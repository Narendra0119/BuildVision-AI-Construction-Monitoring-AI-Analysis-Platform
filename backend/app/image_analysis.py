from dataclasses import dataclass
from typing import Protocol

import cv2
import numpy as np


MIN_IMAGE_WIDTH = 320
MIN_IMAGE_HEIGHT = 240
MIN_SHARPNESS_SCORE = 50.0
ANALYSIS_PENDING_MESSAGE = (
    "Analysis is pending because no validated image analysis model is configured."
)


class InvalidImageError(ValueError):
    pass


@dataclass(frozen=True)
class ImageQuality:
    width: int
    height: int
    sharpness_score: float
    status: str
    warnings: list[str]


@dataclass(frozen=True)
class Detection:
    label: str
    confidence: float
    bounding_box: tuple[float, float, float, float] | None = None


class ImageDetector(Protocol):
    model_name: str
    model_version: str

    def detect(self, image: np.ndarray) -> list[Detection]: ...


def inspect_image(image_bytes: bytes) -> tuple[np.ndarray, ImageQuality]:
    encoded = np.frombuffer(image_bytes, dtype=np.uint8)
    image = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
    if image is None:
        raise InvalidImageError("The uploaded image could not be decoded.")

    height, width = image.shape[:2]
    sharpness_score = float(cv2.Laplacian(image, cv2.CV_64F).var())
    warnings = []
    if width < MIN_IMAGE_WIDTH or height < MIN_IMAGE_HEIGHT:
        warnings.append(
            f"Image dimensions are below the recommended "
            f"{MIN_IMAGE_WIDTH}x{MIN_IMAGE_HEIGHT} minimum."
        )
    if sharpness_score < MIN_SHARPNESS_SCORE:
        warnings.append("Image may be blurry; review it before relying on analysis.")

    quality = ImageQuality(
        width=width,
        height=height,
        sharpness_score=sharpness_score,
        status="review_required" if warnings else "acceptable",
        warnings=warnings,
    )
    return image, quality
