# AsciiArtForge

把 PGM / PPM / BMP 图片转成 ASCII 艺术。零依赖 Python 3，手工解析
Netpbm（P2/P3/P5/P6）与 24 位未压缩 BMP，灰度映射多套字符集，
支持 Floyd-Steinberg 抖动、宽高比校正、反色与边框。

[繁體中文](README.zh-TW.md) · [English](README.en.md)

## 快速开始

```bash
python3 asciiartforge.py photo.ppm -w 100
python3 asciiartforge.py logo.bmp -w 60 --ramp blocks --border
cat image.pgm | python3 asciiartforge.py - -w 80 --dither --invert
```

## 选项

| 选项 | 说明 |
| --- | --- |
| `-w, --width` | 输出宽度（字符数，默认 80） |
| `--height` | 输出行数（默认按宽高比推导） |
| `--ramp` | 字符集：`standard` / `detailed` / `blocks` / `binary` / `minimal` / `digits`，或自定义由暗到亮的字符串 |
| `--invert` | 反色 |
| `--dither` | Floyd-Steinberg 抖动 |
| `--border` | 加边框 |
| `--char-aspect` | 字符高宽比（默认 0.5，终端字体约 2:1） |
| `-o, --output` | 写入文件而非 stdout |

## 库 API

```python
import asciiartforge as af

with open("photo.ppm", "rb") as fh:
    image = af.load_image(fh.read())   # 自动识别 PGM/PPM/BMP
art = af.convert(image, width=100, ramp="blocks", dither=True, border=True)
print(art)
```

主要函数：`parse_pnm`、`parse_bmp`、`load_image`、`to_grayscale`、
`resize_gray`、`convert`。字符集在 `RAMPS` 字典中，由暗到亮排列。

## 说明

- PNM 支持注释（`#`）、任意 maxval（1–65535，含 16 位大端采样），自动缩放至 0–255。
- BMP 仅支持 24 位未压缩（BITMAPINFOHEADER），自下而上与自上而下均可。
- 缩放采用面积加权盒式平均，缩小不丢细节；亮度用 Rec. 601 系数。

## 测试

```bash
python3 -m unittest test_asciiartforge -v
```

## 许可证

MIT
