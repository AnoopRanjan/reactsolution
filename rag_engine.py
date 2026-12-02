"""
Dynamic ML / RAG / LLM + Invisible Proxy Web Search Engine.

Uses NumPy-accelerated TF-IDF + Bigram Cosine Similarity + BM25-inspired boosting
across:
  1. JSON Knowledge DB (`data/qa_db.json`) — 250 Principal Architect scenarios + prompt Q&A + learned entries
  2. Website RAG Corpus — Cheat sheets, Fresh-Grad foundations, SVG/DFD summaries, and README.md chunks
  3. Optional External LLM (OpenAI / Gemini / Ollama) if API key or local endpoint is provided
  4. Invisible Proxy Google-Type Search (`httpx` server-side DuckDuckGo HTML + Wikipedia API)
     that seamlessly resolves out-of-DB questions and dynamically persists learned Q&A to `qa_db.json`.
"""

from __future__ import annotations

import html
import json
import math
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote_plus, unquote

import httpx
import numpy as np

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "could",
    "do", "does", "for", "from", "had", "has", "have", "how", "i", "if", "in",
    "into", "is", "it", "its", "may", "me", "might", "my", "no", "not", "of",
    "on", "or", "our", "out", "should", "so", "some", "such", "than", "that",
    "the", "their", "them", "then", "there", "these", "they", "this", "to",
    "up", "use", "used", "using", "was", "we", "were", "what", "when", "where",
    "which", "while", "who", "why", "will", "with", "would", "you", "your",
}

SYNONYM_MAP = {
    "k8s": "kubernetes",
    "eks": "kubernetes",
    "ecs": "containers",
    "rds": "relational database",
    "aurora": "aurora database",
    "pg": "postgresql",
    "postgres": "postgresql",
    "py": "python",
    "js": "javascript",
    "rsc": "react server components",
    "ssr": "server side rendering",
    "ssg": "static site generation",
    "s3": "amazon s3 object storage",
    "efs": "elastic file system",
    "ebs": "elastic block store",
    "fsx": "fsx storage",
    "ha": "high availability",
    "dr": "disaster recovery",
    "az": "availability zone",
    "tgw": "transit gateway",
    "vpc": "virtual private cloud",
    "iam": "identity access management",
    "kms": "key management service",
    "uc": "unity catalog",
    "dlt": "delta live tables",
    "dfd": "data flow diagram",
    "rag": "retrieval augmented generation",
    "llm": "large language model",
    "db": "database",
    "rpo": "recovery point objective",
    "rto": "recovery time objective",
}


