"""
core/detector.py
----------------
Barcode detection and decoding engine using zxing-cpp + OpenCV.
Works on Windows, macOS, and Linux with no native DLL setup required.

Supported formats (via zxing-cpp):
  QR Code, Micro QR, Data Matrix, Aztec, PDF417, Code 128, Code 39,
  Code 93, EAN-8/13, UPC-A/E, ITF, Codabar, DataBar, and more.
"""

import cv2
import numpy as np
import zxingcpp
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class BarcodeResult:
    """Immutable record of a single decoded barcode."""
    data: str
    barcode_type: str
    polygon: list           # list of (x, y) corner points
    rect: tuple             # bounding box (x, y, w, h)
    frame_number: int
    timestamp_sec: float
    confidence: str = "HIGH"

    def to_dict(self) -> dict:
        return {
            "data": self.data,
            "type": self.barcode_type,
            "rect": {"x": self.rect[0], "y": self.rect[1],
                     "w": self.rect[2], "h": self.rect[3]},
            "frame": self.frame_number,
            "timestamp_sec": round(self.timestamp_sec, 3),
        }


class BarcodeDetector:
    """
    Professional barcode detector powered by zxing-cpp:
    - Pure Python wheels -- no native DLL setup on any platform
    - Multi-format: QR, EAN, Code128, DataMatrix, Aztec, PDF417, ...
    - Adaptive CLAHE preprocessing for low-quality footage
    - Frame-level deduplication
    - Annotated frame output with polygon overlays
    """

    ANNOTATION_COLOR = (0, 230, 118)   # green
    TEXT_COLOR       = (255, 255, 255)

    def __init__(
        self,
        preprocess: bool = True,
        dedup_window: int = 30,
        min_confidence_pixels: int = 20,
    ):
        self.preprocess = preprocess
        self.dedup_window = dedup_window
        self.min_confidence_pixels = min_confidence_pixels
        self._seen: dict[str, int] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def detect_frame(self, frame: np.ndarray, frame_num: int = 0,
                     fps: float = 30.0) -> list[BarcodeResult]:
        """Detect and decode all barcodes in a single BGR frame."""
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        if self.preprocess:
            rgb = self._preprocess_rgb(rgb)

        raw_codes = zxingcpp.read_barcodes(rgb)

        results = []
        for code in raw_codes:
            data = (code.text or "").strip()
            if not data:
                continue

            pos = code.position
            polygon = [
                (pos.top_left.x,     pos.top_left.y),
                (pos.top_right.x,    pos.top_right.y),
                (pos.bottom_right.x, pos.bottom_right.y),
                (pos.bottom_left.x,  pos.bottom_left.y),
            ]

            xs = [p[0] for p in polygon]
            ys = [p[1] for p in polygon]
            x, y = min(xs), min(ys)
            w, h = max(xs) - x, max(ys) - y

            if w < self.min_confidence_pixels or h < self.min_confidence_pixels:
                continue

            last_seen = self._seen.get(data, -self.dedup_window - 1)
            if (frame_num - last_seen) < self.dedup_window:
                continue
            self._seen[data] = frame_num

            ts = frame_num / fps if fps > 0 else 0.0
            barcode_type = str(code.format).replace("BarcodeFormat.", "")

            results.append(BarcodeResult(
                data=data,
                barcode_type=barcode_type,
                polygon=polygon,
                rect=(x, y, w, h),
                frame_number=frame_num,
                timestamp_sec=ts,
            ))

        return results

    def annotate_frame(self, frame: np.ndarray,
                       results: list[BarcodeResult]) -> np.ndarray:
        """Draw bounding polygons and decoded text onto a BGR frame."""
        annotated = frame.copy()
        for r in results:
            pts = np.array(r.polygon, dtype=np.int32)
            cv2.polylines(annotated, [pts], True, self.ANNOTATION_COLOR, 2)

            x, y, w, h = r.rect
            overlay = annotated.copy()
            cv2.rectangle(overlay, (x, y - 28), (x + w, y), (0, 0, 0), -1)
            cv2.addWeighted(overlay, 0.55, annotated, 0.45, 0, annotated)

            label = f"[{r.barcode_type}] {r.data}"
            if len(label) > 50:
                label = label[:47] + "..."
            cv2.putText(annotated, label, (x + 4, y - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.52,
                        self.TEXT_COLOR, 1, cv2.LINE_AA)

        return annotated

    def reset_dedup(self):
        """Clear deduplication memory (call between separate inputs)."""
        self._seen.clear()

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    def _preprocess_rgb(self, rgb: np.ndarray) -> np.ndarray:
        """CLAHE contrast enhancement + Gaussian denoise."""
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        denoised = cv2.GaussianBlur(enhanced, (3, 3), 0)
        return cv2.cvtColor(denoised, cv2.COLOR_GRAY2RGB)