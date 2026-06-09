"""
core/image_processor.py
------------------------
Handles barcode detection on single images or entire folders of images.
Produces annotated image output + JSON/CSV reports — mirrors the
VideoProcessor API so the CLI can treat both uniformly.
"""

import cv2
import json
import csv
import time
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional

from core.detector import BarcodeDetector, BarcodeResult

# Supported image extensions
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif", ".webp"}


@dataclass
class ImageReport:
    """Summary report produced after processing one or more images."""
    source_path: str
    image_count: int
    all_barcodes: list[BarcodeResult] = field(default_factory=list)
    processing_time_sec: float = 0.0
    per_image: dict = field(default_factory=dict)   # {filename: [BarcodeResult]}

    @property
    def unique_count(self) -> int:
        return len(self.all_barcodes)

    def to_dict(self) -> dict:
        return {
            "source": self.source_path,
            "image_count": self.image_count,
            "processing_time_sec": round(self.processing_time_sec, 3),
            "total_barcodes_found": self.unique_count,
            "barcodes": [b.to_dict() for b in self.all_barcodes],
            "per_image": {
                img: [b.to_dict() for b in barcodes]
                for img, barcodes in self.per_image.items()
            },
        }

    def save_json(self, path: Path):
        path.write_text(json.dumps(self.to_dict(), indent=2))

    def save_csv(self, path: Path):
        with open(path, "w", newline="") as f:
            writer = csv.DictWriter(
                f, fieldnames=["source_file", "data", "type", "x", "y", "w", "h"]
            )
            writer.writeheader()
            for img, barcodes in self.per_image.items():
                for b in barcodes:
                    writer.writerow({
                        "source_file": img,
                        "data": b.data,
                        "type": b.barcode_type,
                        "x": b.rect[0], "y": b.rect[1],
                        "w": b.rect[2], "h": b.rect[3],
                    })


class ImageProcessor:
    """
    Processes single images or entire folders.

    Features:
    - Auto-detects single file vs. folder input
    - Saves annotated copies with bounding polygons
    - Per-image + aggregate JSON/CSV output
    - Same preprocessing pipeline as video (CLAHE + denoise)
    """

    def __init__(
        self,
        save_annotated: bool = True,
        output_dir: Path = Path("output"),
        detector_kwargs: Optional[dict] = None,
    ):
        self.save_annotated = save_annotated
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        # For images: disable dedup (every image is independent)
        kwargs = {"dedup_window": 0, **(detector_kwargs or {})}
        self.detector = BarcodeDetector(**kwargs)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def process(
        self,
        input_path: str | Path,
        progress_cb=None,
    ) -> tuple[ImageReport, list[Path]]:
        """
        Process a single image file OR a folder of images.

        Returns:
            (ImageReport, list of annotated image paths)
        """
        input_path = Path(input_path)

        if input_path.is_dir():
            image_paths = sorted([
                p for p in input_path.iterdir()
                if p.suffix.lower() in IMAGE_EXTENSIONS
            ])
            if not image_paths:
                raise ValueError(f"No supported images found in: {input_path}")
            source_label = str(input_path)
        elif input_path.is_file():
            if input_path.suffix.lower() not in IMAGE_EXTENSIONS:
                raise ValueError(
                    f"Unsupported image format: {input_path.suffix}\n"
                    f"Supported: {', '.join(sorted(IMAGE_EXTENSIONS))}"
                )
            image_paths = [input_path]
            source_label = str(input_path)
        else:
            raise FileNotFoundError(f"Path not found: {input_path}")

        t_start = time.perf_counter()
        all_barcodes: list[BarcodeResult] = []
        per_image: dict[str, list[BarcodeResult]] = {}
        annotated_paths: list[Path] = []

        for i, img_path in enumerate(image_paths):
            results, ann_path = self._process_single(img_path, i)
            per_image[img_path.name] = results
            all_barcodes.extend(results)
            if ann_path:
                annotated_paths.append(ann_path)
            if progress_cb:
                progress_cb(i + 1, len(image_paths))

        t_elapsed = time.perf_counter() - t_start

        report = ImageReport(
            source_path=source_label,
            image_count=len(image_paths),
            all_barcodes=all_barcodes,
            processing_time_sec=t_elapsed,
            per_image=per_image,
        )

        # Auto-save results
        stem = Path(source_label).stem if input_path.is_file() else input_path.name
        report.save_json(self.output_dir / f"{stem}_results.json")
        report.save_csv(self.output_dir  / f"{stem}_results.csv")

        return report, annotated_paths

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    def _process_single(
        self, img_path: Path, idx: int = 0
    ) -> tuple[list[BarcodeResult], Optional[Path]]:
        """Load, detect, annotate and save one image."""
        frame = cv2.imread(str(img_path))
        if frame is None:
            raise IOError(f"Could not read image: {img_path}")

        # Reset dedup per image so each is independent
        self.detector.reset_dedup()
        results = self.detector.detect_frame(frame, frame_num=0, fps=1.0)

        ann_path = None
        if self.save_annotated:
            annotated = self.detector.annotate_frame(frame, results)
            ann_path = self.output_dir / f"{img_path.stem}_annotated{img_path.suffix}"
            cv2.imwrite(str(ann_path), annotated)

        return results, ann_path