# AsciiArtForge

把 PGM / PPM / BMP 圖片轉成 ASCII 藝術。零相依 Python 3，手工解析
Netpbm（P2/P3/P5/P6）與 24 位元未壓縮 BMP，灰階映射多套字元集，
支援 Floyd-Steinberg 抖動、寬高比校正、反色與邊框。

[简体中文](README.md) · [English](README.en.md)

## 快速開始

```bash
python3 asciiartforge.py photo.ppm -w 100
python3 asciiartforge.py logo.bmp -w 60 --ramp blocks --border
cat image.pgm | python3 asciiartforge.py - -w 80 --dither --invert
```

## 選項

| 選項 | 說明 |
| --- | --- |
| `-w, --width` | 輸出寬度（字元數，預設 80） |
| `--height` | 輸出行數（預設依寬高比推導） |
| `--ramp` | 字元集：`standard` / `detailed` / `blocks` / `binary` / `minimal` / `digits`，或自訂由暗到亮的字串 |
| `--invert` | 反色 |
| `--dither` | Floyd-Steinberg 抖動 |
| `--border` | 加邊框 |
| `--char-aspect` | 字元高寬比（預設 0.5，終端字型約 2:1） |
| `-o, --output` | 寫入檔案而非 stdout |

## 函式庫 API

```python
import asciiartforge as af

with open("photo.ppm", "rb") as fh:
    image = af.load_image(fh.read())   # 自動識別 PGM/PPM/BMP
art = af.convert(image, width=100, ramp="blocks", dither=True, border=True)
print(art)
```

主要函式：`parse_pnm`、`parse_bmp`、`load_image`、`to_grayscale`、
`resize_gray`、`convert`。字元集在 `RAMPS` 字典中，由暗到亮排列。

## 說明

- PNM 支援註解（`#`）、任意 maxval（1–65535，含 16 位元大端取樣），自動縮放至 0–255。
- BMP 僅支援 24 位元未壓縮（BITMAPINFOHEADER），由下而上與由上而下皆可。
- 縮放採用面積加權盒式平均，縮小不遺失細節；亮度用 Rec. 601 係數。

## 測試

```bash
python3 -m unittest test_asciiartforge -v
```

## 授權

MIT
