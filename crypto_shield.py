"""
Crypto Shield — Pure-Python SHA-256 CTR Stream Cipher + HMAC-SHA256 Integrity.

Encrypts HTML/CSS/JS/JSON assets at rest (`encrypted_assets/*.enc`) and in transit
so source bundles cannot be trivially read on disk or over HTTP, while allowing
the browser bootstrapper to decrypt and mount them smoothly in memory.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
from pathlib import Path
from typing import Dict, Tuple


def _derive_keystream_block(key: bytes, nonce: bytes, counter: int) -> bytes:
    """Derive a 32-byte keystream block via SHA-256(key || nonce || counter_be32)."""
    return hashlib.sha256(key + nonce + counter.to_bytes(4, "big")).digest()


def encrypt_bytes(plaintext: bytes, key: bytes, nonce: bytes | None = None) -> Tuple[bytes, bytes, bytes]:
    """
    Encrypt plaintext using SHA-256 CTR + HMAC-SHA256(nonce || ciphertext).
    Returns (nonce, tag, ciphertext).
    """
    if nonce is None:
        nonce = secrets.token_bytes(16)
    out = bytearray(len(plaintext))
    counter = 0
    for offset in range(0, len(plaintext), 32):
        block = _derive_keystream_block(key, nonce, counter)
        chunk = plaintext[offset : offset + 32]
        for i, b in enumerate(chunk):
            out[offset + i] = b ^ block[i]
        counter += 1
    ciphertext = bytes(out)
    tag = hmac.new(key, nonce + ciphertext, hashlib.sha256).digest()
    return nonce, tag, ciphertext


def decrypt_bytes(ciphertext: bytes, key: bytes, nonce: bytes, tag: bytes) -> bytes:
    """Verify HMAC-SHA256 and decrypt SHA-256 CTR ciphertext."""
    expected_tag = hmac.new(key, nonce + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(expected_tag, tag):
        raise ValueError("Integrity check failed: invalid HMAC tag")
    out = bytearray(len(ciphertext))
    counter = 0
    for offset in range(0, len(ciphertext), 32):
        block = _derive_keystream_block(key, nonce, counter)
        chunk = ciphertext[offset : offset + 32]
        for i, b in enumerate(chunk):
            out[offset + i] = b ^ block[i]
        counter += 1
    return bytes(out)


def pack_envelope(plaintext: bytes, key: bytes, asset_name: str) -> Dict[str, str]:
    """Encrypt plaintext and pack into a JSON-serializable envelope."""
    nonce, tag, ciphertext = encrypt_bytes(plaintext, key)
    return {
        "asset": asset_name,
        "alg": "SHA256-CTR-HMAC",
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "tag": base64.b64encode(tag).decode("ascii"),
        "payload": base64.b64encode(ciphertext).decode("ascii"),
        "bytes": str(len(plaintext)),
    }


def unpack_envelope(envelope: Dict[str, str], key: bytes) -> bytes:
    """Verify and decrypt an envelope dict back into plaintext bytes."""
    nonce = base64.b64decode(envelope["nonce"])
    tag = base64.b64decode(envelope["tag"])
    ciphertext = base64.b64decode(envelope["payload"])
    return decrypt_bytes(ciphertext, key, nonce, tag)


def get_or_create_master_key(key_path: Path) -> bytes:
    """Load or generate a 32-byte master key for encrypted asset storage."""
    if key_path.exists():
        raw = key_path.read_text(encoding="utf-8").strip()
        if len(raw) == 64:
            return bytes.fromhex(raw)
    key = secrets.token_bytes(32)
    key_path.parent.mkdir(parents=True, exist_ok=True)
    key_path.write_text(key.hex(), encoding="utf-8")
    return key


def encrypt_project_assets(base_dir: Path) -> Dict[str, Path]:
    """
    Encrypt `src/styles.css`, `src/app.js`, `data/study_bundle.json`, and `README.md`
    into `encrypted_assets/*.enc`.
    """
    enc_dir = base_dir / "encrypted_assets"
    enc_dir.mkdir(parents=True, exist_ok=True)
    key = get_or_create_master_key(enc_dir / ".master.key")

    targets = {
        "styles.css": base_dir / "src" / "styles.css",
        "app.js": base_dir / "src" / "app.js",
        "study_bundle.json": base_dir / "data" / "study_bundle.json",
        "readme.md": base_dir / "README.md",
    }
    written: Dict[str, Path] = {}
    for asset_name, src_path in targets.items():
        if not src_path.exists():
            continue
        envelope = pack_envelope(src_path.read_bytes(), key, asset_name)
        out_path = enc_dir / f"{asset_name}.enc"
        out_path.write_text(json.dumps(envelope), encoding="utf-8")
        written[asset_name] = out_path
    return written


def mask_session_key(session_key: bytes, mask_seed: bytes) -> str:
    """Mask the 32-byte session key with a 32-byte mask_seed for HTML bootstrap delivery."""
    masked = bytes(a ^ b for a, b in zip(session_key, mask_seed))
    return base64.b64encode(masked).decode("ascii")


def rewrap_for_session(enc_path: Path, master_key: bytes, session_key: bytes, asset_name: str) -> Dict[str, str]:
    """Decrypt at-rest asset using master_key and re-encrypt with ephemeral session_key."""
    envelope = json.loads(enc_path.read_text(encoding="utf-8"))
    plaintext = unpack_envelope(envelope, master_key)
    return pack_envelope(plaintext, session_key, asset_name)
