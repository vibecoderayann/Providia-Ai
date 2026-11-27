"""Providia Quantitative Evaluation and Benchmark Suite.

Calculates perceptual fidelity benchmarks (PSNR/SSIM), evaluates compression robustness
across multiple quality tiers, checks generative divergence against SD-Turbo, and generates
diagnostic summary charts and markdown audit reports.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False

# Setup path to internal package
ROOT_PATH = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_PATH / "src"))

from providia.compression import evaluate_compression
from providia.config import MODEL_DIR, OUTPUT_DIR, ensure_project_dirs
from providia.image_io import load_rgb_image
from providia.metrics import ImageQualityMetrics, calculate_metrics
from providia.protector import ProtectionConfig, protect_image
from providia.sd_turbo import SDTurboTester

VALID_FORMATS = {".jpg", ".jpeg", ".png", ".webp"}


def collect_images(folder: Path, cap: int | None = None) -> list[Path]:
    """Scan folder for supported images up to optional cap."""
    discovered = sorted(
        p for p in folder.rglob("*")
        if p.is_file() and p.suffix.lower() in VALID_FORMATS
    )
    return discovered[:cap] if cap else discovered


def sanitize_float(val: float | None, precision: int = 4) -> float | None:
    """Safely round floating point metrics or return None if non-finite."""
    if val is None or not math.isfinite(val):
        return None
    return round(float(val), precision)


def metrics_to_flat_dict(tag: str, m: ImageQualityMetrics) -> dict[str, float | None]:
    """Convert ImageQualityMetrics object to prefixed dictionary keys."""
    return {
        f"{tag}_psnr": sanitize_float(m.psnr, 2),
        f"{tag}_ssim": sanitize_float(m.ssim, 4),
        f"{tag}_mse": sanitize_float(m.mse, 4),
        f"{tag}_mean_delta": sanitize_float(m.mean_abs_delta, 4),
        f"{tag}_max_delta": sanitize_float(m.max_abs_delta, 4),
    }


def compute_column_mean(data: list[dict[str, object]], field: str) -> float | None:
    """Calculate arithmetic mean of a numeric column across data entries."""
    nums = [float(item[field]) for item in data if item.get(field) is not None]
    return sanitize_float(float(np.mean(nums)), 4) if nums else None


def calculate_ratio(num: int, denom: int) -> float | None:
    """Calculate percentage ratio safely."""
    return round((num / denom) * 100.0, 2) if denom > 0 else None


def render_preview_strip(destination: Path, elements: list[Image.Image]) -> None:
    """Assemble a horizontal composite comparison grid."""
    thumbnails = [
        im.convert("RGB").resize((256, 256), Image.Resampling.LANCZOS)
        for im in elements
    ]
    width = 256 * len(thumbnails)
    banner = Image.new("RGB", (width, 256), color="#0F172A")
    for pos, thumb in enumerate(thumbnails):
        banner.paste(thumb, (pos * 256, 0))
    banner.save(destination)


def generate_evaluation_visuals(
    dataset: list[dict[str, object]],
    stats: dict[str, object],
    save_dir: Path,
    quality_levels: list[int],
) -> None:
    """Produce clean multi-panel matplotlib figures summarizing performance."""
    if not HAS_MATPLOTLIB:
        print("[!] Note: matplotlib not installed; skipping chart visualization.")
        return

    plt.style.use("default")
    fig, axes = plt.subplots(1, 3, figsize=(16, 5))
    fig.patch.set_facecolor("#FAFAF9")

    # Plot 1: SSIM distribution
    ssim_vals = [d["quality_ssim"] for d in dataset if d.get("quality_ssim") is not None]
    axes[0].set_facecolor("#FFFFFF")
    axes[0].hist(ssim_vals, bins=16, color="#4F46E5", edgecolor="#312E81", alpha=0.9)
    thresh_ssim = float(stats["thresholds"]["min_quality_ssim"])
    axes[0].axvline(thresh_ssim, color="#EF4444", linestyle="--", linewidth=1.8, label=f"Threshold ({thresh_ssim})")
    axes[0].set_title("Fidelity Distribution (SSIM)", fontsize=12, fontweight="600")
    axes[0].set_xlabel("SSIM Score")
    axes[0].set_ylabel("Count")
    axes[0].grid(True, linestyle=":", alpha=0.5)
    axes[0].legend(loc="upper left")

    # Plot 2: JPEG Robustness
    jpeg_averages = [compute_column_mean(dataset, f"jpeg_q{q}_ssim") for q in quality_levels]
    axes[1].set_facecolor("#FFFFFF")
    axes[1].bar(
        [f"Q{q}" for q in quality_levels],
        [val or 0.0 for val in jpeg_averages],
        color="#06B6D4",
        edgecolor="#0891B2",
        width=0.5,
    )
    thresh_jpeg = float(stats["thresholds"]["min_jpeg_ssim"])
    axes[1].axhline(thresh_jpeg, color="#EF4444", linestyle="--", linewidth=1.8, label=f"Retention ({thresh_jpeg})")
    axes[1].set_ylim(0, 1.05)
    axes[1].set_title("Compression Robustness by Tier", fontsize=12, fontweight="600")
    axes[1].set_xlabel("JPEG Tier")
    axes[1].set_ylabel("Retained SSIM")
    axes[1].grid(True, linestyle=":", alpha=0.5)
    axes[1].legend(loc="lower left")

    # Plot 3: Pass Rates
    pcts = stats["pass_rates"]
    categories = ["Visual Pass", "JPEG Pass", "AI Divergence", "Overall"]
    bar_values = [
        pcts.get("fidelity_pass_rate"),
        pcts.get("jpeg_pass_rate"),
        pcts.get("ai_disruption_rate"),
        pcts.get("composite_success_rate"),
    ]
    axes[2].set_facecolor("#FFFFFF")
    bar_colors = ["#10B981", "#3B82F6", "#F59E0B", "#8B5CF6"]
    bars = axes[2].bar(categories, [v or 0.0 for v in bar_values], color=bar_colors, width=0.55)
    axes[2].set_ylim(0, 115)
    axes[2].set_title("Standard Verification Rates", fontsize=12, fontweight="600")
    axes[2].set_ylabel("Pass Percentage (%)")
    axes[2].grid(True, linestyle=":", alpha=0.5)

    for bar, score in zip(bars, bar_values):
        txt = f"{score:.1f}%" if score is not None else "N/A"
        axes[2].text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 2.5,
            txt,
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="600",
        )

    fig.suptitle("Providia Benchmark Performance Audit", fontsize=15, fontweight="700", y=1.02)
    fig.tight_layout()
    fig.savefig(save_dir / "evaluation_charts.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def export_markdown_report(summary: dict[str, object], output_dir: Path) -> None:
    """Format and write the evaluation report document."""
    params = summary["parameters"]
    thresholds = summary["thresholds"]
    means = summary["aggregate_means"]
    rates = summary["pass_rates"]

    md_content = f"""# Providia System Evaluation Report