def _stem(word: str) -> str:
    """Lightweight suffix stemmer for technical English terms."""
    if len(word) <= 4:
        return word
    for suffix in ("ation", "ment", "ness", "ing", "ied", "ies", "ers", "ed", "es", "ly", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def tokenize(text: str) -> List[str]:
    """Extract normalized unigrams + domain synonyms + bigrams."""
    cleaned = re.sub(r"[^a-z0-9_+#.-]+", " ", text.lower())
    raw_tokens = [t.strip(".-_") for t in cleaned.split() if len(t.strip(".-_")) >= 2]
    expanded: List[str] = []
    for tok in raw_tokens:
        if tok in STOPWORDS:
            continue
        expanded.append(_stem(tok))
        if tok in SYNONYM_MAP:
            for syn in SYNONYM_MAP[tok].split():
                expanded.append(_stem(syn))
    bigrams = [f"{expanded[i]}_{expanded[i+1]}" for i in range(len(expanded) - 1)]
    return expanded + bigrams


@dataclass
class KnowledgeDoc:
    doc_id: str
    source: str  # "json_db" | "website_rag" | "readme_rag" | "web_proxy"
    section: str
    title: str
    question: str
    answer: str
    tags: List[str] = field(default_factory=list)
    extra: Dict[str, Any] = field(default_factory=dict)

    def searchable_text(self) -> str:
        tag_str = " ".join(self.tags)
        return f"{self.title} {self.title} {self.section} {tag_str} {self.question} {self.answer}"


class ArchitectRAGEngine:
    """Hybrid TF-IDF Cosine + BM25 ML Retriever with Optional LLM & Invisible Web Proxy."""

    def __init__(self, qa_db_path: Path, study_bundle_path: Path, readme_path: Path) -> None:
        self.qa_db_path = qa_db_path
        self.study_bundle_path = study_bundle_path
        self.readme_path = readme_path
        self.docs: List[KnowledgeDoc] = []
        self.vocab: Dict[str, int] = {}
        self.idf: np.ndarray = np.array([])
        self.tfidf_matrix: np.ndarray = np.zeros((0, 0), dtype=np.float32)
        self.doc_tokens: List[List[str]] = []
        self.avg_dl: float = 1.0
        self.stats: Dict[str, Any] = {"queries": 0, "json_hits": 0, "rag_hits": 0, "proxy_hits": 0, "learned_entries": 0}
        self.rebuild_index()

    def rebuild_index(self) -> None:
        """Load JSON DB, Website Study Content, and README.md into the ML vector index."""
        docs: List[KnowledgeDoc] = []

        # 1. Load JSON DB (`data/qa_db.json`)
        if self.qa_db_path.exists():
            try:
                raw_db = json.loads(self.qa_db_path.read_text(encoding="utf-8"))
                entries = raw_db.get("entries", []) if isinstance(raw_db, dict) else raw_db
                for idx, item in enumerate(entries):
                    docs.append(
                        KnowledgeDoc(
                            doc_id=item.get("id", f"QA-{idx+1}"),
                            source=item.get("source", "json_db"),
                            section=item.get("section", "general"),
                            title=item.get("title", "Architecture Q&A"),
                            question=item.get("question", ""),
                            answer=item.get("answer", ""),
                            tags=item.get("tags", []),
                            extra={
                                "tradeoffs": item.get("tradeoffs", ""),
                                "followup": item.get("followup_probe", ""),
                                "url": item.get("url", ""),
                            },
                        )
                    )
            except Exception:
                pass

        # 2. Load Website Study Bundle (`data/study_bundle.json`) for Application RAG
        if self.study_bundle_path.exists():
            try:
                bundle = json.loads(self.study_bundle_path.read_text(encoding="utf-8"))
                for sec in bundle.get("sections", []):
                    sec_id = sec.get("id", "general")
                    sec_title = sec.get("title", sec_id)
                    # Fresh grad primer
                    if sec.get("fresh_grad_primer"):
                        docs.append(
                            KnowledgeDoc(
                                doc_id=f"RAG-{sec_id}-primer",
                                source="website_rag",
                                section=sec_id,
                                title=f"{sec_title} — Fresh Graduate Foundation",
                                question=f"Explain {sec_title} basics for a fresh CS graduate",
                                answer=sec["fresh_grad_primer"],
                                tags=[sec_id, "fundamentals", "fresh-grad"],
                            )
                        )
                    # Cheat sheet blocks
                    for b_idx, block in enumerate(sec.get("cheat_sheet", [])):
                        content_parts = [block.get("summary", "")]
                        for pt in block.get("points", []):
                            content_parts.append(f"- {pt}")
                        if block.get("code"):
                            content_parts.append(f"Example:\n{block['code']}")
                        docs.append(
                            KnowledgeDoc(
                                doc_id=f"RAG-{sec_id}-cs-{b_idx}",
                                source="website_rag",
                                section=sec_id,
                                title=f"{sec_title}: {block.get('heading', 'Cheat Sheet')}",
                                question=f"How does {block.get('heading', '')} work in {sec_title}?",
                                answer="\n".join(p for p in content_parts if p),
                                tags=[sec_id, "cheatsheet", block.get("heading", "").lower()],
                            )
                        )
                    # Video synopses
                    for v_idx, vid in enumerate(sec.get("videos", [])):
                        docs.append(
                            KnowledgeDoc(
                                doc_id=f"RAG-{sec_id}-vid-{v_idx}",
                                source="website_rag",
                                section=sec_id,
                                title=f"Official Video Synopsis: {vid.get('title', '')}",
                                question=f"Summarize {vid.get('title', '')}",
                                answer=f"{vid.get('synopsis', '')} Key takeaways: {'; '.join(vid.get('takeaways', []))}",
                                tags=[sec_id, "video", "official"],
                                extra={"url": f"https://www.youtube.com/watch?v={vid.get('youtube_id', '')}"},
                            )
                        )
            except Exception:
                pass

        # 3. Load README.md sections as Application RAG chunks
        if self.readme_path.exists():
            try:
                readme_text = self.readme_path.read_text(encoding="utf-8")
                chunks = re.split(r"\n(?=##\s+)", readme_text)
                for r_idx, chunk in enumerate(chunks):
                    lines = chunk.strip().splitlines()
                    if not lines:
                        continue
                    heading = lines[0].lstrip("# ").strip()
                    body = "\n".join(lines[1:]).strip()
                    if len(body) < 40:
                        continue
                    docs.append(
                        KnowledgeDoc(
                            doc_id=f"README-{r_idx}",
                            source="readme_rag",
                            section="summary",
                            title=f"README Playbook: {heading}",
                            question=heading,
                            answer=body[:2200],
                            tags=["readme", "playbook", "interview-summary"],
                        )
                    )
            except Exception:
                pass

        self.docs = docs
        if not docs:
            self.vocab = {}
            self.idf = np.array([])
            self.tfidf_matrix = np.zeros((0, 0), dtype=np.float32)
            return

        # Build vocabulary and TF-IDF matrix
        self.doc_tokens = [tokenize(d.searchable_text()) for d in docs]
        self.avg_dl = max(1.0, sum(len(t) for t in self.doc_tokens) / len(self.doc_tokens))

        df: Dict[str, int] = {}
        for tokens in self.doc_tokens:
            for tok in set(tokens):
                df[tok] = df.get(tok, 0) + 1

        # Keep terms appearing at least once; cap huge vocab cleanly if needed
        self.vocab = {tok: i for i, tok in enumerate(df.keys())}
        n_docs = len(docs)
        n_terms = len(self.vocab)
        idf = np.zeros(n_terms, dtype=np.float32)
        for tok, idx in self.vocab.items():
            idf[idx] = math.log((n_docs + 1.0) / (df[tok] + 1.0)) + 1.0
        self.idf = idf

        mat = np.zeros((n_docs, n_terms), dtype=np.float32)
        for row_idx, tokens in enumerate(self.doc_tokens):
            if not tokens:
                continue
            tf_counts: Dict[int, int] = {}
            for tok in tokens:
                t_idx = self.vocab.get(tok)
                if t_idx is not None:
                    tf_counts[t_idx] = tf_counts.get(t_idx, 0) + 1
            dl_norm = 1.0 - 0.35 + 0.35 * (len(tokens) / self.avg_dl)
            for t_idx, count in tf_counts.items():
                # Sublinear BM25-like TF saturation
                tf_weight = (count * 2.2) / (count + 1.2 * dl_norm)
                mat[row_idx, t_idx] = tf_weight * idf[t_idx]
            norm = float(np.linalg.norm(mat[row_idx]))
            if norm > 0:
                mat[row_idx] /= norm
        self.tfidf_matrix = mat

    def search_local(self, query: str, top_k: int = 5, section_filter: Optional[str] = None) -> List[Tuple[KnowledgeDoc, float]]:
        """Retrieve top_k documents ranked by cosine similarity + exact title/tag boost."""
        if not self.docs or self.tfidf_matrix.shape[0] == 0:
            return []

        q_tokens = tokenize(query)
        if not q_tokens:
            return []

        q_vec = np.zeros(len(self.vocab), dtype=np.float32)
        q_counts: Dict[int, int] = {}
        for tok in q_tokens:
            idx = self.vocab.get(tok)
            if idx is not None:
                q_counts[idx] = q_counts.get(idx, 0) + 1
        for idx, cnt in q_counts.items():
            q_vec[idx] = (1.0 + math.log(cnt)) * self.idf[idx]

        q_norm = float(np.linalg.norm(q_vec))
        if q_norm == 0.0:
            return []
        q_vec /= q_norm

        sims = self.tfidf_matrix @ q_vec
        q_lower = query.lower()
        scored: List[Tuple[int, float]] = []
        for idx, base_sim in enumerate(sims):
            doc = self.docs[idx]
            if section_filter and section_filter != "all" and doc.section != section_filter:
                continue
            score = float(base_sim)
            # Boost exact phrase / tag / title overlap
            if doc.title and any(w in doc.title.lower() for w in q_lower.split() if len(w) > 3):
                score += 0.04
            if doc.source == "json_db":
                score += 0.015  # slight preference for structured Q&A DB
            if score > 0.05:
                scored.append((idx, min(0.99, score)))

        scored.sort(key=lambda x: x[1], reverse=True)
        return [(self.docs[i], s) for i, s in scored[:top_k]]

    async def invisible_web_proxy_search(self, query: str) -> Dict[str, Any]:
        """
        Invisible Proxy Google-Type Web Search:
        Executes a server-side search against DuckDuckGo HTML + Wikipedia summary API
        without leaving the app or opening popups, returning clean architectural snippets.
        """
        snippets: List[Dict[str, str]] = []
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        }
        encoded = quote_plus(query.strip())
        ddg_html_url = f"https://html.duckduckgo.com/html/?q={encoded}"
        ddg_ia_url = f"https://api.duckduckgo.com/?q={encoded}&format=json&no_html=1&skip_disambig=1"

        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True, headers=headers) as client:
            # 1. Try DuckDuckGo Instant Answer JSON API
            try:
                ia = await client.get(ddg_ia_url)
                if ia.status_code == 200:
                    ia_json = ia.json()
                    if ia_json.get("AbstractText"):
                        snippets.append({
                            "title": ia_json.get("Heading") or query,
                            "snippet": ia_json["AbstractText"][:500],
                            "url": ia_json.get("AbstractURL") or f"https://duckduckgo.com/?q={encoded}",
                        })
                    for rt in ia_json.get("RelatedTopics", [])[:2]:
                        if isinstance(rt, dict) and rt.get("Text"):
                            snippets.append({
                                "title": (rt.get("Text") or "")[:65],
                                "snippet": rt["Text"][:420],
                                "url": rt.get("FirstURL") or f"https://duckduckgo.com/?q={encoded}",
                            })
            except Exception:
                pass

            # 2. Try DuckDuckGo HTML search proxy
            if len(snippets) < 3:
                try:
                    resp = await client.get(ddg_html_url)
                    if resp.status_code == 200 and resp.text:
                        blocks = re.findall(
                            r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?'
                            r'<a[^>]*class="result__snippet"[^>]*>(.*?)</a>',
                            resp.text,
                            flags=re.DOTALL | re.IGNORECASE,
                        )
                        for href, title_html, snip_html in blocks[:4]:
                            clean_title = html.unescape(re.sub(r"<[^>]+>", "", title_html)).strip()
                            clean_snip = html.unescape(re.sub(r"<[^>]+>", "", snip_html)).strip()
                            m = re.search(r"uddg=([^&]+)", href)
                            clean_url = unquote(m.group(1)) if m else href
                            if clean_title and clean_snip:
                                snippets.append({
                                    "title": clean_title,
                                    "snippet": clean_snip,
                                    "url": clean_url,
                                })
                except Exception:
                    pass

            # 3. Supplement via Wikipedia Search + Summary API
            if len(snippets) < 2:
                try:
                    wiki_q = await client.get(
                        f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={encoded}&srlimit=3&format=json"
                    )
                    if wiki_q.status_code == 200:
                        hits = wiki_q.json().get("query", {}).get("search", [])
                        for h in hits[:2]:
                            title = h.get("title", "")
                            clean_snip = html.unescape(re.sub(r"<[^>]+>", "", h.get("snippet", ""))).strip()
                            if title:
                                sum_resp = await client.get(
                                    f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote_plus(title)}"
                                )
                                extract = ""
                                page_url = f"https://en.wikipedia.org/wiki/{quote_plus(title.replace(' ', '_'))}"
                                if sum_resp.status_code == 200:
                                    sj = sum_resp.json()
                                    extract = sj.get("extract", "")
                                    page_url = sj.get("content_urls", {}).get("desktop", {}).get("page", page_url)
                                if extract or clean_snip:
                                    snippets.append({
                                        "title": f"Wikipedia: {title}",
                                        "snippet": (extract or clean_snip)[:500],
                                        "url": page_url,
                                    })
                except Exception:
                    pass

        return {
            "ok": len(snippets) > 0,
            "snippets": snippets,
            "engine": "Invisible Server-Side Proxy Search (DuckDuckGo + Wikipedia)",
        }

    async def _optional_llm_synthesize(
        self,
        query: str,
        context_chunks: List[str],
        api_key: Optional[str] = None,
        provider: Optional[str] = None,
    ) -> Optional[str]:
        """
        Optional LLM synthesis if user supplies an OpenAI / Gemini API key (or env var)
        or has a local Ollama server running. Returns None if not configured.
        """
        gemini_key = (api_key if provider == "gemini" else None) or os.getenv("GEMINI_API_KEY")
        openai_key = (api_key if provider == "openai" else None) or os.getenv("OPENAI_API_KEY")
        context_blob = "\n\n---\n\n".join(context_chunks[:4])
        system_prompt = (
            "You are a 20-year Principal Full-Stack Solution Architect (React.js, Python/FastAPI, "
            "Amazon Aurora & RDS, AWS Well-Architected, Databricks & S3 Storage). Answer concisely "
            "using the provided RAG context with concrete architectural trade-offs and interview takeaways."
        )
        user_prompt = f"Question: {query}\n\nRetrieved RAG Context:\n{context_blob}"

        if openai_key:
            try:
                async with httpx.AsyncClient(timeout=12.0) as client:
                    r = await client.post(
                        "https://api.openai.com/v1/chat/completions",
                        headers={"Authorization": f"Bearer {openai_key}"},
                        json={
                            "model": "gpt-4o-mini",
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": user_prompt},
                            ],
                            "temperature": 0.2,
                            "max_tokens": 550,
                        },
                    )
                    if r.status_code == 200:
                        return r.json()["choices"][0]["message"]["content"]
            except Exception:
                pass

        if gemini_key:
            try:
                async with httpx.AsyncClient(timeout=12.0) as client:
                    r = await client.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={gemini_key}",
                        json={
                            "contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}],
                            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 600},
                        },
                    )
                    if r.status_code == 200:
                        cands = r.json().get("candidates", [])
                        if cands:
                            return cands[0]["content"]["parts"][0]["text"]
            except Exception:
                pass

        return None

    def append_learned_qa(self, question: str, answer: str, section: str = "web_learned", tags: Optional[List[str]] = None, url: str = "") -> Dict[str, Any]:
        """Persist a newly discovered or user-taught Q&A into `data/qa_db.json` and hot-reload index."""
        db_data: Dict[str, Any] = {"version": "1.0", "entries": []}
        if self.qa_db_path.exists():
            try:
                db_data = json.loads(self.qa_db_path.read_text(encoding="utf-8"))
            except Exception:
                pass

        entries = db_data.setdefault("entries", [])
        new_id = f"LEARNED-{len(entries) + 1:04d}"
        entry = {
            "id": new_id,
            "source": "json_db",
            "section": section,
            "title": question[:80],
            "question": question,
            "answer": answer,
            "tags": tags or ["learned", "proxy-rag"],
            "url": url,
            "created_at": int(time.time()),
        }
        entries.append(entry)
        db_data["total_entries"] = len(entries)
        self.qa_db_path.parent.mkdir(parents=True, exist_ok=True)
        self.qa_db_path.write_text(json.dumps(db_data, indent=2, ensure_ascii=False), encoding="utf-8")
        self.stats["learned_entries"] += 1
        self.rebuild_index()
        return entry

    async def ask(
        self,
        query: str,
        section: str = "all",
        force_web_proxy: bool = False,
        auto_learn: bool = True,
        api_key: Optional[str] = None,
        provider: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Execute hybrid RAG pipeline:
          1. Search JSON DB + Website RAG + README RAG.
          2. If strong JSON DB match -> answer directly from JSON DB + supporting RAG.
          3. If moderate Website RAG match -> synthesize multi-chunk Principal Architect answer (or LLM).
          4. If weak match or `force_web_proxy=True` -> trigger Invisible Proxy Web Search,
             synthesize, and optionally persist to `qa_db.json`.
        """
        self.stats["queries"] += 1
        matches = self.search_local(query, top_k=5, section_filter=section)
        top_score = matches[0][1] if matches else 0.0

        sources_used: List[Dict[str, Any]] = []
        for doc, score in matches[:4]:
            sources_used.append({
                "id": doc.doc_id,
                "source": doc.source,
                "section": doc.section,
                "title": doc.title,
                "score": round(score, 3),
                "url": doc.extra.get("url", ""),
            })

        # Check if we should invoke the Invisible Proxy Google-Type Web Search
        proxy_result: Optional[Dict[str, Any]] = None
        mode = "JSON DB Direct"

        if force_web_proxy or top_score < 0.17:
            proxy_result = await self.invisible_web_proxy_search(query)
            if proxy_result["ok"]:
                self.stats["proxy_hits"] += 1
                mode = "Invisible Proxy Web Search + RAG"
                web_summary_lines = [
                    f"**Live Web Proxy Synthesis for:** _{query}_\n"
                ]
                for idx, s in enumerate(proxy_result["snippets"], 1):
                    web_summary_lines.append(f"{idx}. **{s['title']}** — {s['snippet']} ([source]({s['url']}))")
                    sources_used.append({
                        "id": f"PROXY-{idx}",
                        "source": "web_proxy",
                        "section": "web",
                        "title": s["title"],
                        "score": 0.85,
                        "url": s["url"],
                    })
                if matches:
                    top_doc = matches[0][0]
                    web_summary_lines.append(
                        f"\n**Related Local Architecture Context ({top_doc.title}):**\n{top_doc.answer[:450]}"
                    )
                answer_text = "\n".join(web_summary_lines)

                # Optional LLM refinement over web + local context
                llm_out = await self._optional_llm_synthesize(
                    query,
                    [s["snippet"] for s in proxy_result["snippets"]] + [m[0].answer for m in matches[:2]],
                    api_key=api_key,
                    provider=provider,
                )
                if llm_out:
                    answer_text = llm_out
                    mode = "LLM + Invisible Proxy Web Search"

                if auto_learn:
                    self.append_learned_qa(
                        question=query,
                        answer=answer_text,
                        section=section if section != "all" else "web_learned",
                        tags=["web-proxy", "auto-learned"],
                        url=proxy_result["snippets"][0]["url"],
                    )

                return {
                    "answer": answer_text,
                    "mode": mode,
                    "confidence": round(max(top_score, 0.72), 3),
                    "sources": sources_used,
                    "proxy_used": True,
                    "db_total": len(self.docs),
                }

        # Tier 1 / Tier 2: Local JSON DB + Website Application RAG
        if not matches:
            return {
                "answer": (
                    "No close match was found in the local JSON DB or Website RAG, and the invisible web "
                    "proxy is currently offline/unreachable. Try rephrasing with keywords like React RSC, "
                    "FastAPI asyncpg, Aurora Global Database, AWS Transit Gateway, or Databricks Unity Catalog."
                ),
                "mode": "Offline Fallback",
                "confidence": 0.0,
                "sources": [],
                "proxy_used": bool(proxy_result),
                "db_total": len(self.docs),
            }

        top_doc, top_s = matches[0]
        if top_doc.source == "json_db" and top_s >= 0.25:
            self.stats["json_hits"] += 1
            mode = "JSON DB + RAG Match"
        else:
            self.stats["rag_hits"] += 1
            mode = "Website Application RAG"

        # Try optional external LLM first if configured
        llm_out = await self._optional_llm_synthesize(
            query,
            [f"[{d.title}]\n{d.question}\n{d.answer}" for d, _ in matches[:3]],
            api_key=api_key,
            provider=provider,
        )
        if llm_out:
            return {
                "answer": llm_out,
                "mode": f"LLM + {mode}",
                "confidence": round(top_s, 3),
                "sources": sources_used,
                "proxy_used": False,
                "db_total": len(self.docs),
            }

        # Deterministic Principal Architect Multi-Chunk Synthesizer (works 100% offline!)
        parts = [f"**{top_doc.title}** _({top_doc.source.replace('_', ' ').upper()} · Match {int(top_s * 100)}%)_\n"]
        parts.append(top_doc.answer)
        if top_doc.extra.get("tradeoffs"):
            parts.append(f"\n**Architectural Trade-off:** {top_doc.extra['tradeoffs']}")
        if top_doc.extra.get("followup"):
            parts.append(f"\n**Principal Interviewer Follow-up:** {top_doc.extra['followup']}")

        if len(matches) > 1 and matches[1][1] >= 0.16:
            sec_doc, sec_s = matches[1]
            snippet = sec_doc.answer[:320].rstrip() + ("..." if len(sec_doc.answer) > 320 else "")
            parts.append(f"\n---\n**Supporting Context ({sec_doc.title} · {int(sec_s * 100)}%):**\n{snippet}")

        return {
            "answer": "\n".join(parts),
            "mode": mode,
            "confidence": round(top_s, 3),
            "sources": sources_used,
            "proxy_used": False,
            "db_total": len(self.docs),
        }
