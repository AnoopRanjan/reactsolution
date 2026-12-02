"""
Compiles all 5 section study guides + 250 Principal Architect scenario Q&As
into:
  1. `data/study_bundle.json` (served encrypted to the web app)
  2. `data/qa_db.json` (downloadable JSON Knowledge DB for the ML/RAG/LLM bot)
  3. `encrypted_assets/*.enc` (via `crypto_shield.encrypt_project_assets`)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
if str(DATA_DIR) not in sys.path:
    sys.path.insert(0, str(DATA_DIR))

from crypto_shield import encrypt_project_assets  # noqa: E402
from sections_content import SECTIONS  # noqa: E402


PROMPT_TOPIC_SUPPLEMENTAL_QA: List[Dict[str, Any]] = [
    {
        "id": "CORE-01",
        "source": "json_db",
        "section": "general",
        "title": "End-to-End Fullstack Solution Architect Stack Overview",
        "question": "How do React.js, Python FastAPI, Amazon Aurora/RDS, AWS Solution Architecture, and Databricks + Storage integrate end-to-end?",
        "answer": (
            "1) React 19 (CloudFront + WAF) handles UI, RSC/Streaming SSR, and TanStack Query caching. "
            "2) FastAPI (ALB + ECS Fargate/EKS) runs async ASGI endpoints with Pydantic v2 validation, Redis rate-limiting/idempotency, and OTel tracing. "
            "3) RDS Proxy multiplexes FastAPI connections into Amazon Aurora (6-way storage across 3 AZs, Global DB for cross-region DR). "
            "4) AWS Solution Architecture secures the topology via multi-account SCPs, PrivateLink, Gateway VPC Endpoints (S3/DynamoDB), and Route 53 failover. "
            "5) CDC (DMS/Debezium -> Kinesis) & S3 Events (SQS) feed Databricks Auto Loader into Bronze/Silver/Gold Delta Lakehouse tables governed by Unity Catalog, "
            "while FSx for Lustre/EFS/EBS support ML and stateful POSIX/block workloads."
        ),
        "tags": ["fullstack", "architecture", "react", "fastapi", "aurora", "aws", "databricks", "s3"],
    },
    {
        "id": "CORE-02",
        "source": "json_db",
        "section": "general",
        "title": "Fresh CS Graduate Interview Roadmap",
        "question": "How can a fresh computer science graduate prepare to pass a Solution Architect interview?",
        "answer": (
            "Start with the Level 1 Mental Models in each tab: (1) React UI = f(state) & avoiding fetch waterfalls; "
            "(2) FastAPI async event loop vs sync threadpool; (3) Aurora shared 6-way storage vs RDS EBS replicas; "
            "(4) AWS VPC/IAM/PrivateLink/DR tiers; (5) S3/EFS/EBS/FSx + Delta Lake Medallion layers. "
            "Then read the Summary (README) Playbook end-to-end and practice 10 scenario questions per section in Simulator mode, "
            "always explaining *why* you rejected the other 3 options (latency, cost, blast radius, or RPO/RTO)."
        ),
        "tags": ["fresh-grad", "interview", "roadmap", "preparation"],
    },
    {
        "id": "CORE-03",
        "source": "json_db",
        "section": "general",
        "title": "Audio/Video & Embedded Official Content Troubleshooting",
        "question": "Why does this portal run via Python FastAPI instead of opening index.html directly, and how does asset encryption work?",
        "answer": (
            "Opening HTML via `file://` causes YouTube's embedded player to reject requests with Error 150/153 due to missing HTTP Referer/Origin headers. "
            "Serving via Python FastAPI (`http://127.0.0.1:8000`) with `strict-origin-when-cross-origin` enables smooth embedded official YouTube playback. "
            "Simultaneously, `crypto_shield.py` encrypts CSS, JS, study data, and README using SHA-256 CTR + HMAC-SHA256 at rest and per-session in transit."
        ),
        "tags": ["youtube", "python", "encryption", "crypto", "fastapi"],
    },
]


def load_all_questions() -> Dict[str, List[Dict[str, Any]]]:
    import questions_react
    import questions_fastapi
    import questions_aurora_rds
    import questions_aws_arch
    import questions_databricks_storage

    buckets = {
        "react": questions_react.QUESTIONS,
        "fastapi": questions_fastapi.QUESTIONS,
        "aurora_rds": questions_aurora_rds.QUESTIONS,
        "aws_arch": questions_aws_arch.QUESTIONS,
        "databricks_storage": questions_databricks_storage.QUESTIONS,
    }
    for sec, qlist in buckets.items():
        if len(qlist) != 50:
            raise ValueError(f"Section {sec} has {len(qlist)} questions; expected 50!")
    return buckets


def build_all() -> Dict[str, Any]:
    buckets = load_all_questions()

    # Preserve any previously learned web-proxy Q&As if qa_db.json already exists
    qa_db_path = DATA_DIR / "qa_db.json"
    preserved_learned: List[Dict[str, Any]] = []
    if qa_db_path.exists():
        try:
            existing = json.loads(qa_db_path.read_text(encoding="utf-8"))
            for item in existing.get("entries", []):
                if str(item.get("id", "")).startswith("LEARNED-"):
                    preserved_learned.append(item)
        except Exception:
            pass

    all_questions: List[Dict[str, Any]] = []
    qa_entries: List[Dict[str, Any]] = list(PROMPT_TOPIC_SUPPLEMENTAL_QA)

    for sec_id, qlist in buckets.items():
        for q in qlist:
            all_questions.append(q)
            correct_opt = q["options"][q["correct_index"]]
            qa_entries.append({
                "id": q["id"],
                "source": "json_db",
                "section": sec_id,
                "title": q["title"],
                "question": f"{q['title']}: {q['scenario']}",
                "answer": f"Recommended Choice: {correct_opt}\n\nPrincipal Architect Analysis: {q['architect_answer']}",
                "tradeoffs": q.get("tradeoffs", ""),
                "followup_probe": q.get("followup_probe", ""),
                "tags": [sec_id, q.get("domain_tag", "").lower(), "20yr-scenario"],
            })

    qa_entries.extend(preserved_learned)

    study_bundle = {
        "meta": {
            "title": "Fullstack Solution Architect Portal",
            "total_sections": len(SECTIONS),
            "total_questions": len(all_questions),
            "questions_per_section": {k: len(v) for k, v in buckets.items()},
        },
        "sections": SECTIONS,
        "questions": all_questions,
    }

    study_bundle_path = DATA_DIR / "study_bundle.json"
    study_bundle_path.write_text(json.dumps(study_bundle, indent=2, ensure_ascii=False), encoding="utf-8")

    qa_db = {
        "version": "1.0",
        "description": "Principal Solution Architect RAG + LLM JSON Knowledge DB (250 Scenarios + Core & Learned Q&A)",
        "total_entries": len(qa_entries),
        "entries": qa_entries,
    }
    qa_db_path.write_text(json.dumps(qa_db, indent=2, ensure_ascii=False), encoding="utf-8")

    encrypted_map = encrypt_project_assets(BASE_DIR)
    return {
        "total_questions": len(all_questions),
        "qa_db_entries": len(qa_entries),
        "encrypted_assets": [str(p.name) for p in encrypted_map.values()],
    }


if __name__ == "__main__":
    summary = build_all()
    print("Build complete:", json.dumps(summary, indent=2))
