from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Setup module search path
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from providia.compression import evaluate_compression, save_jpeg_variants
from providia.config import KEY_DIR, OUTPUT_DIR, ensure_project_dirs
from providia.image_io import load_rgb_image
from providia.metrics import calculate_metrics, make_difference_image
from providia.protector import ProtectionConfig, protect_image
from providia.provenance import sign_image, verify_image


def build_cli_parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(
        prog="providia-cli",
        description="Providia Image Protection & Cryptographic Provenance Tool",
    )
    cli.add_argument("image", type=Path, help="Path to source image (PNG, JPG, WEBP)")
    cli.add_argument("--epsilon", type=float, default=8.0 / 255.0, help="Maximum perturbation budget [0.0 - 1.0]")
    cli.add_argument("--seed", type=int, default=42, help="Seed for pseudorandom carrier generation")
    cli.add_argument("--iterations", type=int, default=4, help="Compression feedback loop iterations")
    cli.add_argument("--qualities", type=int, nargs="+", default=[95, 75, 50], help="JPEG compression evaluation rates")
    return cli


def main() -> int:
    parser = build_cli_parser()
    args = parser.parse_args()

    if not args.image.exists():
        print(f"Error: Target image file not found: {args.image}", file=sys.stderr)
        return 1

    ensure_project_dirs()
    source_img = load_rgb_image(args.image)

    config = ProtectionConfig(
        epsilon=args.epsilon,
        seed=args.seed,
        iterations=args.iterations,
        jpeg_qualities=tuple(q for q in args.qualities if q >= 50),
    )

    print(f"Applying protection to {args.image.name} (eps={args.epsilon:.4f}, seed={args.seed})...")
    cloaked_img, carrier_preview = protect_image(source_img, config)

    target_output_dir = OUTPUT_DIR / args.image.stem
    target_output_dir.mkdir(parents=True, exist_ok=True)

    dest_protected = target_output_dir / "protected.png"
    dest_noise = target_output_dir / "noise_preview.png"
    dest_diff = target_output_dir / "difference_x12.png"

    cloaked_img.save(dest_protected)
    carrier_preview.save(dest_noise)
    make_difference_image(source_img, cloaked_img).save(dest_diff)
    save_jpeg_variants(cloaked_img, target_output_dir, args.qualities)

    # Compute fidelity metrics
    scores = calculate_metrics(source_img, cloaked_img).to_dict()
    compression_scores = {
        str(q): metric.to_dict()
        for q, metric in evaluate_compression(source_img, cloaked_img, args.qualities).items()
    }

    # Generate Ed25519 signature
    manifest_doc = sign_image(
        dest_protected,
        KEY_DIR,
        metadata={"epsilon": args.epsilon, "iterations": args.iterations, "seed": args.seed},
    )
    seal_verification = verify_image(dest_protected, manifest_doc, KEY_DIR)

    full_report = {
        "source_input": str(args.image),
        "protected_output": str(dest_protected),
        "carrier_noise_preview": str(dest_noise),
        "difference_map": str(dest_diff),
        "fidelity_metrics": scores,
        "compression_resilience": compression_scores,
        "provenance_manifest": str(manifest_doc),
        "cryptographic_verification": seal_verification.__dict__,
    }

    report_dest = target_output_dir / "report.json"
    report_dest.write_text(json.dumps(full_report, indent=2), encoding="utf-8")

    print("\n--- Providia Protection Report ---")
    print(json.dumps(full_report, indent=2))
    print(f"\nCompleted successfully. Artifacts stored in: {target_output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
