import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

_OCR_BACKEND = Path(__file__).resolve().parents[2]
_WORKER_SCRIPT = _OCR_BACKEND / "ocr_worker.py"

_reader = None


def _easyocr_wanted():

    v = os.environ.get("USE_EASYOCR", "1")

    return v.lower() in ("1", "true", "yes")


def _get_reader():

    global _reader

    if _reader is None:

        import easyocr

        use_gpu = os.environ.get("EASYOCR_GPU", "0").lower() in (
            "1",
            "true",
            "yes",
        )

        _reader = easyocr.Reader(["en"], gpu=use_gpu)

    return _reader


def extract_text_inline(image_path):

    result = _get_reader().readtext(str(Path(image_path).resolve()))

    lines = []

    for item in result:

        if len(item) >= 2 and item[1]:
            lines.append(str(item[1]))

    return "\n".join(lines)


def extract_text(image_path):

    image_path = str(Path(image_path).resolve())

    if not _easyocr_wanted():
        return ""

    if os.environ.get("OCR_INLINE") == "1":
        return extract_text_inline(image_path)

    tmp = (
        Path(image_path).resolve().parent
        / f"_ocr_{uuid.uuid4().hex}.json"
    )

    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0

    try:

        proc = subprocess.run(
            [
                sys.executable,
                str(_WORKER_SCRIPT),
                image_path,
                str(tmp),
            ],
            cwd=str(_OCR_BACKEND),
            stdin=subprocess.DEVNULL,
            timeout=720,
            creationflags=flags,
        )

    except subprocess.TimeoutExpired:

        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass

        return ""

    if proc.returncode != 0:

        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass

        return ""

    try:

        data = json.loads(tmp.read_text(encoding="utf-8"))
        return data.get("text", "") or ""

    except (json.JSONDecodeError, OSError):

        return ""

    finally:

        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
