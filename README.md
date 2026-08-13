# 📦 Barcode Detector

<div align="center">

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-4.8%2B-green?logo=opencv&logoColor=white)
![zxing-cpp](https://img.shields.io/badge/zxing--cpp-2.2%2B-orange)
![License](https://img.shields.io/badge/License-MIT-yellow)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)

A production-ready, multi-format barcode and QR code detection pipeline built on **zxing-cpp** and **OpenCV**.  
Supports video files, single images, and batch image folders — all from a single CLI entry point.

</div>

---

## ✨ Features

- 🔍 **Multi-format decoding** — QR Code, Data Matrix, Aztec, PDF417, Code 128, EAN-13, UPC-A, and 15+ more formats
- 🎬 **Three input modes** — video file, single image, or entire folder of images
- 🧠 **Adaptive preprocessing** — CLAHE contrast enhancement + Gaussian denoising for low-quality/blurry inputs
- 🔁 **Frame-level deduplication** — configurable sliding window prevents duplicate detections in video
- 🖼️ **Annotated output** — bounding polygons with decoded labels drawn directly on frames/images
- 📊 **Structured reports** — JSON + CSV saved automatically after every run
- 🎨 **Rich terminal UI** — live progress bar, stats panel, and formatted detection table

---

## 🏗️ Pipeline Architecture

```
Input (CLI --input)
        │
        ▼
 detect_input_type()         ← routes by file extension or is_dir()
        │
        ├──── Video ──────────────► VideoProcessor
        │                               │
        │                          cv2.VideoCapture
        │                               │
        │                      Frame loop (every N-th frame)
        │                               │
        │                      BarcodeDetector.detect_frame()
        │                          ├── BGR → RGB
        │                          ├── CLAHE enhancement
        │                          ├── Gaussian denoise
        │                          ├── zxingcpp.read_barcodes()
        │                          └── Dedup filter (sliding window)
        │                               │
        │                      BarcodeDetector.annotate_frame()
        │                          ├── Polygon overlay
        │                          └── Semi-transparent label
        │                               │
        │                      VideoReport → JSON + CSV + annotated .mp4
        │
        └──── Image / Folder ────► ImageProcessor
                                        │
                                 Collect image paths
                                        │
                                 Per-image loop (dedup reset each image)
                                        │
                                 BarcodeDetector.detect_frame()
                                        │
                                 BarcodeDetector.annotate_frame()
                                        │
                                 ImageReport → JSON + CSV + annotated image(s)
```

---

## 📁 Project Structure

```
BarcodeDetector/
├── main.py                  # CLI entry point — argument parsing & routing
├── requirements.txt         # Python dependencies
├── core/
│   ├── detector.py          # BarcodeDetector — decode + annotate engine
│   ├── image_processor.py   # ImageProcessor  — single image / folder pipeline
│   └── video_processor.py   # VideoProcessor  — frame-by-frame video pipeline
├── utils/
│   └── logger.py            # Rich-based terminal UI (banner, tables, progress)
├── output/                  # Auto-created — holds all result files
└── test_detector.py         # Unit tests
```

---

## ⚙️ Installation

**Requirements:** Python 3.10+

```bash
git clone https://github.com/Shivam98-cd/BarCodeDetection.git
cd BarCodeDetection
pip install -r requirements.txt
```

**Dependencies:**

| Package | Version | Role |
|---|---|---|
| `opencv-python` | ≥ 4.8.0 | Frame I/O, preprocessing, annotation |
| `zxing-cpp` | ≥ 2.2.0 | Multi-format barcode decoding (pure Python wheels) |
| `rich` | ≥ 13.0.0 | Terminal UI |
| `numpy` | ≥ 1.24.0 | Array operations |

> No native DLL setup required — `zxing-cpp` ships pure Python wheels for all platforms.

---

## 🚀 Usage

```bash
# Process a video file
python main.py --input demo.mp4

# Process a single image
python main.py --input barcode.jpg

# Process a folder of images
python main.py --input ./scans/
```

### All CLI Options

| Flag | Default | Description |
|---|---|---|
| `--input` | *(required)* | Video file, image file, or folder path |
| `--output` | `output/` | Directory for all result files |
| `--skip` | `2` | [Video] Process every N-th frame |
| `--dedup` | `30` | [Video] Dedup window in frames |
| `--no-annotate` | `False` | Skip writing annotated output |
| `--no-preprocess` | `False` | Disable CLAHE + Gaussian denoise |

### More Examples

```bash
# Fast scan — every 5th frame, no annotation output
python main.py --input footage.mp4 --skip 5 --no-annotate

# Maximum accuracy — every frame, no dedup
python main.py --input footage.mp4 --skip 1 --dedup 0

# Batch folder with custom output directory
python main.py --input ./scans/ --output ./results/

# Raw input, no preprocessing (fast, good-quality images)
python main.py --input barcode.jpg --no-preprocess
```

---

## 📂 Output Files

Every run writes to `output/` (or `--output`):

```
output/
├── <stem>_results.json        # Full detection report with metadata
├── <stem>_results.csv         # Flat table — one row per barcode
└── <stem>_annotated.mp4       # Annotated video  (video mode)
    or
└── <stem>_annotated.<ext>     # Annotated image(s) (image mode)
```

**Sample JSON output:**
```json
{
  "source": "demo.mp4",
  "duration_sec": 12.5,
  "fps": 30.0,
  "total_frames": 375,
  "processed_frames": 188,
  "processing_time_sec": 3.21,
  "unique_barcodes_found": 2,
  "barcodes": [
    {
      "data": "https://example.com",
      "type": "QRCode",
      "rect": { "x": 120, "y": 80, "w": 200, "h": 200 },
      "frame": 30,
      "timestamp_sec": 1.0
    }
  ]
}
```

---

## 🔬 Core Components

### `BarcodeDetector` — `core/detector.py`
The central inference engine. Per-frame detection with optional stateful deduplication.

**Preprocessing pipeline** (enabled by default):
1. BGR → RGB color conversion
2. RGB → Grayscale
3. CLAHE (`clipLimit=2.0`, `tileGridSize=8×8`) — adaptive histogram equalization
4. Gaussian blur (`3×3`) — noise suppression
5. Grayscale → RGB (zxing-cpp input format)

### `VideoProcessor` — `core/video_processor.py`
Wraps `cv2.VideoCapture` in a configurable frame-sampling loop. Writes an annotated `.mp4` and returns a `VideoReport` dataclass with full metadata.

### `ImageProcessor` — `core/image_processor.py`
Handles single images and batch folders. Resets deduplication state per image so each file is treated independently. Returns an `ImageReport` with per-image and aggregate breakdowns.

### `utils/logger.py`
Rich-powered console output — fully decoupled from pipeline logic. Handles the progress bar, stats panels, and detection tables.

---

## 🗂️ Supported Barcode Formats

| Category | Formats |
|---|---|
| **2D** | QR Code, Micro QR, Data Matrix, Aztec, PDF417 |
| **Linear (retail)** | EAN-8, EAN-13, UPC-A, UPC-E |
| **Linear (industrial)** | Code 128, Code 39, Code 93, ITF, Codabar |
| **GS1** | DataBar Omnidirectional, Stacked, Limited, Expanded |

### Supported Input Formats

| Type | Extensions |
|---|---|
| **Video** | `.mp4` `.avi` `.mov` `.mkv` `.wmv` `.flv` `.webm` `.m4v` |
| **Image** | `.jpg` `.jpeg` `.png` `.bmp` `.tiff` `.tif` `.webp` |

---

## ⚡ Performance Tips

- `--skip 2` (default) halves frame processing with minimal detection loss on typical footage
- `--no-preprocess` cuts per-frame CPU time ~30% — best for high-quality, well-lit images
- The dedup window stops the same barcode flooding your output in long recordings
- For large image batches, parallelism can be added by wrapping `_process_single` in a `ThreadPoolExecutor`

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).
