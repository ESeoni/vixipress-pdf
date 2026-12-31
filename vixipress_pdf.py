#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 VixiPress contributors
"""VixiPress PDF: shrink image-heavy PDFs below an upload limit, locally.

The compressor renders each page as a JPEG and rebuilds the PDF. That makes
it effective for scanned documents, transcripts, leases, and other PDFs whose
pages are mostly images. The original file is never modified.

Important: the output is image-based. Selectable text, links, form fields,
annotations, and digital signatures are not preserved.
"""

from __future__ import annotations

import argparse
import io
import os
import queue
import subprocess
import sys
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import pymupdf as fitz
from PIL import Image


ATTEMPTS: tuple[tuple[int, int], ...] = (
    (200, 65),
    (200, 55),
    (175, 60),
    (175, 50),
    (150, 65),
    (150, 55),
    (150, 45),
    (125, 55),
    (125, 45),
    (110, 50),
    (100, 45),
    (90, 45),
    (80, 40),
)


@dataclass(frozen=True)
class CompressionResult:
    output_path: Path
    size_bytes: int
    dpi: int
    quality: int
    reached_target: bool
    page_count: int


class CompressionCancelled(Exception):
    """Raised when the user cancels compression."""


ProgressCallback = Callable[[int, int, str], None]


def _clean_grayscale(image: Image.Image) -> Image.Image:
    """Push near-white pixels to white so JPEG can compress backgrounds."""
    return image.point(
        lambda pixel: 255 if pixel > 242 else max(0, int((pixel - 20) * 255 / 222))
    )


def _render_page_as_jpeg(
    page: fitz.Page,
    dpi: int,
    quality: int,
    grayscale: bool,
) -> bytes:
    zoom = dpi / 72
    pixmap = page.get_pixmap(
        matrix=fitz.Matrix(zoom, zoom),
        colorspace=fitz.csGRAY if grayscale else fitz.csRGB,
        alpha=False,
    )

    mode = "L" if grayscale else "RGB"
    image = Image.frombytes(mode, (pixmap.width, pixmap.height), pixmap.samples)
    if grayscale:
        image = _clean_grayscale(image)

    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=quality, optimize=True)
    return buffer.getvalue()


def _build_pdf(
    source: fitz.Document,
    dpi: int,
    quality: int,
    grayscale: bool,
    progress: ProgressCallback | None,
    attempt_index: int,
    cancel_event: threading.Event | None,
) -> bytes:
    output = fitz.open()
    page_count = len(source)
    total_steps = max(1, len(ATTEMPTS) * page_count)

    try:
        for page_index, page in enumerate(source, start=1):
            if cancel_event is not None and cancel_event.is_set():
                raise CompressionCancelled

            jpeg = _render_page_as_jpeg(page, dpi, quality, grayscale)
            new_page = output.new_page(
                width=page.rect.width,
                height=page.rect.height,
            )
            new_page.insert_image(new_page.rect, stream=jpeg)

            if progress is not None:
                completed = attempt_index * page_count + page_index
                progress(
                    completed,
                    total_steps,
                    f"Trying {dpi} DPI, quality {quality} — "
                    f"page {page_index} of {page_count}",
                )

        return output.tobytes(garbage=4, deflate=True)
    finally:
        output.close()


def compress_pdf(
    input_path: Path,
    output_path: Path,
    max_bytes: int,
    grayscale: bool = True,
    password: str | None = None,
    progress: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
) -> CompressionResult:
    """Compress ``input_path`` toward ``max_bytes`` and write ``output_path``."""
    input_path = input_path.expanduser().resolve()
    output_path = output_path.expanduser().resolve()

    if not input_path.is_file():
        raise FileNotFoundError(f"Input file does not exist: {input_path}")
    if input_path == output_path:
        raise ValueError("Output must be different from input; the original is preserved.")
    if max_bytes <= 0:
        raise ValueError("Target size must be greater than zero.")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with fitz.open(input_path) as source:
        if source.needs_pass:
            if not password or not source.authenticate(password):
                raise PermissionError("This PDF is password-protected.")

        page_count = len(source)
        best: tuple[int, int, bytes] | None = None

        for attempt_index, (dpi, quality) in enumerate(ATTEMPTS):
            if cancel_event is not None and cancel_event.is_set():
                raise CompressionCancelled

            pdf_bytes = _build_pdf(
                source,
                dpi,
                quality,
                grayscale,
                progress,
                attempt_index,
                cancel_event,
            )

            if best is None or len(pdf_bytes) < len(best[2]):
                best = (dpi, quality, pdf_bytes)

            if progress is not None:
                progress(
                    (attempt_index + 1) * page_count,
                    len(ATTEMPTS) * page_count,
                    f"{dpi} DPI, quality {quality}: "
                    f"{len(pdf_bytes) / 1024:.0f} KiB",
                )

            if len(pdf_bytes) <= max_bytes:
                output_path.write_bytes(pdf_bytes)
                return CompressionResult(
                    output_path=output_path,
                    size_bytes=len(pdf_bytes),
                    dpi=dpi,
                    quality=quality,
                    reached_target=True,
                    page_count=page_count,
                )

    assert best is not None
    dpi, quality, pdf_bytes = best
    output_path.write_bytes(pdf_bytes)
    return CompressionResult(
        output_path=output_path,
        size_bytes=len(pdf_bytes),
        dpi=dpi,
        quality=quality,
        reached_target=False,
        page_count=page_count,
    )


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.0f} KiB"
    return f"{size_bytes / (1024 * 1024):.2f} MiB"


