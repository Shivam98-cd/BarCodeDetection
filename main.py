#!/usr/bin/env python3
"""
main.py — Barcode Detector CLI
================================
Automatically handles:
  • Video files  (.mp4, .avi, .mov, .mkv, …)
  • Single image (.jpg, .jpeg, .png, .bmp, .tiff, .webp)
  • Image folder (processes every supported image inside)

Usage:
    python main.py --input path/to/video.mp4
    python main.py --input path/to/photo.jpg
    python main.py --input path/to/images_folder/
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from core.image_processor import IMAGE_EXTENSIONS, ImageProcessor
from core.video_processor import VideoProcessor
from utils.logger import (
    console, print_banner, print_report, print_saved,
    print_image_report, print_saved_images, make_progress,
)

VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".wmv", ".flv", ".webm", ".m4v"}


def detect_input_type(path: Path) -> str:
    if path.is_dir():
        return "folder"
    ext = path.suffix.lower()
    if ext in VIDEO_EXTENSIONS:
        return "video"
    if ext in IMAGE_EXTENSIONS:
        return "image"
    raise ValueError(
        f"Unrecognised file type: {path.suffix}\n"
        f"  Supported video:  {', '.join(sorted(VIDEO_EXTENSIONS))}\n"
        f"  Supported images: {', '.join(sorted(IMAGE_EXTENSIONS))}"
    )


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="barcode-detector",
        description="Detect & decode barcodes in videos, images, or image folders.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --input demo.mp4
  python main.py --input barcode.jpg
  python main.py --input ./scans/
  python main.py --input demo.mp4 --skip 5 --no-annotate
        """,
    )
    p.add_argument("--input", required=True,
                   help="Video file, image file, or folder of images")
    p.add_argument("--output", default="output",
                   help="Output directory (default: output/)")
    p.add_argument("--skip", type=int, default=2,
                   help="[Video only] Process every N-th frame (default: 2)")
    p.add_argument("--no-annotate", action="store_true",
                   help="Skip writing annotated output file(s)")
    p.add_argument("--dedup", type=int, default=30,
                   help="[Video only] Dedup window in frames (default: 30)")
    p.add_argument("--no-preprocess", action="store_true",
                   help="Disable CLAHE + denoise preprocessing")
    return p.parse_args()


def handle_video(args, input_path, output_dir):
    console.print(f"[dim]► Mode:       Video[/]")
    console.print(f"[dim]► Input:      {input_path}[/]")
    console.print(f"[dim]► Output dir: {output_dir}[/]")
    console.print(f"[dim]► Frame skip: every {args.skip} frames[/]\n")

    processor = VideoProcessor(
        frame_skip=args.skip,
        save_annotated=not args.no_annotate,
        output_dir=output_dir,
        detector_kwargs={"preprocess": not args.no_preprocess, "dedup_window": args.dedup},
    )

    progress = make_progress()
    task_id = None

    def on_progress(current, total):
        nonlocal task_id
        if task_id is None:
            task_id = progress.add_task("Processing frames…", total=total)
        progress.update(task_id, completed=current)

    with progress:
        report, annotated_path = processor.process(input_path, progress_cb=on_progress)
        if task_id is not None:
            progress.update(task_id, completed=report.total_frames)

    print_report(report)
    stem = input_path.stem
    print_saved(
        json_path=output_dir / f"{stem}_results.json",
        csv_path=output_dir  / f"{stem}_results.csv",
        annotated_path=annotated_path,
    )


def handle_images(args, input_path, output_dir, mode):
    label = "Single Image" if mode == "image" else "Image Folder"
    console.print(f"[dim]► Mode:       {label}[/]")
    console.print(f"[dim]► Input:      {input_path}[/]")
    console.print(f"[dim]► Output dir: {output_dir}[/]\n")

    processor = ImageProcessor(
        save_annotated=not args.no_annotate,
        output_dir=output_dir,
        detector_kwargs={"preprocess": not args.no_preprocess},
    )

    progress = make_progress()
    task_id = None

    def on_progress(current, total):
        nonlocal task_id
        if task_id is None:
            task_id = progress.add_task("Processing images…", total=total)
        progress.update(task_id, completed=current)

    with progress:
        report, annotated_paths = processor.process(input_path, progress_cb=on_progress)
        if task_id is not None:
            progress.update(task_id, completed=report.image_count)

    print_image_report(report)
    stem = input_path.stem if input_path.is_file() else input_path.name
    print_saved_images(
        json_path=output_dir / f"{stem}_results.json",
        csv_path=output_dir  / f"{stem}_results.csv",
        annotated_paths=annotated_paths,
    )


def main():
    args = parse_args()
    print_banner()

    input_path = Path(args.input)
    if not input_path.exists():
        console.print(f"[bold red]✗ Path not found:[/] {input_path}")
        sys.exit(1)

    output_dir = Path(args.output)

    try:
        input_type = detect_input_type(input_path)
    except ValueError as e:
        console.print(f"[bold red]✗ {e}[/]")
        sys.exit(1)

    if input_type == "video":
        handle_video(args, input_path, output_dir)
    else:
        handle_images(args, input_path, output_dir, mode=input_type)

    console.print()


if __name__ == "__main__":
    main()