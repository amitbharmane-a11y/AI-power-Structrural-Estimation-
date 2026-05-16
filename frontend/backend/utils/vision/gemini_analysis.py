import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai

load_dotenv(Path(__file__).resolve().parents[4] / ".env")

_client = None
_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

_EMPTY = {
    "scale": {
        "scale_text": None,
        "ratio_denominator": None,
        "pixels_per_meter": None,
        "meters_per_pixel": None,
        "drawing_unit": "mm",
    },
    "columns": [],
    "beams": [],
    "slabs": [],
    "footings": [],
    "staircases": [],
    "roof_structures": [],
    "structural_steel": [],
    "reinforcement": [],
    "excavation": [],
    "formwork": [],
}


def _get_client():

    global _client

    if _client is None:

        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError("GEMINI_API_KEY is not set in .env")

        _client = genai.Client(api_key=api_key)

    return _client


def _wait_file_ready(client, uploaded, timeout_sec: int = 120):

    name = uploaded.name
    deadline = time.time() + timeout_sec

    while time.time() < deadline:

        uploaded = client.files.get(name=name)
        state = getattr(uploaded, "state", None)
        state_name = getattr(state, "name", None) if state else None

        if state_name in (None, "ACTIVE", "SUCCEEDED"):
            return uploaded

        if state_name == "FAILED":
            raise RuntimeError("Gemini file upload failed")

        time.sleep(2)

    return uploaded


def analyze_drawing(image_path, ocr_text):

    prompt = f"""
    You are a structural quantity surveyor. Analyze this drawing and produce a complete BOQ.
    Use the image as primary source; use OCR text as supplementary.

    OCR TEXT:
    {ocr_text}

    Extract quantities for ALL of these estimation types:
    - Beam Quantity (beams)
    - Column Quantity (columns)
    - Slab Quantity (slabs)
    - Footing Quantity (footings)
    - Steel Reinforcement / Rebar Weight (reinforcement)
    - Excavation Quantity (excavation)
    - RCC Concrete (volumes in m3)
    - Formwork/Shuttering (contact_area_m2 in m2)
    - Staircase Quantity (staircases)
    - Roof Structure Quantity (roof_structures)
    - Structural Steel Quantity (structural_steel, kg)
    - Scale (scale object: scale_text, ratio_denominator)

    Return valid JSON only with this structure:
    {{
      "scale": {{
        "scale_text": "e.g. 1:100",
        "ratio_denominator": 100,
        "pixels_per_meter": null,
        "meters_per_pixel": null,
        "drawing_unit": "mm or m"
      }},
      "columns": [{{"id": "", "size": "LxB mm", "height": m, "count": n}}],
      "beams": [{{"id": "", "size": "BxD mm", "length": m, "count": n}}],
      "slabs": [{{"id": "", "size": "LxB m", "thickness": m, "count": n}}],
      "footings": [{{"id": "", "size": "LxB mm", "depth": m, "count": n}}],
      "staircases": [{{"id": "", "size": "", "volume_m3": n, "count": n}}],
      "roof_structures": [{{"id": "", "size": "", "volume_m3": n, "count": n}}],
      "structural_steel": [{{"id": "", "section": "", "weight_kg": n, "count": n}}],
      "reinforcement": [{{"id": "", "diameter_mm": n, "length": m, "count": n, "weight_kg": n}}],
      "excavation": [{{"id": "", "size": "", "depth": m, "volume_m3": n, "count": n}}],
      "formwork": [{{"id": "", "element": "", "contact_area_m2": n, "count": n}}]
    }}

  Use numeric values where possible. Sizes in mm unless noted.
    """

    try:

        client = _get_client()
        uploaded = client.files.upload(file=str(Path(image_path).resolve()))
        uploaded = _wait_file_ready(client, uploaded)

        response = client.models.generate_content(
            model=_MODEL,
            contents=[uploaded, prompt],
        )

        raw = getattr(response, "text", None)

        if not raw:

            cands = getattr(response, "candidates", None) or []

            if cands:

                parts = getattr(cands[0].content, "parts", None) or []
                raw = "".join(
                    getattr(p, "text", "") or "" for p in parts
                ).strip()

        if not raw:
            return _EMPTY.copy()

        text = raw.replace("```json", "").replace("```", "").strip()
        data = json.loads(text)

        for key in _EMPTY:
            if key not in data:
                data[key] = _EMPTY[key]

        return data

    except json.JSONDecodeError:

        return _EMPTY.copy()

    except Exception:

        return _EMPTY.copy()
