from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from typing import Tuple

import numpy as np
from PIL import Image, ImageFilter

from .image_io import float_array_to_pil, pil_to_float_array


@dataclass(frozen=True)
class ProtectionConfig:
    """Hyperparameters configuring edge-aware imperceptible adversarial cloaking."""
    epsilon: float = 8.0 / 255.0
    seed: int = 42
    iterations: int = 4
    compression_weight: float = 0.16
    jpeg_qualities: tuple[int, ...] = (95, 75)
    edge_weight: float = 0.65


def _compress_array_cycle(tensor_data: np.ndarray, quality: int) -> np.ndarray:
    """Perform in-memory JPEG cycle on float array to calculate compression residual."""
    frame = float_array_to_pil(tensor_data)
    io_buf = BytesIO()
    frame.save(io_buf, format="JPEG", quality=quality, optimize=True)
    io_buf.seek(0)
    with Image.open(io_buf) as compressed_frame:
        return pil_to_float_array(compressed_frame.convert("RGB"))


def _compute_salient_edge_mask(source_tensor: np.ndarray, edge_emphasis: float) -> np.ndarray:
    """Derive structural edge map to conceal perturbation noise in high-frequency regions."""
    luminance = source_tensor.mean(axis=2)
    dy = np.zeros_like(luminance)
    dx = np.zeros_like(luminance)

    dy[1:, :] = np.abs(luminance[1:, :] - luminance[:-1, :])
    dx[:, 1:] = np.abs(luminance[:, 1:] - luminance[:, :-1])

    magnitude = dx + dy
    max_val = magnitude.max()
    if max_val > 0.0:
        magnitude /= max_val

    edge_prior = (1.0 - edge_emphasis) + edge_emphasis * magnitude
    return edge_prior[..., None].astype(np.float32)


def _generate_high_frequency_carrier(spatial_shape: Tuple[int, int, int], seed: int) -> np.ndarray:
    """Synthesize bandpass pseudo-random frequency mask that disrupts vision transformers."""
    random_state = np.random.default_rng(seed)
    white_noise = random_state.normal(0.0, 1.0, size=spatial_shape).astype(np.float32)

    min_val, max_val = white_noise.min(), white_noise.max()
    normalized_noise = ((white_noise - min_val) / (max_val - min_val + 1e-8) * 255.0).astype(np.uint8)

    noise_pil = Image.fromarray(normalized_noise)
    low_pass = np.asarray(noise_pil.filter(ImageFilter.GaussianBlur(radius=1.2)), dtype=np.float32)
    low_pass = (low_pass / 255.0) * 2.0 - 1.0

    high_pass = white_noise - low_pass
    peak_amp = np.max(np.abs(high_pass)) + 1e-8
    return (high_pass / peak_amp).astype(np.float32)


def protect_image(
    source_image: Image.Image,
    configuration: ProtectionConfig,
) -> Tuple[Image.Image, Image.Image]:
    """Protect an image with human-imperceptible perturbations resilient to web compression.

    Returns:
        Tuple containing:
        - The cloaked, protected PIL Image
        - Normalized noise delta visualization image
    """
    clean_tensor = pil_to_float_array(source_image)
    carrier_field = _generate_high_frequency_carrier(clean_tensor.shape, configuration.seed)
    structural_weights = _compute_salient_edge_mask(clean_tensor, configuration.edge_weight)

    delta = carrier_field * structural_weights * configuration.epsilon
    delta = np.clip(delta, -configuration.epsilon, configuration.epsilon)

    # Iterative feedback to compensate for quantization loss during JPEG roundtrip
    num_cycles = max(0, configuration.iterations)
    for _ in range(num_cycles):
        provisional = np.clip(clean_tensor + delta, 0.0, 1.0)
        distortion_gradient = np.zeros_like(provisional)

        for q_step in configuration.jpeg_qualities:
            distortion_gradient += provisional - _compress_array_cycle(provisional, q_step)

        if configuration.jpeg_qualities:
            distortion_gradient /= len(configuration.jpeg_qualities)

        delta = np.clip(
            delta + configuration.compression_weight * distortion_gradient,
            -configuration.epsilon,
            configuration.epsilon,
        )

    immunized_tensor = np.clip(clean_tensor + delta, 0.0, 1.0)
    immunized_image = float_array_to_pil(immunized_tensor)

    # Calculate amplified visualization of the injected protective noise pattern
    divisor = max(configuration.epsilon, 1e-8)
    preview_intensity = ((np.abs(delta) / divisor) * 255.0).clip(0, 255).astype(np.uint8)
    noise_visualization = Image.fromarray(preview_intensity, mode="RGB")

    return immunized_image, noise_visualization
