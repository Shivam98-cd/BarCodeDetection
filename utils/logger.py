"""
utils/logger.py
---------------
Rich-powered terminal logger for beautiful, structured console output.
"""

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn
from rich.text import Text
from rich import box
from rich.syntax import Syntax
import json

console = Console()


def print_banner():
    banner = Text()
    banner.append("  ▐█ BARCODE DETECTOR ", style="bold green")
    banner.append("v1.0", style="dim green")
    banner.append(" ▌\n", style="bold green")
    banner.append("  Powered by zxing-cpp + OpenCV", style="dim")
    console.print(Panel(banner, border_style="green", padding=(0, 2)))


def print_report(report):
    """Print a formatted summary table of detected barcodes."""
    console.print()

    # Stats panel
    stats = (
        f"[bold]Source:[/]  {report.source_path}\n"
        f"[bold]Duration:[/] {report.duration_sec:.1f}s  |  "
        f"[bold]FPS:[/] {report.fps:.1f}  |  "
        f"[bold]Frames processed:[/] {report.processed_frames}/{report.total_frames}\n"
        f"[bold]Processing time:[/] {report.processing_time_sec:.2f}s  |  "
        f"[bold]Unique barcodes found:[/] [green]{report.unique_count}[/]"
    )
    console.print(Panel(stats, title="[bold green]Video Report[/]",
                        border_style="green", padding=(0, 1)))

    if not report.unique_barcodes:
        console.print("[yellow]⚠  No barcodes detected in this video.[/]")
        return

    _print_barcode_table(report.unique_barcodes, show_timestamp=True)


def print_saved(json_path, csv_path, annotated_path):
    lines = [
        f"[bold]JSON:[/]      {json_path}",
        f"[bold]CSV:[/]       {csv_path}",
    ]
    if annotated_path:
        lines.append(f"[bold]Annotated:[/] {annotated_path}")
    console.print(Panel(
        "\n".join(lines),
        title="[bold green]Output Files[/]",
        border_style="dim green",
        padding=(0, 1),
    ))


def print_image_report(report):
    """Print a formatted summary for image(s) processing."""
    console.print()

    mode = "Batch Folder" if report.image_count > 1 else "Single Image"
    stats = (
        f"[bold]Source:[/]  {report.source_path}\n"
        f"[bold]Mode:[/]    {mode}  |  "
        f"[bold]Images processed:[/] {report.image_count}\n"
        f"[bold]Processing time:[/] {report.processing_time_sec:.3f}s  |  "
        f"[bold]Total barcodes found:[/] [green]{report.unique_count}[/]"
    )
    console.print(Panel(stats, title="[bold green]Image Report[/]",
                        border_style="green", padding=(0, 1)))

    if not report.all_barcodes:
        console.print("[yellow]⚠  No barcodes detected.[/]")
        return

    # Per-image breakdown for batch mode
    if report.image_count > 1:
        for img_name, barcodes in report.per_image.items():
            if not barcodes:
                console.print(f"[dim]  {img_name} — no barcodes[/]")
                continue
            console.print(f"\n[bold cyan]  {img_name}[/] — {len(barcodes)} barcode(s)")
            _print_barcode_table(barcodes, show_timestamp=False)
    else:
        _print_barcode_table(report.all_barcodes, show_timestamp=False)


def _print_barcode_table(barcodes, show_timestamp: bool = True):
    table = Table(
        box=box.ROUNDED,
        border_style="green",
        header_style="bold green",
        show_lines=True,
    )
    table.add_column("#",      style="dim",   width=4,  justify="right")
    table.add_column("Type",   style="cyan",  width=12)
    table.add_column("Data",   style="white", min_width=20)
    table.add_column("Rect (x,y,w,h)", style="dim", width=22)
    if show_timestamp:
        table.add_column("Timestamp", style="yellow", width=10, justify="right")

    for i, b in enumerate(barcodes, 1):
        rect_str = f"{b.rect[0]},{b.rect[1]},{b.rect[2]},{b.rect[3]}"
        row = [str(i), b.barcode_type, b.data, rect_str]
        if show_timestamp:
            row.append(f"{b.timestamp_sec:.2f}s")
        table.add_row(*row)

    console.print(table)


def print_saved_images(json_path, csv_path, annotated_paths: list):
    lines = [
        f"[bold]JSON:[/]  {json_path}",
        f"[bold]CSV:[/]   {csv_path}",
    ]
    if annotated_paths:
        lines.append(f"[bold]Annotated images:[/] {len(annotated_paths)} file(s)")
        for p in annotated_paths[:5]:   # show first 5
            lines.append(f"  [dim]{p}[/]")
        if len(annotated_paths) > 5:
            lines.append(f"  [dim]… and {len(annotated_paths) - 5} more[/]")
    console.print(Panel(
        "\n".join(lines),
        title="[bold green]Output Files[/]",
        border_style="dim green",
        padding=(0, 1),
    ))


def make_progress() -> Progress:
    return Progress(
        SpinnerColumn(style="green"),
        TextColumn("[bold green]{task.description}"),
        BarColumn(bar_width=40, style="green", complete_style="bright_green"),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        console=console,
    )