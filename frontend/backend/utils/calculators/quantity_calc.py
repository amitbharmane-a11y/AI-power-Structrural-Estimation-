import re


def to_float(value, default=0.0):

    if value is None:
        return default

    if isinstance(value, (int, float)):
        try:
            f = float(value)
            if f != f:  # NaN
                return default
            return f
        except (TypeError, ValueError):
            return default

    if not isinstance(value, str):
        return default

    text = value.strip().replace(",", "")

    if not text:
        return default

    try:
        return float(text)
    except ValueError:
        pass

    ft_match = re.search(
        r"(\d+)\s*['\u2032\u2019]\s*-?\s*(\d+)?",
        text,
    )

    if ft_match:

        feet = int(ft_match.group(1))
        inches = int(ft_match.group(2) or 0)

        return round(feet * 0.3048 + inches * 0.0254, 3)

    for match in re.finditer(r"\d+\.?\d*|\.\d+", text):

        token = match.group(0)

        if token in (".", ""):
            continue

        try:

            num = float(token)

            if num > 0:
                return num

        except ValueError:
            continue

    return default


def parse_size(size):

    numbers = re.findall(r"\d+", str(size or ""))

    if len(numbers) >= 2:
        return int(numbers[0]) / 1000, int(numbers[1]) / 1000

    if len(numbers) == 1:
        n = int(numbers[0]) / 1000
        return n, n

    return 0.0, 0.0


def _safe_volume(calc_fn, item):

    try:
        return calc_fn(item)
    except (ValueError, TypeError, KeyError, ZeroDivisionError):
        return 0.0


def calculate_column_volume(column):

    l, b = parse_size(column.get("size"))

    h = to_float(column.get("height", 3), 3.0)
    count = to_float(column.get("count", 1), 1.0)

    if count <= 0:
        count = 1.0

    return round(l * b * h * count, 3)


def calculate_beam_volume(beam):

    b, d = parse_size(beam.get("size"))

    length = to_float(beam.get("length", 1), 1.0)
    count = to_float(beam.get("count", 1), 1.0)

    if length <= 0:
        length = 1.0

    if count <= 0:
        count = 1.0

    return round(b * d * length * count, 3)


def calculate_footing_volume(footing):

    l, b = parse_size(footing.get("size"))

    depth = to_float(footing.get("depth", 0.45), 0.45)
    count = to_float(footing.get("count", 1), 1.0)

    if depth <= 0:
        depth = 0.45

    if count <= 0:
        count = 1.0

    return round(l * b * depth * count, 3)


def calculate_quantities(data, scale_info=None, drawing_name=""):

    from utils.calculators.boq_calculator import calculate_full_boq

    return calculate_full_boq(
        data,
        scale_info=scale_info,
        drawing_name=drawing_name,
    )
