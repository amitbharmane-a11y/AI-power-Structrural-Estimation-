from pathlib import Path

import cv2
import numpy as np

_MAX_SIDE_PX = 2000


def _imread(path: str):

    path = str(path)

    image = cv2.imread(path, cv2.IMREAD_UNCHANGED)

    if image is not None:
        return image

    from PIL import Image

    pil = Image.open(path)

    if pil.mode == "RGBA":
        return cv2.cvtColor(np.array(pil), cv2.COLOR_RGBA2BGRA)

    if pil.mode == "L":
        return np.array(pil)

    return cv2.cvtColor(np.array(pil.convert("RGB")), cv2.COLOR_RGB2BGR)


def _to_grayscale(image: np.ndarray) -> np.ndarray:

    if image is None or image.size == 0:
        raise ValueError("Empty image array")

    if len(image.shape) == 2:
        return image

    channels = image.shape[2]

    if channels == 1:
        return image[:, :, 0]

    if channels == 3:
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    if channels == 4:
        return cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)

    raise ValueError(f"Unsupported image shape: {image.shape}")


def preprocess_image(image_path):

    image_path = str(Path(image_path).resolve())

    output_path = "uploads/processed.png"

    image = _imread(image_path)

    if image is None:
        raise ValueError(f"Could not read image: {image_path}")

    gray = _to_grayscale(image)

    h, w = gray.shape[:2]
    longest = max(h, w)

    if longest > _MAX_SIDE_PX:

        scale = _MAX_SIDE_PX / longest

        gray = cv2.resize(
            gray,
            (int(w * scale), int(h * scale)),
            interpolation=cv2.INTER_AREA,
        )

    blur = cv2.GaussianBlur(gray, (5, 5), 0)

    sharpened = cv2.addWeighted(gray, 1.5, blur, -0.5, 0)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    cv2.imwrite(output_path, sharpened)

    return output_path
