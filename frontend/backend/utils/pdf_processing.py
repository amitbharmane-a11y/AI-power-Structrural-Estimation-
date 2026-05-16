"""
PDF page 1 -> PNG.

Default order:
  1) PyMuPDF subprocess (pdf_render_worker.py)
  2) PDFium subprocess (pdfium_render_worker.py, bundled lib via pypdfium2)

  3) Inline PyMuPDF on Linux/macOS only if LINUX_INLINE_PYMUPDF=1 (default on)

  4) Last resort: inline PDFium in job_worker if import works

INLINE_PDF_RENDER=1 forces in-process PyMuPDF first (can crash uvicorn/job_worker on
Windows — use only for debugging).

On Windows, in-process PyMuPDF is skipped unless INLINE_PDF_RENDER=1.
"""

import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[2]
_PYMUPDF_SCRIPT = _BACKEND / "pdf_render_worker.py"
_PDFIUM_SCRIPT = _BACKEND / "pdfium_render_worker.py"


def _subprocess_helper(
    script: Path,
    pdf_path: str,
    out_png: Path,
    log_name: str,
) -> bool:

    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    log_path = Path("uploads") / log_name
    pdf_abs = str(Path(pdf_path).resolve())
    out_abs = str(out_png.resolve())

    try:

        proc = subprocess.run(
            [
                sys.executable,
                str(script),
                pdf_abs,
                out_abs,
            ],
            cwd=str(_BACKEND),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=180,
            creationflags=flags,
        )

    except (subprocess.TimeoutExpired, OSError) as e:

        Path("uploads").mkdir(parents=True, exist_ok=True)

        try:

            log_path.write_text(str(e), encoding="utf-8")

        except OSError:

            pass

        return False

    blob = (
        f"returncode={proc.returncode}\n"
        f"--- stderr ---\n{proc.stderr or ''}\n"
        f"--- stdout ---\n{proc.stdout or ''}\n"
    )

    Path("uploads").mkdir(parents=True, exist_ok=True)

    try:

        log_path.write_text(blob, encoding="utf-8")

    except OSError:

        pass

    return proc.returncode == 0 and out_png.is_file()


def _subprocess_pymupdf(pdf_path: str, out_png: Path) -> bool:

    return _subprocess_helper(
        _PYMUPDF_SCRIPT,
        pdf_path,
        out_png,
        "last_pdf_subprocess.txt",
    )


def _subprocess_pdfium(pdf_path: str, out_png: Path) -> bool:

    return _subprocess_helper(
        _PDFIUM_SCRIPT,
        pdf_path,
        out_png,
        "last_pdfium_subprocess.txt",
    )


def _render_inline_fitz(pdf_path: str, out_png: Path) -> None:

    import fitz

    pdf_path = str(Path(pdf_path).resolve())

    doc = fitz.open(pdf_path)

    try:

        if len(doc) < 1:

            raise ValueError("PDF has no pages")

        page = doc.load_page(0)

        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)

        out_png.parent.mkdir(parents=True, exist_ok=True)

        pix.save(str(out_png))

    finally:

        doc.close()


def _render_inline_pdfium(pdf_path: str, out_png: Path) -> bool:

    try:

        import pypdfium2 as pdfium

    except ImportError:

        return False

    try:

        pdf = pdfium.PdfDocument(str(Path(pdf_path).resolve()))

        try:

            if len(pdf) < 1:

                return False

            page = pdf[0]

            pil = page.render(scale=148 / 72).to_pil()

            out_png.parent.mkdir(parents=True, exist_ok=True)

            pil.save(str(out_png), format="PNG")

            return out_png.is_file()

        finally:

            pdf.close()

    except Exception:

        return False


def convert_pdf_to_images(pdf_path):

    Path("uploads").mkdir(parents=True, exist_ok=True)

    out_name = Path("uploads") / f"page_{uuid.uuid4().hex}_0.png"

    inline_first = os.environ.get("INLINE_PDF_RENDER", "").lower() in (
        "1",
        "true",
        "yes",
    )

    allow_inline_fitz_nonwin = os.environ.get(
        "LINUX_INLINE_PYMUPDF",
        "1",
    ).lower() in ("1", "true", "yes")

    def _success_copy():

        try:

            shutil.copy2(out_name, Path("uploads") / "pdf_last_success.png")

        except OSError:

            pass

        return [str(out_name)]

    if inline_first:

        try:

            _render_inline_fitz(pdf_path, out_name)

            if out_name.is_file():

                return _success_copy()

        except Exception as e:

            try:

                (Path("uploads") / "last_pdf_inline_error.txt").write_text(
                    str(e),
                    encoding="utf-8",
                )

            except OSError:

                pass

        out_name.unlink(missing_ok=True)

        if _subprocess_pymupdf(pdf_path, out_name):

            return _success_copy()

        out_name.unlink(missing_ok=True)

        if _subprocess_pdfium(pdf_path, out_name):

            return _success_copy()

        out_name.unlink(missing_ok=True)

        if _render_inline_pdfium(pdf_path, out_name):

            return _success_copy()

        raise RuntimeError(
            "PDF rasterization failed (INLINE_PDF_RENDER mode). "
            "See uploads/last_pdf*.txt or convert to PNG/JPG."
        ) from None

    if _subprocess_pymupdf(pdf_path, out_name):

        return _success_copy()

    out_name.unlink(missing_ok=True)

    if _subprocess_pdfium(pdf_path, out_name):

        return _success_copy()

    out_name.unlink(missing_ok=True)

    if (not sys.platform.startswith("win")) and allow_inline_fitz_nonwin:

        try:

            _render_inline_fitz(pdf_path, out_name)

            if out_name.is_file():

                return _success_copy()

        except Exception as e:

            try:

                (Path("uploads") / "last_pdf_inline_error.txt").write_text(
                    str(e),
                    encoding="utf-8",
                )

            except OSError:

                pass

        out_name.unlink(missing_ok=True)

    if _render_inline_pdfium(pdf_path, out_name):

        return _success_copy()

    raise RuntimeError(
        "PDF rasterization failed. Install: pip install pypdfium2  |  "
        "Inspect uploads/last_pdf_subprocess.txt, last_pdfium_subprocess.txt, "
        "last_pdf_worker_error.txt, last_pdfium_worker_error.txt  |  "
        "Or upload PNG/JPEG instead."
    ) from None
