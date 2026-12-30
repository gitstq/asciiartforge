# AsciiArtForge

Convert PGM / PPM / BMP images to ASCII art. Zero-dependency Python 3:
hand-written parsers for Netpbm (P2/P3/P5/P6) and 24-bit uncompressed
BMP, multiple character ramps, Floyd-Steinberg dithering, aspect-ratio
correction, inversion and borders.

[简体中文](README.md) · [繁體中文](README.zh-TW.md)

## Quick start

```bash
python3 asciiartforge.py photo.ppm -w 100
python3 asciiartforge.py logo.bmp -w 60 --ramp blocks --border
cat image.pgm | python3 asciiartforge.py - -w 80 --dither --invert
```

## Options

| Option | Description |
| --- | --- |
| `-w, --width` | Output width in characters (default 80) |
| `--height` | Output lines (default: derived from aspect ratio) |
| `--ramp` | Ramp name: `standard` / `detailed` / `blocks` / `binary` / `minimal` / `digits`, or a custom dark-to-bright string |
| `--invert` | Invert luminance |
| `--dither` | Floyd-Steinberg dithering |
| `--border` | Draw a border |
| `--char-aspect` | Character height/width ratio (default 0.5) |
| `-o, --output` | Write to a file instead of stdout |

## Library API

```python
import asciiartforge as af

with open("photo.ppm", "rb") as fh:
    image = af.load_image(fh.read())   # sniffs PGM/PPM/BMP
art = af.convert(image, width=100, ramp="blocks", dither=True, border=True)
print(art)
```

Main functions: `parse_pnm`, `parse_bmp`, `load_image`, `to_grayscale`,
`resize_gray`, `convert`. Ramps live in the `RAMPS` dict, ordered dark
to bright.

## Notes

- PNM comments (`#`) and any maxval (1-65535, including 16-bit
  big-endian samples) are supported and scaled to 0-255.
- BMP support covers 24-bit uncompressed files (BITMAPINFOHEADER),
  both bottom-up and top-down.
- Downscaling uses area-weighted box averaging; luminance uses the
  Rec. 601 coefficients.

## Tests

```bash
python3 -m unittest test_asciiartforge -v
```

## License

MIT
