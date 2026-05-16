"""
Full BOQ calculator — all estimation categories from Gemini JSON only.
"""

from utils.calculators.quantity_calc import (
    calculate_beam_volume,
    calculate_column_volume,
    calculate_footing_volume,
    parse_size,
    to_float,
    _safe_volume,
)


def _row(category, item_id, description, count, dimensions, unit, quantity, notes=""):

    return {
        "Category": category,
        "ID": item_id,
        "Description": description,
        "Count": count,
        "Dimensions": dimensions,
        "Unit": unit,
        "Quantity": round(float(quantity or 0), 4),
        "Notes": notes,
    }


def _slab_volume(slab):

    l, b = parse_size(slab.get("size") or slab.get("dimensions"))

    thickness = to_float(slab.get("thickness") or slab.get("depth"), 0.15)

    count = to_float(slab.get("count", 1), 1.0)

    if thickness > 3:
        thickness = thickness / 1000

    return round(l * b * thickness * max(count, 1), 3)


def _rebar_weight_kg(item):

    w = to_float(item.get("weight_kg") or item.get("rebar_weight"), 0)

    if w > 0:
        return w

    diameter = to_float(item.get("diameter_mm") or item.get("dia"), 12)
    length = to_float(item.get("length", 1), 1.0)
    count = to_float(item.get("count", 1), 1.0)

    unit_weight = (diameter ** 2) / 162.0

    return round(unit_weight * length * count, 2)


def _formwork_area(item, element_type):

    area = to_float(item.get("formwork_m2") or item.get("contact_area_m2"), 0)

    if area > 0:
        return area

    l, b = parse_size(item.get("size"))

    h = to_float(item.get("height", 3), 3.0)

    count = to_float(item.get("count", 1), 1.0)

    if element_type == "column":
        return round(2 * (l + b) * h * count, 3)

    if element_type == "beam":
        length = to_float(item.get("length", 1), 1.0)
        b, d = parse_size(item.get("size"))
        return round(2 * (b + d) * length * count, 3)

    if element_type == "footing":
        depth = to_float(item.get("depth", 0.45), 0.45)
        return round(2 * (l + b) * depth * count, 3)

    return 0.0


def _excavation_volume(item):

    v = to_float(item.get("excavation_m3") or item.get("volume_m3") or item.get("volume"), 0)

    if v > 0:
        return v

    l, b = parse_size(item.get("size"))
    depth = to_float(item.get("depth", 1.0), 1.0)
    count = to_float(item.get("count", 1), 1.0)

    return round(l * b * depth * count, 3)


