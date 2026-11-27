from __future__ import annotations

import json
import sys
from multiprocessing import Process, Queue
from pathlib import Path
from queue import Empty
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

from flask import Flask, jsonify, render_template, request, send_from_directory
from PIL import Image, UnidentifiedImageError
from werkzeug.utils import secure_filename

# Ensure package discoverability
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from providia.compression import evaluate_compression, jpeg_roundtrip
from providia.config import KEY_DIR, MODEL_DIR, OUTPUT_DIR, ensure_project_dirs
from providia.metrics import calculate_metrics, make_difference_image
from providia.protector import ProtectionConfig, protect_image
from providia.provenance import sign_image, verify_image
from providia.sd_turbo import SDTurboTester

BASE_APP_DIR = Path(__file__).resolve().parent
WEB_ARTIFACTS_DIR = OUTPUT_DIR / "web"
BENCHMARKS_DIR = OUTPUT_DIR / "evaluations"
SUPPORTED_IMAGE_TYPES = {"png", "jpg", "jpeg", "webp"}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024
app.config["TEMPLATES_AUTO_RELOAD"] = True


def _check_allowed_extension(filename: str) -> bool:
    """Validate incoming file against supported graphic formats."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in SUPPORTED_IMAGE_TYPES


def _format_float(val: Optional[float]) -> Optional[float]:
    """Round numerical metrics cleanly for JSON representation."""
    return None if val is None else round(float(val), 6)


def _parse_bounded_int(field_str: Optional[str], default_val: int, low_bound: int, high_bound: int) -> int:
    """Parse form integer parameter safely within specified bounds."""
    try:
        parsed = int(field_str or default_val)
        return max(low_bound, min(high_bound, parsed))
    except (TypeError, ValueError):
        return default_val


def _fetch_recent_evaluation() -> Optional[Tuple[str, Dict[str, Any]]]:
    """Locate the most recent evaluation summary bundle on disk."""
    if not BENCHMARKS_DIR.exists():
        return None
    summary_files = sorted(
        BENCHMARKS_DIR.glob("*/summary.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for s_path in summary_files:
        try:
            payload = json.loads(s_path.read_text(encoding="utf-8"))
            return s_path.parent.name, payload
        except (OSError, json.JSONDecodeError):
            continue
    return None


def _background_diffusion_task(
    weights_path: str,
    orig_path: str,
    prot_path: str,
    dest_path: str,
    prompt_str: str,
    seed_val: int,
    exchange_queue: Queue,
) -> None:
    """Execute generative diffusion inference in an isolated sub-process."""
    try:
        pipeline = SDTurboTester(Path(weights_path))
        orig_out = pipeline.run(Image.open(orig_path).convert("RGB"), prompt=prompt_str, seed=seed_val)
        prot_out = pipeline.run(Image.open(prot_path).convert("RGB"), prompt=prompt_str, seed=seed_val)

        out_dir = Path(dest_path)
        orig_dest = out_dir / "sd_turbo_original.png"
        prot_dest = out_dir / "sd_turbo_protected.png"

        orig_out.image.save(orig_dest)
        prot_out.image.save(prot_dest)

        exchange_queue.put(
            {
                "status": "success",
                "device": orig_out.device,
                "orig_filename": orig_dest.name,
                "prot_filename": prot_dest.name,
            }
        )
    except Exception as failure:
        exchange_queue.put({"status": "error", "message": str(failure)})


def _execute_isolated_model(
    orig_path: Path,
    prot_path: Path,
    target_dir: Path,
    prompt: str,
    seed: int,
) -> Tuple[Optional[Dict[str, str]], Optional[str]]:
    """Safely coordinate diffusion inference with strict timeout and crash resilience."""
    if not MODEL_DIR.exists():
        return None, f"Local SD-Turbo weights folder missing: {MODEL_DIR}"

    bridge_queue: Queue = Queue()
    sub_proc = Process(
        target=_background_diffusion_task,
        args=(str(MODEL_DIR), str(orig_path), str(prot_path), str(target_dir), prompt, seed, bridge_queue),
        daemon=True,
    )
    sub_proc.start()
    sub_proc.join(timeout=300)

    if sub_proc.is_alive():
        sub_proc.terminate()
        sub_proc.join(timeout=10)
        return None, "Model inference timed out after 300 seconds."

    if sub_proc.exitcode != 0:
        return None, "Worker process terminated abruptly. Verify hardware capabilities."

    try:
        response = bridge_queue.get(timeout=5)
    except Empty:
        return None, "Process finished without relaying output."
    finally:
        bridge_queue.close()

    if response.get("status") != "success":
        return None, response.get("message", "Inference error occurred.")

    return (
        {
            "device": response["device"],
            "original_url": f"/results/{target_dir.name}/{response['orig_filename']}",
            "protected_url": f"/results/{target_dir.name}/{response['prot_filename']}",
        },
        None,
    )


@app.get("/")
def index() -> str:
    """Render main interactive Providia studio interface."""
    return render_template("index.html")


@app.get("/how-it-works")
def how_it_works() -> str:
    """Render system methodology and architectural overview."""
    return render_template("how_it_works.html")


@app.get("/evaluation")
def evaluation() -> str:
    """Render dataset benchmark metrics and performance charts."""
    recent_eval = _fetch_recent_evaluation()
    if recent_eval is None:
        return render_template("evaluation.html", run_name=None, summary=None, charts=False, report=False)

    folder_name, summary_dict = recent_eval
    active_eval_dir = BENCHMARKS_DIR / folder_name
    return render_template(
        "evaluation.html",
        run_name=folder_name,
        summary=summary_dict,
        charts=(active_eval_dir / "evaluation_charts.png").exists(),
        report=(active_eval_dir / "report.md").exists(),
    )


@app.post("/api/protect")
def process_protection_request():
    """API endpoint to accept uploaded image, inject protective perturbation, and sign."""
    input_file = request.files.get("image")
    if input_file is None or not input_file.filename:
        return jsonify(error="No image file provided for protection."), 400
    if not _check_allowed_extension(input_file.filename):
        return jsonify(error="File format unsupported. Please upload a PNG, JPG, or WEBP image."), 400

    eps_level = _parse_bounded_int(request.form.get("epsilon"), 8, 1, 16)
    iter_cycles = _parse_bounded_int(request.form.get("iterations"), 4, 0, 8)
    entropy_seed = _parse_bounded_int(request.form.get("seed"), 42, 0, 999999)

    requested_qualities = sorted(
        {int(q) for q in request.form.getlist("qualities") if q in {"95", "85", "75", "60", "50"}},
        reverse=True,
    ) or [95, 75]
    enable_model_eval = request.form.get("run_model") == "true"
    synthesis_prompt = request.form.get("prompt", "a realistic portrait photograph, natural lighting").strip()

    try:
        raw_pil = Image.open(input_file.stream).convert("RGB")
        raw_pil.load()
    except (UnidentifiedImageError, OSError, ValueError):
        return jsonify(error="Image stream unreadable or damaged."), 400

    ensure_project_dirs()
    session_id = uuid4().hex[:12]
    session_dir = WEB_ARTIFACTS_DIR / session_id
    session_dir.mkdir(parents=True, exist_ok=True)

    try:
        defense_params = ProtectionConfig(
            epsilon=eps_level / 255.0,
            seed=entropy_seed,
            iterations=iter_cycles,
            jpeg_qualities=tuple(requested_qualities),
        )

        shielded_pil, noise_map_pil = protect_image(raw_pil, defense_params)
        delta_map_pil = make_difference_image(raw_pil, shielded_pil)
        fidelity_scores = calculate_metrics(raw_pil, shielded_pil)
        compression_scores = evaluate_compression(raw_pil, shielded_pil, requested_qualities)

        p_orig = session_dir / "original.png"
        p_prot = session_dir / "protected.png"
        p_noise = session_dir / "noise_preview.png"
        p_diff = session_dir / "difference_x12.png"

        raw_pil.save(p_orig)
        shielded_pil.save(p_prot)
        noise_map_pil.save(p_noise)
        delta_map_pil.save(p_diff)

        provenance_file = sign_image(
            p_prot,
            KEY_DIR,
            metadata={
                "source_filename": secure_filename(input_file.filename),
                "epsilon": eps_level / 255.0,
                "epsilon_pixels": eps_level,
                "iterations": iter_cycles,
                "seed": entropy_seed,
                "jpeg_qualities": requested_qualities,
            },
        )
        seal_check = verify_image(p_prot, provenance_file, KEY_DIR)

        jpeg_entries: List[Dict[str, Any]] = []
        for q_rating in requested_qualities:
            file_jpeg = session_dir / f"protected_jpeg_q{q_rating}.jpg"
            jpeg_roundtrip(shielded_pil, q_rating).save(file_jpeg, format="JPEG", quality=q_rating)
            jpeg_entries.append({"quality": q_rating, "url": f"/results/{session_id}/{file_jpeg.name}"})

        model_results: Optional[Dict[str, str]] = None
        model_error_msg: Optional[str] = None
        if enable_model_eval:
            model_results, model_error_msg = _execute_isolated_model(
                p_orig, p_prot, session_dir, synthesis_prompt, entropy_seed
            )

        return jsonify(
            success=True,
            images={
                "original": f"/results/{session_id}/{p_orig.name}",
                "protected": f"/results/{session_id}/{p_prot.name}",
                "difference": f"/results/{session_id}/{p_diff.name}",
                "noise": f"/results/{session_id}/{p_noise.name}",
            },
            downloads={
                "protected": f"/download/{session_id}/{p_prot.name}",
                "provenance": f"/download/{session_id}/{provenance_file.name}",
            },
            metrics={
                "psnr": _format_float(fidelity_scores.psnr),
                "ssim": _format_float(fidelity_scores.ssim),
                "mse": _format_float(fidelity_scores.mse),
                "mean_abs_delta": _format_float(fidelity_scores.mean_abs_delta),
                "max_abs_delta": _format_float(fidelity_scores.max_abs_delta),
            },
            compression=[
                {
                    "quality": q,
                    "psnr": _format_float(sc.psnr),
                    "ssim": _format_float(sc.ssim),
                    "mse": _format_float(sc.mse),
                }
                for q, sc in compression_scores.items()
            ],
            jpeg_images=jpeg_entries,
            provenance={
                "valid": seal_check.valid,
                "reason": seal_check.reason,
                "hash": seal_check.image_hash,
            },
            model=model_results,
            model_error=model_error_msg,
        )
    except Exception as exc:
        return jsonify(error=f"Processing halted: {exc}"), 500


@app.get("/results/<run_id>/<path:filename>")
def serve_result_asset(run_id: str, filename: str):
    """Serve generated visual results directly for preview."""
    return send_from_directory(WEB_ARTIFACTS_DIR / run_id, filename)


@app.get("/download/<run_id>/<path:filename>")
def download_result_asset(run_id: str, filename: str):
    """Initiate binary download of protected artifact or provenance record."""
    return send_from_directory(WEB_ARTIFACTS_DIR / run_id, filename, as_attachment=True)


@app.get("/evaluation-files/<run_name>/<path:filename>")
def evaluation_file(run_name: str, filename: str):
    """Serve benchmark CSV and visualization files."""
    return send_from_directory(BENCHMARKS_DIR / run_name, filename)


@app.errorhandler(413)
def handle_oversized_payload(_err):
    return jsonify(error="Uploaded file exceeds the maximum 200 MB threshold."), 413


if __name__ == "__main__":
    ensure_project_dirs()
    app.run(host="127.0.0.1", port=5000, debug=False)
