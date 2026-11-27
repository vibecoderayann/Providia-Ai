from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Dict, Iterable, Sequence

from PIL import Image

from .metrics import ImageQualityMetrics, calculate_metrics


def jpeg_roundtrip(source_img: Image.Image, compression_quality: int) -> Image.Image:
    """Simulate lossy JPEG compression roundtrip in memory."""
    stream = BytesIO()
    source_img.convert("RGB").save(
        stream,
        format="JPEG",
        quality=int(compression_quality),
        optimize=True,
    )
    stream.seek(0)
    with Image.open(stream) as decoded:
        return decoded.convert("RGB")


def save_jpeg_variants(
    protected_img: Image.Image,
    target_directory: Path,
    compression_rates: Sequence[int],
) -> Dict[int, Path]:
    """Export encoded JPEG variants representing standard social platforms compression."""
    target_directory.mkdir(parents=True, exist_ok=True)
    generated_records: Dict[int, Path] = {}
    for q_factor in compression_rates:
        target_file = target_directory / f"protected_jpeg_q{q_factor}.jpg"
        protected_img.convert("RGB").save(
            target_file,
            format="JPEG",
            quality=int(q_factor),
            optimize=True,
        )
        generated_records[q_factor] = target_file
    return generated_records


def evaluate_compression(
    baseline_img: Image.Image,
    cloaked_img: Image.Image,
    quality_levels: Iterable[int],
) -> Dict[int, ImageQualityMetrics]:
    """Evaluate structural retention of cloaked image after JPEG re-compression."""
    fidelity_map: Dict[int, ImageQualityMetrics] = {}
    for q in quality_levels:
        encoded_candidate = jpeg_roundtrip(cloaked_img, q)
        fidelity_map[q] = calculate_metrics(baseline_img, encoded_candidate)
    return fidelity_map
