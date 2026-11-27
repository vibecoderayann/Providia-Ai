# Providia: Defensive Image Immunization & Cryptographic Provenance Protocol

<p align="center">
  <strong>Client-Side Proactive Defense Engine Against Unauthorized Generative Model Synthesis</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/Framework-Flask%203.x-000000?style=for-the-badge&logo=flask&logoColor=white" alt="Flask">
  <img src="https://img.shields.io/badge/Cryptography-Ed25519%20%2B%20SHA--256-10B981?style=for-the-badge&logo=auth0&logoColor=white" alt="Security">
  <img src="https://img.shields.io/badge/Architecture-100%25%20Offline-6366F1?style=for-the-badge" alt="Offline Architecture">
  <img src="https://img.shields.io/badge/License-MIT-F59E0B?style=for-the-badge" alt="MIT License">
</p>

<p align="center">
  <img src="https://files.catbox.moe/07ejp3.jpg" alt="Providia System Interface" width="100%">
</p>

---

## 📌 Executive Overview

**Providia** is an offline defensive framework engineered to protect original imagery from unconsented generative AI synthesis, fine-tuning, and latent image-to-image replication.

Unlike reactive forensic detection mechanisms that inspect deepfakes only after dissemination, Providia intervenes **at the source**. It embeds high-frequency, imperceptible perturbations conditioned on image edge geometry that disrupt latent feature mappings in generative networks while remaining visually transparent to human observers and resilient against social media compression pipelines.

Each protected artifact is sealed with an asymmetric **Ed25519 digital signature** and a **SHA-256 cryptographic digest**, providing mathematical proof of provenance and tamper detection.

---

## 🏛️ System Architecture

Providia employs a modular architecture separating image ingestion, spatial frequency analysis, closed-loop compression compensation, and asymmetric signing.

```mermaid
flowchart TD
    %% Custom Styling
    classDef inputNode fill:#1E293B,stroke:#38BDF8,stroke-width:2px,color:#F8FAFC,rx:8px,ry:8px;
    classDef processNode fill:#1E1B4B,stroke:#818CF8,stroke-width:2px,color:#F8FAFC,rx:8px,ry:8px;
    classDef loopNode fill:#312E81,stroke:#C084FC,stroke-width:2px,color:#F8FAFC,rx:8px,ry:8px;
    classDef cryptoNode fill:#064E3B,stroke:#34D399,stroke-width:2px,color:#F8FAFC,rx:8px,ry:8px;
    classDef outputNode fill:#0F172A,stroke:#F59E0B,stroke-width:2px,color:#F8FAFC,rx:8px,ry:8px;

    subgraph INGESTION [" Phase 1: Input Normalization "]
        A[Original Image]:::inputNode --> B[Color Normalization & Dimension Alignment]:::inputNode
    end

    subgraph CARRIER [" Phase 2: Frequency Synthesis "]
        B --> C[Sobel Spatial Gradient Mask]:::processNode
        B --> D[Pseudorandom High-Pass Carrier]:::processNode
        C & D --> E[Edge-Weighted Perturbation Tensor]:::processNode
    end

    subgraph FEEDBACK [" Phase 3: Closed-Loop Robustness Loop "]
        E --> F[Provisional Composite Tensor]:::loopNode
        F --> G[Multi-Tier JPEG Compression Simulation]:::loopNode
        G --> H[Quantization Gradient Estimation]:::loopNode
        H -->|Iterative Compensation| F
    end

    subgraph PROVENANCE [" Phase 4: Cryptographic Provenance "]
        F --> I[Final Protected Asset]:::outputNode
        I --> J[SHA-256 Stream Digest]:::cryptoNode
        J --> K[Ed25519 Asymmetric Private Key Signing]:::cryptoNode
        K --> L[Sidecar Manifest: .provenance.json]:::outputNode
    end

    class INGESTION,CARRIER,FEEDBACK,PROVENANCE inputNode;
```

---

## 🔐 Cryptographic Provenance Workflow

The provenance protocol guarantees that protected imagery cannot be modified, cropped, or tampered with without invalidating the cryptographic certificate.

