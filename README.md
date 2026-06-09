# Barcode Detector

A production-ready, multi-format barcode and QR code detection pipeline built on **zxing-cpp** and **OpenCV**. Supports video files, single images, and batch image folders — all from a single CLI entry point.

---

## Features

- Multi-format decoding: QR Code, Micro QR, Data Matrix, Aztec, PDF417, Code 128, Code 39, Code 93, EAN-8/13, UPC-A/E, ITF, Codabar, DataBar, and more
- Three input modes: video file, single image, or folder of images
- Adaptive CLAHE preprocessing + Gaussian denoising for low-quality inputs
- Frame-level deduplication for video (configurable sliding window)
- Annotated output: bounding polygons with decoded labels overlaid on frames/images
- Structured output: JSON + CSV reports saved automatically
- Rich terminal UI with progress bar, stats panel, and detection table

---

## Pipeline Architecture

```
Input (CLI)
    │
    ▼
detect_input_type()          ← routes by extension or is_dir()
    │
    ├─── Video ──────────────► VideoProcessor
    │                              │
    │                         cv2.VideoCapture
    │                              │
    │                         Frame loop (every N frames via frame_skip)
    │                              │
    │                         BarcodeDetector.detect_frame()
    │                              ├── BGR → RGB conversion
    │                              ├── CLAHE contrast enhancement
    │                              ├── Gaussian denoise
    │                              ├── zxingcpp.read_barcodes()
    │                              └── Dedup filter (sliding window)
    │                              │
    │                         BarcodeDetector.annotate_frame()
    │                              ├── Polygon overlay (polylines)
    │                              └── Label with semi-transparent background
    │                              │
    │                         VideoReport → JSON + CSV + annotated .mp4
    │
    └─── Image / Folder ─────► ImageProcessor
                                   │
                              Collect image paths (single or glob)
                                   │
                              Per-image loop
                                   │
                              BarcodeDetector.detect_frame()  (dedup reset per image)
                                   │
                              BarcodeDetector.annotate_frame()
                                   │
                              ImageReport → JSON + CSV + annotated image(s)
```

---

## Project Structure

```
barcode-detector/
├── main.py                  # CLI entry point — argument parsing and routing
├── requirements.txt
├── core/
│   ├── detector.py          # BarcodeDetector — core decode + annotate engine
│   ├── image_processor.py   # ImageProcessor  — single image / folder pipeline
│   └── video_processor.py   # VideoProcessor  — frame-by-frame video pipeline
├── utils/
│   └── logger.py            # Rich-based terminal UI (banner, tables, progress)
├── output/                  # Auto-created; holds all result files
└── test_detector.py         # Unit tests
```

---

## Installation

Python 3.10+ is required.

```bash
pip install -r requirements.txt
```

**Dependencies:**

| Package | Version | Role |
|---|---|---|
| `opencv-python` | ≥ 4.8.0 | Frame I/O, preprocessing, annotation |
| `zxing-cpp` | ≥ 2.2.0 | Multi-format barcode decoding |
| `rich` | ≥ 13.0.0 | Terminal UI |
| `numpy` | ≥ 1.24.0 | Array operations |

No native DLL setup or additional system libraries required — `zxing-cpp` ships pure Python wheels.

---

## Usage

```bash
# Process a video file
python main.py --input demo.mp4

# Process a single image
python main.py --input barcode.jpg

# Process a folder of images
python main.py --input ./scans/
```

### All Options

| Flag | Default | Description |
|---|---|---|
| `--input` | *(required)* | Video file, image file, or folder |
| `--output` | `output/` | Directory for all result files |
| `--skip` | `2` | [Video] Process every N-th frame |
| `--dedup` | `30` | [Video] Dedup window in frames |
| `--no-annotate` | `False` | Skip writing annotated output |
| `--no-preprocess` | `False` | Disable CLAHE + denoise |

### Examples

