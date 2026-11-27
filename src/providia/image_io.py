from __future__ import annotations

from pathlib import Path
from typing import Union

import numpy as np
from PIL import Image


def load_rgb_image(file_source: Union[str, Path]) -> Image.Image:
    """Read an image from disk and guarantee 3-channel standard RGB mode."""
    with Image.open(file_source) as img:
        return img.convert("RGB")


def pil_to_float_array(img: Image.Image) -> np.ndarray:
    """Convert PIL image to 32-bit floating point array scaled to [0.0, 1.0]."""
    raw_array = np.asarray(img.convert("RGB"), dtype=np.float32)
    return raw_array / 255.0


def float_array_to_pil(arr: np.ndarray) -> Image.Image:
    """Clamp a [0.0, 1.0] float array and reconstruct a PIL RGB image."""
    normalized = np.clip(arr, 0.0, 1.0) * 255.0
    return Image.fromarray(normalized.round().astype(np.uint8), mode="RGB")


def resize_for_model(img: Image.Image, max_dimension: int = 512) -> Image.Image:
    """Scale image so largest edge is at most max_dimension, aligned to multiples of 8."""
    w, h = img.size
    scaling_factor = min(max_dimension / max(w, h), 1.0)
    target_w = max(8, (int(w * scaling_factor) // 8) * 8)
    target_h = max(8, (int(h * scaling_factor) // 8) * 8)
    if (target_w, target_h) == img.size:
        return img
    return img.resize((target_w, target_h), Image.Resampling.LANCZOS)
