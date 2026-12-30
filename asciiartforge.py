"""AsciiArtForge — convert PGM/PPM/BMP images to ASCII art.

Zero-dependency Python 3. Parses Netpbm P2/P3/P5/P6 and 24-bit
uncompressed BMP by hand, maps luminance to character ramps, and
supports Floyd-Steinberg dithering, aspect-ratio correction,
inversion and borders. Library API + CLI.
"""

from __future__ import annotations

import argparse
import struct
import sys
from dataclasses import dataclass

__version__ = "0.1.0"
__all__ = [
    "Image", "RAMPS", "parse_pnm", "parse_bmp", "load_image",
    "to_grayscale", "resize_gray", "convert", "main",
]

# Character ramps ordered from darkest (least ink) to brightest.
# A ramp maps luminance 0..255 onto its characters left to right,
# so the first character represents black and the last white.
RAMPS = {
    "standard": " .:-=+*#%@",
    "detailed": " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$",
    "blocks": " ░▒▓█",
    "binary": " #",
    "minimal": " .#",
    "digits": " .123456789",
}


@dataclass
class Image:
    """An image as rows of (r, g, b) tuples, each channel 0..255."""

    width: int
    height: int
    pixels: list  # list[list[tuple[int, int, int]]]

    def __post_init__(self):
        if self.width <= 0 or self.height <= 0:
            raise ValueError("image dimensions must be positive")
        if len(self.pixels) != self.height:
            raise ValueError("pixel rows do not match height")
        for row in self.pixels:
            if len(row) != self.width:
                raise ValueError("pixel row does not match width")


# ---------------------------------------------------------------- parsing

def _pnm_tokens(data: bytes):
    """Yield whitespace-separated header tokens, skipping # comments."""
    i, n = 0, len(data)
    while i < n:
        c = data[i:i + 1]
        if c == b"#":
            while i < n and data[i:i + 1] not in (b"\n", b"\r"):
                i += 1
        elif c.isspace():
            i += 1
        else:
            j = i
            while j < n and not data[j:j + 1].isspace() and data[j:j + 1] != b"#":
                j += 1
            yield data[i:j], j
            i = j


