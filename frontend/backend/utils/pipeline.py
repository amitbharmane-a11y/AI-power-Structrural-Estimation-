import uuid
from datetime import datetime, timezone
from pathlib import Path

import cv2
from dotenv import load_dotenv

_ENV = Path(__file__).resolve().parents[3] / ".env"
load_dotenv(_ENV)

MAX_BATCH_FILES = 10


def _trace(msg: str) -> None:

    try:

        p = Path("uploads") / "pipeline_trace.txt"
        p.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).isoformat()

        with p.open("a", encoding="utf-8") as f:
            f.write(f"{stamp} {msg}\n")

    except OSError:
        pass


def _image_shape(image_path: str) -> tuple:

    img = cv2.imread(str(image_path))

    if img is None:
        return 0, 0

    h, w = img.shape[:2]
    return w, h


def process_one_drawing(file_path: str, filename: str) -> list:

    from utils.calculators.boq_calculator import calculate_full_boq
    from utils.geometry.scale import resolve_scale
    from utils.image_processing import preprocess_image
    from utils.ocr.easyocr_engine import extract_text
    from utils.pdf_processing import convert_pdf_to_images
    from utils.vision.gemini_analysis import analyze_drawing
    from utils.vision.groq_validation import validate_json

    _trace(f"process start filename={filename!r}")

    if filename.lower().endswith(".pdf"):
        _trace("pdf convert")
        image_paths = convert_pdf_to_images(file_path)
        image_path = image_paths[0]
    else:
        image_path = file_path

    _trace("1 preprocess (OpenCV)")
    processed_image = preprocess_image(image_path)

    w, h = _image_shape(processed_image)

    _trace("2 ocr (EasyOCR)")
    ocr_text = extract_text(processed_image)

    _trace("3 gemini (Google GenAI SDK) — BOQ extraction")
    structured_data = analyze_drawing(processed_image, ocr_text)

    _trace("4 groq validate & correct BOQ (Llama)")
    validated_json = validate_json(structured_data, ocr_text=ocr_text)

    _trace("5 scale")
    scale_info = resolve_scale(ocr_text, validated_json, w, h)

    _trace("6 full BOQ calculate")
    boq_rows = calculate_full_boq(
        validated_json,
        scale_info=scale_info,
        drawing_name=filename,
    )

    for row in boq_rows:
        row["Drawing"] = filename

    _trace(f"done {filename!r} rows={len(boq_rows)}")

    return boq_rows


def run_boq_pipeline(file_path: str, filename: str) -> str:

    from utils.excel.boq_export import export_to_excel

    boq_data = process_one_drawing(file_path, filename)
    out_path = f"uploads/BOQ_{uuid.uuid4().hex}.xlsx"

    return export_to_excel(boq_data, out_path)


def run_batch_boq_pipeline(files: list) -> str:

    from utils.excel.boq_export import export_to_excel

    if not files:
        raise ValueError("No files in batch")

    if len(files) > MAX_BATCH_FILES:
        raise ValueError(f"Maximum {MAX_BATCH_FILES} files per batch")

    all_rows = []
    total = len(files)

    for index, entry in enumerate(files, start=1):

        path = entry["path"]
        name = entry["name"]

        _trace(f"batch {index}/{total} {name!r}")

        rows = process_one_drawing(path, name)

        for row in rows:
            row["Sheet"] = index

        all_rows.extend(rows)

    out_path = f"uploads/BOQ_batch_{uuid.uuid4().hex}.xlsx"

    _trace(f"batch excel rows={len(all_rows)}")

    return export_to_excel(all_rows, out_path)
