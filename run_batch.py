"""Providia Batch Processing Engine.

Executes adversarial cloaking, JPEG robustness transformations, and cryptographic
provenance signing across an entire directory of input images.
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

# Add src to module lookup path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from providia.compression import evaluate_compression, save_jpeg_variants
from providia.config import KEY_DIR, OUTPUT_DIR, ensure_project_dirs
from providia.image_io import load_rgb_image
from providia.metrics import calculate_metrics, make_difference_image
from providia.protector import ProtectionConfig, protect_image
from providia.provenance import sign_image

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def find_supported_images(target_dir: Path) -> list[Path]:
    """Recursively collect all image files with supported extensions."""
    if not target_dir.is_dir():
        return []
    return sorted(
        p for p in target_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )


def execute_batch(
    input_dir: Path,
    output_dir: Path,
    epsilon: float,
    seed: int,
    iterations: int,
    qualities: list[int],
) -> int:
    """Processes images sequentially with quality profiling and digital signature issuance."""
    ensure_project_dirs()
    targets = find_supported_images(input_dir)

    if not targets:
        print(f"[!] No valid images found in: {input_dir}")
        return 1

    batch_output = output_dir / "batch"
    batch_output.mkdir(parents=True, exist_ok=True)
    summary_csv = batch_output / "summary.csv"

    config = ProtectionConfig(
        epsilon=epsilon,
        seed=seed,
        iterations=iterations,
        jpeg_qualities=tuple(qualities),
    )

    print(f"[*] Discovered {len(targets)} image(s) to process.")
    print(f"[*] Perturbation Epsilon: {epsilon:.5f} (~{epsilon * 255:.1f}/255)")
    print(f"[*] Feedback Iterations: {iterations} | Seed: {seed}")
    print(f"[*] Target Directory: {batch_output}\n" + "-" * 60)

    records: list[dict[str, object]] = []
    start_total = time.perf_counter()

    for idx, img_path in enumerate(targets, start=1):
        rel_name = img_path.name
        print(f"[{idx:03d}/{len(targets):03d}] Processing: {rel_name} ...", end=" ", flush=True)
        t0 = time.perf_counter()

        try:
            image = load_rgb_image(img_path)
            cloaked_img, noise_visual = protect_image(image, config)

            run_folder = batch_output / img_path.stem
            run_folder.mkdir(parents=True, exist_ok=True)

            protected_dest = run_folder / "protected.png"
            cloaked_img.save(protected_dest)
            noise_visual.save(run_folder / "noise_preview.png")

            diff_visual = make_difference_image(image, cloaked_img, amplification=12.0)
            diff_visual.save(run_folder / "difference_x12.png")

            save_jpeg_variants(cloaked_img, run_folder, qualities)
            sign_image(protected_dest, KEY_DIR, metadata={"source_file": str(img_path)})

            metrics = calculate_metrics(image, cloaked_img)
            compression_res = evaluate_compression(image, cloaked_img, qualities)

            entry: dict[str, object] = {
                "source_file": str(img_path),
                "filename": img_path.name,
                "width": image.width,
                "height": image.height,
                "psnr_db": round(metrics.psnr, 2),
                "ssim": round(metrics.ssim, 4) if metrics.ssim else 0.0,
                "mse": round(metrics.mse, 4),
                "mean_abs_delta": round(metrics.mean_abs_delta, 4),
                "max_abs_delta": round(metrics.max_abs_delta, 4),
            }

            for q, comp_metric in compression_res.items():
                entry[f"jpeg_q{q}_psnr"] = round(comp_metric.psnr, 2)
                entry[f"jpeg_q{q}_ssim"] = round(comp_metric.ssim, 4) if comp_metric.ssim else 0.0

            records.append(entry)
            elapsed = time.perf_counter() - t0
            print(f"DONE ({elapsed:.2f}s | PSNR: {metrics.psnr:.2f}dB | SSIM: {metrics.ssim:.4f})")

        except Exception as err:
            print(f"FAILED ({err})")

    if records:
        all_keys = sorted({key for rec in records for key in rec.keys()})
        with open(summary_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=all_keys)
            writer.writeheader()
            writer.writerows(records)

    total_time = time.perf_counter() - start_total
    print("-" * 60)
    print(f"[+] Completed {len(records)}/{len(targets)} images in {total_time:.2f}s.")
    print(f"[+] Batch summary saved to: {summary_csv}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Providia Batch Processor: Immunize images in bulk with provenance seals.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--input-dir", type=Path, default=Path("data/input"), help="Folder containing source photos.")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR, help="Destination directory for outputs.")
    parser.add_argument("--epsilon", type=float, default=8.0 / 255.0, help="Perturbation budget.")
    parser.add_argument("--seed", type=int, default=42, help="Pseudorandom generator seed.")
    parser.add_argument("--iterations", type=int, default=4, help="Compression feedback cycles.")
    parser.add_argument("--qualities", type=int, nargs="+", default=[95, 75, 50], help="JPEG survival test qualities.")

    cli_args = parser.parse_args()
    return execute_batch(
        input_dir=cli_args.input_dir,
        output_dir=cli_args.output_dir,
        epsilon=cli_args.epsilon,
        seed=cli_args.seed,
        iterations=cli_args.iterations,
        qualities=cli_args.qualities,
    )


if __name__ == "__main__":
    sys.exit(main())
