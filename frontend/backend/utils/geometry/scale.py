import os
import re
from typing import Any, Optional

from shapely.geometry import box as shapely_box


def parse_scale_from_text(text: str) -> dict:

    text = text or ""

    result = {
        "scale_text": None,
        "ratio_denominator": None,
        "pixels_per_meter": None,
        "meters_per_pixel": None,
    }

    m = re.search(r"1\s*:\s*(\d+)", text, re.I)

    if m:
        result["scale_text"] = m.group(0)
        result["ratio_denominator"] = int(m.group(1))

    ppm = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:px|pixel)s?\s*/\s*m(?:eter)?",
        text,
        re.I,
    )

    if ppm:
        result["pixels_per_meter"] = float(ppm.group(1))
        result["meters_per_pixel"] = 1.0 / result["pixels_per_meter"]

    return result


def resolve_scale(
    ocr_text: str,
    structured_data: dict,
    image_width_px: int,
    image_height_px: int,
) -> dict:

    scale = structured_data.get("scale") if isinstance(structured_data, dict) else {}

    if not isinstance(scale, dict):
        scale = {}

    merged = {
        "scale_text": scale.get("scale_text"),
        "ratio_denominator": scale.get("ratio_denominator"),
        "pixels_per_meter": scale.get("pixels_per_meter"),
        "meters_per_pixel": scale.get("meters_per_pixel"),
        "drawing_unit": scale.get("drawing_unit", "mm"),
    }

    from_text = parse_scale_from_text(ocr_text)

    for key, val in from_text.items():
        if merged.get(key) in (None, "") and val is not None:
            merged[key] = val

    env_ppm = os.environ.get("PIXELS_PER_METER")

    if env_ppm and not merged.get("pixels_per_meter"):

        try:
            merged["pixels_per_meter"] = float(env_ppm)
            merged["meters_per_pixel"] = 1.0 / float(env_ppm)
        except ValueError:
            pass

    env_mpp = os.environ.get("METERS_PER_PIXEL")

    if env_mpp and not merged.get("meters_per_pixel"):

        try:
            merged["meters_per_pixel"] = float(env_mpp)
            merged["pixels_per_meter"] = 1.0 / float(env_mpp)
        except ValueError:
            pass

    if not merged.get("meters_per_pixel"):

        merged["meters_per_pixel"] = 0.001
        merged["pixels_per_meter"] = 1000.0

    merged["image_width_px"] = image_width_px
    merged["image_height_px"] = image_height_px

    return merged


def bbox_pixel_area(det: dict) -> float:

    x1 = float(det.get("x1", 0))
    y1 = float(det.get("y1", 0))
    x2 = float(det.get("x2", 0))
    y2 = float(det.get("y2", 0))

    return shapely_box(x1, y1, x2, y2).area


def pixel_area_to_square_meters(area_px: float, scale_info: dict) -> float:

    mpp = float(scale_info.get("meters_per_pixel", 0.001))

    return round(area_px * (mpp ** 2), 4)


def pixel_length_to_meters(length_px: float, scale_info: dict) -> float:

    mpp = float(scale_info.get("meters_per_pixel", 0.001))

    return round(length_px * mpp, 4)
