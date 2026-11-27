"""Providia: Edge-based privacy & adversarial image protection engine.

Provides high-frequency edge-aware perturbation synthesis, compression
resilience verification, cryptographic Ed25519 provenance signing, and
evaluation metrics.
"""

from __future__ import annotations

from .compression import evaluate_compression, jpeg_roundtrip, save_jpeg_variants
from .config import DATA_DIR, KEY_DIR, MODEL_DIR, OUTPUT_DIR, ensure_project_dirs
from .image_io import float_array_to_pil, load_rgb_image, pil_to_float_array, resize_for_model
from .metrics import ImageQualityMetrics, calculate_metrics, make_difference_image
from .protector import ProtectionConfig, protect_image
from .provenance import VerificationResult, ensure_keys, sha256_file, sign_image, verify_image
from .sd_turbo import SDTurboResult, SDTurboTester

__version__ = "2.0.0"

__all__ = [
    "DATA_DIR",
    "KEY_DIR",
    "MODEL_DIR",
    "OUTPUT_DIR",
    "ImageQualityMetrics",
    "ProtectionConfig",
    "SDTurboResult",
    "SDTurboTester",
    "VerificationResult",
    "calculate_metrics",
    "ensure_keys",
    "ensure_project_dirs",
    "evaluate_compression",
    "float_array_to_pil",
    "jpeg_roundtrip",
    "load_rgb_image",
    "make_difference_image",
    "pil_to_float_array",
    "protect_image",
    "resize_for_model",
    "save_jpeg_variants",
    "sha256_file",
    "sign_image",
    "verify_image",
]