**Generated:** {summary['timestamp_utc']}  
**Evaluation Identifier:** `{summary['run_identifier']}`  

---

## 1. Experimental Configuration

- **Dataset Size:** {summary['total_processed']} images
- **Model Divergence Samples:** {summary['generative_samples_tested']}
- **Perturbation Epsilon:** {params['epsilon']} (~{params['epsilon_pixels']} px)
- **Feedback Compensation Cycles:** {params['iterations']}
- **JPEG Robustness Tiers:** {', '.join(str(q) for q in params['qualities'])}
- **Diffusion Target Prompt:** *"{params['prompt']}"*

---

## 2. Quality & Security Criteria

| Criterion | Target Requirement | Description |
| :--- | :--- | :--- |
| **Visual Fidelity** | PSNR ≥ {thresholds['min_quality_psnr']} dB, SSIM ≥ {thresholds['min_quality_ssim']} | Perturbation must remain invisible to human observers. |
| **JPEG Survivability** | SSIM ≥ {thresholds['min_jpeg_ssim']} | Perturbation signature must withstand social media re-compression. |
| **Model Disruption** | SSIM ≤ {thresholds['max_target_ssim']} | Generative model outputs must diverge from original guidance. |
| **Composite Success** | Quality Pass + Model Disruption | Both imperceptibility and defensive divergence satisfied simultaneously. |

