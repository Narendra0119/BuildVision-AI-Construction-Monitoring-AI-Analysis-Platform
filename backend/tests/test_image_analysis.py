import cv2
import numpy as np
import pytest

from app.image_analysis import InvalidImageError, inspect_image
from app.schemas import ImageAnalysisDetectionRead


def encode_image(width, height, blurry=False):
    image = np.zeros((height, width, 3), dtype=np.uint8)
    if not blurry:
        image[::2, ::2] = 255
    return cv2.imencode(".png", image)[1].tobytes()


def test_quality_report_marks_low_resolution_and_blurry_images_for_review():
    _, quality = inspect_image(encode_image(160, 120, blurry=True))

    assert quality.status == "review_required"
    assert quality.width == 160
    assert quality.height == 120
    assert quality.sharpness_score < 50
    assert len(quality.warnings) == 2


def test_quality_report_accepts_clear_image():
    _, quality = inspect_image(encode_image(640, 480))

    assert quality.status == "acceptable"
    assert quality.width == 640
    assert quality.height == 480
    assert quality.sharpness_score >= 50
    assert quality.warnings == []


def test_quality_report_rejects_unreadable_image():
    with pytest.raises(InvalidImageError):
        inspect_image(b"not an image")


def test_detection_confidence_is_limited_to_zero_through_one():
    with pytest.raises(ValueError):
        ImageAnalysisDetectionRead(label="object", confidence=1.01)
