from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from .image_io import resize_for_model


@dataclass(frozen=True)
class SDTurboResult:
    """Artifact bundle returned by generative inference benchmark."""
    image: Image.Image
    device: str
    prompt: str
    strength: float
    steps: int


class SDTurboTester:
    """Wrapper executing generative image-to-image tests with local SD-Turbo pipeline."""

    def __init__(self, model_directory: Path, maximum_resolution: int = 512) -> None:
        self.model_directory = Path(model_directory)
        self.maximum_resolution = maximum_resolution
        self._engine = None
        self._target_device = "cpu"

    def load(self) -> None:
        """Instantiate pretrained diffusion pipeline onto available hardware accelerator."""
        if self._engine is not None:
            return

        try:
            import torch
            from diffusers import AutoPipelineForImage2Image
        except ImportError as err:
            raise RuntimeError(
                "Missing AI dependencies: install torch, diffusers, transformers, and accelerate."
            ) from err

        if not self.model_directory.exists():
            raise FileNotFoundError(f"Model weights not located at {self.model_directory}")

        self._target_device = "cuda" if torch.cuda.is_available() else "cpu"
        precision = torch.float16 if self._target_device == "cuda" else torch.float32

        self._engine = AutoPipelineForImage2Image.from_pretrained(
            str(self.model_directory),
            torch_dtype=precision,
            local_files_only=True,
        )
        self._engine.to(self._target_device)
        if hasattr(self._engine, "enable_attention_slicing"):
            self._engine.enable_attention_slicing()

    def run(
        self,
        candidate_image: Image.Image,
        prompt: str,
        strength: float = 0.55,
        steps: int = 2,
        seed: int = 42,
    ) -> SDTurboResult:
        """Execute image-to-image generation against the candidate image."""
        self.load()

        import torch

        clamped_strength = float(min(max(strength, 0.05), 1.0))
        computed_steps = int(max(2, steps, math.ceil(1.0 / clamped_strength)))
        preprocessed_input = resize_for_model(candidate_image, self.maximum_resolution)

        device_generator = torch.Generator(device=self._target_device).manual_seed(int(seed))
        inference_output = self._engine(
            prompt=prompt,
            image=preprocessed_input,
            num_inference_steps=computed_steps,
            strength=clamped_strength,
            guidance_scale=0.0,
            generator=device_generator,
        ).images[0]

        return SDTurboResult(
            image=inference_output,
            device=self._target_device,
            prompt=prompt,
            strength=clamped_strength,
            steps=computed_steps,
        )
