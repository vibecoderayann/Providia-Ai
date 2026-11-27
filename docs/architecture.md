# Providia Technical Architecture & Project Specification

## 1. Problem Statement & Motivation

Modern generative diffusion models and vision-language architectures are capable of reproducing, altering, and stylizing personal imagery without consent. Conventional defensive methods either react after deepfakes are distributed (passive forensic detection) or fail under common internet compression. 

**Providia** establishes a proactive defense framework: it applies subtle, high-frequency, imperceptible perturbations locally to an image before publication, neutralizing generative diffusion synthesis while remaining mathematically robust to social media compression pipelines.

---

## 2. Core Objectives

- **Visual Transparency:** Preserve near-perfect human fidelity (\( \text{PSNR} \ge 38\text{ dB} \), \( \text{SSIM} \ge 0.98 \)).
- **Generative Disruption:** Divert AI latent feature representations so image-to-image copiers yield incoherent artifacts.
- **Compression Survivability:** Maintain adversarial disruption across standard JPEG re-compression cycles (Q95, Q75, Q50).
- **Cryptographic Provenance:** Generate cryptographic Ed25519 digital signatures and SHA-256 byte digests proving authentic authorship.
- **Zero-Trust Offline Operation:** Complete processing 100% locally on the user's workstation without third-party cloud data transmission.

---

## 3. Threat Model & Assumptions

1. **Attacker Capabilities:**
   - Possesses access to public images uploaded to web platforms or messaging services.
   - Attempts to feed images into generative AI pipelines (e.g., Stable Diffusion, SD-Turbo, ControlNet) for unauthorized variation, inpainting, or deepfake synthesis.
2. **Defender Capabilities:**
   - Immunizes the original image locally prior to distribution.
   - Embeds resilient high-frequency perturbation patterns coupled with verifiable cryptographic metadata.

---

## 4. Architectural Components

1. **Image Ingestion & Preprocessing (`image_io.py`):**
   - Color space normalization, dimension alignment to 8-pixel boundaries, and float32 tensor conversion.
2. **Perturbation & Cloaking Engine (`protector.py`):**
   - High-pass frequency carrier synthesis combined with Sobel-derived spatial edge masking.
   - Iterative compression feedback loop to simulate lossy compression artifacts during perturbation synthesis.
3. **Robustness Evaluation Engine (`compression.py`):**
   - Multi-tier JPEG survival testing across social media compression profiles.
4. **Perceptual Metrics Benchmark (`metrics.py`):**
   - Strict PSNR, SSIM, MSE, Mean Absolute Error, and amplified difference rendering.
5. **Cryptographic Authenticity Engine (`provenance.py`):**
   - Public-key Ed25519 asymmetric signature generation, SHA-256 integrity validation, and sidecar JSON certificate emission.
6. **Web Interface (`app.py`):**
   - Interactive Flask application featuring responsive drag-and-drop ingestion, interactive before-and-after sliders, real-time metric gauges, and instant certificate downloads.

---

## 5. Experimental Protocols & Benchmarks

1. Ingest evaluation datasets (test portraits, artwork, photography).
2. Measure baseline visual fidelity metrics between original and cloaked assets.
3. Subject cloaked assets to progressive lossy compression (JPEG Q95, Q75, Q50) and verify perturbation retention.
4. Execute comparative SD-Turbo image-to-image synthesis on clean vs. cloaked pairs.
5. Verify cryptographic signature integrity under untouched conditions and flag tampering under modifications.
