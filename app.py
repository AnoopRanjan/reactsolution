"""
Fullstack Solution Architect Portal — FastAPI Encrypted Server + ML/RAG/Proxy Bot.

Serves:
  - Encrypted HTML/CSS/JS & study bundles via SHA-256 CTR + HMAC-SHA256 (`crypto_shield.py`)
  - Smooth official YouTube embeds over HTTP (`http://127.0.0.1:8000`)
  - Full `README.md` Summary endpoint (`/api/readme`)
  - Dynamic ML TF-IDF/BM25 RAG + Optional LLM + Invisible Web Proxy Bot (`/api/bot/ask`)
  - Downloadable & dynamically extensible JSON Knowledge DB (`/api/db/download`, `/api/db/learn`)
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import secrets
import threading
import time
import webbrowser
from pathlib import Path
from typing import Any, Dict, List, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from crypto_shield import (
    encrypt_project_assets,
    get_or_create_master_key,
    mask_session_key,
    rewrap_for_session,
)
from rag_engine import ArchitectRAGEngine

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
ENC_DIR = BASE_DIR / "encrypted_assets"
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"

QA_DB_PATH = DATA_DIR / "qa_db.json"
STUDY_BUNDLE_PATH = DATA_DIR / "study_bundle.json"
README_PATH = BASE_DIR / "README.md"

# Auto-bootstrap data, diagrams, and encrypted assets if missing
if not QA_DB_PATH.exists() or not STUDY_BUNDLE_PATH.exists():
    from data.build_db import build_all
    build_all()

if not (STATIC_DIR / "images" / "fullstack_end_to_end_arch.png").exists():
    from generate_diagrams import generate_all
    generate_all(BASE_DIR)

# Ensure encrypted assets exist at boot
MASTER_KEY = get_or_create_master_key(ENC_DIR / ".master.key")
if not (ENC_DIR / "app.js.enc").exists() or not (ENC_DIR / "styles.css.enc").exists():
    encrypt_project_assets(BASE_DIR)

# Per-server-session ephemeral encryption key for transport wrapping
SESSION_KEY = secrets.token_bytes(32)
MASK_SEED = secrets.token_bytes(32)
MASKED_SESSION_KEY_B64 = mask_session_key(SESSION_KEY, MASK_SEED)
MASK_SEED_B64 = base64.b64encode(MASK_SEED).decode("ascii")

app = FastAPI(
    title="Fullstack Solution Architect Portal",
    description="Encrypted Fullstack Solution Architect Academy with Embedded Official Videos, Flowcharts/DFDs, 250 Scenarios & Dynamic RAG+Proxy Bot",
    version="1.0.0",
)

STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

rag_engine = ArchitectRAGEngine(
    qa_db_path=QA_DB_PATH,
    study_bundle_path=STUDY_BUNDLE_PATH,
    readme_path=README_PATH,
)


class BotAskRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=1000)
    section: str = Field(default="all")
    force_web_proxy: bool = Field(default=False)
    auto_learn: bool = Field(default=True)
    api_key: Optional[str] = Field(default=None)
    provider: Optional[str] = Field(default=None)


class LearnQARequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000)
    answer: str = Field(..., min_length=5, max_length=8000)
    section: str = Field(default="general")
    tags: List[str] = Field(default_factory=lambda: ["custom", "user-taught"])


@app.get("/", response_class=HTMLResponse)
async def serve_index() -> HTMLResponse:
    index_path = TEMPLATES_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=500, detail="index.html template missing")

    # Refresh encrypted assets if source files were modified in dev
    encrypt_project_assets(BASE_DIR)

    boot_config = json.dumps({
        "k": MASKED_SESSION_KEY_B64,
        "m": MASK_SEED_B64,
        "alg": "SHA256-CTR-HMAC",
        "origin": "http://127.0.0.1:8000",
    })
    html_text = index_path.read_text(encoding="utf-8").replace("__VAULT_BOOT_JSON__", boot_config)
    return HTMLResponse(
        content=html_text,
        headers={
            "Cache-Control": "no-store",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "Content-Security-Policy": "frame-src 'self' https://www.youtube.com https://www.youtube-nocookie.com;",
            "Permissions-Policy": 'autoplay=(self "https://www.youtube.com" "https://www.youtube-nocookie.com"), fullscreen=(self "https://www.youtube.com" "https://www.youtube-nocookie.com")',
        },
    )


@app.get("/api/secure-asset/{asset_name}")
async def get_encrypted_asset(asset_name: str) -> JSONResponse:
    allowed = {"styles.css", "app.js", "study_bundle.json", "readme.md"}
    if asset_name not in allowed:
        raise HTTPException(status_code=404, detail="Unknown encrypted asset")

    enc_path = ENC_DIR / f"{asset_name}.enc"
    if not enc_path.exists():
        encrypt_project_assets(BASE_DIR)
    if not enc_path.exists():
        raise HTTPException(status_code=404, detail="Encrypted asset not built yet")

    wrapped = rewrap_for_session(enc_path, MASTER_KEY, SESSION_KEY, asset_name)
    return JSONResponse(content=wrapped, headers={"Cache-Control": "no-store"})


@app.get("/api/readme")
async def get_readme() -> Dict[str, Any]:
    if not README_PATH.exists():
        raise HTTPException(status_code=404, detail="README.md not found")
    return {"content": README_PATH.read_text(encoding="utf-8")}


@app.post("/api/bot/ask")
async def ask_bot(payload: BotAskRequest) -> Dict[str, Any]:
    result = await rag_engine.ask(
        query=payload.query.strip(),
        section=payload.section,
        force_web_proxy=payload.force_web_proxy,
        auto_learn=payload.auto_learn,
        api_key=payload.api_key,
        provider=payload.provider,
    )
    return result


@app.post("/api/db/learn")
async def learn_qa(payload: LearnQARequest) -> Dict[str, Any]:
    entry = rag_engine.append_learned_qa(
        question=payload.question.strip(),
        answer=payload.answer.strip(),
        section=payload.section,
        tags=payload.tags,
    )
    return {"status": "saved", "entry": entry, "db_total": len(rag_engine.docs)}


@app.get("/api/db/download")
async def download_json_db(section: str = Query(default="all")) -> Response:
    if not QA_DB_PATH.exists():
        raise HTTPException(status_code=404, detail="qa_db.json not built yet")
    raw = json.loads(QA_DB_PATH.read_text(encoding="utf-8"))
    if section != "all":
        filtered = [e for e in raw.get("entries", []) if e.get("section") == section]
        raw["entries"] = filtered
        raw["total_entries"] = len(filtered)
        raw["filtered_section"] = section
    body = json.dumps(raw, indent=2, ensure_ascii=False)
    filename = "architect_rag_qa_db.json" if section == "all" else f"architect_rag_qa_db_{section}.json"
    return Response(
        content=body,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/videos")
async def list_videos() -> Dict[str, Any]:
    """Return all curated official module videos with standard and privacy-enhanced embed URLs."""
    if not STUDY_BUNDLE_PATH.exists():
        raise HTTPException(status_code=404, detail="study_bundle.json not found")
    bundle = json.loads(STUDY_BUNDLE_PATH.read_text(encoding="utf-8"))
    catalog = []
    for sec in bundle.get("sections", []):
        for v in sec.get("videos", []):
            vid = v.get("youtube_id", "")
            catalog.append({
                "section": sec.get("id"),
                "section_title": sec.get("short_title"),
                "youtube_id": vid,
                "title": v.get("title"),
                "channel": v.get("channel"),
                "embed_url": f"https://www.youtube.com/embed/{vid}?rel=0&modestbranding=1&playsinline=1",
                "nocookie_embed_url": f"https://www.youtube-nocookie.com/embed/{vid}?rel=0&modestbranding=1&playsinline=1",
                "watch_url": f"https://www.youtube.com/watch?v={vid}",
            })
    return {"total_videos": len(catalog), "videos": catalog}


@app.get("/api/videos/oembed/{youtube_id}")
async def check_video_oembed(youtube_id: str) -> Dict[str, Any]:
    """Verify live YouTube oEmbed metadata for an 11-char video ID."""
    import re
    import httpx

    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", youtube_id):
        raise HTTPException(status_code=400, detail="Invalid 11-character YouTube video ID")
    oembed_url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={youtube_id}&format=json"
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.get(oembed_url)
            if resp.status_code == 200:
                meta = resp.json()
                return {
                    "ok": True,
                    "youtube_id": youtube_id,
                    "title": meta.get("title"),
                    "author_name": meta.get("author_name"),
                    "embed_url": f"https://www.youtube.com/embed/{youtube_id}?rel=0&modestbranding=1&playsinline=1",
                }
            return {"ok": False, "youtube_id": youtube_id, "status_code": resp.status_code}
    except Exception as exc:
        return {"ok": False, "youtube_id": youtube_id, "error": str(exc)}


@app.get("/api/health")
async def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "encryption": "SHA256-CTR-HMAC",
        "rag_indexed_docs": len(rag_engine.docs),
        "rag_stats": rag_engine.stats,
    }


def _open_browser_when_ready(url: str) -> None:
    def _runner() -> None:
        time.sleep(1.2)
        webbrowser.open(url)
    threading.Thread(target=_runner, daemon=True).start()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Fullstack Solution Architect Web Portal")
    parser.add_argument("--host", default=os.getenv("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", "8000")))
    parser.add_argument("--open", action="store_true", help="Open portal in default browser")
    args = parser.parse_args()
    if args.open:
        _open_browser_when_ready(f"http://{args.host}:{args.port}")
    uvicorn.run("app:app", host=args.host, port=args.port, reload=False)