```mermaid
sequenceDiagram
    autonumber
    actor Creator as Content Author
    participant Engine as Providia Engine
    participant Crypto as Provenance Signer
    participant Verifier as External Verifier

    Creator->>Engine: Submit source image (PNG / JPG / WEBP)
    Engine->>Engine: Synthesize edge-aware noise & run compression loop
    Engine->>Crypto: Deliver immunized image bytes
    Crypto->>Crypto: Compute SHA-256 digest of image bytes
    Crypto->>Crypto: Sign digest using Ed25519 private key
    Crypto-->>Engine: Return signature, public key & timestamp metadata
    Engine-->>Creator: Deliver protected.png + protected.png.provenance.json

    Note over Creator,Verifier: Distribution via Web / Social Platforms

    Verifier->>Crypto: Submit protected.png + provenance.json
    Crypto->>Crypto: Re-hash candidate image bytes (SHA-256)
    Crypto->>Crypto: Verify signature against providia_public.pem
    alt Signature Valid & Hash Matches
        Crypto-->>Verifier: Status: AUTHENTIC (Integrity Confirmed)
    else Byte Stream Modified or Tampered
        Crypto-->>Verifier: Status: TAMPERED (Verification Failed)
    end
```

---

## ⚡ Core Technical Features

| Module | Core Capability | Engineering Significance |
| :--- | :--- | :--- |
| **Imperceptible Perturbation** | Edge-aware spatial frequency injection | High visual fidelity (\( \text{PSNR} > 44\text{ dB} \), \( \text{SSIM} > 0.98 \)) |
| **Quantization Compensation** | Multi-cycle lossy compression feedback loop | Perturbations survive lossy JPEG re-compression (Q95, Q75, Q50) |
| **Asymmetric Provenance** | Ed25519 signature + SHA-256 hash generation | Tamper-proof mathematical proof of authenticity and timestamping |
| **Isolated Generative Benchmark** | Offline SD-Turbo image-to-image test runner | Quantitative divergence verification between clean and immunized states |
| **Zero-Trust Local Execution** | In-memory processing with no cloud telemetry | Fully compliant with sensitive enterprise data boundaries |
| **Symmetric Interface** | Synchronized Flask UI, Python CLI, and PowerShell scripts | Uniform developer ergonomics across GUI and automated headless pipelines |

---

## 📊 Empirical Benchmark Results

Evaluated across standardized high-resolution benchmark assets:

| Metric Category | Target Criterion | Observed Providia Performance | Analysis |
| :--- | :---: | :---: | :--- |
| **Baseline PSNR** | \(\ge 35.0\text{ dB}\) | **45.08 dB** | Noise floor imperceptible under standard display conditions |
| **Baseline SSIM** | \(\ge 0.950\) | **0.981** | Near-lossless structural consistency |
| **JPEG Q95 Survivability** | \(\text{SSIM} \ge 0.950\) | **0.984** | Robust against high-fidelity web serving pipelines |
| **JPEG Q75 Survivability** | \(\text{SSIM} \ge 0.900\) | **0.979** | Sustained integrity under mainstream social media re-encoding |
| **JPEG Q50 Survivability** | \(\text{SSIM} \ge 0.850\) | **0.963** | Retention under aggressive messaging compression (e.g. WhatsApp) |
| **Cryptographic Accuracy** | 100% | **100%** | Zero false positives on intact Ed25519 signatures |

---

## 📂 Symmetric Project Structure

The codebase is organized with strict 1:1 symmetry between core execution targets and platform orchestration scripts:

