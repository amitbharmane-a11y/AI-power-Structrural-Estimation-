"""Render first PDF page (subprocess). Writes traceback to uploads/ on failure."""

import sys
import traceback
from pathlib import Path


def _log_err(msg: str) -> None:

    p = Path(__file__).resolve().parent / "uploads" / "last_pdf_worker_error.txt"

    p.parent.mkdir(parents=True, exist_ok=True)

    p.write_text(msg, encoding="utf-8")


def main() -> None:

    if len(sys.argv) < 3:

        _log_err("usage: pdf_render_worker.py <pdf_path> <out_png_path>")
        sys.exit(2)

    pdf_path = sys.argv[1]
    out_png = Path(sys.argv[2])

    try:

        import fitz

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

    except Exception:

        _log_err(traceback.format_exc())
        sys.exit(1)


if __name__ == "__main__":
    main()
