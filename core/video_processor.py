"""
core/video_processor.py
------------------------
Orchestrates frame-by-frame video ingestion, detection, annotation,
and result aggregation. Supports progress callbacks for UI integration.
"""

import cv2
import json
import csv
from pathlib import Path
from typing import Callable, Optional
from dataclasses import dataclass, field

from core.detector import BarcodeDetector, BarcodeResult


@dataclass
class VideoReport:
    """Summary report produced after processing a video."""
    source_path: str
    total_frames: int
    processed_frames: int
    duration_sec: float
    fps: float
    unique_barcodes: list[BarcodeResult] = field(default_factory=list)
    processing_time_sec: float = 0.0

    @property
    def unique_count(self) -> int:
        return len(self.unique_barcodes)

    def to_dict(self) -> dict:
        return {
            "source": self.source_path,
            "duration_sec": round(self.duration_sec, 2),
            "fps": round(self.fps, 2),
            "total_frames": self.total_frames,
            "processed_frames": self.processed_frames,
            "processing_time_sec": round(self.processing_time_sec, 2),
            "unique_barcodes_found": self.unique_count,
            "barcodes": [b.to_dict() for b in self.unique_barcodes],
        }

    def save_json(self, path: Path):
        path.write_text(json.dumps(self.to_dict(), indent=2))

    def save_csv(self, path: Path):
        with open(path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["data", "type", "frame",
                                                    "timestamp_sec", "x", "y", "w", "h"])
            writer.writeheader()
            for b in self.unique_barcodes:
                writer.writerow({
                    "data": b.data,
                    "type": b.barcode_type,
                    "frame": b.frame_number,
                    "timestamp_sec": b.timestamp_sec,
                    "x": b.rect[0], "y": b.rect[1],
                    "w": b.rect[2], "h": b.rect[3],
                })


class VideoProcessor:
    """
    Processes a video file end-to-end:
    - Reads frames at configurable intervals (frame_skip)
    - Runs BarcodeDetector on each frame
    - Optionally writes an annotated output video
    - Returns a structured VideoReport
    """

    def __init__(
        self,
        frame_skip: int = 2,          # process every Nth frame (speed/accuracy tradeoff)
        save_annotated: bool = True,
        output_dir: Path = Path("output"),
        detector_kwargs: Optional[dict] = None,
    ):
        self.frame_skip = max(1, frame_skip)
        self.save_annotated = save_annotated
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.detector = BarcodeDetector(**(detector_kwargs or {}))

    def process(
        self,
        video_path: str | Path,
        progress_cb: Optional[Callable[[int, int], None]] = None,
    ) -> VideoReport:
        """
        Process a video file.

        Args:
            video_path:   Path to input video.
            progress_cb:  Optional callback(current_frame, total_frames).

        Returns:
            VideoReport with all decoded barcodes and metadata.
        """
        import time
        video_path = Path(video_path)
        cap = cv2.VideoCapture(str(video_path))

        if not cap.isOpened():
            raise FileNotFoundError(f"Cannot open video: {video_path}")

        fps          = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width        = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height       = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        duration_sec = total_frames / fps

        # Output annotated video writer
        writer = None
        annotated_path = None
        if self.save_annotated:
            stem = video_path.stem
            annotated_path = self.output_dir / f"{stem}_annotated.mp4"
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = cv2.VideoWriter(str(annotated_path), fourcc, fps, (width, height))

        self.detector.reset_dedup()
        all_results: list[BarcodeResult] = []
        frame_num = 0
        processed = 0
        t_start = time.perf_counter()

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            results = []
            if frame_num % self.frame_skip == 0:
                results = self.detector.detect_frame(frame, frame_num, fps)
                all_results.extend(results)
                processed += 1

            if writer is not None:
                annotated = self.detector.annotate_frame(frame, results)
                writer.write(annotated)

            if progress_cb and frame_num % 30 == 0:
                progress_cb(frame_num, total_frames)

            frame_num += 1

        cap.release()
        if writer:
            writer.release()

        t_elapsed = time.perf_counter() - t_start

        report = VideoReport(
            source_path=str(video_path),
            total_frames=total_frames,
            processed_frames=processed,
            duration_sec=duration_sec,
            fps=fps,
            unique_barcodes=all_results,
            processing_time_sec=t_elapsed,
        )

        # Auto-save results
        stem = video_path.stem
        report.save_json(self.output_dir / f"{stem}_results.json")
        report.save_csv(self.output_dir / f"{stem}_results.csv")

        return report, annotated_path