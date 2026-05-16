"""Render PDF page 0 with pypdfium2 only (isolate from PyMuPDF / job_worker crashes)."""

import sys
import traceback
from pathlib import Path


def _log_err(text: str) -> None:

    p = Path(__file__).resolve().parent / "uploads" / "last_pdfium_worker_error.txt"

    p.parent.mkdir(parents=True, exist_ok=True)

    p.write_text(text, encoding="utf-8")


def main() -> None:

    if len(sys.argv) < 3:

        _log_err("usage: pdfium_render_worker.py <pdf_path> <out_png_path>")
        sys.exit(2)

    pdf_path = sys.argv[1]
    out_png = Path(sys.argv[2])

    try:

        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(pdf_path)

        try:

            if len(pdf) < 1:

                raise ValueError("PDF has no pages")

            page = pdf[0]

            pil = page.render(scale=148 / 72).to_pil()

            out_png.parent.mkdir(parents=True, exist_ok=True)

            pil.save(str(out_png), format="PNG")

        finally:

            pdf.close()

    except Exception:

        _log_err(traceback.format_exc())
        sys.exit(1)


if __name__ == "__main__":
    main()
