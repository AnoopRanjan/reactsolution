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


def test_embedded_videos_catalog_headers_and_oembed_unit(monkeypatch) -> None:
    import re

    # 1. Verify index response sets YouTube-compatible CSP, Referrer-Policy & Permissions-Policy
    idx_resp = asyncio.run(_get("/"))
    assert idx_resp.status_code == 200
    csp = idx_resp.headers.get("content-security-policy", "")
    assert "https://www.youtube.com" in csp
    assert "https://www.youtube-nocookie.com" in csp
    assert idx_resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"

    # 2. Verify /api/videos returns 12 valid official videos across all 5 sections
    vid_resp = asyncio.run(_get("/api/videos"))
    assert vid_resp.status_code == 200
    vdata = vid_resp.json()
    assert vdata["total_videos"] == 12
    sections_seen = set()
    for item in vdata["videos"]:
        sections_seen.add(item["section"])
        assert re.fullmatch(r"[A-Za-z0-9_-]{11}", item["youtube_id"]), f"Invalid ID: {item['youtube_id']}"
        assert item["embed_url"].startswith(f"https://www.youtube.com/embed/{item['youtube_id']}?")
        assert item["nocookie_embed_url"].startswith(f"https://www.youtube-nocookie.com/embed/{item['youtube_id']}?")
        assert "playsinline=1" in item["embed_url"]
    assert sections_seen == {"react", "fastapi", "aurora_rds", "aws_arch", "databricks_storage"}

    # 3. Verify decrypted app.js includes embed hosts, strict-origin-when-cross-origin & privacy toggle
    js_env = asyncio.run(_get("/api/secure-asset/app.js")).json()
    js_code = unpack_envelope(js_env, portal_app.SESSION_KEY).decode("utf-8")
    assert "https://www.youtube.com" in js_code
    assert "https://www.youtube-nocookie.com" in js_code
    assert 'referrerpolicy="strict-origin-when-cross-origin"' in js_code
    assert "toggle-video-privacy" in js_code
    assert "speak-synopsis" in js_code

    # 4. Unit test /api/videos/oembed/{id} input validation & mocked oEmbed lookup
    bad_resp = asyncio.run(_get("/api/videos/oembed/not-valid"))
    assert bad_resp.status_code == 400

    class _MockResponse:
        status_code = 200
        def json(self):
            return {"title": "What is Delta Lake?", "author_name": "Databricks"}

    class _MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def get(self, url):
            assert "PftRBoqjhZM" in url
            return _MockResponse()

    monkeypatch.setattr(httpx, "AsyncClient", _MockAsyncClient)
    ok_body = asyncio.run(portal_app.check_video_oembed("PftRBoqjhZM"))
    assert ok_body["ok"] is True
    assert ok_body["author_name"] == "Databricks"
    assert ok_body["embed_url"] == "https://www.youtube.com/embed/PftRBoqjhZM?rel=0&modestbranding=1&playsinline=1"