```bash
# Fast scan — process every 5th frame, skip annotation
python main.py --input footage.mp4 --skip 5 --no-annotate

# High-quality scan — no dedup, full preprocessing
python main.py --input footage.mp4 --skip 1 --dedup 0

# Batch folder with custom output path
python main.py --input ./scans/ --output ./results/
```

---

## Output

For every run, the pipeline writes to the `output/` directory (or `--output`):

```
output/
├── <stem>_results.json       # Full detection report with metadata
├── <stem>_results.csv        # Flat table — one row per barcode detection
└── <stem>_annotated.mp4      # Video with polygon overlays (if not --no-annotate)
    or
└── <stem>_annotated.<ext>    # Annotated image(s)
```

**JSON report structure (video):**
```json
{
  "source": "demo.mp4",
  "duration_sec": 12.5,
  "fps": 30.0,
  "total_frames": 375,
  "processed_frames": 188,
  "processing_time_sec": 3.21,
  "unique_barcodes_found": 4,
  "barcodes": [
    {
      "data": "https://example.com",
      "type": "QRCode",
      "rect": {"x": 120, "y": 80, "w": 200, "h": 200},
      "frame": 30,
      "timestamp_sec": 1.0
    }
  ]
}
```

---

## Core Components

### `BarcodeDetector` (`core/detector.py`)

The central inference engine. Stateless per-frame detection with optional stateful deduplication.

```python
detector = BarcodeDetector(
    preprocess=True,       # CLAHE + Gaussian denoise
    dedup_window=30,       # suppress re-detection within N frames
    min_confidence_pixels=20,
)

results = detector.detect_frame(frame, frame_num=42, fps=30.0)
annotated = detector.annotate_frame(frame, results)
```

**Preprocessing pipeline** (when `preprocess=True`):
1. BGR → RGB
2. RGB → Grayscale
3. CLAHE (`clipLimit=2.0`, `tileGridSize=8×8`) — adaptive histogram equalization
4. Gaussian blur (`3×3` kernel) — noise reduction
5. Grayscale → RGB (zxing-cpp input format)

### `VideoProcessor` (`core/video_processor.py`)

Wraps OpenCV `VideoCapture` in a frame loop with configurable sampling, deduplication, and annotated video output. Returns a `VideoReport` dataclass with full metadata.

### `ImageProcessor` (`core/image_processor.py`)

Handles single images and batch folders. Resets the deduplication state between images so each is treated as an independent input. Returns an `ImageReport` with per-image and aggregate breakdowns.

### `utils/logger.py`

Rich-powered console output. Provides the progress bar, stats panels, and detection tables. Decoupled from all processing logic — can be replaced or silenced without affecting the pipeline.

---

## Supported Formats

| Category | Formats |
|---|---|
| 2D | QR Code, Micro QR, Data Matrix, Aztec, PDF417 |
| Linear (retail) | EAN-8, EAN-13, UPC-A, UPC-E |
| Linear (industrial) | Code 128, Code 39, Code 93, ITF, Codabar |
| GS1 | DataBar (Omnidirectional, Stacked, Limited, Expanded) |

### Supported Input Formats

| Type | Extensions |
|---|---|
| Video | `.mp4`, `.avi`, `.mov`, `.mkv`, `.wmv`, `.flv`, `.webm`, `.m4v` |
| Image | `.jpg`, `.jpeg`, `.png`, `.bmp`, `.tiff`, `.tif`, `.webp` |

---

## Performance Notes

- `--skip 2` (default) halves the frame processing load with minimal detection loss on typical footage
- `--no-preprocess` reduces per-frame CPU time by ~30% — suitable for high-quality, well-lit input
- The deduplication window prevents the same barcode from flooding the output in long-running captures
- For batch image folders, all I/O is sequential; parallelism can be added by wrapping `_process_single` in a `ThreadPoolExecutor`

---

## License

MIT
