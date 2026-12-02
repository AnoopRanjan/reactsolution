"""
Comprehensive test suite for the Fullstack Solution Architect Portal:
  - Validates 250 Principal Architect scenarios (50 per section)
  - Validates SHA256-CTR + HMAC-SHA256 encryption/decryption & tamper detection
  - Validates FastAPI routes, encrypted asset delivery, JSON DB download, and RAG Bot
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import app as portal_app  # noqa: E402
from crypto_shield import decrypt_bytes, encrypt_bytes, unpack_envelope  # noqa: E402


async def _get(path: str) -> httpx.Response:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=portal_app.app),
        base_url="http://testserver",
    ) as client:
        return await client.get(path)


async def _post(path: str, payload: dict) -> httpx.Response:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=portal_app.app),
        base_url="http://testserver",
    ) as client:
        return await client.post(path, json=payload)


def test_250_scenarios_count_and_schema() -> None:
    bundle = json.loads((ROOT / "data" / "study_bundle.json").read_text(encoding="utf-8"))
    assert bundle["meta"]["total_sections"] == 5
    assert bundle["meta"]["total_questions"] == 250

    per_sec = {}
    seen_ids = set()
    for q in bundle["questions"]:
        assert q["id"] not in seen_ids, f"Duplicate question ID: {q['id']}"
        seen_ids.add(q["id"])
        per_sec[q["section"]] = per_sec.get(q["section"], 0) + 1
        assert len(q["options"]) == 4
        assert 0 <= q["correct_index"] <= 3
        assert len(q["scenario"]) > 40
        assert len(q["architect_answer"]) > 40

    assert per_sec == {
        "react": 50,
        "fastapi": 50,
        "aurora_rds": 50,
        "aws_arch": 50,
        "databricks_storage": 50,
    }


def test_crypto_shield_roundtrip_and_tamper_check() -> None:
    key = b"0123456789abcdef0123456789abcdef"
    msg = b"Principal Architect Encrypted Payload Test" * 12
    nonce, tag, ct = encrypt_bytes(msg, key)
    assert ct != msg
    assert decrypt_bytes(ct, key, nonce, tag) == msg

    # Tamper 1 byte -> must raise ValueError
    tampered = bytes([ct[0] ^ 0xFF]) + ct[1:]
    try:
        decrypt_bytes(tampered, key, nonce, tag)
        assert False, "Expected ValueError on tampered ciphertext"
    except ValueError:
        pass


def test_index_and_encrypted_asset_decryption() -> None:
    resp = asyncio.run(_get("/"))
    assert resp.status_code == 200
    assert "strict-origin-when-cross-origin" in resp.text
    assert "__vault_boot__" in resp.text

    for asset_name in ("styles.css", "app.js", "study_bundle.json", "readme.md"):
        r = asyncio.run(_get(f"/api/secure-asset/{asset_name}"))
        assert r.status_code == 200
        env = r.json()
        assert env["alg"] == "SHA256-CTR-HMAC"
        plaintext = unpack_envelope(env, portal_app.SESSION_KEY)
        assert len(plaintext) > 100


def test_readme_summary_and_images_exist() -> None:
    r = asyncio.run(_get("/api/readme"))
    assert r.status_code == 200
    content = r.json()["content"]
    assert "Fullstack Solution Architect Master Playbook" in content
    for img_name in (
        "fullstack_end_to_end_arch.png",
        "dfd_level1_dataflow.png",
        "aws_storage_databricks_matrix.png",
    ):
        img_resp = asyncio.run(_get(f"/static/images/{img_name}"))
        assert img_resp.status_code == 200
        assert len(img_resp.content) > 10_000


def test_json_db_download_and_rag_bot() -> None:
    dl_all = asyncio.run(_get("/api/db/download"))
    assert dl_all.status_code == 200
    data_all = dl_all.json()
    assert data_all["total_entries"] >= 253

    dl_react = asyncio.run(_get("/api/db/download?section=react"))
    assert dl_react.status_code == 200
    assert dl_react.json()["total_entries"] == 50

    bot_resp = asyncio.run(
        _post(
            "/api/bot/ask",
            {"query": "Aurora I/O-Optimized vs Standard break-even cost", "force_web_proxy": False},
        )
    )
    assert bot_resp.status_code == 200
    body = bot_resp.json()
    assert body["confidence"] > 0.2
    assert len(body["answer"]) > 50
    assert len(body["sources"]) >= 1
