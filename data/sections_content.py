"""
Complete Course Study Material, Fresh-Grad-to-Principal Roadmaps, Official YouTube
Video Synopses, Cheat Sheets, and Beautiful SVG Flowcharts & DFD Diagrams for all 5 domains.
"""

from __future__ import annotations

from typing import Any, Dict, List


SECTIONS: List[Dict[str, Any]] = [
    {
        "id": "react",
        "title": "React.js Fullstack Architecture",
        "short_title": "React.js",
        "subtitle": "Concurrent Rendering, React 19 RSC, State & Edge Performance",
        "badge": "Module 01 · Frontend Tier",
        "color": "#38bdf8",
        "fresh_grad_primer": (
            "Think of React as a deterministic UI state machine: UI = f(state). A fresh graduate starts by thinking "
            "about components and `useState`, but a Principal Architect designs around **render waterfalls, bundle boundaries, "
            "hydration costs, and server-vs-client ownership**. With React 18/19, React splits work into interruptible fiber "
            "lanes (Concurrent Rendering) and shifts heavy data-fetching & zero-bundle components to the server (React Server "
            "Components / RSC) while keeping interactive islands minimal on the client. Mastering React at scale means eliminating "
            "cascading network waterfalls, keeping INP (Interaction to Next Paint) < 200ms, and separating Server State (TanStack Query) "
            "from ephemeral UI State."
        ),
        "interview_roadmap": [
            {"level": "Level 1 · CS Grad", "focus": "Virtual DOM reconciliation, keys, Fiber tree, Hooks lifecycle, controlled vs uncontrolled inputs, memoization basics."},
            {"level": "Level 2 · Senior", "focus": "TanStack Query stale-while-revalidate, optimistic updates, code splitting (`React.lazy` + Suspense), error boundaries, Core Web Vitals (LCP/INP/CLS)."},
            {"level": "Level 3 · 20-Yr Principal", "focus": "Streaming SSR + Selective Hydration, RSC serialization boundary, React Compiler auto-memoization, Module Federation micro-frontends, CSP/XSS defense & memory-leak profiling."}
        ],
        "videos": [
            {
                "youtube_id": "T8TZQ6k4SLE",
                "title": "React Conf 2024 Day 1 Keynote — React 19 & React Compiler",
                "channel": "React Conf Official (Meta Core Team)",
                "duration": "Official Keynote",
                "synopsis": (
                    "Official React Core Team keynote unveiling React 19 Actions (`useActionState`, `useOptimistic`), "
                    "Server Components stability, Asset Loading, and the React Compiler — which automatically memoizes "
                    "component subtrees at build time without manual `useMemo`/`useCallback` clutter."
                ),
                "takeaways": [
                    "React Compiler enforces Rules of React statically to eliminate unnecessary re-renders.",
                    "Actions unify pending states, optimistic UI, and progressive form error handling.",
                    "Server Components shift zero-JS dependencies out of the client bundle."
                ]
            },
            {
                "youtube_id": "0ckOUBiuxVY",
                "title": "React Conf 2024 Day 2 — Deep Dives & Ecosystem Architecture",
                "channel": "React Conf Official",
                "duration": "Official Stream",
                "synopsis": (
                    "Official architectural talks covering streaming Suspense boundaries, fullstack React routing/data loaders, "
                    "cross-platform rendering patterns, and large-scale production migrations."
                ),
                "takeaways": [
                    "Co-locate Suspense boundaries with slow data dependencies to unblock First Contentful Paint.",
                    "Avoid client-side fetch waterfalls by hoisting data queries to route loaders or RSC."
                ]
            }
        ],
        "cheat_sheet": [
            {
                "heading": "Rendering Topologies & Latency Matrix",
                "summary": "Choose the right rendering strategy per route instead of forcing CSR or SSR everywhere.",
                "points": [
                    "CSR (SPA): Fast subsequent transitions, zero server compute; poor SEO & slower initial LCP on low-end mobile.",
                    "Streaming SSR + Selective Hydration (`renderToPipeableStream`): Sends HTML shell immediately; hydrates visible/interacted Suspense islands first.",
                    "RSC (React Server Components): Executes DB/API reads on server, streams serialized tree (no client JS for server-only libs).",
                    "React 19 `useTransition` & `useOptimistic`: Keeps urgent typing/click lanes responsive while background transitions commit."
                ],
                "code": "// React 19 Concurrent + Optimistic Pattern\nconst [optimisticItems, addOptimistic] = useOptimistic(items, (s, n) => [...s, n]);\nconst [isPending, startTransition] = useTransition();\nfunction onSave(item) {\n  startTransition(async () => { addOptimistic(item); await api.save(item); });\n}"
            },
            {
                "heading": "State Partitioning & Performance Guardrails",
                "summary": "90% of enterprise React performance bugs come from putting Server Cache inside global Redux/Context.",
                "points": [
                    "Server State -> TanStack Query / Apollo / Relay (deduping, background staleTime, GC cache).",
                    "Global Client UI State -> Zustand / Jotai atomic selectors (never put high-frequency scroll/mouse state in top-level Context).",
                    "URL State -> Search params for filters/pagination so links are shareable & SSR-friendly.",
                    "Large Lists (>500 rows) -> Windowing (`@tanstack/react-virtual`) + Web Workers for heavy JSON/CSV transforms."
                ],
                "code": "// Atomic Selector prevents whole-tree re-renders\nconst activeFilter = useFilterStore((s) => s.status);"
            },
            {
                "heading": "Security, Resilience & Micro-Frontend Rules",
                "summary": "Hardening React at Principal Architect scale.",
                "points": [
                    "Never store long-lived JWT refresh tokens in `localStorage` (XSS risk); use `HttpOnly; Secure; SameSite=Lax` cookies via BFF.",
                    "Strict CSP with per-request nonce (`script-src 'nonce-...' 'strict-dynamic'`) + DOMPurify for any rich HTML.",
                    "Micro-Frontends: Share singleton React via Module Federation, isolate CSS (`@layer` / CSS Modules), communicate via versioned CustomEvents or URL."
                ]
            }
        ],
        "image": "/static/images/fullstack_end_to_end_arch.png",
        "flowchart_title": "React 19 Concurrent & RSC Rendering Flowchart",
        "flowchart_svg": """<svg viewBox="0 0 880 340" class="arch-svg" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <marker id="arr-r" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#38bdf8"/></marker>
    <marker id="arr-g" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#34d399"/></marker>
  </defs>
  <rect x="14" y="14" width="852" height="312" rx="14" fill="#0b1222" stroke="#1e293b" stroke-width="1.5"/>
  <rect x="40" y="130" width="145" height="68" rx="10" fill="#0f2942" stroke="#38bdf8" stroke-width="2"/>
  <text x="112" y="159" fill="#f8fafc" font-size="12" font-weight="700" text-anchor="middle">Browser Request</text>
  <text x="112" y="177" fill="#94a3b8" font-size="10" text-anchor="middle">CloudFront Edge</text>

  <polygon points="295,112 375,164 295,216 215,164" fill="#172554" stroke="#818cf8" stroke-width="2"/>
  <text x="295" y="160" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">Static /</text>
  <text x="295" y="175" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">Interactive?</text>

  <rect x="425" y="42" width="190" height="66" rx="10" fill="#064e3b" stroke="#34d399" stroke-width="2"/>
  <text x="520" y="69" fill="#f8fafc" font-size="12" font-weight="700" text-anchor="middle">Server Component (RSC)</text>
  <text x="520" y="87" fill="#a7f3d0" font-size="10" text-anchor="middle">0KB Client JS · Direct API/DB</text>

  <rect x="425" y="218" width="190" height="66" rx="10" fill="#312e81" stroke="#818cf8" stroke-width="2"/>
  <text x="520" y="245" fill="#f8fafc" font-size="12" font-weight="700" text-anchor="middle">Client Island ("use client")</text>
  <text x="520" y="263" fill="#c7d2fe" font-size="10" text-anchor="middle">useTransition · Selective Hydrate</text>

  <rect x="670" y="128" width="170" height="72" rx="10" fill="#1e293b" stroke="#22d3ee" stroke-width="2"/>
  <text x="755" y="156" fill="#f8fafc" font-size="12" font-weight="700" text-anchor="middle">Suspense Stream</text>
  <text x="755" y="174" fill="#67e8f9" font-size="10" text-anchor="middle">LCP &lt; 1.8s · INP &lt; 100ms</text>

  <line x1="185" y1="164" x2="213" y2="164" stroke="#38bdf8" stroke-width="2" marker-end="url(#arr-r)"/>
  <path d="M295,112 L295,75 L421,75" fill="none" stroke="#34d399" stroke-width="2" marker-end="url(#arr-g)"/>
  <text x="348" y="66" fill="#34d399" font-size="10" font-weight="600">Zero-JS Data</text>
  <path d="M295,216 L295,251 L421,251" fill="none" stroke="#38bdf8" stroke-width="2" marker-end="url(#arr-r)"/>
  <text x="348" y="270" fill="#38bdf8" font-size="10" font-weight="600">Interactive UI</text>
  <path d="M615,75 L755,75 L755,124" fill="none" stroke="#34d399" stroke-width="2" marker-end="url(#arr-g)"/>
  <path d="M615,251 L755,251 L755,204" fill="none" stroke="#38bdf8" stroke-width="2" marker-end="url(#arr-r)"/>
</svg>""",
        "dfd_title": "React Client-BFF Data Flow Diagram (DFD Level-1)",
        "dfd_svg": """<svg viewBox="0 0 880 300" class="arch-svg" xmlns="http://www.w3.org/2000/svg">
  <defs><marker id="arr-d1" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#38bdf8"/></marker></defs>
  <rect x="14" y="14" width="852" height="272" rx="14" fill="#0b1222" stroke="#1e293b" stroke-width="1.5"/>
  <rect x="36" y="112" width="136" height="66" rx="6" fill="#0f172a" stroke="#38bdf8" stroke-width="2"/>
  <text x="104" y="141" fill="#f8fafc" font-size="12" font-weight="700" text-anchor="middle">E1: User</text>
  <text x="104" y="159" fill="#94a3b8" font-size="10" text-anchor="middle">Input Events / Clicks</text>

  <circle cx="305" cy="145" r="54" fill="#1e293b" stroke="#818cf8" stroke-width="2.2"/>
  <text x="305" y="138" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">1.0 React</text>
  <text x="305" y="154" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">Scheduler</text>
  <text x="305" y="170" fill="#a5b4fc" font-size="9.5" text-anchor="middle">Fiber Lanes</text>

  <circle cx="520" cy="145" r="54" fill="#1e293b" stroke="#22d3ee" stroke-width="2.2"/>
  <text x="520" y="138" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">2.0 Query</text>
  <text x="520" y="154" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">&amp; BFF Proxy</text>
  <text x="520" y="170" fill="#67e8f9" font-size="9.5" text-anchor="middle">HttpOnly Cookie</text>

  <rect x="678" y="48" width="166" height="58" fill="#090d16" stroke="#34d399" stroke-width="2"/>
  <text x="761" y="75" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">D1: Query Cache</text>
  <text x="761" y="92" fill="#6ee7b7" font-size="9.5" text-anchor="middle">Stale-While-Revalidate</text>

  <rect x="678" y="186" width="166" height="58" fill="#090d16" stroke="#fbbf24" stroke-width="2"/>
  <text x="761" y="213" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">D2: FastAPI Origin</text>
  <text x="761" y="230" fill="#fde68a" font-size="9.5" text-anchor="middle">JSON / SSE Stream</text>

  <line x1="172" y1="145" x2="248" y2="145" stroke="#38bdf8" stroke-width="2" marker-end="url(#arr-d1)"/>
  <text x="210" y="134" fill="#e2e8f0" font-size="9.5" text-anchor="middle">F1: DOM</text>
  <line x1="359" y1="145" x2="463" y2="145" stroke="#38bdf8" stroke-width="2" marker-end="url(#arr-d1)"/>
  <text x="411" y="134" fill="#e2e8f0" font-size="9.5" text-anchor="middle">F2: Fetch</text>
  <path d="M565,112 L674,77" fill="none" stroke="#34d399" stroke-width="2" marker-end="url(#arr-d1)"/>
  <text x="615" y="84" fill="#6ee7b7" font-size="9.5" text-anchor="middle">F3: Hit</text>
  <path d="M565,178 L674,215" fill="none" stroke="#fbbf24" stroke-width="2" marker-end="url(#arr-d1)"/>
  <text x="615" y="212" fill="#fde68a" font-size="9.5" text-anchor="middle">F4: Miss</text>
</svg>"""
    },
    {
        "id": "fastapi",
        "title": "Python & FastAPI Backend Architecture",
        "short_title": "Python & FastAPI",
        "subtitle": "ASGI Event Loop, Pydantic v2, Asyncpg Pools & Distributed Resilience",
        "badge": "Module 02 · API & Compute Tier",
        "color": "#818cf8",
        "fresh_grad_primer": (
            "If you learned Flask or Django in college, you learned **WSGI** (synchronous: one thread handles one request at a time, "
            "blocking while waiting for a database or API). **FastAPI** runs on **ASGI** (`uvicorn` + `asyncio` event loop): a single "
            "process can juggle thousands of concurrent I/O waits (DB queries, S3 calls, LLM streams) without spawning thousands of OS threads. "
            "At the same time, Python's **GIL** means CPU-heavy work or synchronous `requests`/`time.sleep()` inside `async def` routes "
            "will **freeze the entire event loop** for every user! A Principal Architect knows exactly when to use `async def` vs `def` (threadpool), "
            "how to tune Gunicorn/Uvicorn workers (`1` per vCPU in containers), and how to validate millions of payloads with Pydantic v2 (Rust-backed)."
        ),
        "interview_roadmap": [
            {"level": "Level 1 · CS Grad", "focus": "Path/query/body params, Pydantic BaseModel validation, OpenAPI Swagger docs, Dependency Injection (`Depends`), status codes."},
            {"level": "Level 2 · Senior", "focus": "`async def` vs `def` threadpool behavior, SQLAlchemy 2.0 + `asyncpg`, lifespan context managers, JWT/OAuth2 auth, structured logging."},
            {"level": "Level 3 · 20-Yr Principal", "focus": "Event-loop starvation diagnostics, zero-copy streaming/SSE, distributed idempotency keys, circuit breakers, Celery/ARQ/Temporal offloading, OpenTelemetry tracing."}
        ],
        "videos": [
            {
                "youtube_id": "oKZnP_ECjnQ",
                "title": "FastAPI & Friends — Official PyCon Keynote by Sebastián Ramírez",
                "channel": "PyCon Official (Sebastián Ramírez / tiangolo)",
                "duration": "Official Keynote",
                "synopsis": (
                    "FastAPI creator Sebastián Ramírez explains the architectural philosophy behind FastAPI, Starlette, and Pydantic: "
                    "leveraging standard Python type hints for zero-duplication validation, serialization, dependency injection, and "
                    "high-throughput async I/O."
                ),
                "takeaways": [
                    "Type annotations drive runtime validation, OpenAPI schema generation, and IDE safety from one source of truth.",
                    "Dependency Injection (`Depends`) cleanly composes auth, DB sessions, and rate-limiters with automatic teardown (`yield`)."
                ]
            },
            {
                "youtube_id": "37CcB2GBdlY",
                "title": "High-Performance Python APIs with FastAPI & Pydantic",
                "channel": "Official Python Conference Talk",
                "duration": "Official Session",
                "synopsis": (
                    "Deep dive into ASGI concurrency, Pydantic v2 Rust core serialization speedups, async database drivers, "
                    "and production container deployment patterns."
                ),
                "takeaways": [
                    "Pydantic v2 (`pydantic-core` in Rust) delivers 5x-50x faster validation than v1.",
                    "Never call blocking I/O inside `async def`; offload CPU work to process pools or task queues."
                ]
            }
        ],
        "cheat_sheet": [
            {
                "heading": "ASGI Event Loop Rules (The #1 FastAPI Interview Trap)",
                "summary": "Know the exact difference between `async def` and `def` in FastAPI!",
                "points": [
                    "`async def` runs directly on the main `asyncio` event loop. Any blocking call (`requests.get`, `psycopg2`, `time.sleep`, heavy PDF parsing) stalls ALL concurrent requests on that worker!",
                    "`def` (sync endpoint) is automatically dispatched by FastAPI/Starlette to an `anyio` worker threadpool (default 40 threads).",
                    "CPU-bound tasks (ML inference, image resizing, crypto) -> offload to `ProcessPoolExecutor` or background workers (Celery/ARQ/SQS) because Python threads share the GIL.",
                    "In Kubernetes/ECS: run `uvicorn main:app --workers 1` per container and scale horizontally via HPA/ECS tasks rather than bloated multi-worker pods."
                ],
                "code": "# Lifespan + Async Pool (Best Practice)\n@asynccontextmanager\nasync def lifespan(app: FastAPI):\n    app.state.pool = await asyncpg.create_pool(DSN, min_size=5, max_size=20)\n    yield\n    await app.state.pool.close()"
            },
            {
                "heading": "Async SQLAlchemy 2.0, Backpressure & Idempotency",
                "summary": "Prevent connection storms, duplicate writes, and cascading timeouts.",
                "points": [
                    "Always pass `expire_on_commit=False` on `async_sessionmaker` to avoid implicit lazy-load I/O errors (`MissingGreenlet`).",
                    "Use `Idempotency-Key` header + Redis atomic `SET NX EX` on POST/payment endpoints so retries never double-charge.",
                    "Enforce outbound timeouts (`httpx.Timeout(5.0, connect=2.0)`) + circuit breakers + jittered exponential backoff.",
                    "`BackgroundTasks` runs in-process after response; if the pod restarts, the job is lost — use SQS/Temporal/Celery for durable workflows."
                ]
            },
            {
                "heading": "Streaming, WebSockets & Zero-Trust Auth",
                "summary": "Real-time AI/RAG streaming & enterprise API security.",
                "points": [
                    "Use `StreamingResponse` / SSE (`text/event-stream`) for LLM token streaming or 10GB S3 exports (constant memory).",
                    "Multi-pod WebSockets require Redis Pub/Sub or AWS API Gateway WebSockets so pod A can broadcast to pod B's clients.",
                    "Validate JWTs via cached JWKS keys (with `kid` rotation fallback) and propagate `X-Request-ID` / W3C `traceparent` across microservices."
                ]
            }
        ],
        "image": "/static/images/fullstack_end_to_end_arch.png",
        "flowchart_title": "FastAPI ASGI Request & Threadpool Decision Flowchart",
        "flowchart_svg": """<svg viewBox="0 0 880 330" class="arch-svg" xmlns="http://www.w3.org/2000/svg">
  <defs><marker id="arr-f" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#818cf8"/></marker></defs>
  <rect x="14" y="14" width="852" height="302" rx="14" fill="#0b1222" stroke="#1e293b" stroke-width="1.5"/>
  <rect x="34" y="128" width="142" height="66" rx="10" fill="#1e1b4b" stroke="#818cf8" stroke-width="2"/>
  <text x="105" y="156" fill="#f8fafc" font-size="12" font-weight="700" text-anchor="middle">ALB / HTTP/2</text>
  <text x="105" y="174" fill="#c7d2fe" font-size="10" text-anchor="middle">Uvicorn ASGI</text>

  <rect x="215" y="128" width="145" height="66" rx="10" fill="#1e293b" stroke="#38bdf8" stroke-width="2"/>
  <text x="287" y="156" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">Pydantic v2 + DI</text>
  <text x="287" y="174" fill="#94a3b8" font-size="10" text-anchor="middle">JWT + Rate Limit</text>

  <polygon points="465,106 548,161 465,216 382,161" fill="#312e81" stroke="#818cf8" stroke-width="2"/>
  <text x="465" y="157" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">Workload</text>
  <text x="465" y="172" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">Type?</text>

  <rect x="605" y="34" width="235" height="64" rx="10" fill="#064e3b" stroke="#34d399" stroke-width="2"/>
  <text x="722" y="61" fill="#f8fafc" font-size="12" font-weight="700" text-anchor="middle">async def (Non-Blocking I/O)</text>
  <text x="722" y="79" fill="#a7f3d0" font-size="10" text-anchor="middle">asyncpg · httpx · Redis · SSE</text>

  <rect x="605" y="128" width="235" height="64" rx="10" fill="#451a03" stroke="#fbbf24" stroke-width="2"/>
  <text x="722" y="155" fill="#f8fafc" font-size="12" font-weight="700" text-anchor="middle">def (AnyIO Threadpool)</text>
  <text x="722" y="173" fill="#fde68a" font-size="10" text-anchor="middle">Legacy Sync SDKs (40 Threads)</text>

  <rect x="605" y="222" width="235" height="64" rx="10" fill="#500724" stroke="#f472b6" stroke-width="2"/>
  <text x="722" y="249" fill="#f8fafc" font-size="12" font-weight="700" text-anchor="middle">CPU / Long Job -> Queue</text>
  <text x="722" y="267" fill="#fbcfe8" font-size="10" text-anchor="middle">SQS / Celery / ProcessPool</text>

  <line x1="176" y1="161" x2="211" y2="161" stroke="#818cf8" stroke-width="2" marker-end="url(#arr-f)"/>
  <line x1="360" y1="161" x2="379" y2="161" stroke="#818cf8" stroke-width="2" marker-end="url(#arr-f)"/>
  <path d="M465,106 L465,66 L601,66" fill="none" stroke="#34d399" stroke-width="2" marker-end="url(#arr-f)"/>
  <line x1="548" y1="161" x2="601" y2="161" stroke="#fbbf24" stroke-width="2" marker-end="url(#arr-f)"/>
  <path d="M465,216 L465,254 L601,254" fill="none" stroke="#f472b6" stroke-width="2" marker-end="url(#arr-f)"/>
</svg>""",
        "dfd_title": "FastAPI Async Pipeline & Telemetry Data Flow Diagram (DFD)",
        "dfd_svg": """<svg viewBox="0 0 880 290" class="arch-svg" xmlns="http://www.w3.org/2000/svg">
  <defs><marker id="arr-fd" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#818cf8"/></marker></defs>
  <rect x="14" y="14" width="852" height="262" rx="14" fill="#0b1222" stroke="#1e293b" stroke-width="1.5"/>
  <rect x="34" y="108" width="130" height="64" rx="6" fill="#0f172a" stroke="#38bdf8" stroke-width="2"/>
  <text x="99" y="136" fill="#f8fafc" font-size="12" font-weight="700" text-anchor="middle">E1: React / API</text>
  <text x="99" y="154" fill="#94a3b8" font-size="10" text-anchor="middle">Signed JSON</text>

  <circle cx="290" cy="140" r="52" fill="#1e293b" stroke="#818cf8" stroke-width="2.2"/>
  <text x="290" y="135" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">1.0 Auth &amp;</text>
  <text x="290" y="151" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">Idempotency</text>

  <circle cx="500" cy="140" r="52" fill="#1e293b" stroke="#22d3ee" stroke-width="2.2"/>
  <text x="500" y="135" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">2.0 Async</text>
  <text x="500" y="151" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">Domain Svc</text>

  <rect x="665" y="42" width="175" height="54" fill="#090d16" stroke="#34d399" stroke-width="2"/>
  <text x="752" y="68" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">D1: Aurora via RDS Proxy</text>
  <text x="752" y="84" fill="#6ee7b7" font-size="9.5" text-anchor="middle">ACID Transactions</text>

  <rect x="665" y="116" width="175" height="54" fill="#090d16" stroke="#fbbf24" stroke-width="2"/>
  <text x="752" y="142" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">D2: Redis + SQS</text>
  <text x="752" y="158" fill="#fde68a" font-size="9.5" text-anchor="middle">Dedup + Async Jobs</text>

  <rect x="665" y="190" width="175" height="54" fill="#090d16" stroke="#f472b6" stroke-width="2"/>
  <text x="752" y="216" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">D3: OTel / X-Ray</text>
  <text x="752" y="232" fill="#fbcfe8" font-size="9.5" text-anchor="middle">Spans &amp; Metrics</text>

  <line x1="164" y1="140" x2="235" y2="140" stroke="#818cf8" stroke-width="2" marker-end="url(#arr-fd)"/>
  <line x1="342" y1="140" x2="445" y2="140" stroke="#818cf8" stroke-width="2" marker-end="url(#arr-fd)"/>
  <path d="M545,112 L661,69" fill="none" stroke="#34d399" stroke-width="2" marker-end="url(#arr-fd)"/>
  <line x1="552" y1="140" x2="661" y2="143" stroke="#fbbf24" stroke-width="2" marker-end="url(#arr-fd)"/>
  <path d="M545,168 L661,217" fill="none" stroke="#f472b6" stroke-width="2" marker-end="url(#arr-fd)"/>
</svg>"""
    },
    {
        "id": "aurora_rds",
        "title": "Amazon Aurora & Amazon RDS",
        "short_title": "Aurora & RDS",
        "subtitle": "6-Way Distributed Storage, Global DB, RDS Proxy & Zero-ETL",
        "badge": "Module 03 · Relational Data Tier",
        "color": "#34d399",
        "fresh_grad_primer": (
            "Traditional **Amazon RDS** works like a managed database running on top of an attached EBS disk (or Multi-AZ synchronous disk mirror). "
            "If you add 5 read replicas, you replicate logs over the network to 5 separate disks. **Amazon Aurora** completely re-architected "
            "the storage layer: compute nodes only send lightweight redo log records to a shared, self-healing **distributed storage volume "
            "replicated 6 ways across 3 Availability Zones** (4/6 write quorum, 3/6 read quorum). Because all Aurora replicas read from that "
            "exact same shared storage volume, replication lag drops to < 20ms, failover takes < 30s, and storage auto-scales up to 128 TiB!"
        ),
        "interview_roadmap": [
            {"level": "Level 1 · CS Grad", "focus": "RDS vs Aurora basics, Multi-AZ (HA) vs Read Replicas (Scaling), automated backups & snapshots, security groups."},
            {"level": "Level 2 · Senior", "focus": "Aurora 6-way quorum, RDS Proxy for Lambda/FastAPI connection storms, Aurora Serverless v2 ACUs, Blue/Green zero-downtime upgrades."},
            {"level": "Level 3 · 20-Yr Principal", "focus": "Aurora I/O-Optimized vs Standard break-even (25% I/O spend), Global DB RPO <1s & Write Forwarding, MVCC XID wraparound & Vacuum tuning, pgvector + Zero-ETL to Redshift."}
        ],
        "videos": [
            {
                "youtube_id": "kVVdHezNTpw",
                "title": "AWS re:Invent 2024 — Deep Dive into Amazon Aurora & Innovations (DAT405)",
                "channel": "AWS Events Official",
                "duration": "Official re:Invent",
                "synopsis": (
                    "Deep architectural walkthrough of Amazon Aurora's log-structured distributed storage engine, Serverless v2 "
                    "scale-to-zero / rapid ACU scaling, Aurora I/O-Optimized cost model, `pgvector` HNSW indexing, and Zero-ETL analytics."
                ),
                "takeaways": [
                    "Aurora eliminates double-write buffer & dirty page checkpoints by pushing only redo logs to storage nodes.",
                    "I/O-Optimized saves up to 40% when I/O charges exceed 25% of total cluster spend."
                ]
            },
            {
                "youtube_id": "sfZUQ6sFpxE",
                "title": "AWS re:Invent 2025 — Deep Dive into Amazon Aurora (DAT441)",
                "channel": "AWS Events Official",
                "duration": "Official re:Invent",
                "synopsis": (
                    "Latest Aurora architectural innovations covering global resilience, high-throughput write scaling, "
                    "AI/vector workloads, and operational observability with Performance Insights."
                ),
                "takeaways": [
                    "Pair Aurora Global Database with Route 53 + RDS Proxy for sub-minute cross-region DR.",
                    "Use Blue/Green deployments for major PostgreSQL/MySQL version upgrades with <1 minute switchover."
                ]
            }
        ],
        "cheat_sheet": [
            {
                "heading": "Aurora vs RDS Standard vs RDS Multi-AZ Cluster",
                "summary": "Know the exact storage, quorum, and failover differences for system design interviews.",
                "points": [
                    "Aurora Storage Quorum: 6 copies across 3 AZs (2 per AZ). Writes succeed on 4/6; reads on 3/6. Survives AZ+1 node failure with zero data loss.",
                    "Aurora Global Database: Dedicated storage-level replication across regions (<1s typical RPO, <1 min RTO promotion), up to 5 secondary regions.",
                    "RDS Proxy: Sits in front of RDS/Aurora to multiplex 10,000+ ephemeral Lambda/Fargate connections into pooled DB connections & cuts failover time by up to 66%.",
                    "Beware RDS Proxy Pinning: Session-level `SET` vars, temp tables, or `PREPARE` statements pin a client to a single backend connection!"
                ]
            },
            {
                "heading": "PostgreSQL & Aurora Production Survival Rules",
                "summary": "20-year DBA/Architect war-story metrics interviewers love.",
                "points": [
                    "Never let `MaximumUsedTransactionIDs` climb near 2B -> monitor `autovacuum` & long-running idle transactions to prevent XID wraparound shutdown.",
                    "Replication Slot Bloat: An abandoned logical replication slot (DMS/Debezium) retains WAL forever until storage fills — set `rds.logical_replication` + slot lag alarms.",
                    "Fast Clone (Copy-on-Write): Spin up multi-terabyte staging/QA clones in minutes paying only for delta writes.",
                    "Backtrack (Aurora MySQL) & Point-in-Time Recovery (PITR): Rewind accidental `DROP TABLE` without full snapshot restore."
                ],
                "code": "-- Check Aurora PostgreSQL replication lag & long-running blockers\nSELECT pid, now() - query_start AS duration, wait_event, state\nFROM pg_stat_activity WHERE state != 'idle' ORDER BY duration DESC;"
            }
        ],
        "image": "/static/images/fullstack_end_to_end_arch.png",
        "flowchart_title": "Aurora 6-Way Storage Quorum & RDS Proxy Failover Flowchart",
        "flowchart_svg": """<svg viewBox="0 0 880 330" class="arch-svg" xmlns="http://www.w3.org/2000/svg">
  <defs><marker id="arr-a" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#34d399"/></marker></defs>
  <rect x="14" y="14" width="852" height="302" rx="14" fill="#0b1222" stroke="#1e293b" stroke-width="1.5"/>
  <rect x="34" y="122" width="142" height="68" rx="10" fill="#1e1b4b" stroke="#818cf8" stroke-width="2"/>
  <text x="105" y="151" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">FastAPI / Lambda</text>
  <text x="105" y="169" fill="#c7d2fe" font-size="10" text-anchor="middle">10,000+ Conns</text>

  <rect x="214" y="122" width="150" height="68" rx="10" fill="#064e3b" stroke="#34d399" stroke-width="2"/>
  <text x="289" y="151" fill="#f8fafc" font-size="12" font-weight="700" text-anchor="middle">RDS Proxy</text>
  <text x="289" y="169" fill="#a7f3d0" font-size="10" text-anchor="middle">Multiplex + IAM Auth</text>

  <rect x="404" y="54" width="175" height="66" rx="10" fill="#065f46" stroke="#34d399" stroke-width="2"/>
  <text x="491" y="81" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">Writer Instance (AZ-a)</text>
  <text x="491" y="99" fill="#a7f3d0" font-size="10" text-anchor="middle">Redo Logs Only (No Data Pages)</text>

  <rect x="404" y="196" width="175" height="66" rx="10" fill="#0f2942" stroke="#38bdf8" stroke-width="2"/>
  <text x="491" y="223" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">Reader Replicas (AZ-b/c)</text>
  <text x="491" y="241" fill="#93c5fd" font-size="10" text-anchor="middle">&lt;20ms Lag · Auto Failover</text>

  <rect x="630" y="54" width="210" height="208" rx="12" fill="#090d16" stroke="#fbbf24" stroke-width="2"/>
  <text x="735" y="84" fill="#fbbf24" font-size="12" font-weight="700" text-anchor="middle">Aurora Shared Storage</text>
  <text x="735" y="106" fill="#e2e8f0" font-size="10.5" text-anchor="middle">6 Copies across 3 AZs</text>
  <rect x="652" y="122" width="166" height="34" rx="6" fill="#451a03" stroke="#fbbf24"/>
  <text x="735" y="143" fill="#fde68a" font-size="10" font-weight="700" text-anchor="middle">Write Quorum: 4 / 6</text>
  <rect x="652" y="168" width="166" height="34" rx="6" fill="#0c4a6e" stroke="#38bdf8"/>
  <text x="735" y="189" fill="#bae6fd" font-size="10" font-weight="700" text-anchor="middle">Read Quorum: 3 / 6</text>
  <text x="735" y="232" fill="#94a3b8" font-size="9.5" text-anchor="middle">Auto-scales 10GB -> 128TB</text>

  <line x1="176" y1="156" x2="210" y2="156" stroke="#34d399" stroke-width="2" marker-end="url(#arr-a)"/>
  <path d="M364,140 L400,87" fill="none" stroke="#34d399" stroke-width="2" marker-end="url(#arr-a)"/>
  <path d="M364,172 L400,229" fill="none" stroke="#38bdf8" stroke-width="2" marker-end="url(#arr-a)"/>
  <line x1="579" y1="87" x2="626" y2="87" stroke="#fbbf24" stroke-width="2" marker-end="url(#arr-a)"/>
  <line x1="579" y1="229" x2="626" y2="229" stroke="#38bdf8" stroke-width="2" marker-end="url(#arr-a)"/>
</svg>""",
        "dfd_title": "Aurora Global Database & Zero-ETL Data Flow Diagram (DFD)",
        "dfd_svg": """<svg viewBox="0 0 880 280" class="arch-svg" xmlns="http://www.w3.org/2000/svg">
  <defs><marker id="arr-ad" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#34d399"/></marker></defs>
  <rect x="14" y="14" width="852" height="252" rx="14" fill="#0b1222" stroke="#1e293b" stroke-width="1.5"/>
  <rect x="34" y="102" width="136" height="64" rx="6" fill="#0f172a" stroke="#818cf8" stroke-width="2"/>
  <text x="102" y="130" fill="#f8fafc" font-size="12" font-weight="700" text-anchor="middle">E1: OLTP Writers</text>
  <text x="102" y="148" fill="#94a3b8" font-size="10" text-anchor="middle">us-east-1 Primary</text>

  <circle cx="290" cy="134" r="50" fill="#1e293b" stroke="#34d399" stroke-width="2.2"/>
  <text x="290" y="129" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">1.0 Aurora</text>
  <text x="290" y="145" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">Engine</text>

  <rect x="425" y="42" width="166" height="54" fill="#090d16" stroke="#34d399" stroke-width="2"/>
  <text x="508" y="68" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">D1: Local 6-Way Vol</text>
  <text x="508" y="84" fill="#6ee7b7" font-size="9.5" text-anchor="middle">RPO = 0 Multi-AZ</text>

  <circle cx="508" cy="196" r="46" fill="#1e293b" stroke="#fbbf24" stroke-width="2.2"/>
  <text x="508" y="191" fill="#f8fafc" font-size="10.5" font-weight="700" text-anchor="middle">2.0 Storage</text>
  <text x="508" y="207" fill="#f8fafc" font-size="10.5" font-weight="700" text-anchor="middle">Replication</text>

  <rect x="668" y="42" width="174" height="54" fill="#090d16" stroke="#f472b6" stroke-width="2"/>
  <text x="755" y="68" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">D2: Redshift Zero-ETL</text>
  <text x="755" y="84" fill="#fbcfe8" font-size="9.5" text-anchor="middle">Near Real-Time BI</text>

  <rect x="668" y="168" width="174" height="54" fill="#090d16" stroke="#38bdf8" stroke-width="2"/>
  <text x="755" y="194" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">D3: eu-west-1 Global</text>
  <text x="755" y="210" fill="#bae6fd" font-size="9.5" text-anchor="middle">RPO &lt; 1s · Read Local</text>

  <line x1="170" y1="134" x2="236" y2="134" stroke="#34d399" stroke-width="2" marker-end="url(#arr-ad)"/>
  <path d="M335,108 L421,69" fill="none" stroke="#34d399" stroke-width="2" marker-end="url(#arr-ad)"/>
  <path d="M335,160 L458,196" fill="none" stroke="#fbbf24" stroke-width="2" marker-end="url(#arr-ad)"/>
  <line x1="591" y1="69" x2="664" y2="69" stroke="#f472b6" stroke-width="2" marker-end="url(#arr-ad)"/>
  <line x1="554" y1="196" x2="664" y2="196" stroke="#38bdf8" stroke-width="2" marker-end="url(#arr-ad)"/>
</svg>"""
    },
    {
        "id": "aws_arch",
        "title": "AWS Solution Architecture",
        "short_title": "AWS Architecture",
        "subtitle": "Well-Architected 6 Pillars, Multi-Account VPC, Cell Isolation & DR",
        "badge": "Module 04 · Cloud Infrastructure Tier",
        "color": "#f472b6",
        "fresh_grad_primer": (
            "A junior engineer deploys one EC2 instance in one public subnet and calls it a day. A **Solution Architect** designs for "
            "**blast-radius containment, zero-trust networking, predictable cost, and automated recovery when an entire Region or AZ goes dark**. "
            "Every AWS decision maps to the **6 Pillars of the AWS Well-Architected Framework**: Operational Excellence, Security, Reliability, "
            "Performance Efficiency, Cost Optimization, and Sustainability. At enterprise scale, you isolate workloads into separate AWS Accounts "
            "(AWS Organizations + SCPs), connect VPCs privately via Transit Gateway / PrivateLink (never public internet!), and decouple spikes "
            "with SQS/EventBridge."
        ),
        "interview_roadmap": [
            {"level": "Level 1 · CS Grad", "focus": "VPC, Public vs Private subnets, NAT Gateway, ALB vs NLB, Route 53, IAM roles vs users, S3 & CloudFront."},
            {"level": "Level 2 · Senior", "focus": "Multi-AZ vs Multi-Region DR (Backup, Pilot Light, Warm Standby, Active-Active), SQS/SNS/EventBridge, ECS Fargate vs Lambda vs EKS."},
            {"level": "Level 3 · 20-Yr Principal", "focus": "Control Tower multi-account Landing Zone, Transit Gateway vs PrivateLink IPv4 overlap, Cell-Based Architecture & Shuffle Sharding, KMS CMK rotation & FinOps."}
        ],
        "videos": [
            {
                "youtube_id": "Pd5p-fzwsLA",
                "title": "AWS re:Invent 2024 — Design Well-Architected Networks on AWS (NET202)",
                "channel": "AWS Events Official",
                "duration": "Official re:Invent",
                "synopsis": (
                    "Official AWS networking deep dive on designing resilient, secure multi-AZ and multi-Region VPC architectures, "
                    "Transit Gateway hub-and-spoke routing, PrivateLink service exposure, and eliminating single points of failure."
                ),
                "takeaways": [
                    "Use VPC Gateway Endpoints (free!) for S3 & DynamoDB to bypass NAT Gateway data-processing fees.",
                    "Prefer AWS PrivateLink for cross-VPC/cross-account SaaS exposure when CIDR ranges overlap."
                ]
            },
            {
                "youtube_id": "jtjEWlGkwjQ",
                "title": "AWS re:Invent 2024 — Are You Well-Architected? (TNC206)",
                "channel": "AWS Events Official",
                "duration": "Official re:Invent",
                "synopsis": (
                    "Official AWS Well-Architected Framework session demonstrating how Principal Architects evaluate trade-offs "
                    "across the 6 pillars (Reliability, Security, Cost, Performance, Ops, Sustainability) using the Well-Architected Tool."
                ),
                "takeaways": [
                    "Design for failure using cellular architectures and shuffle sharding to bound noisy-neighbor blast radius.",
                    "Automate compliance guardrails via AWS Organizations SCPs and AWS Config."
                ]
            }
        ],
        "cheat_sheet": [
            {
                "heading": "DR Strategies: RPO / RTO / Cost Ladder",
                "summary": "Memorize the exact RPO/RTO trade-off table for every AWS Architect interview.",
                "points": [
                    "Backup & Restore (RPO hours, RTO hours, $): Cross-region snapshots/S3 CRR.",
                    "Pilot Light (RPO mins, RTO 10s of mins, $$): Core DB (Aurora Global) replicated live; compute scaled from 0 on failover.",
                    "Warm Standby (RPO secs, RTO mins, $$$): Scaled-down active copy running in DR region; auto-scales up on Route 53 failover.",
                    "Multi-Site Active-Active (RPO ~0, RTO <1s, $$$$): DynamoDB Global Tables / Aurora Global + Route 53 latency/health routing."
                ]
            },
            {
                "heading": "Networking & FinOps Traps (20-Yr Principal Gold)",
                "summary": "Avoid the silent bills and CIDR dead-ends.",
                "points": [
                    "NAT Gateway Trap: Routing S3/DynamoDB/ECR traffic through NAT GW costs $0.045/GB + hourly fee! Always attach S3/DDB Gateway Endpoints + Interface Endpoints where justified.",
                    "Cross-AZ Data Transfer ($0.01/GB each way = $0.02/GB): Use ALB cross-zone carefully, Topology Aware Routing in EKS, and local AZ caching.",
                    "Overlapping CIDRs across acquired companies? Transit Gateway routing breaks; use **AWS PrivateLink** or NAT-on-TGW.",
                    "ALB (L7 HTTP/gRPC/Cognito/WAF) vs NLB (L4 ultra-low latency, static IP, millions RPS, preserves source IP)."
                ]
            }
        ],
        "image": "/static/images/dfd_level1_dataflow.png",
        "flowchart_title": "AWS Multi-Account Zero-Trust & DR Failover Flowchart",
        "flowchart_svg": """<svg viewBox="0 0 880 330" class="arch-svg" xmlns="http://www.w3.org/2000/svg">
  <defs><marker id="arr-w" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#f472b6"/></marker></defs>
  <rect x="14" y="14" width="852" height="302" rx="14" fill="#0b1222" stroke="#1e293b" stroke-width="1.5"/>
  <rect x="34" y="124" width="150" height="66" rx="10" fill="#500724" stroke="#f472b6" stroke-width="2"/>
  <text x="109" y="151" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">Route 53 + Shield</text>
  <text x="109" y="169" fill="#fbcfe8" font-size="10" text-anchor="middle">Health Check &amp; DNS</text>

  <polygon points="295,102 375,157 295,212 215,157" fill="#1e293b" stroke="#38bdf8" stroke-width="2"/>
  <text x="295" y="153" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">Primary</text>
  <text x="295" y="168" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">Healthy?</text>

  <rect x="424" y="38" width="204" height="72" rx="10" fill="#064e3b" stroke="#34d399" stroke-width="2"/>
  <text x="526" y="65" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">Region A: Cell 1..N (VPC)</text>
  <text x="526" y="83" fill="#a7f3d0" font-size="10" text-anchor="middle">WAF -> ALB -> ECS/Lambda</text>
  <text x="526" y="98" fill="#6ee7b7" font-size="9.5" text-anchor="middle">PrivateLink + S3 GW Endpoint</text>

  <rect x="424" y="206" width="204" height="72" rx="10" fill="#451a03" stroke="#fbbf24" stroke-width="2"/>
  <text x="526" y="233" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">Region B: Warm Standby</text>
  <text x="526" y="251" fill="#fde68a" font-size="10" text-anchor="middle">Promote Aurora Global (&lt;1m)</text>
  <text x="526" y="266" fill="#fcd34d" font-size="9.5" text-anchor="middle">Scale ECS Tasks via ASG</text>

  <rect x="676" y="122" width="166" height="70" rx="10" fill="#1e1b4b" stroke="#818cf8" stroke-width="2"/>
  <text x="759" y="151" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">Org SCP + KMS</text>
  <text x="759" y="169" fill="#c7d2fe" font-size="10" text-anchor="middle">CloudTrail + GuardDuty</text>

  <line x1="184" y1="157" x2="212" y2="157" stroke="#f472b6" stroke-width="2" marker-end="url(#arr-w)"/>
  <path d="M295,102 L295,74 L420,74" fill="none" stroke="#34d399" stroke-width="2" marker-end="url(#arr-w)"/>
  <text x="352" y="65" fill="#34d399" font-size="10" font-weight="700">YES (Active)</text>
  <path d="M295,212 L295,242 L420,242" fill="none" stroke="#fbbf24" stroke-width="2" marker-end="url(#arr-w)"/>
  <text x="352" y="259" fill="#fbbf24" font-size="10" font-weight="700">NO (Failover)</text>
  <path d="M628,74 L759,74 L759,118" fill="none" stroke="#818cf8" stroke-width="2" marker-end="url(#arr-w)"/>
  <path d="M628,242 L759,242 L759,196" fill="none" stroke="#818cf8" stroke-width="2" marker-end="url(#arr-w)"/>
</svg>""",
        "dfd_title": "AWS VPC & Event-Driven Security Data Flow Diagram (DFD)",
        "dfd_svg": """<svg viewBox="0 0 880 280" class="arch-svg" xmlns="http://www.w3.org/2000/svg">
  <defs><marker id="arr-wd" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#f472b6"/></marker></defs>
  <rect x="14" y="14" width="852" height="252" rx="14" fill="#0b1222" stroke="#1e293b" stroke-width="1.5"/>
  <rect x="34" y="102" width="136" height="64" rx="6" fill="#0f172a" stroke="#38bdf8" stroke-width="2"/>
  <text x="102" y="130" fill="#f8fafc" font-size="12" font-weight="700" text-anchor="middle">E1: Clients</text>
  <text x="102" y="148" fill="#94a3b8" font-size="10" text-anchor="middle">Global Traffic</text>

  <circle cx="290" cy="134" r="50" fill="#1e293b" stroke="#f472b6" stroke-width="2.2"/>
  <text x="290" y="129" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">1.0 WAF &amp;</text>
  <text x="290" y="145" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">Edge Filter</text>

  <circle cx="495" cy="134" r="50" fill="#1e293b" stroke="#818cf8" stroke-width="2.2"/>
  <text x="495" y="129" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">2.0 Event</text>
  <text x="495" y="145" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">Bus (SQS)</text>

  <rect x="665" y="42" width="175" height="54" fill="#090d16" stroke="#34d399" stroke-width="2"/>
  <text x="752" y="68" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">D1: Private Microsvc</text>
  <text x="752" y="84" fill="#6ee7b7" font-size="9.5" text-anchor="middle">KMS + IAM Least Priv</text>

  <rect x="665" y="170" width="175" height="54" fill="#090d16" stroke="#fbbf24" stroke-width="2"/>
  <text x="752" y="196" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">D2: DLQ + S3 Audit</text>
  <text x="752" y="212" fill="#fde68a" font-size="9.5" text-anchor="middle">CloudTrail Immutable</text>

  <line x1="170" y1="134" x2="236" y2="134" stroke="#f472b6" stroke-width="2" marker-end="url(#arr-wd)"/>
  <line x1="340" y1="134" x2="441" y2="134" stroke="#818cf8" stroke-width="2" marker-end="url(#arr-wd)"/>
  <path d="M540,108 L661,69" fill="none" stroke="#34d399" stroke-width="2" marker-end="url(#arr-wd)"/>
  <path d="M540,160 L661,197" fill="none" stroke="#fbbf24" stroke-width="2" marker-end="url(#arr-wd)"/>
</svg>"""
    },
    {
        "id": "databricks_storage",
        "title": "Databricks Lakehouse & AWS Storage Integration",
        "short_title": "Databricks & Storage",
        "subtitle": "Delta Lake, Unity Catalog, Auto Loader & S3/EFS/EBS/FSx Matrix",
        "badge": "Module 05 · Lakehouse & Storage Tier",
        "color": "#fbbf24",
        "fresh_grad_primer": (
            "Historically, companies had two disconnected worlds: **Data Lakes** (cheap S3 object storage, chaotic schemas, no ACID transactions) "
            "and **Data Warehouses** (expensive, structured SQL, no unstructured/ML support). **Databricks Lakehouse** unifies both directly on top "
            "of Amazon S3 using **Delta Lake** (Parquet files + an ACID `_delta_log` JSON/checkpoint transaction log). **Unity Catalog** governs every "
            "table, file, ML model, and lineage graph across workspaces using IAM Storage Credentials. Meanwhile, as an AWS Architect, you must pick the "
            "right storage primitive: **S3** (Object/Lakehouse), **EBS** (Single-AZ Block), **EFS** (Multi-AZ Shared POSIX), or **FSx for Lustre** (Sub-ms HPC/ML)."
        ),
        "interview_roadmap": [
            {"level": "Level 1 · CS Grad", "focus": "S3 Object vs EBS Block vs EFS File, S3 storage classes, Parquet columnar format, Bronze/Silver/Gold Medallion architecture."},
            {"level": "Level 2 · Senior", "focus": "Delta Lake `_delta_log`, Time Travel, `OPTIMIZE` + Z-Order vs Liquid Clustering, Auto Loader (`cloudFiles`), Unity Catalog External Locations."},
            {"level": "Level 3 · 20-Yr Principal", "focus": "S3 3,500 PUT / 5,500 GET per prefix scaling, S3 Express One Zone, Cross-Account SSE-KMS grants, Photon + Deletion Vectors, Delta Sharing & FSx Lustre ML pipelines."}
        ],
        "videos": [
            {
                "youtube_id": "PftRBoqjhZM",
                "title": "What is Delta Lake? — Official Databricks Lakehouse Architecture",
                "channel": "Databricks Official",
                "duration": "Official Overview",
                "synopsis": (
                    "Official Databricks explanation of Delta Lake's ACID transaction log over cloud object storage, "
                    "schema enforcement/evolution, unified batch + streaming, and Time Travel rollback."
                ),
                "takeaways": [
                    "Delta Lake guarantees ACID isolation on S3 via optimistic concurrency control in `_delta_log`.",
                    "Liquid Clustering replaces rigid Hive partitioning + Z-Ordering with incremental, skew-resistant clustering."
                ]
            },
            {
                "youtube_id": "1ZSf9iU7X0o",
                "title": "Unity Catalog Overview — Unified Governance for Data & AI",
                "channel": "Databricks Official",
                "duration": "Official Overview",
                "synopsis": (
                    "Official Databricks walkthrough of Unity Catalog: three-level namespace (`catalog.schema.table`), "
                    "column-level lineage, fine-grained row/column RBAC, and secure AWS S3 Storage Credentials."
                ),
                "takeaways": [
                    "Unity Catalog separates AWS IAM Role credentials (Storage Credentials) from External Locations & table ACLs.",
                    "Enables zero-copy open Delta Sharing across organizations without duplicating S3 petabytes."
                ]
            },
            {
                "youtube_id": "NXehLy7IiPM",
                "title": "AWS re:Invent 2024 — Dive Deep on Amazon S3 (STG302)",
                "channel": "AWS Events Official",
                "duration": "Official re:Invent",
                "synopsis": (
                    "Official AWS engineering deep dive into S3 strong read-after-write consistency, 11 9s durability, "
                    "prefix scaling, S3 Express One Zone single-digit ms latency, and S3 Tables (Iceberg/Lakehouse optimization)."
                ),
                "takeaways": [
                    "S3 supports 3,500 PUT and 5,500 GET/HEAD requests per second per partitioned prefix automatically.",
                    "Multipart upload + S3 Transfer Acceleration + Gateway VPC Endpoints maximize Databricks & FastAPI throughput."
                ]
            },
            {
                "youtube_id": "S4swTRi1i0w",
                "title": "AWS re:Invent 2025 — Deep Dive on Amazon S3 & S3 Tables (STG407)",
                "channel": "AWS Events Official",
                "duration": "Official re:Invent",
                "synopsis": (
                    "Covers next-gen S3 architectures: S3 Tables, S3 Metadata, S3 Vectors for AI, and automated compaction/tiering "
                    "for petabyte-scale lakehouses."
                ),
                "takeaways": [
                    "Use S3 Intelligent-Tiering for unpredictable analytics access patterns with zero retrieval fees.",
                    "Combine S3 Object Lock (WORM) + Versioning + Cross-Region Replication for ransomware-proof compliance."
                ]
            }
        ],
        "cheat_sheet": [
            {
                "heading": "Databricks Delta Lake & Unity Catalog Mastery",
                "summary": "Core optimizations that turn slow Spark jobs into sub-second Lakehouse queries.",
                "points": [
                    "Auto Loader (`cloudFiles`) in File Notification Mode (SQS + SNS) scales to millions of S3 files/hour without expensive `S3 ListObjectsV2` scans.",
                    "Deletion Vectors (Merge-on-Read) make `MERGE`/`UPDATE`/`DELETE` up to 10x faster by marking deleted rows instead of rewriting entire Parquet files.",
                    "Liquid Clustering (`CLUSTER BY (...)`) adapts automatically as query filters evolve — prefer it over static `PARTITIONED BY` on high-cardinality columns.",
                    "Unity Catalog Cross-Account Access: Databricks Control Plane assumes an AWS IAM Role (External ID) -> accesses S3 bucket + SSE-KMS key (`kms:Decrypt`, `kms:GenerateDataKey`)."
                ],
                "code": "-- Modern Databricks Delta Table with Liquid Clustering & Deletion Vectors\nCREATE TABLE prod.finance.ledger_silver (\n  txn_id STRING, account_id BIGINT, event_ts TIMESTAMP, amount DECIMAL(18,2)\n) USING DELTA\nCLUSTER BY (account_id, event_ts)\nTBLPROPERTIES ('delta.enableDeletionVectors' = 'true');"
            },
            {
                "heading": "AWS Storage Decision Matrix (S3 vs EBS vs EFS vs FSx)",
                "summary": "Pick the exact storage service in 5 seconds during an architecture interview.",
                "points": [
                    "Amazon S3: Unlimited object lake, 11 9s durability, strong consistency, Gateway VPC Endpoint (free!). Use S3 Express One Zone for <10ms ML/shuffle.",
                    "Amazon EBS (`gp3` / `io2 Block Express`): Single-AZ raw block device for EC2/self-managed DBs; `gp3` decouples IOPS (3,000-16,000) & throughput from GiB size.",
                    "Amazon EFS: Multi-AZ serverless NFSv4 POSIX file system for shared ECS/EKS pods, CMS assets, or ML notebooks.",
                    "Amazon FSx for Lustre: Parallel POSIX file system delivering 100s GB/s synced bi-directionally with S3 for distributed PyTorch/GPU training."
                ]
            }
        ],
        "image": "/static/images/aws_storage_databricks_matrix.png",
        "flowchart_title": "Databricks Medallion & S3 Auto Loader Integration Flowchart",
        "flowchart_svg": """<svg viewBox="0 0 880 330" class="arch-svg" xmlns="http://www.w3.org/2000/svg">
  <defs><marker id="arr-db" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#fbbf24"/></marker></defs>
  <rect x="14" y="14" width="852" height="302" rx="14" fill="#0b1222" stroke="#1e293b" stroke-width="1.5"/>
  <rect x="34" y="122" width="142" height="68" rx="10" fill="#451a03" stroke="#fbbf24" stroke-width="2"/>
  <text x="105" y="150" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">S3 Raw Bucket</text>
  <text x="105" y="168" fill="#fde68a" font-size="10" text-anchor="middle">SNS -> SQS File Events</text>

  <rect x="210" y="122" width="142" height="68" rx="10" fill="#78350f" stroke="#f59e0b" stroke-width="2"/>
  <text x="281" y="150" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">Auto Loader</text>
  <text x="281" y="168" fill="#fde68a" font-size="10" text-anchor="middle">Bronze Raw Delta</text>

  <rect x="386" y="122" width="146" height="68" rx="10" fill="#1e293b" stroke="#38bdf8" stroke-width="2"/>
  <text x="459" y="150" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">Silver Curated</text>
  <text x="459" y="168" fill="#93c5fd" font-size="10" text-anchor="middle">Dedup + Liquid Cluster</text>

  <rect x="566" y="48" width="150" height="66" rx="10" fill="#064e3b" stroke="#34d399" stroke-width="2"/>
  <text x="641" y="75" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">Gold BI Tables</text>
  <text x="641" y="93" fill="#a7f3d0" font-size="10" text-anchor="middle">Photon SQL Warehouse</text>

  <rect x="566" y="198" width="150" height="66" rx="10" fill="#312e81" stroke="#818cf8" stroke-width="2"/>
  <text x="641" y="225" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">Vector Search / ML</text>
  <text x="641" y="243" fill="#c7d2fe" font-size="10" text-anchor="middle">FSx Lustre + FastAPI</text>

  <rect x="748" y="48" width="98" height="216" rx="10" fill="#500724" stroke="#f472b6" stroke-width="2"/>
  <text x="797" y="140" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">Unity</text>
  <text x="797" y="157" fill="#f8fafc" font-size="11.5" font-weight="700" text-anchor="middle">Catalog</text>
  <text x="797" y="177" fill="#fbcfe8" font-size="9.5" text-anchor="middle">IAM + KMS</text>
  <text x="797" y="193" fill="#fbcfe8" font-size="9.5" text-anchor="middle">Lineage</text>

  <line x1="176" y1="156" x2="206" y2="156" stroke="#fbbf24" stroke-width="2" marker-end="url(#arr-db)"/>
  <line x1="352" y1="156" x2="382" y2="156" stroke="#fbbf24" stroke-width="2" marker-end="url(#arr-db)"/>
  <path d="M532,140 L562,81" fill="none" stroke="#34d399" stroke-width="2" marker-end="url(#arr-db)"/>
  <path d="M532,172 L562,231" fill="none" stroke="#818cf8" stroke-width="2" marker-end="url(#arr-db)"/>
  <line x1="716" y1="81" x2="744" y2="81" stroke="#f472b6" stroke-width="2" marker-end="url(#arr-db)"/>
  <line x1="716" y1="231" x2="744" y2="231" stroke="#f472b6" stroke-width="2" marker-end="url(#arr-db)"/>
</svg>""",
        "dfd_title": "Unity Catalog & S3 Lakehouse Data Flow Diagram (DFD)",
        "dfd_svg": """<svg viewBox="0 0 880 280" class="arch-svg" xmlns="http://www.w3.org/2000/svg">
  <defs><marker id="arr-dbd" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#fbbf24"/></marker></defs>
  <rect x="14" y="14" width="852" height="252" rx="14" fill="#0b1222" stroke="#1e293b" stroke-width="1.5"/>
  <rect x="34" y="102" width="136" height="64" rx="6" fill="#0f172a" stroke="#38bdf8" stroke-width="2"/>
  <text x="102" y="130" fill="#f8fafc" font-size="12" font-weight="700" text-anchor="middle">E1: Producers</text>
  <text x="102" y="148" fill="#94a3b8" font-size="10" text-anchor="middle">DMS / Kinesis / S3</text>

  <circle cx="290" cy="134" r="50" fill="#1e293b" stroke="#fbbf24" stroke-width="2.2"/>
  <text x="290" y="129" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">1.0 Unity</text>
  <text x="290" y="145" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">ACL Check</text>

  <circle cx="495" cy="134" r="50" fill="#1e293b" stroke="#34d399" stroke-width="2.2"/>
  <text x="495" y="129" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">2.0 Photon</text>
  <text x="495" y="145" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">Delta Engine</text>

  <rect x="665" y="42" width="175" height="54" fill="#090d16" stroke="#fbbf24" stroke-width="2"/>
  <text x="752" y="68" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">D1: S3 Delta + _delta_log</text>
  <text x="752" y="84" fill="#fde68a" font-size="9.5" text-anchor="middle">SSE-KMS Encrypted</text>

  <rect x="665" y="170" width="175" height="54" fill="#090d16" stroke="#818cf8" stroke-width="2"/>
  <text x="752" y="196" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">D2: Delta Sharing / API</text>
  <text x="752" y="212" fill="#c7d2fe" font-size="9.5" text-anchor="middle">Zero-Copy Presigned URLs</text>

  <line x1="170" y1="134" x2="236" y2="134" stroke="#fbbf24" stroke-width="2" marker-end="url(#arr-dbd)"/>
  <line x1="340" y1="134" x2="441" y2="134" stroke="#34d399" stroke-width="2" marker-end="url(#arr-dbd)"/>
  <path d="M540,108 L661,69" fill="none" stroke="#fbbf24" stroke-width="2" marker-end="url(#arr-dbd)"/>
  <path d="M540,160 L661,197" fill="none" stroke="#818cf8" stroke-width="2" marker-end="url(#arr-dbd)"/>
</svg>"""
    }
]
