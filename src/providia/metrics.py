from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional

import numpy as np
from PIL import Image

from .image_io import pil_to_float_array


@dataclass(frozen=True)
class ImageQualityMetrics:
    """Mathematical fidelity evaluation between original and protected signals."""
    psnr: float
    ssim: Optional[float]
    mse: float
    mean_abs_delta: float
    max_abs_delta: float

    def to_dict(self) -> Dict[str, Optional[float]]:
        return asdict(self)


def calculate_metrics(reference: Image.Image, candidate: Image.Image) -> ImageQualityMetrics:
    """Compute PSNR, SSIM, MSE, and delta metrics between reference and candidate images."""
    if reference.size != candidate.size:
        candidate = candidate.resize(reference.size, Image.Resampling.LANCZOS)

    ref_arr = pil_to_float_array(reference)
    cand_arr = pil_to_float_array(candidate)
    residual = ref_arr - cand_arr

    mean_squared_err = float(np.mean(residual ** 2))
    if mean_squared_err <= 1e-12:
        peak_snr = float("inf")
    else:
        peak_snr = float(20.0 * math.log10(1.0 / math.sqrt(mean_squared_err)))

    structural_similarity_val: Optional[float] = None
    try:
        from skimage.metrics import structural_similarity
        computed_ssim = structural_similarity(
            ref_arr,
            cand_arr,
            channel_axis=2,
            data_range=1.0,
        )
        structural_similarity_val = float(computed_ssim)
    except Exception:
        structural_similarity_val = None

    abs_residual = np.abs(residual)
    return ImageQualityMetrics(
        psnr=peak_snr,
        ssim=structural_similarity_val,
        mse=mean_squared_err,
        mean_abs_delta=float(np.mean(abs_residual)),
        max_abs_delta=float(np.max(abs_residual)),
    )


def make_difference_image(reference: Image.Image, candidate: Image.Image, amplification: float = 12.0) -> Image.Image:
    """Generate a magnified difference map highlighting perturbations added to the image."""
    if reference.size != candidate.size:
        candidate = candidate.resize(reference.size, Image.Resampling.LANCZOS)

    ref_mat = pil_to_float_array(reference)
    cand_mat = pil_to_float_array(candidate)
    magnified_delta = np.abs(cand_mat - ref_mat) * amplification

    clamped_output = (np.clip(magnified_delta, 0.0, 1.0) * 255.0).astype(np.uint8)
    return Image.fromarray(clamped_output, mode="RGB")