def parse_pnm(data: bytes) -> Image:
    """Parse a Netpbm image: P2/P5 (PGM gray) or P3/P6 (PPM color)."""
    tokens = _pnm_tokens(data)
    try:
        magic, pos = next(tokens)
        if magic not in (b"P2", b"P3", b"P5", b"P6"):
            raise ValueError(f"unsupported Netpbm magic: {magic!r}")
        width_tok, pos = next(tokens)
        height_tok, pos = next(tokens)
        maxval_tok, pos = next(tokens)
    except StopIteration:
        raise ValueError("truncated Netpbm header") from None
    width, height, maxval = int(width_tok), int(height_tok), int(maxval_tok)
    if width <= 0 or height <= 0:
        raise ValueError("image dimensions must be positive")
    if not 1 <= maxval <= 65535:
        raise ValueError("maxval must be in 1..65535")
    channels = 3 if magic in (b"P3", b"P6") else 1
    count = width * height * channels

    def scale(v: int) -> int:
        return (v * 255 + maxval // 2) // maxval

    if magic in (b"P2", b"P3"):  # ASCII samples
        values = []
        for tok, _ in tokens:
            values.append(scale(int(tok)))
            if len(values) == count:
                break
        if len(values) < count:
            raise ValueError("truncated Netpbm pixel data")
    else:  # binary samples start after a single whitespace byte
        start = pos + 1
        if maxval > 255:
            raw = data[start:start + count * 2]
            if len(raw) < count * 2:
                raise ValueError("truncated Netpbm pixel data")
            values = [scale(struct.unpack_from(">H", raw, i * 2)[0])
                      for i in range(count)]
        else:
            raw = data[start:start + count]
            if len(raw) < count:
                raise ValueError("truncated Netpbm pixel data")
            values = [scale(b) for b in raw]

    pixels = []
    idx = 0
    for _ in range(height):
        row = []
        for _ in range(width):
            if channels == 3:
                row.append((values[idx], values[idx + 1], values[idx + 2]))
                idx += 3
            else:
                v = values[idx]
                row.append((v, v, v))
                idx += 1
        pixels.append(row)
    return Image(width, height, pixels)


def parse_bmp(data: bytes) -> Image:
    """Parse a 24-bit uncompressed BMP (BITMAPINFOHEADER)."""
    if len(data) < 54 or data[:2] != b"BM":
        raise ValueError("not a BMP file")
    data_offset = struct.unpack_from("<I", data, 10)[0]
    header_size = struct.unpack_from("<I", data, 14)[0]
    if header_size < 40:
        raise ValueError("unsupported BMP header (need BITMAPINFOHEADER)")
    width = struct.unpack_from("<i", data, 18)[0]
    raw_height = struct.unpack_from("<i", data, 22)[0]
    planes = struct.unpack_from("<H", data, 26)[0]
    bpp = struct.unpack_from("<H", data, 28)[0]
    compression = struct.unpack_from("<I", data, 30)[0]
    if planes != 1 or bpp != 24 or compression != 0:
        raise ValueError("only 24-bit uncompressed BMP is supported")
    if width <= 0 or raw_height == 0:
        raise ValueError("invalid BMP dimensions")
    top_down = raw_height < 0
    height = abs(raw_height)
    row_size = ((width * 3 + 3) // 4) * 4  # rows padded to 4 bytes
    if len(data) < data_offset + row_size * height:
        raise ValueError("truncated BMP pixel data")

    pixels = []
    for y in range(height):
        src_y = y if top_down else height - 1 - y
        base = data_offset + src_y * row_size
        row = []
        for x in range(width):
            b, g, r = data[base + x * 3: base + x * 3 + 3]
            row.append((r, g, b))
        pixels.append(row)
    return Image(width, height, pixels)


def load_image(data: bytes) -> Image:
    """Sniff the format from magic bytes and parse PNM or BMP."""
    if data[:2] in (b"P2", b"P3", b"P5", b"P6"):
        return parse_pnm(data)
    if data[:2] == b"BM":
        return parse_bmp(data)
    raise ValueError("unsupported image format (expected PGM/PPM/BMP)")


# -------------------------------------------------------------- conversion

def luminance(r: int, g: int, b: int) -> float:
    """Rec. 601 luma, 0..255."""
    return 0.299 * r + 0.587 * g + 0.114 * b


def to_grayscale(image: Image) -> list:
    """Return rows of luminance floats 0..255."""
    return [[luminance(r, g, b) for (r, g, b) in row] for row in image.pixels]


def resize_gray(gray: list, out_w: int, out_h: int) -> list:
    """Box-average downscale (or nearest upscale) a grayscale grid."""
    in_h = len(gray)
    in_w = len(gray[0]) if in_h else 0
    if in_w == 0 or in_h == 0:
        raise ValueError("empty grayscale grid")
    if out_w <= 0 or out_h <= 0:
        raise ValueError("output dimensions must be positive")
    out = []
    for oy in range(out_h):
        y0 = oy * in_h / out_h
        y1 = (oy + 1) * in_h / out_h
        row = []
        for ox in range(out_w):
            x0 = ox * in_w / out_w
            x1 = (ox + 1) * in_w / out_w
            total = 0.0
            weight = 0.0
            yi = int(y0)
            while yi < y1 and yi < in_h:
                wy = min(y1, yi + 1) - max(y0, yi)
                xi = int(x0)
                while xi < x1 and xi < in_w:
                    wx = min(x1, xi + 1) - max(x0, xi)
                    total += gray[yi][xi] * wx * wy
                    weight += wx * wy
                    xi += 1
                yi += 1
            row.append(total / weight if weight else 0.0)
        out.append(row)
    return out


def _resolve_ramp(ramp: str) -> str:
    chars = RAMPS.get(ramp, ramp)
    if len(chars) < 2:
        raise ValueError("ramp needs at least 2 characters")
    return chars


def convert(image: Image, width: int = 80, ramp: str = "standard",
            invert: bool = False, dither: bool = False,
            border: bool = False, char_aspect: float = 0.5,
            height: int | None = None) -> str:
    """Render *image* as ASCII art text.

    ``width`` is the output width in characters. Output height is
    derived from the image aspect ratio corrected by ``char_aspect``
    (character height/width ratio, ~0.5 for typical terminals)
    unless ``height`` is given explicitly. ``ramp`` is a name from
    RAMPS or a custom string ordered dark to bright.
    """
    if width <= 0:
        raise ValueError("width must be positive")
    if char_aspect <= 0:
        raise ValueError("char_aspect must be positive")
    chars = _resolve_ramp(ramp)
    if height is None:
        height = max(1, round(width * image.height / image.width * char_aspect))
    if height <= 0:
        raise ValueError("height must be positive")

    gray = resize_gray(to_grayscale(image), width, height)
    if invert:
        gray = [[255.0 - v for v in row] for row in gray]

    levels = len(chars)
    lines = []
    if dither:
        work = [row[:] for row in gray]
        for y in range(height):
            line = []
            for x in range(width):
                old = min(255.0, max(0.0, work[y][x]))
                idx = round(old / 255.0 * (levels - 1))
                line.append(chars[idx])
                err = old - idx / (levels - 1) * 255.0
                # Floyd-Steinberg error diffusion
                if x + 1 < width:
                    work[y][x + 1] += err * 7 / 16
                if y + 1 < height:
                    if x > 0:
                        work[y + 1][x - 1] += err * 3 / 16
                    work[y + 1][x] += err * 5 / 16
                    if x + 1 < width:
                        work[y + 1][x + 1] += err * 1 / 16
            lines.append("".join(line))
    else:
        for row in gray:
            lines.append("".join(
                chars[min(levels - 1, max(0, round(v / 255.0 * (levels - 1))))]
                for v in row))

    if border:
        edge = "+" + "-" * width + "+"
        lines = [edge] + ["|" + line + "|" for line in lines] + [edge]
    return "\n".join(lines)


# --------------------------------------------------------------------- CLI

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="asciiartforge",
        description="Convert a PGM/PPM/BMP image to ASCII art.")
    parser.add_argument("input", help="input image path (PGM/PPM/BMP), - for stdin")
    parser.add_argument("-w", "--width", type=int, default=80,
                        help="output width in characters (default 80)")
    parser.add_argument("--height", type=int, default=None,
                        help="output height in lines (default: from aspect)")
    parser.add_argument("--ramp", default="standard",
                        help="ramp name (%s) or custom dark-to-bright string"
                             % ", ".join(sorted(RAMPS)))
    parser.add_argument("--invert", action="store_true", help="invert luminance")
    parser.add_argument("--dither", action="store_true",
                        help="Floyd-Steinberg dithering")
    parser.add_argument("--border", action="store_true", help="draw a border")
    parser.add_argument("--char-aspect", type=float, default=0.5,
                        help="character height/width ratio (default 0.5)")
    parser.add_argument("-o", "--output", default=None,
                        help="write art to this file instead of stdout")
    parser.add_argument("--version", action="version",
                        version=f"asciiartforge {__version__}")
    args = parser.parse_args(argv)

    try:
        if args.input == "-":
            data = sys.stdin.buffer.read()
        else:
            with open(args.input, "rb") as fh:
                data = fh.read()
        art = convert(load_image(data), width=args.width, ramp=args.ramp,
                      invert=args.invert, dither=args.dither,
                      border=args.border, char_aspect=args.char_aspect,
                      height=args.height)
    except (OSError, ValueError) as exc:
        print(f"asciiartforge: {exc}", file=sys.stderr)
        return 1

    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(art + "\n")
    else:
        print(art)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
