import io
import struct
import unittest
from contextlib import redirect_stderr, redirect_stdout

import asciiartforge as af


def gray_image(rows):
    return af.Image(len(rows[0]), len(rows),
                    [[(v, v, v) for v in row] for row in rows])


def make_bmp(rows, top_down=False):
    """Build a 24-bit BMP from rows of (r, g, b)."""
    h, w = len(rows), len(rows[0])
    row_size = ((w * 3 + 3) // 4) * 4
    body = bytearray()
    order = range(h) if top_down else range(h - 1, -1, -1)
    for y in order:
        line = bytearray()
        for (r, g, b) in rows[y]:
            line += bytes((b, g, r))
        line += b"\x00" * (row_size - w * 3)
        body += line
    offset = 54
    header = b"BM" + struct.pack("<IHHI", offset + len(body), 0, 0, offset)
    dib = struct.pack("<IiiHHIIiiII", 40, w, -h if top_down else h,
                      1, 24, 0, len(body), 2835, 2835, 0, 0)
    return header + dib + bytes(body)


class TestPnm(unittest.TestCase):
    def test_p2_ascii_gray(self):
        img = af.parse_pnm(b"P2\n2 2\n255\n0 128 255 64\n")
        self.assertEqual((img.width, img.height), (2, 2))
        self.assertEqual(img.pixels[0][1], (128, 128, 128))

    def test_p2_comments_and_maxval_scaling(self):
        img = af.parse_pnm(b"P2 # demo\n# full line\n2 1\n15\n0 15\n")
        self.assertEqual(img.pixels[0], [(0, 0, 0), (255, 255, 255)])

    def test_p3_ascii_color(self):
        img = af.parse_pnm(b"P3\n1 1\n255\n255 0 0\n")
        self.assertEqual(img.pixels[0][0], (255, 0, 0))

    def test_p5_binary_gray(self):
        img = af.parse_pnm(b"P5\n3 1\n255\n" + bytes((0, 127, 255)))
        self.assertEqual([p[0] for p in img.pixels[0]], [0, 127, 255])

    def test_p6_binary_color(self):
        img = af.parse_pnm(b"P6\n1 2\n255\n" + bytes((1, 2, 3, 4, 5, 6)))
        self.assertEqual(img.pixels, [[(1, 2, 3)], [(4, 5, 6)]])

    def test_p5_16bit_big_endian(self):
        data = b"P5\n2 1\n65535\n" + struct.pack(">HH", 0, 65535)
        img = af.parse_pnm(data)
        self.assertEqual(img.pixels[0], [(0, 0, 0), (255, 255, 255)])

    def test_pnm_truncated(self):
        with self.assertRaises(ValueError):
            af.parse_pnm(b"P5\n4 4\n255\n\x00\x01")

    def test_pnm_bad_magic(self):
        with self.assertRaises(ValueError):
            af.parse_pnm(b"P9\n1 1\n255\n0\n")

    def test_pnm_bad_maxval(self):
        with self.assertRaises(ValueError):
            af.parse_pnm(b"P2\n1 1\n0\n0\n")


class TestBmp(unittest.TestCase):
    def test_bmp_bottom_up(self):
        data = make_bmp([[(255, 0, 0), (0, 255, 0)],
                         [(0, 0, 255), (255, 255, 255)]])
        img = af.parse_bmp(data)
        self.assertEqual(img.pixels[0][0], (255, 0, 0))
        self.assertEqual(img.pixels[1][1], (255, 255, 255))

    def test_bmp_top_down(self):
        data = make_bmp([[(10, 20, 30)], [(40, 50, 60)]], top_down=True)
        img = af.parse_bmp(data)
        self.assertEqual(img.pixels, [[(10, 20, 30)], [(40, 50, 60)]])

    def test_bmp_row_padding_odd_width(self):
        data = make_bmp([[(1, 2, 3), (4, 5, 6), (7, 8, 9)]])
        img = af.parse_bmp(data)
        self.assertEqual(img.pixels[0][2], (7, 8, 9))

    def test_bmp_rejects_32bit(self):
        data = bytearray(make_bmp([[(0, 0, 0)]]))
        struct.pack_into("<H", data, 28, 32)
        with self.assertRaises(ValueError):
            af.parse_bmp(bytes(data))

    def test_bmp_truncated(self):
        with self.assertRaises(ValueError):
            af.parse_bmp(make_bmp([[(0, 0, 0)] * 4] * 4)[:60])

    def test_load_image_sniffing(self):
        self.assertEqual(af.load_image(b"P2\n1 1\n255\n7\n").pixels[0][0],
                         (7, 7, 7))
        self.assertEqual(af.load_image(make_bmp([[(9, 8, 7)]])).pixels[0][0],
                         (9, 8, 7))
        with self.assertRaises(ValueError):
            af.load_image(b"\x89PNG....")


class TestConvert(unittest.TestCase):
    def test_black_and_white(self):
        art = af.convert(gray_image([[0, 255]]), width=2, height=1)
        self.assertEqual(art, " @")

    def test_invert(self):
        art = af.convert(gray_image([[0, 255]]), width=2, height=1,
                         invert=True)
        self.assertEqual(art, "@ ")

    def test_gradient_order(self):
        art = af.convert(gray_image([[0, 64, 128, 192, 255]]),
                         width=5, height=1)
        ramp = af.RAMPS["standard"]
        idx = [ramp.index(c) for c in art]
        self.assertEqual(idx, sorted(idx))
        self.assertEqual(art[0], " ")
        self.assertEqual(art[-1], "@")

    def test_aspect_correction_default(self):
        # square image, width 10, char_aspect 0.5 -> 5 lines
        img = gray_image([[128] * 10 for _ in range(10)])
        lines = af.convert(img, width=10).split("\n")
        self.assertEqual(len(lines), 5)
        self.assertTrue(all(len(l) == 10 for l in lines))

    def test_char_aspect_one(self):
        img = gray_image([[128] * 4 for _ in range(4)])
        self.assertEqual(len(af.convert(img, width=4,
                                        char_aspect=1.0).split("\n")), 4)

    def test_explicit_height(self):
        img = gray_image([[128] * 4 for _ in range(4)])
        self.assertEqual(len(af.convert(img, width=4, height=3).split("\n")), 3)

    def test_downscale_box_average(self):
        # left half black, right half white -> " @"
        img = gray_image([[0, 0, 255, 255]])
        self.assertEqual(af.convert(img, width=2, height=1), " @")
        # uniform mix averages to mid gray
        img = gray_image([[0, 255]])
        art = af.convert(img, width=1, height=1)
        self.assertIn(art, af.RAMPS["standard"][3:7])

    def test_blocks_ramp(self):
        art = af.convert(gray_image([[0, 255]]), width=2, height=1,
                         ramp="blocks")
        self.assertEqual(art, " █")

    def test_custom_ramp(self):
        art = af.convert(gray_image([[0, 128, 255]]), width=3, height=1,
                         ramp="ab")
        self.assertEqual(art, "abb")

    def test_bad_ramp(self):
        with self.assertRaises(ValueError):
            af.convert(gray_image([[0]]), width=1, height=1, ramp="x")

    def test_border(self):
        art = af.convert(gray_image([[255]]), width=1, height=1, border=True)
        self.assertEqual(art, "+-+\n|@|\n+-+")

    def test_dither_mid_gray_mixes(self):
        img = gray_image([[128] * 8 for _ in range(8)])
        art = af.convert(img, width=8, height=8, ramp="binary", dither=True)
        chars = set(art.replace("\n", ""))
        self.assertEqual(chars, {" ", "#"})
        plain = af.convert(img, width=8, height=8, ramp="binary")
        self.assertEqual(set(plain.replace("\n", "")), {"#"})

    def test_dither_extremes_unchanged(self):
        img = gray_image([[0, 255], [255, 0]])
        art = af.convert(img, width=2, height=2, ramp="binary", dither=True)
        self.assertEqual(art, " #\n# ")

    def test_luminance_weights(self):
        self.assertAlmostEqual(af.luminance(255, 0, 0), 76.245, places=2)
        self.assertAlmostEqual(af.luminance(0, 255, 0), 149.685, places=2)
        self.assertAlmostEqual(af.luminance(255, 255, 255), 255.0, places=6)

    def test_resize_upscale(self):
        out = af.resize_gray([[0.0, 255.0]], 4, 1)
        self.assertEqual(out[0][0], 0.0)
        self.assertEqual(out[0][-1], 255.0)

    def test_invalid_width(self):
        with self.assertRaises(ValueError):
            af.convert(gray_image([[0]]), width=0)


class TestCli(unittest.TestCase):
    def run_cli(self, argv, stdin=b""):
        out, err = io.StringIO(), io.StringIO()
        old = af.sys.stdin
        af.sys.stdin = io.TextIOWrapper(io.BytesIO(stdin))
        try:
            with redirect_stdout(out), redirect_stderr(err):
                code = af.main(argv)
        finally:
            af.sys.stdin = old
        return code, out.getvalue(), err.getvalue()

    def test_cli_stdin(self):
        code, out, _ = self.run_cli(["-", "-w", "2", "--height", "1"],
                                    b"P2\n2 1\n255\n0 255\n")
        self.assertEqual(code, 0)
        self.assertEqual(out, " @\n")

    def test_cli_border_and_invert(self):
        code, out, _ = self.run_cli(
            ["-", "-w", "1", "--height", "1", "--border", "--invert"],
            b"P2\n1 1\n255\n255\n")
        self.assertEqual(code, 0)
        self.assertEqual(out, "+-+\n| |\n+-+\n")

    def test_cli_bad_input(self):
        code, _, err = self.run_cli(["-"], b"not an image")
        self.assertEqual(code, 1)
        self.assertIn("asciiartforge:", err)

    def test_cli_missing_file(self):
        code, _, _ = self.run_cli(["/nonexistent/nope.pgm"])
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