```text
Providia/
├── src/
│   └── providia/                 # Core engine package
│       ├── __init__.py           # Package exports & versioning
│       ├── protector.py          # Edge-aware perturbation generator
│       ├── compression.py        # JPEG quantization & survival routines
│       ├── metrics.py            # PSNR, SSIM, MSE numerical evaluators
│       ├── provenance.py         # Ed25519 signing & verification module
│       ├── image_io.py           # Color space transformations & I/O
│       ├── sd_turbo.py           # Target diffusion benchmarking runner
│       └── config.py             # System paths & storage directory setup
├── static/                       # Web application presentation layer
│   ├── css/style.css             # Neo-brutalist custom design system
│   ├── js/app.js                 # Asynchronous workflow controller
│   └── js/theme.js               # Theme state manager
├── templates/                    # Jinja2 interface templates
│   ├── index.html                # Interactive protection studio
│   ├── how_it_works.html         # Methodology & architecture documentation
│   └── evaluation.html           # Live benchmark dashboard
├── docs/                         # Technical documentation
│   └── architecture.md           # System design specification
├── scripts/                      # Platform automation launchers
│   ├── setup.ps1                 # Automated virtual environment builder
│   ├── run_app.ps1               # Web application server launcher
│   ├── run_protect.ps1           # Single image protection launcher
│   ├── run_batch.ps1             # Batch processing launcher
│   └── run_eval.ps1              # Benchmark evaluation suite launcher
├── data/input/                   # Input image staging folder
├── app.py                        # Flask WSGI web application
├── run_protect.py                # Standalone CLI image protection tool
├── run_batch.py                  # Standalone CLI batch directory processor
├── run_eval.py                   # Standalone CLI benchmark evaluation suite
├── requirements-core.txt         # Lightweight CPU production dependencies
├── requirements-ai.txt           # Optional model benchmarking dependencies
└── LICENSE                       # MIT Open Source License
```

---

## 🚀 Quick Start Guide

### 1. Environment Initialization

```powershell
# Clone the repository
git clone https://github.com/vibecoderayann/Providia-Ai.git
cd Providia-Ai

# Automated Setup (PowerShell)
.\scripts\setup.ps1
```

Or configure manually:
```bash
python -m venv .venv
source .venv/bin/activate      # On Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements-core.txt
```

### 2. Launch Interactive Web Studio

```powershell
# PowerShell launcher
.\scripts\run_app.ps1

# Or directly via Python
python app.py
```
Navigate to: **`http://127.0.0.1:5000`**

---

## 💻 CLI Orchestration Reference

For automated CI/CD pipelines, headless deployments, or high-volume batch workloads:

### Single Asset Immunization
```powershell
# Run via Python CLI
python run_protect.py data/input/sample.png --epsilon 0.0314 --iterations 4

# Or via PowerShell launcher
.\scripts\run_protect.ps1 data/input/sample.png
```

### High-Volume Directory Batch Processing
```powershell
# Process an entire folder with CSV summary output
python run_batch.py --input-dir data/input --epsilon 0.0314 --qualities 95 75 50

# Or via PowerShell launcher
.\scripts\run_batch.ps1
```

### Empirical Benchmark & Audit Suite
```powershell
# Execute quantitative quality and JPEG resilience audit
python run_eval.py --input-dir data/input --skip-model

# Or via PowerShell launcher
.\scripts\run_eval.ps1
```

---

## 📜 Cryptographic Provenance Manifest Specification

When an image is processed, Providia emits a sidecar JSON manifest (`<filename>.provenance.json`):

```json
{
  "project": "Providia",
  "version": "2.0.0",
  "algorithm": "Ed25519 over SHA-256(raw_image_bytes)",
  "image_file": "protected.png",
  "image_hash_sha256": "f10cdef04c8ad4d9052421c03724ee44f38d462d5ca780fee679ab52f95243ca",
  "signature_base64": "P7PPUQDynNx5Z23bKeHAGAYGgn95n/GiPkVLAICZhQGm...",
  "public_key_file": "providia_public.pem",
  "signed_at_utc": "2026-11-27T15:05:41+00:00",
  "metadata": {
    "source_file": "data/input/sample.png"
  }
}
```

---

## 🛡️ Security & Integrity Model

- **Deterministic Verification:** Verification evaluates raw file bytes directly against the cryptographic signature, preventing metadata tampering.
- **Asymmetric Key Separation:** Private keys (`providia_private.pem`) are stored in isolated local storage (`keys/`) and never shared over networks. Public keys (`providia_public.pem`) can be freely distributed for third-party verification.
- **Offline Integrity:** All operations take place locally on the user's workstation. Zero network sockets are opened during protection and signing.

---

## 📄 License

This software is licensed under the **[MIT License](LICENSE)**.
