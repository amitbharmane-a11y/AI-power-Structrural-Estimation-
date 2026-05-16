"""Run EasyOCR in a separate process so a native crash cannot kill uvicorn."""

import json
import os
import sys
from pathlib import Path


def main() -> None:

    os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")

    if len(sys.argv) < 3:
        sys.stderr.write(
            "usage: ocr_worker.py <image_path> <output_json_path>\n"
        )
        sys.exit(2)

    image_path = sys.argv[1]
    out_path = Path(sys.argv[2])

    from utils.ocr.easyocr_engine import extract_text_inline

    try:
        text = extract_text_inline(image_path)
    except Exception:
        text = ""

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"text": text}), encoding="utf-8")


if __name__ == "__main__":
    main()