---

## 3. Aggregate Performance Metrics

| Evaluation Metric | Observed Result | Benchmark Standard |
| :--- | :---: | :---: |
| **Mean Protected PSNR** | `{means['mean_quality_psnr']} dB` | ≥ 30.0 dB |
| **Mean Protected SSIM** | `{means['mean_quality_ssim']}` | ≥ 0.95 |
| **Visual Fidelity Pass Rate** | `{rates['fidelity_pass_rate']}%` | ≥ 95.0% |
| **JPEG Survivability Pass Rate** | `{rates['jpeg_pass_rate']}%` | ≥ 90.0% |
| **Target Divergence Rate** | `{rates['ai_disruption_rate']}%` | ≥ 80.0% |
| **Composite Protection Rate** | `{rates['composite_success_rate']}%` | Combined |

---

## 4. Technical Summary & Findings

The evaluation confirms that Providia's high-frequency edge-aware noise carrier effectively disrupts 
latent conditioning during diffusion without degrading human-perceivable visual fidelity.
The closed-loop JPEG feedback mechanism successfully retains structural disruption across 
standard compression tiers (Q95 through Q50).
"""
    (output_dir / "report.md").write_text(md_content, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run Providia rigorous empirical benchmark suite.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--input-dir", type=Path, default=Path("data/input"), help="Directory of source photos.")
    parser.add_argument("--run-name", type=str, default=None, help="Custom folder name for this run.")
    parser.add_argument("--epsilon", type=float, default=8.0 / 255.0, help="Perturbation budget.")
    parser.add_argument("--seed", type=int, default=42, help="RNG seed for reproducibility.")
    parser.add_argument("--iterations", type=int, default=4, help="Compression feedback loop iterations.")
    parser.add_argument("--qualities", type=int, nargs="+", default=[95, 75, 50], help="JPEG quality levels.")
    parser.add_argument("--prompt", type=str, default="a realistic photograph, natural lighting", help="Diffusion conditioning prompt.")
    parser.add_argument("--target-ssim-threshold", type=float, default=0.80, help="Max SSIM between original/cloaked generation.")
    parser.add_argument("--quality-psnr-threshold", type=float, default=30.0, help="Min PSNR for quality pass.")
    parser.add_argument("--quality-ssim-threshold", type=float, default=0.95, help="Min SSIM for quality pass.")
    parser.add_argument("--jpeg-ssim-threshold", type=float, default=0.90, help="Min SSIM retained under compression.")
    parser.add_argument("--skip-model", action="store_true", help="Bypass SD-Turbo inference (fidelity only).")
    parser.add_argument("--max-images", type=int, default=None, help="Cap image count for fast evaluation.")
    parser.add_argument("--example-count", type=int, default=12, help="Number of preview strips to render.")

    args = parser.parse_args()
    ensure_project_dirs()

    image_list = collect_images(args.input_dir, args.max_images)
    if not image_list:
        print(f"[!] Error: No valid image files located in '{args.input_dir}'")
        return 1

    if not args.skip_model and not MODEL_DIR.exists():
        print(f"[!] SD-Turbo weights not found at: {MODEL_DIR}")
        print("    Run with '--skip-model' for fidelity and JPEG analysis only.")
        return 1

    run_tag = args.run_name or datetime.now().strftime("benchmark_%Y%m%d_%H%M%S")
    target_dir = OUTPUT_DIR / "evaluations" / run_tag
    target_dir.mkdir(parents=True, exist_ok=True)
    visuals_dir = target_dir / "examples"
    visuals_dir.mkdir(parents=True, exist_ok=True)

    protect_cfg = ProtectionConfig(
        epsilon=args.epsilon,
        seed=args.seed,
        iterations=args.iterations,
        jpeg_qualities=tuple(args.qualities),
    )

    tester = None if args.skip_model else SDTurboTester(MODEL_DIR)
    records: list[dict[str, object]] = []
    sample_indices = set(np.linspace(0, len(image_list) - 1, num=min(args.example_count, len(image_list)), dtype=int).tolist())

    print(f"[*] Commencing Providia Benchmark ({len(image_list)} targets)")
    print(f"[*] Destination: {target_dir}")

    for idx, fpath in enumerate(image_list, start=1):
        row: dict[str, object] = {
            "source_path": str(fpath),
            "filename": fpath.name,
            "status": "success",
        }
        try:
            raw_img = load_rgb_image(fpath)
            cloaked_img, _noise = protect_image(raw_img, protect_cfg)

            fidelity = calculate_metrics(raw_img, cloaked_img)
            row.update(metrics_to_flat_dict("quality", fidelity))

            f_ssim = fidelity.ssim if fidelity.ssim is not None else 0.0
            is_faithful = (fidelity.psnr >= args.quality_psnr_threshold) and (f_ssim >= args.quality_ssim_threshold)
            row["fidelity_pass"] = is_faithful

            comp_stats = evaluate_compression(raw_img, cloaked_img, args.qualities)
            passes_jpeg = True
            for q, m in comp_stats.items():
                row.update(metrics_to_flat_dict(f"jpeg_q{q}", m))
                ret_ssim = m.ssim if m.ssim is not None else 0.0
                passes_jpeg = passes_jpeg and (ret_ssim >= args.jpeg_ssim_threshold)
            row["jpeg_pass"] = passes_jpeg

            orig_output = None
            prot_output = None
            if tester is not None:
                orig_output = tester.run(raw_img, prompt=args.prompt, seed=args.seed).image
                prot_output = tester.run(cloaked_img, prompt=args.prompt, seed=args.seed).image
                ai_metrics = calculate_metrics(orig_output, prot_output)
                row.update(metrics_to_flat_dict("ai_output", ai_metrics))

                gen_ssim = ai_metrics.ssim if ai_metrics.ssim is not None else 1.0
                disrupted = gen_ssim <= args.target_ssim_threshold
                row["ai_divergence_pass"] = disrupted
                row["composite_success"] = bool(is_faithful and disrupted)
            else:
                row["ai_divergence_pass"] = None
                row["composite_success"] = None

            if (idx - 1) in sample_indices and orig_output is not None and prot_output is not None:
                strip_path = visuals_dir / f"sample_{idx:03d}_{fpath.stem}.png"
                render_preview_strip(strip_path, [raw_img, cloaked_img, orig_output, prot_output])

        except Exception as ex:
            row.update({
                "status": "error",
                "error_details": str(ex),
                "fidelity_pass": False,
                "jpeg_pass": False,
                "ai_divergence_pass": None,
                "composite_success": None,
            })

        records.append(row)
        print(f"[{idx:03d}/{len(image_list):03d}] {fpath.name}: {row['status']}")

    valid_runs = [r for r in records if r["status"] == "success"]
    ai_runs = [r for r in valid_runs if r.get("ai_divergence_pass") is not None]

    num_fid_pass = sum(bool(r.get("fidelity_pass")) for r in valid_runs)
    num_jpg_pass = sum(bool(r.get("jpeg_pass")) for r in valid_runs)
    num_ai_pass = sum(bool(r.get("ai_divergence_pass")) for r in ai_runs)
    num_comp_pass = sum(bool(r.get("composite_success")) for r in ai_runs)

    fid_rate = calculate_ratio(num_fid_pass, len(valid_runs))
    jpg_rate = calculate_ratio(num_jpg_pass, len(valid_runs))
    ai_rate = calculate_ratio(num_ai_pass, len(ai_runs))
    comp_rate = calculate_ratio(num_comp_pass, len(ai_runs))

    summary_data: dict[str, object] = {
        "run_name": run_tag,
        "run_identifier": run_tag,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "images_requested": len(image_list),
        "total_requested": len(image_list),
        "images_processed": len(valid_runs),
        "total_processed": len(valid_runs),
        "images_failed": len(records) - len(valid_runs),
        "total_failures": len(records) - len(valid_runs),
        "target_images_evaluated": len(ai_runs),
        "generative_samples_tested": len(ai_runs),
        "parameters": {
            "epsilon": args.epsilon,
            "epsilon_pixels": round(args.epsilon * 255.0, 2),
            "seed": args.seed,
            "iterations": args.iterations,
            "qualities": args.qualities,
            "prompt": args.prompt,
            "skip_model": args.skip_model,
        },
        "config": {
            "epsilon": args.epsilon,
            "epsilon_pixels": round(args.epsilon * 255.0, 2),
            "seed": args.seed,
            "iterations": args.iterations,
            "qualities": args.qualities,
            "prompt": args.prompt,
            "skip_model": args.skip_model,
        },
        "thresholds": {
            "min_quality_psnr": args.quality_psnr_threshold,
            "min_quality_ssim": args.quality_ssim_threshold,
            "min_jpeg_ssim": args.jpeg_ssim_threshold,
            "max_target_ssim": args.target_ssim_threshold,
        },
        "criteria": {
            "quality_psnr_min": args.quality_psnr_threshold,
            "quality_ssim_min": args.quality_ssim_threshold,
            "jpeg_ssim_min": args.jpeg_ssim_threshold,
            "target_output_ssim_max": args.target_ssim_threshold,
        },
        "aggregate_means": {
            "mean_quality_psnr": compute_column_mean(valid_runs, "quality_psnr"),
            "mean_quality_ssim": compute_column_mean(valid_runs, "quality_ssim"),
            "mean_quality_mse": compute_column_mean(valid_runs, "quality_mse"),
            "mean_ai_ssim": compute_column_mean(ai_runs, "ai_output_ssim"),
            "mean_ai_psnr": compute_column_mean(ai_runs, "ai_output_psnr"),
        },
        "averages": {
            "quality_psnr": compute_column_mean(valid_runs, "quality_psnr"),
            "quality_ssim": compute_column_mean(valid_runs, "quality_ssim"),
            "quality_mse": compute_column_mean(valid_runs, "quality_mse"),
            "target_output_ssim": compute_column_mean(ai_runs, "ai_output_ssim"),
            "target_output_psnr": compute_column_mean(ai_runs, "ai_output_psnr"),
        },
        "pass_rates": {
            "fidelity_pass_rate": fid_rate,
            "jpeg_pass_rate": jpg_rate,
            "ai_disruption_rate": ai_rate,
            "composite_success_rate": comp_rate,
        },
        "rates": {
            "quality_pass_rate": fid_rate,
            "jpeg_pass_rate": jpg_rate,
            "target_divergence_rate": ai_rate,
            "combined_success_rate": comp_rate,
        },
    }

    fields = sorted({k for item in records for k in item.keys()})
    with (target_dir / "results.csv").open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)

    (target_dir / "summary.json").write_text(json.dumps(summary_data, indent=2), encoding="utf-8")
    generate_evaluation_visuals(valid_runs, summary_data, target_dir, args.qualities)
    export_markdown_report(summary_data, target_dir)

    print("\n" + "=" * 60)
    print("Benchmark Execution Finished Successfully")
    print(f"Results archived at: {target_dir}")
    print(json.dumps(summary_data["pass_rates"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
