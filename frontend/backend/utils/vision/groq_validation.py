import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[4] / ".env")

_SCHEMA_KEYS = (
    "scale",
    "columns",
    "beams",
    "slabs",
    "footings",
    "staircases",
    "roof_structures",
    "structural_steel",
    "reinforcement",
    "excavation",
    "formwork",
)

_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
_client = None


def _groq_enabled() -> bool:
    return os.environ.get("USE_GROQ", "1").lower() in ("1", "true", "yes")


def _get_client():
    global _client

    if _client is None:
        from groq import Groq

        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY is not set in .env")
        _client = Groq(api_key=api_key)

    return _client


def _extract_json(text: str) -> dict | None:
    text = text.replace("```json", "").replace("```", "").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
    return None


def validate_json(data, ocr_text: str = "") -> dict:
    """Validate and correct Gemini BOQ JSON using Groq (Llama)."""

    if not _groq_enabled():
        return data if isinstance(data, dict) else {}

    if not isinstance(data, dict):
        data = {}

    if not os.getenv("GROQ_API_KEY"):
        raise ValueError("USE_GROQ is enabled but GROQ_API_KEY is not set in .env")

    ocr_block = f"\nOCR TEXT (reference):\n{ocr_text}\n" if ocr_text else ""

    prompt = f"""
You are a structural quantity surveyor validating a Bill of Quantities (BOQ) JSON
extracted from a structural drawing by another model.

{ocr_block}
INPUT JSON:
{json.dumps(data, indent=2)}

Tasks:
1. Fix incorrect or missing fields; keep the same JSON structure.
2. Convert descriptive strings to numbers where a quantity is intended (e.g. height, length, count, volume_m3, weight_kg, contact_area_m2).
3. Ensure arrays exist for all categories: columns, beams, slabs, footings, staircases,
   roof_structures, structural_steel, reinforcement, excavation, formwork.
4. Preserve scale (scale_text, ratio_denominator, pixels_per_meter, meters_per_pixel, drawing_unit).

Return ONLY valid JSON with keys:
scale, columns, beams, slabs, footings, staircases,
roof_structures, structural_steel, reinforcement, excavation, formwork.
"""

    try:
        response = _get_client().chat.completions.create(
            model=_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
        )

        text = response.choices[0].message.content or ""
        parsed = _extract_json(text)

        if not isinstance(parsed, dict):
            return data

        merged = dict(data)
        for key in _SCHEMA_KEYS:
            if key in parsed and parsed[key] is not None:
                merged[key] = parsed[key]

        merged["_groq_validated"] = True
        merged["_groq_model"] = _MODEL
        return merged

    except Exception as exc:
        if os.environ.get("GROQ_REQUIRED", "0").lower() in ("1", "true", "yes"):
            raise RuntimeError(f"Groq BOQ validation failed: {exc}") from exc
        return data