def _open_folder(path: Path) -> None:
    folder = path.parent
    if sys.platform.startswith("win"):
        os.startfile(folder)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(folder)])
    else:
        subprocess.Popen(["xdg-open", str(folder)])


def launch_gui() -> None:
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog, ttk

    # Drag-and-drop is optional. The app works without tkinterdnd2; if it is
    # installed, dropping a PDF onto the window selects it.
    try:
        from tkinterdnd2 import DND_FILES, TkinterDnD

        root = TkinterDnD.Tk()
        drag_and_drop = True
    except Exception:
        root = tk.Tk()
        DND_FILES = None
        drag_and_drop = False

    root.title("VixiPress PDF")
    root.minsize(640, 520)

    input_var = tk.StringVar()
    output_var = tk.StringVar()
    target_var = tk.StringVar(value="950")
    grayscale_var = tk.BooleanVar(value=True)
    status_var = tk.StringVar(value="Choose a PDF to get started.")
    details_var = tk.StringVar(
        value="Runs locally. Your original file is never modified."
    )

    events: queue.Queue[tuple[str, object]] = queue.Queue()
    cancel_event = threading.Event()
    worker: threading.Thread | None = None
    last_output: Path | None = None

    main = ttk.Frame(root, padding=18)
    main.pack(fill="both", expand=True)
    main.columnconfigure(1, weight=1)

    title = ttk.Label(main, text="VixiPress PDF", font=("TkDefaultFont", 20, "bold"))
    title.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 4))

    subtitle = ttk.Label(
        main,
        text="Shrink an image-heavy PDF below an upload limit — without uploading it anywhere.",
        wraplength=600,
    )
    subtitle.grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 18))

    ttk.Label(main, text="PDF file").grid(row=2, column=0, sticky="w", pady=6)
    input_entry = ttk.Entry(main, textvariable=input_var)
    input_entry.grid(row=2, column=1, sticky="ew", padx=8, pady=6)

    def suggested_output(input_path: Path) -> Path:
        return input_path.with_name(f"{input_path.stem}-compressed.pdf")

    def set_input(path_text: str) -> None:
        path = Path(path_text).expanduser()
        input_var.set(str(path))
        output_var.set(str(suggested_output(path)))
        if path.is_file():
            details_var.set(f"Original size: {_format_size(path.stat().st_size)}")
        status_var.set("Ready when you are.")

    def choose_input() -> None:
        selected = filedialog.askopenfilename(
            title="Choose a PDF",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
        )
        if selected:
            set_input(selected)

    ttk.Button(main, text="Browse…", command=choose_input).grid(
        row=2, column=2, sticky="e", pady=6
    )

    ttk.Label(main, text="Save as").grid(row=3, column=0, sticky="w", pady=6)
    ttk.Entry(main, textvariable=output_var).grid(
        row=3, column=1, sticky="ew", padx=8, pady=6
    )

    def choose_output() -> None:
        initial = Path(output_var.get()).expanduser() if output_var.get() else Path.home()
        selected = filedialog.asksaveasfilename(
            title="Save compressed PDF as",
            initialdir=str(initial.parent),
            initialfile=initial.name,
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")],
        )
        if selected:
            output_var.set(selected)

    ttk.Button(main, text="Browse…", command=choose_output).grid(
        row=3, column=2, sticky="e", pady=6
    )

    ttk.Label(main, text="Target size").grid(row=4, column=0, sticky="w", pady=6)
    target_frame = ttk.Frame(main)
    target_frame.grid(row=4, column=1, sticky="w", padx=8, pady=6)
    ttk.Entry(target_frame, textvariable=target_var, width=10).pack(side="left")
    ttk.Label(target_frame, text=" KiB").pack(side="left")

    ttk.Checkbutton(
        main,
        text="Convert pages to grayscale (smaller; recommended for documents)",
        variable=grayscale_var,
    ).grid(row=5, column=1, columnspan=2, sticky="w", padx=8, pady=(8, 14))

    warning = ttk.Label(
        main,
        text=(
            "Heads-up: the compressed copy is image-based. Selectable text, links, "
            "form fields, annotations, and digital signatures will not be preserved. "
            "Keep your original."
        ),
        wraplength=600,
    )
    warning.grid(row=6, column=0, columnspan=3, sticky="w", pady=(0, 16))

    progress_bar = ttk.Progressbar(main, mode="determinate", maximum=100)
    progress_bar.grid(row=7, column=0, columnspan=3, sticky="ew", pady=(0, 8))

    ttk.Label(main, textvariable=status_var, wraplength=600).grid(
        row=8, column=0, columnspan=3, sticky="w"
    )
    ttk.Label(main, textvariable=details_var, wraplength=600).grid(
        row=9, column=0, columnspan=3, sticky="w", pady=(2, 16)
    )

    button_frame = ttk.Frame(main)
    button_frame.grid(row=10, column=0, columnspan=3, sticky="e")

    open_folder_button = ttk.Button(button_frame, text="Open output folder", state="disabled")
    open_folder_button.pack(side="right", padx=(8, 0))

    cancel_button = ttk.Button(button_frame, text="Cancel", state="disabled")
    cancel_button.pack(side="right", padx=(8, 0))

    compress_button = ttk.Button(button_frame, text="Compress PDF")
    compress_button.pack(side="right")

    if drag_and_drop:
        details_var.set(
            "Runs locally. Your original file is never modified. "
            "You can also drag a PDF onto this window."
        )

        def handle_drop(event: object) -> None:
            raw = getattr(event, "data", "")
            paths = root.tk.splitlist(raw)
            for candidate in paths:
                if candidate.lower().endswith(".pdf"):
                    set_input(candidate)
                    break

        root.drop_target_register(DND_FILES)
        root.dnd_bind("<<Drop>>", handle_drop)

    def set_running(running: bool) -> None:
        compress_button.configure(state="disabled" if running else "normal")
        cancel_button.configure(state="normal" if running else "disabled")
        input_entry.configure(state="disabled" if running else "normal")

    def progress_callback(completed: int, total: int, message: str) -> None:
        percent = 100 * completed / total if total else 0
        events.put(("progress", (percent, message)))

    def worker_main(
        input_path: Path,
        output_path: Path,
        max_bytes: int,
        grayscale: bool,
        password: str | None,
    ) -> None:
        try:
            result = compress_pdf(
                input_path,
                output_path,
                max_bytes,
                grayscale=grayscale,
                password=password,
                progress=progress_callback,
                cancel_event=cancel_event,
            )
        except CompressionCancelled:
            events.put(("cancelled", None))
        except Exception as exc:  # Show the real error instead of failing silently.
            events.put(("error", exc))
        else:
            events.put(("done", result))

    def start_compression() -> None:
        nonlocal worker, last_output

        input_text = input_var.get().strip()
        output_text = output_var.get().strip()
        if not input_text:
            messagebox.showwarning("Choose a PDF", "Choose the PDF you want to compress.")
            return

        input_path = Path(input_text).expanduser()
        if not input_path.is_file():
            messagebox.showerror("File not found", f"Could not find:\n{input_path}")
            return

        output_path = (
            Path(output_text).expanduser()
            if output_text
            else suggested_output(input_path)
        )
        if output_path.suffix.lower() != ".pdf":
            output_path = output_path.with_suffix(".pdf")
            output_var.set(str(output_path))

        if input_path.resolve() == output_path.resolve():
            messagebox.showerror(
                "Choose a different output",
                "The output must be different from the original so the original stays intact.",
            )
            return

        try:
            target_kib = int(target_var.get())
            if target_kib <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Invalid target size",
                "Enter a target size as a whole number of KiB, such as 950.",
            )
            return

        if output_path.exists() and not messagebox.askyesno(
            "Replace existing file?",
            f"{output_path.name} already exists. Replace it?",
        ):
            return

        password: str | None = None
        try:
            with fitz.open(input_path) as probe:
                if probe.needs_pass:
                    password = simpledialog.askstring(
                        "PDF password",
                        "This PDF is password-protected. Enter its password:",
                        show="*",
                        parent=root,
                    )
                    if password is None:
                        return
                    if not probe.authenticate(password):
                        messagebox.showerror("Incorrect password", "That password did not unlock the PDF.")
                        return
        except Exception as exc:
            messagebox.showerror("Could not open PDF", str(exc))
            return

        cancel_event.clear()
        last_output = None
        open_folder_button.configure(state="disabled")
        progress_bar.configure(value=0)
        status_var.set("Compressing…")
        details_var.set(f"Original size: {_format_size(input_path.stat().st_size)}")
        set_running(True)

        worker = threading.Thread(
            target=worker_main,
            args=(
                input_path,
                output_path,
                target_kib * 1024,
                grayscale_var.get(),
                password,
            ),
            daemon=True,
        )
        worker.start()

    def cancel_compression() -> None:
        cancel_event.set()
        status_var.set("Cancelling after the current page…")
        cancel_button.configure(state="disabled")

    def open_output_folder() -> None:
        if last_output is not None:
            _open_folder(last_output)

    compress_button.configure(command=start_compression)
    cancel_button.configure(command=cancel_compression)
    open_folder_button.configure(command=open_output_folder)

    def poll_events() -> None:
        nonlocal last_output
        try:
            while True:
                kind, payload = events.get_nowait()
                if kind == "progress":
                    percent, message = payload  # type: ignore[misc]
                    progress_bar.configure(value=percent)
                    status_var.set(message)
                elif kind == "done":
                    result = payload  # type: ignore[assignment]
                    last_output = result.output_path
                    progress_bar.configure(value=100)
                    set_running(False)
                    open_folder_button.configure(state="normal")
                    if result.reached_target:
                        status_var.set(
                            f"Done — {_format_size(result.size_bytes)} "
                            f"({result.dpi} DPI, JPEG quality {result.quality})."
                        )
                    else:
                        status_var.set(
                            f"Smallest result was {_format_size(result.size_bytes)} "
                            f"({result.dpi} DPI, JPEG quality {result.quality}); "
                            "it did not reach the target."
                        )
                    details_var.set(str(result.output_path))
                elif kind == "cancelled":
                    progress_bar.configure(value=0)
                    status_var.set("Compression cancelled. No output was written.")
                    set_running(False)
                elif kind == "error":
                    progress_bar.configure(value=0)
                    status_var.set("Compression failed.")
                    details_var.set(str(payload))
                    set_running(False)
                    messagebox.showerror("Compression failed", str(payload))
        except queue.Empty:
            pass
        root.after(100, poll_events)

    root.after(100, poll_events)
    root.mainloop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Shrink an image-heavy PDF below an upload limit, locally."
    )
    parser.add_argument("input", nargs="?", type=Path, help="Input PDF; omit to open the GUI")
    parser.add_argument("output", nargs="?", type=Path, help="Output PDF")
    parser.add_argument(
        "--max-kb",
        type=int,
        default=950,
        help="Maximum output size in KiB (default: 950)",
    )
    parser.add_argument(
        "--color",
        action="store_true",
        help="Keep color instead of converting pages to grayscale",
    )
    args = parser.parse_args(argv)

    if args.input is None:
        launch_gui()
        return 0

    output = args.output or args.input.with_name(f"{args.input.stem}-compressed.pdf")

    def show_progress(completed: int, total: int, message: str) -> None:
        percent = 100 * completed / total if total else 0
        print(f"\r{percent:5.1f}%  {message:<70}", end="", flush=True)

    try:
        result = compress_pdf(
            args.input,
            output,
            args.max_kb * 1024,
            grayscale=not args.color,
            progress=show_progress,
        )
    except Exception as exc:
        print(f"\nError: {exc}", file=sys.stderr)
        return 1

    print(
        f"\nSaved {result.output_path} "
        f"({_format_size(result.size_bytes)}, {result.dpi} DPI, "
        f"JPEG quality {result.quality})"
    )
    if not result.reached_target:
        print("Warning: the result did not reach the requested target size.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
