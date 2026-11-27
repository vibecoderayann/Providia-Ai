from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple, Union

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

PRIVATE_KEY_FILE = "providia_private.pem"
PUBLIC_KEY_FILE = "providia_public.pem"


@dataclass(frozen=True)
class VerificationResult:
    """Represents verification state of an image against its cryptographic record."""
    valid: bool
    reason: str
    image_hash: Optional[str] = None


def sha256_file(filepath: Union[str, Path]) -> str:
    """Calculate SHA-256 cryptographic digest of a binary file in stream chunks."""
    hasher = hashlib.sha256()
    with open(filepath, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def ensure_keys(storage_directory: Path) -> Tuple[Path, Path]:
    """Retrieve existing local Ed25519 keys or generate a fresh keypair securely."""
    storage_directory.mkdir(parents=True, exist_ok=True)
    priv_target = storage_directory / PRIVATE_KEY_FILE
    pub_target = storage_directory / PUBLIC_KEY_FILE

    if priv_target.exists() and pub_target.exists():
        return priv_target, pub_target

    new_private_key = Ed25519PrivateKey.generate()
    new_public_key = new_private_key.public_key()

    priv_target.write_bytes(
        new_private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    pub_target.write_bytes(
        new_public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    return priv_target, pub_target


def _read_private_key(key_location: Path) -> Ed25519PrivateKey:
    return serialization.load_pem_private_key(key_location.read_bytes(), password=None)


def _read_public_key(key_location: Path) -> Ed25519PublicKey:
    return serialization.load_pem_public_key(key_location.read_bytes())


def sign_image(
    target_image: Union[str, Path],
    key_dir: Path,
    metadata: Optional[Dict[str, Any]] = None,
) -> Path:
    """Compute cryptographic hash and asymmetric Ed25519 signature for an image file.

    Generates a companion provenance JSON manifest alongside the image.
    """
    image_path = Path(target_image)
    private_key_path, public_key_path = ensure_keys(key_dir)

    computed_digest = sha256_file(image_path)
    signing_key = _read_private_key(private_key_path)
    digital_sig = signing_key.sign(bytes.fromhex(computed_digest))

    provenance_doc = {
        "project": "Providia",
        "algorithm": "Ed25519 over SHA-256(image_bytes)",
        "image_file": image_path.name,
        "image_hash_sha256": computed_digest,
        "signature_base64": base64.b64encode(digital_sig).decode("ascii"),
        "public_key_file": public_key_path.name,
        "signed_at_utc": datetime.now(timezone.utc).isoformat(),
        "metadata": metadata or {},
    }

    manifest_output_path = image_path.with_suffix(image_path.suffix + ".provenance.json")
    manifest_output_path.write_text(json.dumps(provenance_doc, indent=2), encoding="utf-8")
    return manifest_output_path


def verify_image(
    image_target: Union[str, Path],
    manifest_target: Union[str, Path],
    key_dir: Path,
) -> VerificationResult:
    """Verify digital seal of an image using stored public key and provenance record."""
    img_p = Path(image_target)
    manifest_p = Path(manifest_target)
    pub_key_p = key_dir / PUBLIC_KEY_FILE

    if not img_p.exists():
        return VerificationResult(False, "Target image file not found.")
    if not manifest_p.exists():
        return VerificationResult(False, "Associated provenance manifest missing.")
    if not pub_key_p.exists():
        return VerificationResult(False, "Authoritative public verification key missing.")

    try:
        manifest_data = json.loads(manifest_p.read_text(encoding="utf-8"))
    except Exception:
        return VerificationResult(False, "Failed to parse provenance manifest as valid JSON.")

    live_digest = sha256_file(img_p)
    recorded_digest = manifest_data.get("image_hash_sha256")
    if live_digest != recorded_digest:
        return VerificationResult(False, "Pixel data modified: checksum mismatch.", live_digest)

    raw_signature = base64.b64decode(manifest_data.get("signature_base64", ""))
    verification_key = _read_public_key(pub_key_p)
    try:
        verification_key.verify(raw_signature, bytes.fromhex(live_digest))
    except InvalidSignature:
        return VerificationResult(False, "Cryptographic signature failed validation against public key.", live_digest)

    return VerificationResult(True, "Digital signature and byte integrity confirmed.", live_digest)