def calculate_full_boq(data: dict, scale_info: dict = None, drawing_name: str = "") -> list:

    if not isinstance(data, dict):
        data = {}

    scale_info = scale_info or {}
    rows = []
    prefix = f"{drawing_name} | " if drawing_name else ""

    for col in data.get("columns", []) or []:

        if not isinstance(col, dict):
            continue

        vol = _safe_volume(calculate_column_volume, col)

        rows.append(_row("Column Quantity", col.get("id"), prefix + "RCC column", col.get("count"), col.get("size"), "m3", vol))
        rows.append(_row("RCC Concrete Quantity", col.get("id"), prefix + "Column concrete", col.get("count"), col.get("size"), "m3", vol))
        rows.append(_row("Formwork/Shuttering Quantity", col.get("id"), prefix + "Column formwork", col.get("count"), col.get("size"), "m2", _formwork_area(col, "column")))

    for beam in data.get("beams", []) or []:

        if not isinstance(beam, dict):
            continue

        vol = _safe_volume(calculate_beam_volume, beam)

        rows.append(_row("Beam Quantity", beam.get("id"), prefix + "RCC beam", beam.get("count"), beam.get("size"), "m3", vol))
        rows.append(_row("RCC Concrete Quantity", beam.get("id"), prefix + "Beam concrete", beam.get("count"), beam.get("size"), "m3", vol))
        rows.append(_row("Formwork/Shuttering Quantity", beam.get("id"), prefix + "Beam formwork", beam.get("count"), beam.get("size"), "m2", _formwork_area(beam, "beam")))

    for slab in data.get("slabs", []) or []:

        if not isinstance(slab, dict):
            continue

        vol = _slab_volume(slab)

        rows.append(_row("Slab Quantity", slab.get("id"), prefix + "RCC slab", slab.get("count"), slab.get("size") or slab.get("thickness"), "m3", vol))
        rows.append(_row("RCC Concrete Quantity", slab.get("id"), prefix + "Slab concrete", slab.get("count"), slab.get("size"), "m3", vol))

    for footing in data.get("footings", []) or []:

        if not isinstance(footing, dict):
            continue

        vol = _safe_volume(calculate_footing_volume, footing)

        rows.append(_row("Footing Quantity", footing.get("id"), prefix + "RCC footing", footing.get("count"), footing.get("size"), "m3", vol))
        rows.append(_row("RCC Concrete Quantity", footing.get("id"), prefix + "Footing concrete", footing.get("count"), footing.get("size"), "m3", vol))
        rows.append(_row("Excavation Quantity", footing.get("id"), prefix + "Footing excavation", footing.get("count"), footing.get("size"), "m3", _excavation_volume(footing)))
        rows.append(_row("Formwork/Shuttering Quantity", footing.get("id"), prefix + "Footing formwork", footing.get("count"), footing.get("size"), "m2", _formwork_area(footing, "footing")))

    for stair in data.get("staircases", []) or []:

        if not isinstance(stair, dict):
            continue

        vol = to_float(stair.get("volume_m3"), 0) or _slab_volume(stair)

        rows.append(_row("Staircase Quantity", stair.get("id"), prefix + "Staircase", stair.get("count"), stair.get("size"), "m3", vol))
        rows.append(_row("RCC Concrete Quantity", stair.get("id"), prefix + "Staircase concrete", stair.get("count"), stair.get("size"), "m3", vol))

    for roof in data.get("roof_structures", []) or []:

        if not isinstance(roof, dict):
            continue

        vol = to_float(roof.get("volume_m3"), 0) or _slab_volume(roof)

        rows.append(_row("Roof Structure Quantity", roof.get("id"), prefix + "Roof structure", roof.get("count"), roof.get("size"), "m3", vol))
        rows.append(_row("RCC Concrete Quantity", roof.get("id"), prefix + "Roof concrete", roof.get("count"), roof.get("size"), "m3", vol))

    for steel in data.get("structural_steel", []) or []:

        if not isinstance(steel, dict):
            continue

        weight = to_float(steel.get("weight_kg") or steel.get("weight"), 0)

        rows.append(_row("Structural Steel Quantity", steel.get("id"), prefix + "Structural steel", steel.get("count"), steel.get("size") or steel.get("section"), "kg", weight))

    for rebar in data.get("reinforcement", []) or []:

        if not isinstance(rebar, dict):
            continue

        w = _rebar_weight_kg(rebar)

        rows.append(_row("Steel Reinforcement Quantity", rebar.get("id"), prefix + "Reinforcement", rebar.get("count"), rebar.get("size") or rebar.get("diameter_mm"), "kg", w))
        rows.append(_row("Rebar Weight", rebar.get("id"), prefix + "Rebar weight", rebar.get("count"), rebar.get("diameter_mm"), "kg", w))

    for exc in data.get("excavation", []) or []:

        if not isinstance(exc, dict):
            continue

        vol = _excavation_volume(exc)

        rows.append(_row("Excavation Quantity", exc.get("id"), prefix + "Excavation", exc.get("count"), exc.get("size"), "m3", vol))

    for fw in data.get("formwork", []) or []:

        if not isinstance(fw, dict):
            continue

        area = to_float(fw.get("contact_area_m2") or fw.get("formwork_m2"), 0)

        rows.append(_row("Formwork/Shuttering Quantity", fw.get("id"), prefix + (fw.get("element") or "Formwork"), fw.get("count"), fw.get("size"), "m2", area))

    if scale_info:

        rows.append(_row(
            "Scale Conversion",
            "SCALE",
            scale_info.get("scale_text") or "from drawing / OCR",
            1,
            f"1:{scale_info.get('ratio_denominator', 'N/A')}",
            "ratio",
            1,
            notes=f"ppm={scale_info.get('pixels_per_meter')}",
        ))

        rows.append(_row(
            "Pixel-to-Meter Conversion",
            "P2M",
            "Gemini + scale parse",
            1,
            f"{scale_info.get('image_width_px')}x{scale_info.get('image_height_px')} px",
            "m/px",
            scale_info.get("meters_per_pixel", 0),
        ))

    return rows


def calculate_quantities(data, scale_info=None, drawing_name="", **kwargs):

    return calculate_full_boq(data, scale_info=scale_info, drawing_name=drawing_name)
