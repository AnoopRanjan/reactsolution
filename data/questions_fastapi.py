"""50 Principal Solution Architect scenario-based interview questions for Python & FastAPI."""

QUESTIONS: list[dict] = [
    {
        "id": "FASTAPI-01",
        "section": "fastapi",
        "number": 1,
        "title": "ASGI vs WSGI & Kubernetes Worker Topology Under CPU Throttling",
        "domain_tag": "Runtime & Concurrency",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "You migrated a high-throughput B2B API gateway (8,000 RPS peak, 95% I/O-bound downstream "
            "calls with p50=18ms) from Flask+Gunicorn (sync WSGI) to FastAPI+Gunicorn+UvicornWorker "
            "on EKS. Each pod has `requests.cpu=1000m`, `limits.cpu=1000m`, `memory=2Gi`, and runs "
            "with `--workers 4` (`WEB_CONCURRENCY=4`). During traffic spikes, pods stay at 45% average "
            "CPU, yet p99 latency jumps from 45ms to 1,400ms and Kubernetes CFS throttling hits 68% "
            "of periods (`nr_throttled`). What is the root cause and optimal production topology?"
        ),
        "options": [
            "Switch back to sync Gunicorn WSGI with `--worker-class gevent --worker-connections 1000` because ASGI adds per-request coroutine scheduling overhead.",
            "Increase `--workers` from 4 to 16 per pod so Uvicorn has more event loops to absorb queued connections during spikes.",
            "Run 1 Uvicorn process per container (`--workers 1`), remove/raise CFS CPU `limits` (or align 1 worker per guaranteed vCPU), and scale horizontally via HPA on concurrency/latency.",
            "Set `UVICORN_LOOP=asyncio` and disable `httptools` so each worker yields more frequently to the Linux CFS scheduler."
        ],
        "correct_index": 2,
        "architect_answer": (
            "A single Uvicorn `uvloop` event loop can multiplex thousands of concurrent I/O-bound coroutines "
            "on 1 core. Running 4 separate Gunicorn worker processes inside a container capped at `1000m` "
            "(100ms CPU quota per 100ms CFS period across ALL processes/threads in the cgroup) means 4 Python "
            "processes + their AnyIO threadpools compete for a single core's 100ms budget. When 4 workers burst "
            "simultaneously for 25ms, the entire cgroup exhausts its 100ms CFS quota and is hard-throttled "
            "for the remaining 75ms - directly inflating p99 by multiples of the 100ms CFS period even when "
            "average CPU looks low (45%). Running 1 Uvicorn process per pod (`--workers 1`) eliminates "
            "intra-pod worker competition, reduces baseline memory (no duplicate Python/OpenAPI/Pydantic "
            "heaps), delegates process supervision to Kubernetes, and removing tight CFS CPU limits (or "
            "sizing 1 worker = 1 full vCPU) eliminates CFS throttling spikes. Option A trades ASGI clarity "
            "for monkey-patched gevent fragility; Option B worsens CFS starvation 4x; Option D only makes "
            "parsing/looping slower."
        ),
        "tradeoffs": (
            "1-process-per-pod increases pod count in Kubernetes (more ENI/IP consumption and DaemonSet/"
            "sidecar overhead if using Istio/Envoy per pod). If sidecar overhead is large, use larger pods "
            "(e.g., `4000m` CPU request) with Gunicorn managing 4 `UvicornWorker` processes (1 per vCPU) "
            "and avoid strict CFS `limits`."
        ),
        "followup_probe": (
            "If your cluster enforces strict CPU `limits` via an OPA Gatekeeper policy, how would you tune "
            "kubelet `cpuCFSQuotaPeriod` or pod sizing to prevent 100ms tail-latency stalls?"
        ),
    },
    {
        "id": "FASTAPI-02",
        "section": "fastapi",
        "number": 2,
        "title": "Silent Event Loop Blocking in Async Endpoints",
        "domain_tag": "Asyncio Internals",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A FastAPI service handling 1,200 RPS (SLA: p99 < 120ms) exposes `/healthz`, `/orders`, and a "
            "new `/invoices/sign` endpoint (`async def`). Whenever 10 clients/sec hit `/invoices/sign`, "
            "which uses `boto3` to fetch a KMS key and `cryptography` RSA-4096 signing, `/healthz` fails "
            "Kubernetes liveness probes (timeout 1s) and `/orders` p99 explodes to 3.8s across all clients, "
            "even though CPU is only 22% on an 8-vCPU node with 2 workers."
        ),
        "options": [
            "Increase Uvicorn `--backlog` from 2048 to 8192 and raise `--timeout-keep-alive` so `/healthz` connections aren't dropped.",
            "Replace `boto3` with `aioboto3`/async KMS, offload blocking RSA signing to a bounded `ThreadPoolExecutor`/`ProcessPoolExecutor` (or make non-async handlers `def`), and alert on event-loop lag.",
            "Wrap the `boto3` call in `asyncio.create_task()` inside `async def sign_invoice()` so it runs concurrently on the event loop.",
            "Enable `asyncio.set_event_loop_policy(uvloop.EventLoopPolicy())` because `uvloop` automatically preempts synchronous C-extension and `boto3` calls."
        ],
        "correct_index": 1,
        "architect_answer": (
            "`async def` routes execute directly on the single-threaded event loop of each worker. Calling "
            "synchronous `boto3` (which uses `botocore`/`urllib3` blocking sockets) blocks the entire worker "
            "thread for 80-300ms per network round-trip, starving `/healthz` and `/orders` coroutines queued "
            "on the same loop. RSA-4096 signing also holds CPU inside OpenSSL C-bindings. Wrapping `boto3` "
            "in `asyncio.create_task()` (Option C) does nothing - coroutines only yield at `await` points, "
            "never inside blocking sync functions. `uvloop` (Option D) is cooperative, not preemptive. "
            "Option A masks symptoms and increases queue latency. Making I/O genuinely async (`aioboto3`), "
            "offloading CPU crypto to a bounded thread/process pool (OpenSSL releases the GIL during RSA "
            "math, though a ProcessPool or dedicated signing service prevents CPU starvation on API pods), "
            "and instrumenting event-loop lag (`loop.time()` drift metric) resolves the stall."
        ),
        "tradeoffs": (
            "Running RSA-4096 in a threadpool frees the event loop for `/healthz`, but high concurrency still "
            "saturates CPU cores on the API pod. Moving heavy signing to a separate worker service or "
            "ProcessPool protects HTTP latency SLAs."
        ),
        "followup_probe": (
            "How would you implement an automated CI check or ASGI middleware detector that catches any "
            "endpoint blocking the event loop for more than 15ms during load tests?"
        ),
    },
    {
        "id": "FASTAPI-03",
        "section": "fastapi",
        "number": 3,
        "title": "AnyIO Threadpool Starvation From Synchronous Dependencies",
        "domain_tag": "Threadpool Tuning",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Your FastAPI application uses synchronous `def` endpoints for legacy SOAP/ERP integration "
            "(average latency 600ms via `zeep`/`requests`) alongside fast `async def` endpoints. Under "
            "normal load (30 RPS to ERP), everything works. At 80 RPS to ERP, NOT ONLY do ERP endpoints "
            "queue up to 12 seconds, but unrelated `async def` endpoints that use `UploadFile.read()` or "
            "`run_in_threadpool` for Jinja2/file I/O also freeze at 12+ seconds, while CPU sits at 8%."
        ),
        "options": [
            "Convert all `def` endpoints to `async def` without changing `zeep`/`requests` so they bypass the AnyIO threadpool limit.",
            "Increase Uvicorn `--limit-concurrency` to 10000 so FastAPI accepts more simultaneous requests into the threadpool.",
            "Pin `PYTHONASYNCIO_DEBUG=1` to force AnyIO to dynamically spawn unlimited OS threads on demand.",
            "Bulkhead slow ERP sync calls behind a dedicated `anyio.CapacityLimiter` / bounded `ThreadPoolExecutor` with strict timeouts, and tune `anyio.to_thread.current_default_thread_limiter().total_tokens` carefully."
        ],
        "correct_index": 3,
        "architect_answer": (
            "FastAPI runs every sync `def` route, sync `Depends()`, and `UploadFile` disk-spool operation "
            "on AnyIO's default threadpool, whose `CapacityLimiter` defaults to 40 tokens per worker. At "
            "80 RPS * 0.6s = 48 concurrent ERP calls needed (Little's Law), all 40 threads are occupied, "
            "starving `UploadFile` and every other threadpool-backed operation across the worker. Option A "
            "is catastrophic: moving blocking `zeep` into `async def` freezes the entire event loop. Option "
            "B only affects HTTP connection limits, not AnyIO's 40-token limiter. Option C is false; debug "
            "mode does not uncap threads. The Principal solution is bulkheading: assign a dedicated "
            "`anyio.CapacityLimiter` (e.g., 25 tokens) or isolated `ThreadPoolExecutor` specifically for the "
            "slow ERP client with strict connect/read timeouts, raise the global AnyIO limiter modestly if "
            "needed, and fail-fast with `503` when the ERP bulkhead saturates so core routes stay healthy."
        ),
        "tradeoffs": (
            "Increasing AnyIO threads from 40 to 200 helps for pure blocking socket I/O (which releases the "
            "GIL), but increases thread stack RSS and worsens GIL contention if threads run Python bytecode. "
            "Bulkheading with separate limiters gives predictable isolation."
        ),
        "followup_probe": (
            "Using Little's Law, if the ERP SLA allows 2s timeouts and you run 4 workers, what happens to "
            "your ERP backend connection pool if you blindly set `total_tokens=250` per worker?"
        ),
    },
    {
        "id": "FASTAPI-04",
        "section": "fastapi",
        "number": 4,
        "title": "CPU-Bound Workloads, GIL Contention & Multiprocessing Memory Explosion",
        "domain_tag": "GIL & Compute Offloading",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An internal analytics API built on FastAPI loads a 1.4GB scikit-learn/XGBoost model artifact "
            "at startup and runs synchronous `predict_proba` (25ms pure Python/NumPy pre-processing + "
            "inference) on incoming batches. A senior engineer put `ProcessPoolExecutor(max_workers=8)` "
            "inside each of the 4 Gunicorn Uvicorn workers inside a 16GB RAM pod. Within 10 minutes of "
            "traffic, Kubernetes OOMKills the pod (Exit 137) and p95 latency oscillates wildly."
        ),
        "options": [
            "Remove nested `ProcessPoolExecutor` inside multi-worker Gunicorn; decouple inference into a dedicated model-serving tier (e.g., ONNX Runtime/Triton or Ray/Celery pods with `OMP_NUM_THREADS=1`) called asynchronously, or run 1 gateway worker + bounded process pool sized to physical cores.",
            "Switch `ProcessPoolExecutor` to `ThreadPoolExecutor(max_workers=16)` because NumPy and scikit-learn release the GIL for 100% of preprocessing and JSON parsing.",
            "Set `multiprocessing.set_start_method('spawn')` inside the 4 Gunicorn workers so each child process lazily loads only the weights it uses.",
            "Use `gunicorn --preload` with 32 Uvicorn workers and run `predict_proba` directly inside `async def` to avoid pickle serialization overhead."
        ],
        "correct_index": 0,
        "architect_answer": (
            "4 Gunicorn workers x 8 `ProcessPoolExecutor` children = 32+ processes! On `spawn`, or once "
            "Copy-on-Write pages dirty from Python reference counts (`Py_INCREF` during inference/GC), "
            "32 processes * ~1.4GB easily exceeds 16GB RAM -> OOMKill. Even worse, OpenMP/BLAS inside each "
            "process defaults to spawning `nproc` threads, causing massive thread oversubscription (32 * 8 "
            "= 256 threads thrashing cores). Option B fails because Python preprocessing (dicts, pandas, "
            "Pydantic) holds the GIL. Option C spawns 32 fresh 1.4GB processes immediately on pool warmup, "
            "guaranteeing OOM. Option D blocks each worker's event loop and still creates 32 processes. "
            "Separating the FastAPI I/O gateway from compute (async RPC to ONNX Runtime/Triton or dedicated "
            "worker pods with `OMP_NUM_THREADS=1`), or keeping 1 gateway + bounded process pool equal to "
            "physical cores, eliminates OOM and stabilizes tail latency."
        ),
        "tradeoffs": (
            "Offloading to a dedicated inference service adds 1-3ms network/serialization overhead (gRPC/"
            "Arrow) per call, but allows independent CPU/GPU autoscaling, zero-downtime model swaps, and "
            "protects FastAPI HTTP SLAs from compute spikes."
        ),
        "followup_probe": (
            "Why does Linux Copy-on-Write (COW) still leak memory over hours when sharing a large Python "
            "object tree across forked processes, and how does `gc.freeze()` mitigate it?"
        ),
    },
    {
        "id": "FASTAPI-05",
        "section": "fastapi",
        "number": 5,
        "title": "Intermittent 502 Bad Gateway Behind AWS ALB Due to Keep-Alive Race",
        "domain_tag": "HTTP & Reverse Proxy Tuning",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Your FastAPI service runs behind an AWS Application Load Balancer (ALB) with default idle "
            "timeout = 60s. Under low-to-moderate traffic (50-200 RPS), clients intermittently receive "
            "HTTP 502 Bad Gateway (~0.2% of requests). FastAPI application logs show zero 5xx errors and "
            "zero exceptions for those timestamps, while ALB access logs show `elb_status_code=502` "
            "and `target_status_code=-`."
        ),
        "options": [
            "Lower Uvicorn `--timeout-keep-alive` from 60s to 5s (the default) so Uvicorn recycles idle TCP connections faster than the ALB.",
            "Enable HTTP/2 on Uvicorn directly using `--http h2` so ALB reuses a single multiplexed stream without closing TCP sockets.",
            "Set Uvicorn `--timeout-keep-alive` strictly HIGHER than the ALB idle timeout (e.g., `--timeout-keep-alive 75` when ALB is `60s`), and tune `--backlog 2048`.",
            "Disable HTTP keep-alive in ALB target group attributes so every request opens a fresh 3-way TCP handshake."
        ],
        "correct_index": 2,
        "architect_answer": (
            "`elb_status_code=502` with `target_status_code=-` indicates ALB failed to get a valid HTTP "
            "response from the target due to a premature TCP FIN/RST from Uvicorn. Uvicorn's default "
            "`--timeout-keep-alive` is 5 seconds, whereas AWS ALB's default idle timeout is 60 seconds. "
            "At t=5.000s, Uvicorn closes an idle pooled connection with TCP FIN right as ALB dispatches a "
            "new request onto that exact keep-alive socket; ALB hits a closed/reset socket and returns 502 "
            "to the client. Option A makes the race condition happen every 5 seconds. Option B is invalid "
            "because Uvicorn does not natively terminate HTTP/2 (Hypercorn does, and ALB->target HTTP/2 "
            "still requires aligned timeouts). Option D adds TLS/TCP handshake latency and ephemeral port "
            "exhaustion under load. Setting `--timeout-keep-alive 75` ensures the upstream ALB always "
            "initiates idle connection teardown first."
        ),
        "tradeoffs": (
            "Keeping backend idle sockets open for 75s slightly increases file descriptors (`ulimit -n`) "
            "and per-connection memory (~10-20KB per idle socket in Uvicorn/OS kernel) on FastAPI pods, "
            "which is negligible compared to eliminating 502 races."
        ),
        "followup_probe": (
            "What happens if you place Nginx Ingress Controller in front of Uvicorn AND AWS ALB in front "
            "of Nginx - what keep-alive timeout ordering must hold across all three hops?"
        ),
    },
    {
        "id": "FASTAPI-06",
        "section": "fastapi",
        "number": 6,
        "title": "Gunicorn max_requests Jitter & C-Extension Memory Fragmentation Storms",
        "domain_tag": "Worker Lifecycle & Memory",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A FastAPI document-processing service uses `lxml` and `pandas` inside 8 Gunicorn "
            "`UvicornWorker` processes on 16GB VMs. Over 12 hours, RSS climbs until OOM. To prevent OOMs, "
            "an engineer adds `--max-requests 50000`. Now, every 3 hours, the API suffers a simultaneous "
            "8-second latency cliff and dropped healthchecks across the entire fleet."
        ),
        "options": [
            "Add `--max-requests-jitter 10000` (10-25% of `max-requests`), tune `--graceful-timeout` so workers recycle asynchronously, and address glibc arena fragmentation via `MALLOC_ARENA_MAX=2` or `jemalloc`.",
            "Decrease `--max-requests` to `5000` so workers restart faster and finish rebooting within 1 second.",
            "Set `gc.set_threshold(100, 5, 5)` in `lifespan` so Python's cyclic GC immediately frees all `lxml` C-heap allocations back to the OS.",
            "Replace Gunicorn with `uvicorn --workers 8` because Uvicorn's built-in process manager handles memory defragmentation automatically."
        ],
        "correct_index": 0,
        "architect_answer": (
            "With deterministic `--max-requests 50000` and balanced socket accept across 8 workers, all "
            "8 workers hit their 50,000th request within seconds of each other and recycle simultaneously. "
            "While all 8 workers drain and re-import heavy libraries (`pandas`, `numpy`, `lxml`, OpenAPI "
            "schema), zero workers are ready to serve new connections -> 8-second stall. Option B makes the "
            "thundering-herd outage happen 10x more often. Option C misunderstands `gc`: Python's cyclic GC "
            "does not return fragmented glibc `malloc` arenas or `libxml2` C-heap buffers to the OS, and "
            "aggressive GC increases stop-the-world pauses. Option D is false; Uvicorn's multiprocess mode "
            "lacks `--max-requests` and does not defragment memory. Adding `--max-requests-jitter` staggers "
            "worker restarts so 7 of 8 workers remain hot while 1 recycles, and pairing with `jemalloc` or "
            "`MALLOC_ARENA_MAX=2` directly tackles the underlying C-heap fragmentation."
        ),
        "tradeoffs": (
            "Recycled workers drop local in-memory caches and warm `asyncpg` pools, causing brief cold "
            "spikes for 1/8th of capacity; therefore `max_requests` should be paired with `jemalloc`/"
            "`malloc_trim` investigation rather than set aggressively low."
        ),
        "followup_probe": (
            "Why can using Gunicorn `--preload` with SQLAlchemy `AsyncEngine` or `aioboto3` cause silent "
            "connection errors or deadlocks after `fork()`?"
        ),
    },
    {
        "id": "FASTAPI-07",
        "section": "fastapi",
        "number": 7,
        "title": "Pydantic v2 Validation Bottleneck on Multi-Megabyte JSON Payloads",
        "domain_tag": "Serialization & Validation",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An ingestion endpoint `POST /telemetry/batch` accepts JSON payloads containing 15,000 nested "
            "sensor readings (~4.5 MB per request) validated via a Pydantic v2 `BaseModel` with two "
            "`@field_validator` Python hooks. At just 40 RPS, worker CPU hits 100% and event-loop lag "
            "reaches 950ms because `pydantic_core` + Python validators run synchronously inside `async def`."
        ),
        "options": [
            "Replace `@field_validator` Python hooks with Pydantic v2 Rust constraints (`Annotated[float, Field(ge=0, le=100)]`), parse raw bytes directly via `Model.model_validate_json(await request.body())` to eliminate double parsing, and offload multi-MB batch validation or switch to chunked NDJSON.",
            "Downgrade from Pydantic v2 to Pydantic v1 because v1 uses lazy validation on nested lists.",
            "Add `model_config = ConfigDict(arbitrary_types_allowed=True)` to skip validating nested list elements automatically.",
            "Change the route from `async def` to `def` and keep calling `json.loads()` before `Model(**data)` so FastAPI skips Pydantic."
        ],
        "correct_index": 0,
        "architect_answer": (
            "FastAPI's default JSON body parsing calls `await request.json()` (`json.loads` creating tens "
            "of thousands of intermediate dicts) and then passes those dicts to `model_validate()`, doing "
            "a two-pass parse. Worse, `@field_validator` forces `pydantic_core` (Rust) to cross the PyO3 "
            "boundary into Python 15,000 times per request, holding the GIL and blocking the event loop "
            "for ~200ms+. Option B is 5-20x slower (Pydantic v1 is pure Python). Option C only allows "
            "arbitrary non-Pydantic types, it does not skip validation of typed fields. Option D still "
            "double-parses and loses type validation. Using `model_validate_json(body)` parses JSON and "
            "validates in a single Rust pass inside `pydantic_core` without intermediate Python dicts; "
            "replacing Python validators with `Annotated`/`Field` metadata keeps validation 100% in Rust; "
            "and for 4.5MB payloads, offloading or streaming NDJSON protects event-loop latency."
        ),
        "tradeoffs": (
            "`model_validate_json` inside a custom `Request` dependency bypasses FastAPI's automatic OpenAPI "
            "body schema unless explicitly documented via `openapi_extra` or a thin schema wrapper. Also "
            "`pydantic_core` holds the GIL during `model_validate_json` unless payloads are chunked."
        ),
        "followup_probe": (
            "If the batch endpoint must return per-item validation errors without rejecting the entire "
            "15,000-item batch (partial success 207 Multi-Status), how do you structure Pydantic v2 `TypeAdapter`?"
        ),
    },
    {
        "id": "FASTAPI-08",
        "section": "fastapi",
        "number": 8,
        "title": "Response Serialization Overhead & jsonable_encoder Latency Cliff",
        "domain_tag": "Serialization & Validation",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A catalog endpoint `GET /products/export` fetches 25,000 SQLAlchemy rows in 35ms via "
            "`asyncpg`, but total FastAPI request duration is 680ms. Flamegraphs show 92% of CPU spent "
            "inside `fastapi.encoders.jsonable_encoder` and stdlib `json.dumps` when returning "
            "`list[ProductSchema]`."
        ),
        "options": [
            "Keep `response_model=list[ProductSchema]` and switch `JSONResponse` to `StreamingResponse` yielding `json.dumps(row)` one row at a time.",
            "Enable `GZipMiddleware(minimum_size=500)` so smaller network payloads reduce `jsonable_encoder` work.",
            "Add `from_attributes=True` and `validate_assignment=True` on `ProductSchema` so FastAPI caches serialized JSON strings per object.",
            "Set `response_model=None` (documenting via `responses={200: {'model': list[ProductSchema]}}`), serialize directly with `TypeAdapter(list[ProductSchema]).dump_json(rows)` or `orjson.dumps`, and return `Response(content=..., media_type='application/json')` or `ORJSONResponse`."
        ],
        "correct_index": 3,
        "architect_answer": (
            "When a FastAPI route declares `response_model=list[ProductSchema]` and returns Python "
            "objects or Pydantic models, FastAPI runs `response_model` validation AND `jsonable_encoder` "
            "(which recursively inspects types in pure Python, converts datetimes/UUIDs/Decimals to dicts/"
            "strings) and then runs stdlib `json.dumps`. On 25,000 objects this burns ~600ms of single-"
            "threaded event-loop CPU! Option A still runs stdlib `json.dumps` 25,000 times and keeps "
            "validation overhead if not careful. Option B compresses AFTER serialization, adding even more "
            "CPU. Option C is false (`validate_assignment` adds validation overhead and caches nothing). "
            "Bypassing `jsonable_encoder` via `TypeAdapter.dump_json()` (Rust-backed serialization in "
            "Pydantic v2) or `orjson.dumps()` on trusted DB rows/mappings into `Response` cuts serialization "
            "time by 10-30x while preserving OpenAPI docs via `responses=`."
        ),
        "tradeoffs": (
            "Setting `response_model=None` removes automatic response stripping of extra fields (e.g., "
            "accidental `hashed_password` leaks). Mitigate by selecting explicit columns in SQLAlchemy "
            "or using `TypeAdapter.dump_json` against a strict DTO."
        ),
        "followup_probe": (
            "When `orjson` serializes `Decimal` or SQLAlchemy `Row` objects, it raises `TypeError` by "
            "default; how do you handle `Decimal` precision safely without losing money rounding accuracy?"
        ),
    },
    {
        "id": "FASTAPI-09",
        "section": "fastapi",
        "number": 9,
        "title": "SQLAlchemy 2.0 + asyncpg + PgBouncer Transaction Pooling Failures",
        "domain_tag": "Database & Pooling",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "After scaling your FastAPI fleet to 60 pods (each with `AsyncEngine` `pool_size=10, "
            "max_overflow=10`), you hit PostgreSQL `max_connections=500`. You place PgBouncer in "
            "`pool_mode=transaction` in front of Postgres. Immediately, production endpoints fail with "
            "`asyncpg.exceptions.DuplicatePreparedStatementError: prepared statement '__asyncpg_stmt_1' "
            "already exists` and stale `InvalidCachedStatementError`."
        ),
        "options": [
            "Switch PgBouncer to `pool_mode=session` and set `AsyncEngine` `pool_size=50` per pod.",
            "Replace `asyncpg` with `psycopg2` inside `AsyncEngine` because `psycopg2` uses client-side string interpolation.",
            "Set `connect_args={'statement_cache_size': 0, 'prepared_statement_cache_size': 0}` (or disable prepared statements on `asyncpg`), switch SQLAlchemy `AsyncEngine` to `poolclass=NullPool` (letting PgBouncer pool), and configure `pool_pre_ping` only if retaining a small app pool.",
            "Set `isolation_level='AUTOCOMMIT'` on `create_async_engine` so PgBouncer ignores prepared statements."
        ],
        "correct_index": 2,
        "architect_answer": (
            "`asyncpg` aggressively caches server-side PostgreSQL prepared statements per TCP connection "
            "by default. In PgBouncer `transaction` pooling, consecutive transactions on the same client "
            "connection are multiplexed onto different physical Postgres backend connections, causing "
            "`DuplicatePreparedStatementError` or missing prepared statement errors. Furthermore, maintaining "
            "an application-side `AsyncAdaptedQueuePool` on top of PgBouncer creates double-pooling (60 pods "
            "holding idle PgBouncer client slots). Setting `statement_cache_size=0` (and `prepared_statement_"
            "cache_size=0` in `asyncpg` / SQLAlchemy `connect_args`) disables `asyncpg` statement caching, "
            "and `NullPool` delegates connection pooling cleanly to PgBouncer (using Unix socket/localhost "
            "sidecar or fast intra-AZ TCP). Option A re-exhausts `max_connections` (60 * 50 = 3,000). "
            "Option B crashes (`psycopg2` is sync, not an asyncio driver). Option D breaks multi-statement "
            "transactions and doesn't disable `asyncpg` prepared statements."
        ),
        "tradeoffs": (
            "Disabling `asyncpg` prepared statement caching forfeits ~5-15% query parse-plan reuse latency "
            "on high-frequency simple queries, and `NullPool` adds a TCP/PgBouncer handshake if PgBouncer "
            "isn't a local sidecar. Alternatively, PgBouncer >=1.21 supports `max_prepared_statements` "
            "protocol-level tracking, allowing prepared statements with `statement_cache_size>0` if "
            "PgBouncer version and SQLAlchemy settings are verified."
        ),
        "followup_probe": (
            "If you upgrade to PgBouncer 1.21+ with `max_prepared_statements=100`, why does SQLAlchemy's "
            "`asyncpg` dialect still require unique statement names (`prepared_statement_name_func`)?"
        ),
    },
    {
        "id": "FASTAPI-10",
        "section": "fastapi",
        "number": 10,
        "title": "SQLAlchemy 2.0 AsyncSession MissingGreenlet & Detached Instance Traps",
        "domain_tag": "Database & ORM",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A FastAPI endpoint creates an `Order` via `AsyncSession`, calls `await session.commit()`, "
            "and then returns the ORM object directly as `OrderResponse` (`from_attributes=True`). In "
            "staging, every `POST /orders` fails with `sqlalchemy.exc.MissingGreenlet: greenlet_spawn "
            "has not been called; can't call await_only() here` during Pydantic response serialization."
        ),
        "options": [
            "Change the endpoint from `async def` to `def` so SQLAlchemy can perform synchronous lazy-loading during Pydantic serialization.",
            "Configure `async_sessionmaker(expire_on_commit=False)`, explicitly eager-load required relationships (`selectinload`/`joinedload`) before commit, or map to DTOs inside the session scope; optionally set `lazy='raise'` on ORM relationships to catch N+1/implicit I/O in tests.",
            "Install `nest_asyncio` and call `nest_asyncio.apply()` in `lifespan` so Pydantic getters can trigger hidden `await` calls.",
            "Remove `await session.commit()` and rely on FastAPI's `yield` dependency teardown to commit after response serialization completes."
        ],
        "correct_index": 1,
        "architect_answer": (
            "By default, SQLAlchemy expires all ORM attributes upon `commit()` (`expire_on_commit=True`). "
            "When Pydantic subsequently reads `order.id`, `order.created_at`, or `order.items` during "
            "response serialization (synchronous attribute access), SQLAlchemy attempts an implicit lazy "
            "SQL refresh/load outside an `await` context, raising `MissingGreenlet` because async I/O "
            "cannot occur inside synchronous property `__get__`. Setting `expire_on_commit=False` keeps "
            "scalar attributes readable post-commit, and `selectinload()`/`joinedload()` loads nested "
            "collections explicitly in async queries. Adding `lazy='raise'` on relationships turns silent "
            "lazy loads into immediate test failures. Option A fails (`AsyncSession` cannot run in sync "
            "`def` without an event loop). Option C corrupts asyncio task state and breaks `uvloop`. Option D "
            "returns `201 Created` to the client BEFORE knowing whether `COMMIT` succeeded (e.g., deferred "
            "FK/constraint violation)!"
        ),
        "tradeoffs": (
            "`expire_on_commit=False` means server-generated triggers/defaults (`onupdate`, DB-computed "
            "columns) are not automatically refreshed unless you explicitly call `await session.refresh(obj, "
            "attribute_names=[...])` or use `INSERT ... RETURNING`."
        ),
        "followup_probe": (
            "Why should you prefer `selectinload()` over `joinedload()` when eager-loading a 1-to-many "
            "collection alongside `LIMIT/OFFSET` pagination in SQLAlchemy 2.0?"
        ),
    },
    {
        "id": "FASTAPI-11",
        "section": "fastapi",
        "number": 11,
        "title": "FastAPI Yield Dependency Holding DB Connections Open During Slow Downstream Calls",
        "domain_tag": "Dependency Injection",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An endpoint `POST /checkout` injects `db: AsyncSession = Depends(get_db)` (an `async def` "
            "generator yielding a session and closing it after `yield`). Inside the route, it reads the "
            "cart (5ms), calls an external Stripe/fraud API (avg 1.8s, p99 6s), and writes the result "
            "(5ms). At just 35 RPS, the Postgres connection pool (`pool_size=20, max_overflow=10`) "
            "completely exhausts with `TimeoutError: QueuePool limit of size 20 overflow 10 reached`, "
            "taking down unrelated read-only endpoints."
        ),
        "options": [
            "Stop holding a `yield` DB session across the entire request lifespan when external I/O occurs: scope DB transactions tightly with explicit `async with session_factory() as db:` blocks before and after the external HTTP call (or use the Outbox pattern), and understand FastAPI `yield` dependency teardown ordering.",
            "Pass `Depends(get_db, use_cache=False)` so FastAPI closes and recycles the DB connection before the Stripe call.",
            "Move the Stripe HTTP call into a `BackgroundTasks` callback while keeping `Depends(get_db)` open until the response is sent.",
            "Increase `pool_size=200` and `max_overflow=300` on every FastAPI pod so each Stripe call can keep its Postgres connection parked."
        ],
        "correct_index": 0,
        "architect_answer": (
            "In FastAPI, a `yield` dependency's cleanup block (everything after `yield`, including returning "
            "the connection to the SQLAlchemy pool) executes ONLY AFTER the route handler AND any "
            "`StreamingResponse` finishes (note: in FastAPI >=0.106, `yield` dependency exit runs BEFORE "
            "background tasks, and in >=0.118 `yield` exit runs BEFORE sending the response unless "
            "configured, wait - during the route handler's `await stripe_call()` itself, the session is "
            "100% still held!). At 35 RPS * 1.8s = 63 concurrent requests, 63 DB connections are pinned "
            "idle-in-transaction (or checked out) waiting on Stripe, exhausting the 30-connection pool! "
            "Option B (`use_cache=False`) only prevents sharing within sub-dependencies and leaks more "
            "connections. Option C fails if checkout must return Stripe's synchronous payment result. "
            "Option D shifts exhaustion to Postgres `max_connections` and memory. Scoping `async with "
            "async_session() as db:` narrowly around the initial read and final write (using optimistic "
            "locking/idempotency rather than holding a DB transaction open across HTTP) cuts DB connection "
            "hold time from 1,810ms to 10ms (180x higher pool capacity)."
        ),
        "tradeoffs": (
            "Releasing the DB transaction between read and write introduces a non-atomic gap where cart "
            "items could change mid-payment; mitigate via a `PENDING_PAYMENT` state transition or version "
            "column optimistic concurrency check on the final update."
        ),
        "followup_probe": (
            "What subtle error-handling change happened in FastAPI 0.118 regarding when `yield` dependency "
            "`except` blocks run relative to sending the HTTP response?"
        ),
    },
    {
        "id": "FASTAPI-12",
        "section": "fastapi",
        "number": 12,
        "title": "Lifespan Context Manager, Shared httpx Pools & Startup Dependency Failures",
        "domain_tag": "Lifespan & Resource Mgmt",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A FastAPI BFF aggregates 4 internal microservices. Developers currently instantiate "
            "`async with httpx.AsyncClient() as client:` inside every `Depends(get_client)` call, "
            "and use `@app.on_event('startup')` to connect Redis. Under 2,000 RPS, pods hit ephemeral "
            "port exhaustion (`EADDRNOTAVAIL`), TLS handshake CPU spikes to 90%, and during Redis blips "
            "at boot, pods start accepting traffic with `app.state.redis = None`."
        ),
        "options": [
            "Set `httpx.AsyncClient(http2=False, verify=False)` inside `Depends(get_client)` to eliminate TLS handshake CPU.",
            "Create a global module-level `httpx.AsyncClient()` outside any function so it initializes at import time before Uvicorn starts.",
            "Keep `@app.on_event('startup')` and wrap Redis connection in `try/except: pass` so pods still pass Kubernetes liveness probes.",
            "Migrate to FastAPI's `lifespan` async context manager to initialize and cleanly `aclose()` a shared `httpx.AsyncClient` (with tuned `Limits` and `Timeout`) and Redis pool stored on `app.state` (or `request.state` yielded from lifespan), failing fast on critical startup dependencies."
        ],
        "correct_index": 3,
        "architect_answer": (
            "Instantiating `httpx.AsyncClient()` per request opens and closes a fresh TCP+TLS connection on "
            "every single downstream call -> ephemeral port exhaustion (`TIME_WAIT`), TCP slow-start, and "
            "massive TLS CPU. Module-level `AsyncClient()` initialization (Option B) binds/creates internal "
            "async primitives before `uvloop` starts or across `fork()`, causing loop-mismatch bugs and "
            "unclosed sockets on shutdown. Option A disables certificate verification (critical security "
            "flaw) and still leaks sockets. Option C silently boots broken pods into the load balancer. "
            "FastAPI's `lifespan` context manager guarantees startup completes inside the worker's running "
            "event loop before serving traffic, exposes state cleanly via `yield {'http': client, 'redis': "
            "redis}` (accessed via `request.state`), enforces fail-fast startup if critical stores are "
            "unreachable, and runs deterministic `await client.aclose()` during graceful shutdown."
        ),
        "tradeoffs": (
            "A single shared `httpx.AsyncClient` shares one `Limits(max_connections=100, "
            "max_keepalive_connections=20)` pool across all 4 downstream services unless you instantiate "
            "per-service clients in `lifespan` for bulkhead isolation (preventing one slow downstream "
            "service from exhausting the connection pool of the other 3)."
        ),
        "followup_probe": (
            "How does yielding a dictionary `{...}` from `lifespan` populate `request.state` in Starlette/"
            "FastAPI, and why does `TestClient(app)` behave differently if you omit `with TestClient(app)`?"
        ),
    },
    {
        "id": "FASTAPI-13",
        "section": "fastapi",
        "number": 13,
        "title": "StreamingResponse Memory Bloat & DB Cursor Lifecycle Management",
        "domain_tag": "Streaming & Backpressure",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An enterprise reporting endpoint streams 2 million rows (~800MB CSV) using "
            "`StreamingResponse(generate_csv(db), media_type='text/csv')` where `db` comes from "
            "`Depends(get_db)`. When 10 clients on slow mobile networks trigger exports and 3 cancel "
            "mid-download, pods OOMKill at 4GB RAM and `asyncpg` logs `InterfaceError: cannot perform "
            "operation: another operation is in progress` / leaked open transactions."
        ),
        "options": [
            "Buffer the CSV into a `SpooledTemporaryFile` first, close `db`, and return `FileResponse` so DB connections don't stay open.",
            "Increase `asyncpg` `command_timeout=3600` and wrap `generate_csv` in `try/except Exception: pass`.",
            "Stream using a dedicated DB session created INSIDE the async generator (`async with session_factory() as session:`) with server-side cursor chunking (`stream_scalars` / `yield_per(1000)`), batch chunks to ~64KB buffers, and handle `asyncio.CancelledError`/`GeneratorExit` in `finally` to close the cursor cleanly.",
            "Use `StreamingResponse` with a synchronous `def generate_csv()` reading `fetchall()` in one shot so AnyIO handles memory pressure."
        ],
        "correct_index": 2,
        "architect_answer": (
            "Two failures occur here: (1) Fetching 2M rows without a server-side cursor (`stream()` / "
            "`yield_per`) pulls all 800MB+ Python ORM objects into pod RAM immediately -> OOMKill. (2) "
            "Sharing a `Depends(get_db)` session across a slow `StreamingResponse` pins a Postgres "
            "connection/transaction for minutes, and when a client aborts mid-stream, Starlette cancels "
            "the generator (`asyncio.CancelledError`) while `asyncpg` may still have an active cursor or "
            "unclosed transaction if not explicitly rolled back/closed inside `try ... finally` in the "
            "generator itself. Note also: writing 1 tiny row per `yield` creates millions of ASGI `send` "
            "events; batching 500-1,000 rows (~64KB) per `yield` balances memory and throughput while "
            "preserving TCP backpressure. Option A writes 800MB per export to ephemeral pod disk (eviction "
            "risk) and adds huge Time-To-First-Byte latency; Option D loads everything into RAM (`fetchall`)."
        ),
        "tradeoffs": (
            "Holding a server-side Postgres cursor open during a 10-minute slow client download still holds "
            "a Postgres snapshot (preventing `VACUUM` of dead tuples -> table bloat). For multi-minute "
            "exports at scale, prefer async job generation to S3 + presigned download URL."
        ),
        "followup_probe": (
            "Why does wrapping a generator with `BaseHTTPMiddleware` completely defeat `StreamingResponse` "
            "memory bounds and cause OOMKill on 800MB exports?"
        ),
    },
    {
        "id": "FASTAPI-14",
        "section": "fastapi",
        "number": 14,
        "title": "Server-Sent Events (SSE) Buffering, HTTP/1.1 Connection Limits & Reconnects",
        "domain_tag": "SSE & Real-Time APIs",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "You built an LLM token-streaming UI backed by FastAPI + `sse-starlette` (`EventSourceResponse`). "
            "It works locally, but in production behind Nginx Ingress and Cloudflare, tokens freeze for "
            "15 seconds and arrive in giant bursts. Additionally, users opening 7 browser tabs on the "
            "same domain freeze all API calls (even `/me` and `/settings`) across every tab."
        ),
        "options": [
            "Switch from SSE to HTTP polling every 100ms because browsers limit SSE streams to 1 per domain.",
            "Set `X-Accel-Buffering: no` and `Cache-Control: no-cache, no-transform` headers to disable Nginx/CDN buffering, send periodic `: keepalive` SSE comments every 15s, serve the app over HTTP/2 (raising browser stream limit from 6 TCP sockets to 100+ multiplexed streams), and support `Last-Event-ID` resume.",
            "Wrap `EventSourceResponse` with `GZipMiddleware(minimum_size=1)` so each token flushes immediately as a compressed frame.",
            "Increase Nginx `proxy_buffer_size` to `128k` so Nginx flushes the entire LLM response in one packet."
        ],
        "correct_index": 1,
        "architect_answer": (
            "Nginx buffers upstream responses in memory (default 4k/8k buffers) before flushing to clients, "
            "and `GZipMiddleware` (Option C) buffers compressed blocks until flush threshold -> tokens stall "
            "until buffers fill. Setting `X-Accel-Buffering: no` disables Nginx response buffering, and "
            "`Cache-Control: no-cache, no-transform` prevents proxies/CDNs from compressing or caching the "
            "event stream. Second, over HTTP/1.1, browsers enforce a hard limit of 6 concurrent TCP "
            "connections per origin; 6 open `EventSource` tabs consume all 6 slots, deadlocking normal "
            "fetch/XHR calls across all tabs! Serving over HTTP/2 (TLS ALPN `h2` at ALB/Nginx/Cloudflare) "
            "multiplexes 100+ SSE streams over a single TCP connection. Option A wastes massive bandwidth "
            "and adds latency; Option D makes buffering delays even worse."
        ),
        "tradeoffs": (
            "Disabling Nginx buffering means slow mobile clients tie up FastAPI worker coroutines longer; "
            "ensure `ping` heartbeats detect dead half-open TCP sockets and enforce max stream duration "
            "with `Last-Event-ID` resumption backed by a short-TTL Redis stream."
        ),
        "followup_probe": (
            "If you use `sse-starlette` behind Istio/Envoy or AWS ALB, what happens when the client closes "
            "the browser tab mid-LLM-generation, and how do you avoid burning LLM GPU tokens for disconnected clients?"
        ),
    },
    {
        "id": "FASTAPI-15",
        "section": "fastapi",
        "number": 15,
        "title": "Scaling WebSockets to 200k Connections With Redis Pub/Sub Fan-Out",
        "domain_tag": "WebSockets & Distributed State",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A collaborative dashboard requires 200,000 concurrent WebSocket connections across 40 FastAPI "
            "pods (5,000 WS/pod). Initially, each pod runs a Redis `PSUBSCRIBE room:*` listener per "
            "connected client, opening 200,000 Redis connections and saturating Redis CPU at 100%. "
            "When an engineer switches to 1 global `SUBSCRIBE broadcast` per pod, a single slow mobile "
            "client stalls broadcasts to all 4,999 other users on that pod."
        ),
        "options": [
            "Maintain ONE multiplexed Redis Pub/Sub connection (or sharded pub/sub `SSUBSCRIBE` on Redis Cluster) per FastAPI pod dispatching into per-connection bounded `asyncio.Queue(maxsize=N)` buffers, with a per-socket writer task that drops/disconnects slow consumers on queue-full or send timeout.",
            "Enable sticky sessions on the ALB and store all room broadcasts in local Python dicts without Redis so pods don't need Pub/Sub.",
            "Use `await asyncio.gather(*[ws.send_text(msg) for ws in room_clients])` directly inside the Redis reader loop so all clients receive frames in parallel.",
            "Move WebSocket connections into FastAPI `BackgroundTasks` so each connection gets its own OS thread."
        ],
        "correct_index": 0,
        "architect_answer": (
            "Opening 1 Redis connection per WebSocket (200k Redis connections) wastes file descriptors "
            "and Redis `ae` loop time. Conversely, calling `await ws.send_text()` sequentially inside a "
            "pod's Redis reader loop allows one slow TCP client (full send buffer causing `send_text` to "
            "block) to freeze the entire pod's Redis fan-out. Option C (`asyncio.gather`) still waits for "
            "the slowest client in the batch before reading the next Redis message, AND if one client "
            "disconnects without `return_exceptions=True`, it aborts the gather. Option B fails cross-pod "
            "delivery (users on Pod A never see updates from Pod B). Option D explodes RAM with 5,000 "
            "threads per pod. The canonical architecture is 1 shared Redis Pub/Sub subscriber per pod "
            "(using Redis 7 Sharded Pub/Sub `SSUBSCRIBE` if clustered, or local reference-counted channel "
            "subscriptions) doing non-blocking `queue.put_nowait(msg)` into each WebSocket's bounded "
            "`asyncio.Queue`; on `QueueFull`, evict/disconnect the slow consumer (or coalesce state) so "
            "healthy clients never experience head-of-line blocking."
        ),
        "tradeoffs": (
            "Redis Pub/Sub is fire-and-forget (at-most-once): messages published while a pod reconnects "
            "to Redis or a mobile client switches cell towers are lost. If guaranteed delivery/replay is "
            "needed, pair with Redis Streams (`XADD`/`XREAD`) or Kafka + sequence-number catchup."
        ),
        "followup_probe": (
            "At 5,000 WebSockets per pod, how much RAM does each coroutine + `asyncio.Queue` + TLS/TCP "
            "buffer consume, and why does `websocket.receive()` + writer task create 2 tasks per socket?"
        ),
    },
    {
        "id": "FASTAPI-16",
        "section": "fastapi",
        "number": 16,
        "title": "WebSocket Authentication, Token Leakage & Mid-Session Revocation",
        "domain_tag": "WebSockets & Security",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A security audit flags your FastAPI WebSocket endpoint `/ws/stream?token=eyJ...`: (1) raw "
            "JWTs appear in ALB, Nginx, and Datadog access logs; (2) users whose accounts are suspended "
            "remain connected to `/ws/stream` for days because the JWT was only checked during the "
            "initial HTTP Upgrade handshake."
        ),
        "options": [
            "Pass the JWT in a custom `Authorization: Bearer` header from browser `new WebSocket(url)` API and re-verify it inside FastAPI HTTP middleware on every WebSocket message.",
            "Keep `?token=` in the URL and encrypt the query string with AES-ECB on the frontend before connecting.",
            "Set `HttpOnly` JWT cookies with `SameSite=None` without CSRF/Origin checking because WebSockets are immune to Cross-Site WebSocket Hijacking.",
            "Authenticate via a short-lived opaque one-time ticket (obtained via `POST /ws/ticket`) or first-frame auth message (with strict 3s auth timeout), enforce `Origin` header validation if using cookies, and subscribe the WS pod to a Redis revocation/session channel (plus periodic token TTL checks) to close revoked connections immediately."
        ],
        "correct_index": 3,
        "architect_answer": (
            "Browser `WebSocket` APIs cannot set arbitrary `Authorization` headers (Option A is impossible "
            "in browsers, and HTTP middleware only runs ONCE at the `scope['type']=='websocket'` handshake, "
            "not per frame!). Query-string tokens leak into proxy logs, browser history, and `Referer` "
            "headers (Option B doesn't prevent replay of the encrypted token from logs). Option C is a "
            "classic vulnerability: browsers send cookies automatically on WS upgrades regardless of site, "
            "making unvalidated cookie WS endpoints vulnerable to Cross-Site WebSocket Hijacking (CSWSH). "
            "Using a 15-second single-use opaque ticket (`POST /ws/ticket` -> `/ws/stream?ticket=...` "
            "consumed via atomic Redis `GETDEL`) or first-frame `auth` payload prevents durable JWT leakage; "
            "checking `Origin` prevents CSWSH; and pushing `user_revoked:{id}` over Redis Pub/Sub (or "
            "checking session expiry/heartbeat) terminates active sockets immediately upon suspension."
        ),
        "tradeoffs": (
            "First-frame auth requires accepting the TCP/WS upgrade before verifying identity, exposing "
            "the endpoint to unauthenticated socket-slot exhaustion unless protected by a tight 2-3s "
            "auth deadline and per-IP connection rate limiting at the edge."
        ),
        "followup_probe": (
            "Why do some teams abuse `Sec-WebSocket-Protocol` to pass bearer tokens from browsers, and what "
            "RFC 6455 handshake pitfall causes clients to immediately disconnect if the server doesn't echo it?"
        ),
    },
    {
        "id": "FASTAPI-17",
        "section": "fastapi",
        "number": 17,
        "title": "Starlette BackgroundTasks Data Loss & Migration to Durable Queues",
        "domain_tag": "Async Jobs & Durability",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Your FastAPI billing service returns `200 OK` on `POST /subscriptions` and uses "
            "`background_tasks.add_task(provision_tenant_and_send_invoice, sub_id)`. During autoscaling "
            "scale-in and rolling Kubernetes deploys, ~1.5% of paid subscriptions never get provisioned, "
            "and when the email vendor blips for 30 seconds, tasks silently fail with zero retries."
        ),
        "options": [
            "Increase `BackgroundTasks` retries by wrapping `provision_tenant_and_send_invoice` in a `while True` retry loop with `asyncio.sleep(60)`.",
            "Configure Kubernetes `terminationGracePeriodSeconds: 600` so `BackgroundTasks` always finish before SIGKILL.",
            "Replace `BackgroundTasks` with a transactional Outbox table in Postgres (committed in the same DB transaction as the subscription) polled/relayed to a durable broker (ARQ/Celery/Kafka/Temporal) with idempotent consumers, retries, and DLQs; reserve `BackgroundTasks` only for truly non-critical, sub-second best-effort side effects.",
            "Move the call into `asyncio.create_task()` inside the route handler so Uvicorn tracks it independently of Starlette."
        ],
        "correct_index": 2,
        "architect_answer": (
            "Starlette `BackgroundTasks` runs in-process inside the exact API worker that handled the HTTP "
            "request. It has zero persistence, zero retry/backoff/DLQ semantics, and if the pod OOMKills, "
            "crashes, or hits `timeout-graceful-shutdown`, in-flight tasks vanish permanently. Worse, if "
            "you enqueue to Celery/Redis directly after `db.commit()` without an Outbox, a crash between "
            "`commit()` and `redis.rpush()` still loses the job (dual-write problem). Option A hangs "
            "graceful shutdown and consumes worker memory/slots for minutes. Option B doesn't protect "
            "against OOMKill (`SIGKILL`), process crashes, or 30s vendor outages, and stalls rolling "
            "deploys. Option D is even worse (`create_task` isn't awaited on shutdown and risks GC!). "
            "Writing an Outbox record atomically inside the subscription DB transaction and relaying it to "
            "ARQ/Celery/Temporal guarantees at-least-once durable execution with exponential backoff."
        ),
        "tradeoffs": (
            "The transactional Outbox + worker tier adds infrastructure (Redis/Postgres/Kafka + worker "
            "deployment + relay latency of ~50-500ms or CDC Debezium complexity) compared to zero-infra "
            "`BackgroundTasks`, so only pay this cost for business-critical side effects."
        ),
        "followup_probe": (
            "How does `SELECT ... FOR UPDATE SKIP LOCKED` enable a lightweight Postgres-only Outbox worker "
            "without needing Debezium or Kafka for moderate throughput (<2,000 jobs/sec)?"
        ),
    },
    {
        "id": "FASTAPI-18",
        "section": "fastapi",
        "number": 18,
        "title": "Celery vs ARQ vs Temporal for Multi-Step Distributed Sagas",
        "domain_tag": "Workflow Orchestration",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Your FastAPI checkout orchestrator executes a 5-step workflow: (1) authorize card, "
            "(2) reserve warehouse inventory, (3) purchase FedEx shipping label (takes 5s-15m during "
            "carrier rate-limit outages), (4) capture payment, (5) send receipt. Currently implemented "
            "as a Celery `chain()` over Redis. When step 3 times out after 20 retries or a worker "
            "restarts mid-chain, customers end up with uncaptured authorizations, orphaned inventory "
            "locks, and zero compensating rollbacks."
        ),
        "options": [
            "Switch from Celery `chain()` to `ARQ` (`arq.create_pool`) because ARQ runs inside asyncio and automatically rolls back prior steps on exception.",
            "Adopt Temporal (durable execution engine) with a FastAPI async client starting workflows and Temporal Python workers executing idempotent Activities with explicit Saga compensation logic, heartbeats, and deterministic timers.",
            "Keep Celery on Redis and add `acks_late=True` with `task_reject_on_worker_lost=True` so Celery automatically reverses steps 1 and 2 on failure.",
            "Run all 5 steps sequentially inside the FastAPI `POST /checkout` route wrapped in a single Postgres `BEGIN ... COMMIT` transaction."
        ],
        "correct_index": 1,
        "architect_answer": (
            "Celery and ARQ are stateless task queues, not durable state machines. `acks_late=True` "
            "(Option C) only re-queues the failed individual task (step 3); it does NOT retain workflow "
            "history, execute compensating Saga actions (void card auth, release inventory), or survive "
            "multi-hour carrier outages cleanly without complex custom state tables. ARQ (Option A) is "
            "great for lightweight async Redis background jobs, not multi-step Saga compensation. "
            "Option D holds a Postgres transaction open across external HTTP calls for up to 15 minutes "
            "(catastrophic DB pool and lock contention, and HTTP responses time out). Temporal persists "
            "event-sourced workflow execution state, handles long-running backoff timers natively across "
            "worker restarts without holding threads/sockets, and cleanly models Saga `try/except` "
            "compensations (e.g., `release_inventory`, `void_auth`) with per-activity idempotency keys."
        ),
        "tradeoffs": (
            "Temporal introduces a stateful cluster (Temporal Server + Postgres/Cassandra persistence) "
            "and requires strict workflow code determinism (no random/clock/network I/O inside Workflow "
            "definitions outside Activities), increasing operational complexity versus ARQ/Celery."
        ),
        "followup_probe": (
            "If you deploy a new version of your Temporal worker while 10,000 checkout workflows are "
            "mid-sleep at Step 3, how do you prevent `NonDeterministicWorkflowError` on replay?"
        ),
    },
    {
        "id": "FASTAPI-19",
        "section": "fastapi",
        "number": 19,
        "title": "Distributed Rate Limiting, Race Conditions & Redis Failure Modes",
        "domain_tag": "Rate Limiting & Resilience",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "You implement a FastAPI rate limiter using `GET count` -> check `< 100` -> `INCR count` -> "
            "`EXPIRE` in Redis per API key. Under a 2,000-concurrent-request burst, clients bypass the "
            "100 req/min cap and land 340 requests before throttling kicks in. Also, last week when "
            "ElastiCache Redis failed over for 8 seconds, the entire API returned 500 Internal Server Error."
        ),
        "options": [
            "Wrap the `GET`/`INCR` sequence in `asyncio.Lock()` inside each FastAPI worker so concurrent coroutines check Redis sequentially.",
            "Use Redis `MULTI/EXEC` without `WATCH` to bundle `GET` and `INCR`, and fail-closed with `503` whenever Redis times out.",
            "Replace Redis with an in-memory `slowapi` dict per FastAPI worker and divide the limit by pod count.",
            "Execute an atomic Redis Lua script implementing a Token Bucket or GCRA (Generic Cell Rate Algorithm) returning `{allowed, remaining, reset_after}`, emit standard `RateLimit-*`/`Retry-After` headers, and degrade gracefully (fail-open with short-lived in-process local fallback limiter + tight 15ms Redis timeout) during Redis failovers."
        ],
        "correct_index": 3,
        "architect_answer": (
            "Separate `GET` and `INCR` suffer a classic TOCTOU race condition across pods (and coroutines): "
            "hundreds of requests read `99` before any `INCR` commits. Furthermore, `INCR` + `EXPIRE` "
            "isn't atomic (a crash between them creates a permanent key with no TTL), and fixed-window "
            "counters allow 2x boundary bursts at `:59` and `:00`. Option A only locks within 1 worker "
            "process (useless across 20 pods) and serializes all API requests. Option B without `WATCH` "
            "doesn't make branching atomic, and failing closed turns a cache failover into a total API "
            "outage. Option C breaks whenever HPA scales pods or traffic skews across pods. An atomic "
            "Redis Lua script (Token Bucket or GCRA storing a single timestamp/tokens key) eliminates "
            "races and boundary spikes in 1 RTT; pairing with a 15ms Redis socket timeout + in-memory "
            "per-pod emergency cap ensures high availability during Redis failovers."
        ),
        "tradeoffs": (
            "Failing open (with a local pod fallback) during a Redis outage prevents false-positive outages "
            "for legitimate users, at the cost of temporarily allowing `N_pods * local_limit` during an "
            "active DDoS/abuse event; high-security auth endpoints (`/login`) may instead choose fail-closed."
        ),
        "followup_probe": (
            "Why does GCRA (Generic Cell Rate Algorithm) use far less Redis memory and handle smooth "
            "bursting better than a Redis Sorted Set (`ZADD`/`ZREMRANGEBYSCORE`) sliding-window log?"
        ),
    },
    {
        "id": "FASTAPI-20",
        "section": "fastapi",
        "number": 20,
        "title": "API Idempotency Keys & Concurrent Duplicate Payment Requests",
        "domain_tag": "Distributed Correctness",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Mobile clients on flaky LTE retry `POST /v1/transfers` with the same `Idempotency-Key` "
            "header after a 3-second client timeout while the first request is STILL executing on Pod A "
            "(takes 4.5s). Your current implementation checks Redis `GET idem:{key}` at the start and "
            "writes the response at the end. Both Pod A and Pod B find a cache miss and double-charge "
            "the customer $2,500."
        ),
        "options": [
            "Increase mobile client HTTP timeout from 3s to 60s so retries never overlap with Pod A's execution.",
            "Acquire an atomic lease BEFORE side effects (`INSERT INTO idempotency_keys ... ON CONFLICT DO NOTHING` or Redis `SET NX` with `IN_PROGRESS` + request SHA-256); reject payload mismatches with `422`, return `409 Conflict` (`Retry-After`) while `IN_PROGRESS`, and commit the final response atomically with the ledger write.",
            "Acquire an in-process `asyncio.Lock` keyed by `Idempotency-Key` in FastAPI middleware.",
            "Return `200 OK` immediately on duplicate `Idempotency-Key` even before Pod A finishes, using an empty JSON body `{}`."
        ],
        "correct_index": 1,
        "architect_answer": (
            "Checking `GET` before execution and `SET` after execution fails completely for concurrent "
            "in-flight retries across Pod A and Pod B. Option A is futile on cellular networks where TCP "
            "connections drop regardless of timeout. Option C only locks within a single worker process, "
            "not between Pod A and Pod B. Option D breaks client contracts and returns success even if "
            "Pod A subsequently fails with a declined card (`402`). Acquiring an atomic distributed lease "
            "(`INSERT ... ON CONFLICT DO NOTHING` in Postgres, or Redis `SET key IN_PROGRESS NX EX 60` + "
            "recovery fencing) before calling the payment processor blocks concurrent execution; storing "
            "a canonical SHA-256 of the request body prevents accidental key reuse with a different amount "
            "(`422 Unprocessable Entity`); returning `409 Conflict` for an active `IN_PROGRESS` key tells "
            "the client to retry shortly; and saving the serialized response in the same Postgres "
            "transaction as the transfer guarantees crash consistency."
        ),
        "tradeoffs": (
            "If Pod A crashes (OOMKill) mid-payment after acquiring `IN_PROGRESS` in Postgres without "
            "releasing it, the key stays stuck until a lease `expires_at` timestamp passes; include a "
            "lease expiry/recovery check and pass the exact same `Idempotency-Key` downstream to Stripe/bank rails."
        ),
        "followup_probe": (
            "Why does storing the idempotency record in Postgres inside the same transaction as the "
            "`transfers` insert beat storing idempotency exclusively in Redis for financial ledgers?"
        ),
    },
    {
        "id": "FASTAPI-21",
        "section": "fastapi",
        "number": 21,
        "title": "OAuth2 / JWT Validation & Zero-Outage JWKS Key Rotation",
        "domain_tag": "Auth & Security",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Your FastAPI resource servers (120 pods, 15,000 RPS) validate RS256 JWTs signed by an "
            "external IdP (Okta/Auth0) using `PyJWT` (`PyJWKClient`). When the IdP rotates its signing "
            "key (`kid` changes), your API suffers a 45-second 401/503 outage: pods either reject valid "
            "new tokens until the 15-minute JWKS TTL expires, or 15,000 RPS stampede the IdP's "
            "`/.well-known/jwks.json` endpoint and get rate-limited (HTTP 429)."
        ),
        "options": [
            "Cache the JWKS map in memory (or shared Redis) with a background/periodic refresh, trigger a singleflight (`asyncio.Lock`) JWKS refresh on unknown `kid` (rate-limited to e.g. once per 30s to block DoS with bogus `kid`s), retain previous keys during overlap windows, and validate `iss`/`aud`/`alg` explicitly with a small `leeway`.",
            "Call the IdP's `/oauth/userinfo` or `/oauth/introspect` endpoint synchronously on every FastAPI request so key rotation is handled remotely.",
            "Disable signature verification during key rotation windows and rely on `exp` and `aud` claims only.",
            "Set `PyJWKClient(cache_keys=False)` so every request fetches the latest JWKS from Okta/Auth0 immediately."
        ],
        "correct_index": 0,
        "architect_answer": (
            "Naive TTL-only caching rejects newly signed tokens until the TTL expires; naive cache-miss "
            "refreshing without singleflight or cooldown lets an attacker send 10,000 requests with fake "
            "`kid` headers to DDoS your IdP into 429 rate limits (and note `PyJWT`'s `PyJWKClient` uses "
            "sync `urllib`, which blocks the FastAPI event loop if called directly inside `async def`!). "
            "Option B adds 30-80ms per request and creates a hard runtime dependency on the IdP at 15,000 "
            "RPS. Option C is a catastrophic security breach (anyone can forge admin JWTs). Option D "
            "triggers 15,000 RPS against the IdP continuously. An async JWKS client (via shared `httpx."
            "AsyncClient`) with in-memory key caching, singleflight `asyncio.Lock` refresh on unseen `kid` "
            "(bounded by a 30s negative-cache/cooldown against forged `kid` floods), retaining old keys "
            "until `Cache-Control: max-age` expires, and explicit `algorithms=['RS256']`, `audience`, "
            "`issuer`, and `leeway=30` guarantees zero-downtime key rotation."
        ),
        "tradeoffs": (
            "Caching JWKS for e.g. 5-15 minutes means an emergency key revocation (compromised private "
            "signing key) takes up to the cooldown interval (30s if pushed or TTL) to propagate unless "
            "you support an out-of-band cache invalidation webhook/pub-sub signal."
        ),
        "followup_probe": (
            "Why must you NEVER trust the `alg` header inside an incoming JWT (e.g., passing `algorithms="
            "jwt.get_unverified_header(token)['alg']`) when calling `jwt.decode()`?"
        ),
    },
    {
        "id": "FASTAPI-22",
        "section": "fastapi",
        "number": 22,
        "title": "Fine-Grained RBAC/ABAC Authorization Without Per-Request DB Bottlenecks",
        "domain_tag": "Auth & Authorization",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A multi-tenant SaaS FastAPI backend checks 40+ granular permissions (`invoice:approve`, "
            "`ledger:export`, etc.) per request. Currently, `Depends(require_permission('...'))` runs a "
            "4-table SQL JOIN (`users -> roles -> role_permissions -> org_policies`) on every endpoint, "
            "accounting for 55% of total Postgres CPU. Moving all 400 permissions into the JWT bloats "
            "headers past Nginx's 8KB limit (431 Request Header Fields Too Large) and makes permission "
            "revocation lag by 1 hour."
        ),
        "options": [
            "Increase Nginx `large_client_header_buffers` to `128k` and embed all 400 permission strings in every JWT.",
            "Cache the SQLAlchemy `AsyncSession` result objects directly in an unbounded `@lru_cache` on the `require_permission` dependency.",
            "Remove authorization checks from read endpoints (`GET`) and only run the 4-table JOIN on `POST`/`PUT`/`DELETE`.",
            "Keep JWTs lean (user/org IDs + `auth_epoch`/version), evaluate fine-grained RBAC/ABAC via an embedded policy engine (OPA/Cedar sidecar or versioned Redis permission bitmap/set cached briefly in-process with Redis pub/sub invalidation), and enforce tenant/resource ABAC predicates in the data query."
        ],
        "correct_index": 3,
        "architect_answer": (
            "Stuffing hundreds of fine-grained permissions into JWTs breaks HTTP header limits (8KB/16KB "
            "proxies/CDNs), exposes internal capability names to clients, and leaves revoked permissions "
            "valid until JWT expiry. Option B (`@lru_cache` on async functions or SQLAlchemy objects) "
            "doesn't work properly across coroutines, leaks memory without bounds, and causes stale "
            "permissions across pods. Option C introduces Broken Object/Function Level Authorization "
            "(BOLA/BFLA) data leaks on `GET`. Keeping JWTs tiny (identity + `perm_version`) while "
            "resolving role->permission bitmasks/sets via a fast Redis-backed + short-TTL L1 cache "
            "(invalidated via `perm_version` mismatch or pub/sub) or a local OPA/Cedar policy sidecar "
            "cuts Postgres auth load by >95% while preserving sub-second revocation."
        ),
        "tradeoffs": (
            "Separating coarse RBAC (sidecar/Redis) from instance-level ABAC (e.g., 'only invoices in "
            "region=EU created by user') means authorization happens in two layers: policy check at the "
            "FastAPI `Security` dependency plus `WHERE tenant_id = :tid` predicate pushdown in SQL."
        ),
        "followup_probe": (
            "If an admin demotes a malicious user right now, how do you combine a 5-minute JWT access "
            "token with an `auth_epoch` counter in Redis without defeating stateless JWT speed?"
        ),
    },
    {
        "id": "FASTAPI-23",
        "section": "fastapi",
        "number": 23,
        "title": "OpenTelemetry Context Propagation Loss & Tail-Based Sampling Cost",
        "domain_tag": "Observability & Tracing",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "You instrumented FastAPI with `opentelemetry-instrumentation-fastapi` and `httpx`. Two "
            "problems emerge in production: (1) spans spawned inside `anyio.to_thread.run_sync` or "
            "handed off to Celery tasks show up as disconnected root traces instead of children of the "
            "HTTP request; (2) exporting 100% of traces at 10,000 RPS costs $28,000/month in vendor "
            "ingest, yet 1% head-sampling misses 99% of rare 5xx errors and p99 latency outliers."
        ),
        "options": [
            "Pass the `Span` object in JSON over Celery and call `span.set_status()` inside the worker; set head sampling to 0.1%.",
            "Propagate W3C `traceparent` explicitly across Celery message headers (using `TraceContextTextMapPropagator().inject/extract`) and preserve `contextvars.copy_context()` across thread/task boundaries; switch SDKs to 100% export to an OpenTelemetry Collector cluster performing Tail-Based Sampling (keeping 100% of errors/slow traces >500ms + 1% healthy baseline).",
            "Disable `BatchSpanProcessor` and use `SimpleSpanProcessor` so spans flush synchronously before any thread switch.",
            "Use `BaseHTTPMiddleware` to manually mutate `request.headers` with a UUID `X-Trace-Id` instead of OpenTelemetry context."
        ],
        "correct_index": 1,
        "architect_answer": (
            "Async Python relies on `contextvars` for active span context. While `asyncio.create_task()` "
            "and `anyio.to_thread.run_sync()` copy `contextvars` automatically, custom `ThreadPoolExecutor."
            "submit()` calls do NOT unless wrapped in `contextvars.copy_context().run(...)`, and async "
            "brokers (Celery/Kafka/SQS) cross process boundaries requiring explicit W3C `traceparent` "
            "header injection/extraction. Head-based sampling decides whether to record a trace at ingress "
            "before knowing if the request will fail or hit 2s latency! Routing 100% of spans over "
            "gRPC from FastAPI's `BatchSpanProcessor` to a Load-Balanced OTel Collector tier running "
            "`tail_sampling` (grouped by TraceID) keeps 100% of 5xx errors and slow traces while dropping "
            "99% of fast 200 OK traces before billing egress. Option A can't serialize live Span objects "
            "to JSON; Option C blocks the FastAPI event loop on every span export."
        ),
        "tradeoffs": (
            "Tail-based sampling requires trace-ID-aware consistent hashing (`loadbalancingexporter`) in "
            "front of stateful OTel Collectors so all spans of a trace land on the same collector RAM "
            "buffer for the 10-30s decision window, increasing collector memory footprint."
        ),
        "followup_probe": (
            "Why can `opentelemetry-instrumentation-fastapi`'s ASGI span wrapper silently add 1-2ms overhead "
            "per request if high-cardinality route attributes or request/response body hooks are enabled?"
        ),
    },
    {
        "id": "FASTAPI-24",
        "section": "fastapi",
        "number": 24,
        "title": "Cascading Outages, httpx Timeouts & Adaptive Circuit Breakers",
        "domain_tag": "Resilience & Fault Tolerance",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Your FastAPI order service calls a third-party tax calculation API via a shared "
            "`httpx.AsyncClient`. Normally tax calculation takes 40ms. During a partial outage at the "
            "tax vendor, TCP connects succeed, TLS succeeds, and sockets hang silently for 60 seconds. "
            "Within 15 seconds, every FastAPI worker's `httpx` pool (`max_connections=100`) fills up, "
            "causing unrelated endpoints sharing that client (or waiting on health/order threads) to "
            "cascade into complete 504 downtime."
        ),
        "options": [
            "Set `httpx.Timeout(None)` and `max_connections=10000` so requests wait patiently until the tax vendor recovers.",
            "Wrap the `httpx` call in `asyncio.wait_for(..., timeout=1.0)` without closing or isolating the `httpx` pool, and retry 5 times immediately in a tight `for` loop.",
            "Configure per-phase `httpx.Timeout(timeout=3.0, connect=0.5, read=2.0, pool=0.25)`, isolate the tax vendor in its own dedicated `AsyncClient` bulkhead, wrap calls in a sliding-window Circuit Breaker (`OPEN` -> jittered `HALF-OPEN`), and retry only idempotent requests with exponential backoff + full jitter + retry budget.",
            "Move the `httpx` call into a synchronous `requests.post()` inside `def` routes because `requests` closes sockets faster."
        ],
        "correct_index": 2,
        "architect_answer": (
            "Without tight `read` and `pool` timeouts, hanging downstream sockets pin all 100 connections "
            "in the shared `httpx` pool; if other services share that client, they fail with `PoolTimeout` "
            "(missing bulkhead). Tight `connect=0.5s, read=2.0s, pool=0.25s` caps wait time, while a "
            "Circuit Breaker trips to `OPEN` after e.g. >50% failure/timeout rate over 20 requests, "
            "failing fast in <1ms (returning cached/fallback tax rate or clean `503`) and probing gently "
            "in `HALF-OPEN` rather than sending 1,000 RPS of doomed 2-second hangs to a struggling vendor. "
            "Option A guarantees total exhaustion. Option B retries 5x immediately (amplifying load 5x -> "
            "retry storm!). Option D starves the 40-token AnyIO threadpool in <1 second."
        ),
        "tradeoffs": (
            "Per-pod in-memory circuit breakers are simple and zero-dependency, but with 100 FastAPI pods "
            "each pod probes independently during `HALF-OPEN`; if traffic is low per pod, a sliding window "
            "takes longer to trip unless aggregated or tuned per-pod (`minimum_calls=10`)."
        ),
        "followup_probe": (
            "What is a 'retry budget' (or token-bucket retry cap), and why is it superior to fixed "
            "`max_retries=3` during a brownout?"
        ),
    },
    {
        "id": "FASTAPI-25",
        "section": "fastapi",
        "number": 25,
        "title": "Zero-Downtime Rolling Deployments & Kubernetes SIGTERM Drain Races",
        "domain_tag": "Deployment & Lifecycle",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Every time you deploy your FastAPI service on EKS (behind AWS ALB Ingress using IP targets "
            "and Kubernetes readiness probes), clients observe a 10-second burst of HTTP 502/connection "
            "reset errors even though `--timeout-graceful-shutdown 30` is passed to Uvicorn."
        ),
        "options": [
            "Remove `--timeout-graceful-shutdown` so Uvicorn shuts down instantaneously and Kubernetes restarts traffic faster.",
            "Add a `preStop` lifecycle hook (`sleep 10` or `sleep 15`) before `SIGTERM` reaches Uvicorn (ensuring kube-proxy/ALB target deregistration propagates before Uvicorn stops accepting sockets), align `terminationGracePeriodSeconds` > `preStop` + `--timeout-graceful-shutdown`, and keep serving in-flight requests cleanly.",
            "Switch Kubernetes `preStop` to send `SIGKILL` to Uvicorn immediately while leaving the readiness probe returning 200.",
            "Set `readinessProbe.periodSeconds=1` and `failureThreshold=1`; Kubernetes will wait for ALB deregistration before sending `SIGTERM`."
        ],
        "correct_index": 1,
        "architect_answer": (
            "In Kubernetes, sending `SIGTERM` to the container and updating `EndpointSlice` / AWS ALB "
            "target group deregistration happen ASYNCHRONOUSLY IN PARALLEL! When `SIGTERM` hits Uvicorn "
            "at `t=0ms`, Uvicorn immediately stops accepting new connections on its listening socket and "
            "marks itself shutting down, EVEN THOUGH AWS ALB / kube-proxy continues routing new packets "
            "to that pod IP for 5-15 seconds until deregistration and health-check propagation finish -> "
            "connection refused / 502! Option D is a common myth: Kubernetes does NOT wait for readiness "
            "or ALB deregistration before sending `SIGTERM` on pod termination. A `lifecycle.preStop` "
            "`sleep 15` delays `SIGTERM` delivery to Uvicorn while Kubernetes marks the pod `Terminating` "
            "and drains it from Endpoints/ALB, allowing Uvicorn to cleanly serve those trailing 15s of "
            "arriving requests before `SIGTERM` triggers `--timeout-graceful-shutdown 30`."
        ),
        "tradeoffs": (
            "A 15-second `preStop` sleep adds 15 seconds per rolling batch to deployment duration and "
            "delays HPA scale-in termination slightly; tune `maxSurge`/`maxUnavailable` accordingly."
        ),
        "followup_probe": (
            "Why should you NOT fail `/readyz` immediately on `SIGTERM` inside `preStop` if your ALB "
            "uses `deregistration_delay`, vs why you SHOULD fail `/readyz` if using Nginx Ingress?"
        ),
    },
    {
        "id": "FASTAPI-26",
        "section": "fastapi",
        "number": 26,
        "title": "Diagnosing & Fixing Memory Leaks & Arena Fragmentation in Long-Lived Services",
        "domain_tag": "Memory & Profiling",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A FastAPI service running 1 Uvicorn worker per 2GB pod climbs steadily in RSS by 40MB/hour "
            "until Kubernetes OOMKills it at 2.0GB. `gc.get_objects()` count stays flat after the first "
            "hour, yet `ps`/`container_memory_working_set_bytes` keeps rising monotonically during bursts "
            "of variable-sized PDF parsing and large JSON responses."
        ),
        "options": [
            "Disable Python garbage collection (`gc.disable()`) because cyclic GC prevents objects from returning to Linux.",
            "Call `del response` at the end of every FastAPI route handler.",
            "Increase pod memory limits from 2GB to 32GB so the leak takes 30 days instead of 2 days.",
            "Capture `tracemalloc` diffs (checking both Python allocations like accidental `@lru_cache` on `self`/unbounded dicts AND `ctypes` C-heap growth), inspect glibc `malloc_info` / `MALLOC_ARENA_MAX=2` or switch to `LD_PRELOAD=libjemalloc.so`, and run `libc.malloc_trim(0)` or bounded worker recycling if native C extensions fragment arenas."
        ],
        "correct_index": 3,
        "architect_answer": (
            "Flat `gc.get_objects()` combined with monotonically rising RSS during variable-sized "
            "allocations points directly to native allocator fragmentation (glibc `ptmalloc2` creating "
            "multiple 64MB arenas across AnyIO threads and never returning fragmented free pages above "
            "the high-water mark to the kernel) OR C-extension leaks (`pypdf`/`lxml`/OpenSSL buffers) "
            "invisible to Python's `gc`. (If `tracemalloc` grows, inspect Python caches like `@lru_cache` "
            "on instance methods pinning `self` or logging handlers/exception tracebacks). Option A "
            "causes true cyclic reference leaks; Option B is a no-op since local variables already drop "
            "refcounts on return; Option C merely postpones the OOMKill. Switching Linux container runtime "
            "to `jemalloc` (or tuning `MALLOC_ARENA_MAX=2` + periodic `malloc_trim(0)` for glibc) plus "
            "`tracemalloc` snapshot diffs isolates whether the growth is Python-object retention or "
            "native heap fragmentation."
        ),
        "tradeoffs": (
            "`tracemalloc` adds ~10-25% CPU and memory overhead if left enabled continuously at high "
            "frame depth (`tracemalloc.start(25)`); enable it dynamically via an admin debug signal/endpoint "
            "or `memray` in staging/canary pods rather than 100% of production traffic."
        ),
        "followup_probe": (
            "Why does decorating a class method with `@functools.lru_cache` inside a request-scoped "
            "FastAPI service object create a subtle memory leak even when `maxsize=128`?"
        ),
    },
    {
        "id": "FASTAPI-27",
        "section": "fastapi",
        "number": 27,
        "title": "Zero-Downtime Alembic Schema Evolution & Pydantic Rolling Deploy Safety",
        "domain_tag": "Schema & Zero-Downtime",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "You need to rename column `customers.phone` to `customers.primary_phone` and make it "
            "`NOT NULL` in a 400M-row Postgres table while 30 FastAPI pods run rolling deployments "
            "(v1 and v2 pods coexist for 15 minutes). Last time a developer ran `ALTER TABLE ... RENAME "
            "COLUMN` in Alembic pre-deploy, the site went down for 12 minutes with `UndefinedColumnError` "
            "and `ACCESS EXCLUSIVE` lock queues."
        ),
        "options": [
            "Execute Expand-and-Contract across multiple releases: (1) Expand: add nullable `primary_phone` + dual-write trigger/app code + chunked backfill; (2) Validate `NOT NULL` via `CHECK (primary_phone IS NOT NULL) NOT VALID` then `VALIDATE CONSTRAINT` (no `ACCESS EXCLUSIVE` scan); (3) Deploy v2 reading/writing `primary_phone` (with Pydantic `extra='ignore'` on shared DTOs); (4) Contract: drop `phone` only after zero v1 pods remain.",
            "Set `model_config = ConfigDict(extra='forbid')` on all Pydantic response/internal schemas and run `ALTER TABLE RENAME` inside FastAPI `lifespan`.",
            "Run `alembic upgrade head` in an initContainer on every pod using `ALTER TABLE ... ADD COLUMN ... DEFAULT ... NOT NULL` and immediately update v2 ORM models.",
            "Take a 15-minute maintenance window and scale FastAPI replicas to 0 before running Alembic."
        ],
        "correct_index": 0,
        "architect_answer": (
            "During rolling deploys, v1 and v2 FastAPI pods simultaneously query the same Postgres schema "
            "and share serialized payloads (Redis caches, Kafka events, client DTOs). Renaming or dropping "
            "a column immediately breaks all running v1 pods (`UndefinedColumnError`), while adding a "
            "`NOT NULL` constraint directly or running `RENAME` acquires an `ACCESS EXCLUSIVE` lock "
            "(and validating 400M rows blocks all reads/writes!). Furthermore, `extra='forbid'` (Option B) "
            "causes v1 consumers to crash with `ValidationError` as soon as v2 adds a new field to cached "
            "JSON/events, and running Alembic in every pod's `lifespan` or `initContainer` creates race "
            "conditions. Expand-and-Contract with `NOT VALID` -> `VALIDATE CONSTRAINT` (which takes only "
            "`SHARE UPDATE EXCLUSIVE`, allowing concurrent reads/writes) keeps v1 and v2 100% compatible "
            "with zero lock outages."
        ),
        "tradeoffs": (
            "Expand-and-Contract requires 2-3 separate PRs/deploys and careful discipline to actually "
            "execute the final Contract cleanup PR so technical debt and dual-write triggers don't linger."
        ),
        "followup_probe": (
            "In PostgreSQL 11+, adding a nullable or constant-default column is instant metadata-only; "
            "why does `ALTER TABLE ... ADD COLUMN ... NOT NULL` WITHOUT a default (or with a volatile "
            "default like `gen_random_uuid()`) still cause an `ACCESS EXCLUSIVE` table rewrite?"
        ),
    },
    {
        "id": "FASTAPI-28",
        "section": "fastapi",
        "number": 28,
        "title": "API Versioning Governance & Pydantic Adapter Layers",
        "domain_tag": "API Architecture",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Your external B2B FastAPI platform has 400 enterprise integrators locked onto `/v1/` while "
            "you launch `/v2/` with restructured nested payloads. Developers duplicated all 80 router "
            "files and service classes into `app/v1/` and `app/v2/`, and within 3 months, security fixes "
            "and business logic diverged between v1 and v2."
        ),
        "options": [
            "Force all 400 enterprise customers to migrate from `/v1/` to `/v2/` within 7 days by turning off `/v1/`.",
            "Keep duplicated `app/v1/` and `app/v2/` business logic trees and enforce a manual PR checklist to copy-paste every bugfix.",
            "Maintain ONE canonical internal domain/service layer; mount thin `/v1` and `/v2` `APIRouter`s whose Pydantic schemas act as anti-corruption adapters transforming v1 requests/responses to/from the canonical domain model (or Stripe-style pinned date-version middleware transforms), and emit RFC 8594 `Deprecation`/`Sunset` headers.",
            "Stop versioning URLs entirely and mutate `/orders` response fields dynamically based on the `User-Agent` header."
        ],
        "correct_index": 2,
        "architect_answer": (
            "Duplicating business logic across `app/v1` and `app/v2` guarantees behavioral drift, double "
            "testing burden, and missed security patches. Forcing 7-day migrations breaks enterprise SLAs "
            "(Option A), and `User-Agent` sniffing (Option D) destroys OpenAPI contracts and CDN caching. "
            "The Principal architecture keeps a single source of truth in the domain/service layer and "
            "treats versioned Pydantic models (`v1.OrderCreate -> DomainOrder -> v1.OrderOut`) as thin "
            "serialization adapters on separate `APIRouter(prefix='/v1')` / `APIRouter(prefix='/v2')` "
            "mounts (producing clean per-version OpenAPI specs), coupled with `Deprecation`, `Sunset`, and "
            "telemetry tracking per-client version usage before sunsetting."
        ),
        "tradeoffs": (
            "When v2 introduces fundamentally new domain capabilities (e.g., split shipments that v1 "
            "assumed were 1-to-1 with orders), the v1 adapter must implement explicit fallback rules "
            "(e.g., aggregating or rejecting multi-shipment orders with clear 409 semantics), which "
            "eventually makes supporting very old adapters costly."
        ),
        "followup_probe": (
            "How does Stripe's date-based `Stripe-Version` header + request/response gate pattern compare "
            "to FastAPI URL path versioning (`/v1/`, `/v2/`) for OpenAPI SDK generation?"
        ),
    },
    {
        "id": "FASTAPI-29",
        "section": "fastapi",
        "number": 29,
        "title": "5GB Video File Uploads to S3 Without Pod Disk Eviction or RAM Spikes",
        "domain_tag": "Streaming & Storage",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A media API exposes `POST /videos` accepting `file: UploadFile = File(...)` up to 5GB "
            "and uploads it to S3. Under concurrent uploads, pods get `Evicted` by kubelet (`ephemeral-"
            "storage` limit exceeded) because FastAPI's `UploadFile` (`SpooledTemporaryFile`) writes "
            "above 1MB to `/tmp`, and if replaced with `await file.read()`, pods OOMKill immediately."
        ),
        "options": [
            "Increase `SpooledTemporaryFile` threshold to 5GB in Starlette's `MultiPartParser` so files stay in RAM instead of `/tmp`.",
            "Eliminate proxying 5GB through FastAPI wherever possible by issuing short-lived S3 Presigned URLs / S3 Multipart Upload session tokens (plus completion webhook/callback); if server-side proxying is mandatory (e.g., inline AV scan/encryption), stream `request.stream()` (avoiding `UploadFile` full spooling) directly into S3 `UploadPart` chunks (5-16MB) with bounded memory.",
            "Attach a 500GB EBS `PersistentVolumeClaim` to each FastAPI pod mounted at `/tmp`.",
            "Switch the route to synchronous `def` and read `file.file.read(1024)` in a loop into `boto3.upload_fileobj`."
        ],
        "correct_index": 1,
        "architect_answer": (
            "Proxying multi-gigabyte uploads through API pods wastes network egress (2x bandwidth: "
            "client -> ALB -> FastAPI -> S3), pins worker slots for minutes, and either OOMs (RAM) or "
            "evicts pods (`/tmp` ephemeral storage). Option A guarantees instant OOMKill; Option C breaks "
            "ReadWriteOnce PVC scheduling across multiple HPA pods and wastes EBS IOPS. The gold-standard "
            "cloud architecture offloads data-plane bytes directly from client to S3 via Presigned URLs "
            "(or Multipart Presigned URLs for >100MB with S3 EventBridge/Lambda verification), keeping "
            "FastAPI purely on the fast control plane. When compliance/VPC rules force server-side "
            "streaming, bypass `UploadFile` multipart spooling (use raw `PUT` + `async for chunk in "
            "request.stream():` or `streaming-form-data`) and pipe 8-16MB parts into S3 Multipart Upload "
            "via `aioboto3` so pod RAM stays flat at ~16MB per upload."
        ),
        "tradeoffs": (
            "S3 Presigned Multipart uploads push client-side retry/ETag tracking complexity onto the "
            "frontend/SDK and require asynchronous malware scanning (e.g., quarantine bucket -> ClamAV "
            "worker -> clean bucket) before publishing the asset."
        ),
        "followup_probe": (
            "Why does FastAPI's `UploadFile` STILL consume `/tmp` disk even if you iterate "
            "`await file.read(65536)` inside the route handler?"
        ),
    },
    {
        "id": "FASTAPI-30",
        "section": "fastapi",
        "number": 30,
        "title": "gRPC vs GraphQL (Strawberry) vs FastAPI REST Trade-Offs",
        "domain_tag": "API Protocols & Architecture",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "You are designing a platform with three distinct interfaces: (A) internal high-frequency "
            "fraud-scoring mesh (25,000 RPS, strict <8ms p99, polyglot Python/Go/Rust services); "
            "(B) a mobile BFF where iOS/Android screens fetch varying combinations of user, orders, and "
            "recommendations over high-latency 3G; (C) a public partner webhook/API ecosystem."
        ),
        "options": [
            "Use FastAPI + JSON REST for all three interfaces so there is only one serialization format.",
            "Expose GraphQL (Strawberry) publicly to external partners with unrestricted nested depth, and use GraphQL for the 25,000 RPS Go-to-Python fraud mesh.",
            "Use gRPC over HTTP/1.1 for the mobile BFF directly from iOS/Android browsers without a proxy.",
            "Match protocol to boundary: use gRPC (Protobuf over HTTP/2) for the internal polyglot low-latency mesh (A), Strawberry GraphQL inside FastAPI with DataLoaders/persisted queries/depth limits for the mobile BFF (B), and versioned FastAPI OpenAPI REST for public partners (C)."
        ],
        "correct_index": 3,
        "architect_answer": (
            "No single protocol wins everywhere. (A) At 25,000 RPS and <8ms p99 across Go/Rust/Python, "
            "JSON text parsing + HTTP/1.1 overhead in FastAPI REST or GraphQL eats too much CPU/latency; "
            "gRPC provides compact binary Protobuf contracts, HTTP/2 multiplexing, and native streaming/"
            "deadlines. (B) For mobile BFFs over slow networks, GraphQL (e.g. Strawberry mounted on "
            "FastAPI) eliminates multi-round-trip waterfall requests and over-fetching - PROVIDED you "
            "enforce DataLoaders (preventing N+1 DB queries), query depth/complexity limits, and persisted "
            "queries. (C) Public partner APIs overwhelmingly prefer OpenAPI REST for zero-tooling curl/SDK "
            "accessibility, HTTP caching (`ETag`/`Cache-Control`), and predictable rate-limiting/WAF "
            "inspection. Option B risks GraphQL DoS on public endpoints and adds massive overhead to "
            "fraud scoring."
        ),
        "tradeoffs": (
            "Running gRPC with Python `grpcio` requires careful attention: `grpc.aio` runs on asyncio "
            "while Protobuf C-extension serialization still touches the GIL, and Kubernetes L4 load "
            "balancing breaks HTTP/2 gRPC connection multiplexing unless you use headless services, "
            "Envoy/Istio L7 gRPC balancing, or client-side xDS."
        ),
        "followup_probe": (
            "Why does standard Kubernetes ClusterIP `iptables` Service load-balancing cause severe hot-"
            "spotting for gRPC clients, and how do you solve it?"
        ),
    },
    {
        "id": "FASTAPI-31",
        "section": "fastapi",
        "number": 31,
        "title": "Starlette BaseHTTPMiddleware Buffering Bug & Pure ASGI Middleware",
        "domain_tag": "Middleware & ASGI",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "You added two custom Starlette `BaseHTTPMiddleware` classes (request timing + audit logger) "
            "to your FastAPI app. Afterward: (1) SSE token streams and 500MB `StreamingResponse` exports "
            "stall or OOMKill pods; (2) `contextvars` set inside the middleware intermittently vanish or "
            "leak; (3) p99 latency on tiny `/ping` routes rises by 4ms per middleware layer."
        ),
        "options": [
            "Rewrite performance-critical and streaming-safe middlewares as Pure ASGI middlewares implementing `__call__(self, scope, receive, send)` (only wrapping `http` scope and forwarding `send` chunks directly without buffering into memory), and understand Starlette's LIFO middleware execution order.",
            "Combine both `BaseHTTPMiddleware` subclasses into one `BaseHTTPMiddleware` and call `await response.body()` inside `dispatch()`.",
            "Set `app.middleware_stack = None` so FastAPI skips `BaseHTTPMiddleware` on `StreamingResponse` routes.",
            "Move the audit logger from `BaseHTTPMiddleware` into `lifespan`."
        ],
        "correct_index": 0,
        "architect_answer": (
            "Starlette's `BaseHTTPMiddleware` spawns an internal AnyIO task group and memory object "
            "stream (`create_memory_object_stream`) per request to wrap `call_next(request)`. This adds "
            "significant per-request coroutine/task overhead, alters `contextvars` propagation across task "
            "boundaries in subtle ways, swallows/wraps exceptions from background tasks or streaming "
            "generators, and if anyone reads/clones `response.body_iterator`, buffers entire multi-hundred-MB "
            "streams into RAM (or stalls SSE chunk flushing!). Option B explicitly buffers the whole body "
            "into RAM (`await response.body()`), breaking streaming completely. Option C breaks routing/CORS. "
            "Option D runs only once at startup/shutdown, not per request. Pure ASGI middleware (`async def "
            "__call__(self, scope, receive, send)`) operates directly on the ASGI `send` callable with "
            "zero task-group spawning and zero response buffering."
        ),
        "tradeoffs": (
            "Pure ASGI middleware is slightly more verbose to write (inspecting `scope['type'] == 'http'`, "
            "intercepting `http.response.start` headers and `http.response.body` events) than "
            "`BaseHTTPMiddleware.dispatch`, so keep a small tested template in your shared platform library."
        ),
        "followup_probe": (
            "In what order do middlewares execute when you call `app.add_middleware(A)` followed by "
            "`app.add_middleware(B)`, and why does putting `CORSMiddleware` in the wrong order cause "
            "500 error responses to fail browser CORS checks?"
        ),
    },
    {
        "id": "FASTAPI-32",
        "section": "fastapi",
        "number": 32,
        "title": "OpenAPI Schema Bloat, Startup Spikes & Production Docs Hardening",
        "domain_tag": "API Governance & Security",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A large enterprise FastAPI monolith has 650 endpoints and 1,800 Pydantic models. Cold-start "
            "OpenAPI generation on the first `/openapi.json` hit freezes the worker for 3.2 seconds and "
            "produces an 11MB JSON spec that crashes developers' Swagger UI browser tabs. Additionally, "
            "penetration testers flagged `/docs` and `/openapi.json` publicly exposing internal admin "
            "schemas in production."
        ),
        "options": [
            "Delete all Pydantic `response_model` annotations across the codebase to shrink `/openapi.json`.",
            "Disable public docs/schema in production (`openapi_url=None, docs_url=None, redoc_url=None` gated by env/internal auth), pre-generate and serve static `openapi.json` at CI build time (with `ORJSONResponse` / CDN caching for internal developer portal), and split bounded contexts into separate FastAPI sub-apps/services.",
            "Set `app.openapi = lambda: {}` in production while keeping `/docs` enabled so Swagger UI loads instantly.",
            "Serve `/docs` from a synchronous `def` endpoint so OpenAPI generation runs in AnyIO's threadpool."
        ],
        "correct_index": 1,
        "architect_answer": (
            "FastAPI lazily computes `app.openapi()` on the first request to `/openapi.json` inside the "
            "event loop, causing a multi-second freeze on huge schemas, and public `/openapi.json` + "
            "`/docs` gives attackers a complete blueprint of internal admin/shadow routes and model "
            "constraints. Option A forfeits runtime validation, serialization contracts, and internal "
            "SDK generation. Option C renders a broken empty Swagger UI. Option D doesn't fix `app.openapi()` "
            "lock-free or security exposure. Setting `openapi_url=None` (and `docs_url=None, redoc_url=None`) "
            "in public production disables the attack surface and eliminates runtime schema memory/CPU; "
            "generating `openapi.json` once in CI to publish to an authenticated internal developer portal "
            "(Backstage/Redocly) gives instant static delivery without overloading API workers."
        ),
        "tradeoffs": (
            "Disabling `/docs` in production means internal support engineers must use the authenticated "
            "staging/internal portal or exported OpenAPI spec; keep `/docs` enabled in dev/staging or "
            "behind an internal mTLS/VPN-only ingress."
        ),
        "followup_probe": (
            "How does `APIRoute(include_in_schema=False)` compare to `openapi_url=None`, and why can "
            "generating `openapi.json` in CI also catch Pydantic forward-reference (`model_rebuild`) bugs "
            "before deployment?"
        ),
    },
    {
        "id": "FASTAPI-33",
        "section": "fastapi",
        "number": 33,
        "title": "Multi-Tenant Isolation & Postgres Row-Level Security (RLS) Pooling Leak",
        "domain_tag": "Security & Multi-Tenancy",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "You enforce B2B tenant isolation using PostgreSQL Row-Level Security (RLS): each FastAPI "
            "request extracts `tenant_id` from the JWT and executes `await session.execute(text(\"SET "
            "app.tenant_id = :tid\"), {'tid': tenant_id})` at the start of the `Depends(get_db)` session. "
            "During a load test, Tenant B intermittently sees Tenant A's invoices!"
        ),
        "options": [
            "Switch from `asyncpg` to `psycopg3` because `psycopg3` automatically clears session variables on `commit()`.",
            "Store `tenant_id` in a global Python variable inside `app.state` instead of PostgreSQL session variables.",
            "Run `RESET ALL` in a `BackgroundTasks` callback after the HTTP response is sent.",
            "Replace `SET` (connection-scoped!) with `SET LOCAL app.tenant_id = ...` (or `set_config('app.tenant_id', :tid, true)`) strictly inside an active DB transaction, verify the app DB role is NOT `SUPERUSER`/`BYPASSRLS`, and configure `reset_on_return` / `DISCARD ALL` cleanly if using session pools."
        ],
        "correct_index": 3,
        "architect_answer": (
            "CRITICAL SECURITY BUG! In PostgreSQL, `SET app.tenant_id = ...` is SESSION/CONNECTION-scoped, "
            "not transaction-scoped. When SQLAlchemy returns the connection to `AsyncAdaptedQueuePool` "
            "(or PgBouncer returns it to its pool), `app.tenant_id` remains set to Tenant A's ID on that "
            "physical Postgres backend! If a subsequent request from Tenant B runs a read before setting "
            "the variable—or fails halfway and falls back—it silently queries Tenant A's rows! Using "
            "`SET LOCAL` (or `SELECT set_config('app.tenant_id', :tid, true)` with `is_local=true` which "
            "also supports bind parameters unlike `SET LOCAL`) scopes the setting strictly to the current "
            "transaction (`BEGIN ... COMMIT/ROLLBACK`), automatically clearing it when the transaction "
            "ends. Also, ensure the FastAPI DB user is NOT table owner or `BYPASSRLS` (otherwise RLS is "
            "silently skipped unless `FORCE ROW LEVEL SECURITY` is enabled). Option C runs too late and "
            "on a potentially different pooled connection!"
        ),
        "tradeoffs": (
            "`SET LOCAL` / `set_config(..., true)` requires every query—even read-only `GET`s—to run "
            "inside an explicit `BEGIN` transaction block (no autocommit reads), adding a tiny transaction "
            "wrap overhead (~0.2ms) which is well worth airtight DB-enforced tenant isolation."
        ),
        "followup_probe": (
            "Why does `SET LOCAL app.tenant_id = :tid` fail with a PostgreSQL syntax error in `asyncpg`, "
            "and why is `SELECT set_config('app.tenant_id', :tid, true)` safer than f-string interpolation?"
        ),
    },
    {
        "id": "FASTAPI-34",
        "section": "fastapi",
        "number": 34,
        "title": "Read-Replica Lag & Read-Your-Own-Writes Consistency in FastAPI",
        "domain_tag": "Database & Consistency",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "To offload read traffic (85% reads), you route FastAPI `GET` endpoints to an AWS Aurora/"
            "Postgres read replica and `POST/PUT/DELETE` to the primary writer. Users create a project "
            "(`POST /projects` -> `201`), immediately redirect to `GET /projects/{id}`, and get `404 "
            "Not Found` whenever replica lag spikes from 5ms to 250ms."
        ),
        "options": [
            "Route 100% of all `GET` and `POST` traffic back to the primary writer permanently.",
            "Add `await asyncio.sleep(0.5)` at the end of every `POST`/`PUT`/`DELETE` handler so replication catches up before returning `201`.",
            "Implement Read-Your-Own-Writes via a short-lived signed cookie/header or Redis marker (`write_ts` / Postgres LSN `pg_current_wal_lsn()`) so requests within the lag window (e.g., 2-5s post-write or until replica `pg_last_wal_replay_lsn() >= target_lsn`) route to the primary writer, while all other reads scale on replicas.",
            "Set `isolation_level='SERIALIZABLE'` on the read-replica `AsyncEngine` so it blocks until the primary catches up."
        ],
        "correct_index": 2,
        "architect_answer": (
            "Asynchronous replication means read replicas lag behind the primary by milliseconds to seconds "
            "under write bursts. Option A throws away read-scaling capacity; Option B degrades p99 latency "
            "for every mutation and still fails when lag exceeds 500ms; Option D is false (`SERIALIZABLE` "
            "on a replica only guarantees snapshot consistency against the replica's current WAL position, "
            "never waiting for primary WAL). Routing reads selectively via a FastAPI DB-routing dependency: "
            "either (a) returning `201` with the created payload directly (so the UI avoids an immediate "
            "re-fetch) PLUS setting a short-TTL sticky-to-primary token (`session_primary_until` in "
            "Redis/cookie for 3-5s) per user/tenant after mutations, or (b) passing the writer's WAL LSN "
            "and checking replica replay LSN with fallback to primary, preserves Read-Your-Own-Writes "
            "consistency while keeping ~95%+ of reads on replicas."
        ),
        "tradeoffs": (
            "Sticky-primary cookies/Redis markers for 3-5s are far simpler and faster than querying "
            "`pg_last_wal_replay_lsn()` on every read, though during a rare 10-second replica lag spike "
            "a 3s window may still miss unless coupled with LSN verification on critical endpoints."
        ),
        "followup_probe": (
            "How do you configure SQLAlchemy's `Session.get_bind()` or two separate FastAPI dependencies "
            "(`get_write_db` vs `get_read_db`) cleanly without accidentally issuing a lazy write on the "
            "read-only replica?"
        ),
    },
    {
        "id": "FASTAPI-35",
        "section": "fastapi",
        "number": 35,
        "title": "High-Throughput Ingestion: SQLAlchemy ORM vs asyncpg COPY Protocol",
        "domain_tag": "Database & Throughput",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A FastAPI telemetry collector ingests 400,000 IoT events/minute in batches of 2,000 rows "
            "into PostgreSQL. Using SQLAlchemy `session.add_all([TelemetryEvent(**r) for r in rows])`, "
            "each 2,000-row batch takes 1,100ms (mostly Python ORM state tracking, UUID/PK mapping, and "
            "multi-row parameter binding), saturating worker CPU and falling behind ingress."
        ),
        "options": [
            "Decouple bursty HTTP ingestion via an in-process/Kafka micro-batch buffer and write directly to Postgres using `asyncpg` binary/text `copy_records_to_table()` (or SQLAlchemy Core `insert()` with unnest arrays if `ON CONFLICT` upserts are needed), bypassing ORM unit-of-work overhead.",
            "Switch from `asyncpg` to `aiomysql` or SQLite WAL inside the pod because Postgres cannot ingest 400k rows/min.",
            "Call `await session.flush()` inside a `for` loop after each of the 2,000 `TelemetryEvent` objects.",
            "Increase `AsyncEngine` `pool_size` from 10 to 100 so more ORM `add_all` batches run concurrently on the same CPU core."
        ],
        "correct_index": 0,
        "architect_answer": (
            "400k rows/min is only ~6,700 rows/sec—trivial for PostgreSQL, which easily handles 50k-100k+ "
            "rows/sec via `COPY`. The bottleneck is SQLAlchemy ORM's Unit-of-Work state machine creating "
            "2,000 instrumented Python instances and generating 2,000 individual `INSERT`s (or huge bound "
            "tuples) on the event loop! `asyncpg`'s native `Connection.copy_records_to_table()` streams "
            "PostgreSQL's binary `COPY IN` protocol directly, cutting a 2,000-row write from 1,100ms to "
            "<15ms (~70x faster!). When deduplication (`ON CONFLICT DO NOTHING/UPDATE`) is required, "
            "either `COPY` into a `TEMP` staging table then `INSERT ... SELECT ... ON CONFLICT`, or pass "
            "columnar arrays to `INSERT INTO t SELECT * FROM UNNEST($1::uuid[], $2::timestamptz[], ...)` "
            "via SQLAlchemy Core `text()`/`insert()`. Option C triggers 2,000 DB round-trips per batch! "
            "Option D increases CPU/lock contention."
        ),
        "tradeoffs": (
            "`COPY` bypasses SQLAlchemy ORM defaults/events (`onupdate`, Python-side UUID generators) "
            "and fails the entire batch on a single bad constraint unless staged through a temporary "
            "table or validated upstream with Pydantic `TypeAdapter`."
        ),
        "followup_probe": (
            "Why does `INSERT INTO ... SELECT * FROM UNNEST(...)` outperform multi-row `VALUES (...), "
            "(...), ...` in Postgres for 5,000-row upserts when using `asyncpg`?"
        ),
    },
    {
        "id": "FASTAPI-36",
        "section": "fastapi",
        "number": 36,
        "title": "Webhook Ingestion, HMAC Verification & ASGI Request Body Re-Reading",
        "domain_tag": "Security & Webhooks",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Your FastAPI webhook receiver `/webhooks/stripe` verifies `Stripe-Signature` HMAC-SHA256 "
            "over raw request bytes inside a dependency, then parses the Pydantic payload in the route. "
            "Two issues occur: (1) adding a logging `BaseHTTPMiddleware` that calls `await request.body()` "
            "causes the route handler to hang forever; (2) verifying HMAC using `json.dumps(payload)` "
            "fails intermittently due to whitespace/key-order differences, and attackers replayed a "
            "valid captured webhook 50 times."
        ),
        "options": [
            "Disable HMAC verification and verify webhooks solely by checking the `User-Agent: Stripe` header.",
            "Re-serialize the parsed Pydantic model with `model.model_dump_json()` before computing HMAC-SHA256.",
            "Read raw `bytes` via `await request.body()` once in a FastAPI dependency (avoiding `BaseHTTPMiddleware` body consumption), validate HMAC-SHA256 over the exact raw bytes using `hmac.compare_digest`, enforce a tight timestamp tolerance (e.g., `abs(now - ts) <= 300s`) + Redis/DB event-ID deduplication, and enqueue asynchronously returning `202`/`200` fast.",
            "Compare the computed hex digest with `==` instead of `hmac.compare_digest` so FastAPI short-circuits invalid requests faster."
        ],
        "correct_index": 2,
        "architect_answer": (
            "First, `BaseHTTPMiddleware` consuming `request.stream()` breaks downstream ASGI body reads "
            "unless cached/replayed in a pure ASGI wrapper (and FastAPI routes cache `request._body` only "
            "within the same `Request` instance). Second, HMAC signatures are computed over exact wire "
            "bytes—re-serializing parsed JSON (Option B) alters whitespace, float formatting (`10.0` vs "
            "`10`), and Unicode escaping, breaking signatures. Third, comparing signatures with `==` "
            "(Option D) introduces timing side-channels; always use constant-time `hmac.compare_digest()`. "
            "Finally, HMAC alone doesn't stop replay attacks: checking the signed `t=` timestamp within "
            "a 5-minute window AND recording `event_id` idempotency before fast-acknowledging (`200`/`202` "
            "after durable enqueue) prevents duplicates and Stripe 5-second timeout retries."
        ),
        "tradeoffs": (
            "Enforcing a strict 300s timestamp replay window requires NTP clock synchronization across "
            "pods (e.g. AWS Time Sync / chrony) and means legitimate vendor retries delayed >5 minutes "
            "must re-sign with a fresh timestamp (which Stripe does, whereas custom partners might not)."
        ),
        "followup_probe": (
            "If you MUST enforce a 1MB max body size on `/webhooks/*` before `await request.body()` "
            "allocates memory (protecting against chunked Transfer-Encoding DoS without `Content-Length`), "
            "how do you enforce it at the ASGI `receive` level?"
        ),
    },
    {
        "id": "FASTAPI-37",
        "section": "fastapi",
        "number": 37,
        "title": "Two-Tier Caching (L1 + Redis) & Cache Stampede Prevention",
        "domain_tag": "Caching & Performance",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A FastAPI product-config endpoint serves 12,000 RPS from Redis (`TTL=300s`). Every 5 "
            "minutes when the hottest key `tenant:global:features` expires (recomputation takes 800ms "
            "in Postgres), 9,600 concurrent requests miss Redis simultaneously and slam Postgres, "
            "driving DB CPU to 100% and causing a 15-second brownout."
        ),
        "options": [
            "Set `TTL=0` (infinite TTL) in Redis and never expire cached keys.",
            "Combine per-pod singleflight (`asyncio.Lock` keyed per cache key) with distributed Redis `SET NX` recomputation lock / Stale-While-Revalidate (or XFetch probabilistic early expiration) plus a tiny in-process L1 TTL cache (`cachetools.TTLCache` 2-5s) for ultra-hot read keys.",
            "Decorate the async route handler with `@functools.lru_cache(maxsize=1024)`.",
            "Increase Redis `maxmemory` and SQLAlchemy `pool_size=500` so all 9,600 stampede queries reach Postgres simultaneously."
        ],
        "correct_index": 1,
        "architect_answer": (
            "A thundering-herd cache stampede occurs when thousands of concurrent readers miss an expired "
            "key during its 800ms rebuild window. Option C (`@lru_cache` on an `async def` function) "
            "caches the coroutine object itself—raising `RuntimeError: cannot reuse already awaited "
            "coroutine` on the second call! Option A serves permanently stale config. Option D melts "
            "Postgres. Combining: (1) a tiny 2-5s L1 in-process cache (`aiocache`/bounded `TTLCache`) "
            "absorbing 12,000 RPS down to a few Redis reads/sec per pod; (2) per-pod singleflight "
            "(`asyncio.Lock` per key) so at most 1 coroutine per pod queries Redis/DB on miss; and "
            "(3) Stale-While-Revalidate (storing `{value, soft_ttl, hard_ttl}` in Redis so 1 worker "
            "acquires a `SET NX` lock to refresh asynchronously while others keep serving slightly stale "
            "data, or XFetch early probabilistic refresh) completely eliminates Postgres stampedes."
        ),
        "tradeoffs": (
            "L1 in-process caching introduces brief cross-pod inconsistency (up to L1 TTL, e.g., 3s) "
            "unless invalidated via Redis Pub/Sub, and Stale-While-Revalidate requires careful handling "
            "if stale data is strictly forbidden for financial balances."
        ),
        "followup_probe": (
            "How does the XFetch (optimal probabilistic cache stampede prevention) formula decide when "
            "to refresh a key early before its Redis TTL actually hits zero?"
        ),
    },
    {
        "id": "FASTAPI-38",
        "section": "fastapi",
        "number": 38,
        "title": "Python GIL, Free-Threading (PEP 703 / 3.13t) vs Dedicated Compute Architecture",
        "domain_tag": "Runtime & GIL Strategy",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Your VP of Engineering asks whether upgrading your FastAPI + PyTorch + Pandas + "
            "`cryptography` + `asyncpg` production stack to Python 3.13's experimental free-threaded "
            "build (`python3.13t`, `--disable-gil`) will let you replace multi-worker Gunicorn with a "
            "single multi-threaded process to share a 6GB in-memory embedding index across 16 cores."
        ),
        "options": [
            "Migrate immediately to `python3.13t` in production; all PyPI C-extensions (`numpy`, `torch`, `pydantic_core`, `asyncpg`) automatically support lock-free multi-threading with zero performance penalty.",
            "Run `python3.13t` with `PYTHON_GIL=1` because that gives 2x faster single-thread performance while still sharing memory across workers.",
            "Use Python `threading.Thread` inside standard CPython 3.12 because `asyncio` automatically disables the GIL on `await`.",
            "Advise against `python3.13t` as a drop-in production silver bullet right now: many C-extensions still re-enable the GIL at import time if lacking `Py_MOD_GIL_NOT_USED`, single-threaded execution has ~5-10% overhead, and `asyncio` still runs 1 event loop per thread; instead, share the 6GB index via OS `fork` + `gc.freeze()`, `mmap`/Arrow IPC, or a dedicated Rust/C++/Triton vector service."
        ],
        "correct_index": 3,
        "architect_answer": (
            "PEP 703 (`python3.13t`) is a milestone, NOT a zero-cost drop-in for complex FastAPI + ML "
            "production stacks yet. First, if ANY imported C-extension (`PyTorch`, `asyncpg`, `lxml`, "
            "legacy wheels) hasn't declared `Py_MOD_GIL_NOT_USED`, CPython 3.13t dynamically RE-ENABLES "
            "the GIL at runtime with a warning! Second, free-threading incurs ~5-10% single-thread CPU "
            "overhead (biased reference counting / mimicking locks), and `asyncio` event loops are still "
            "single-threaded per loop (you'd still have to explicitly dispatch across a threadpool). "
            "Option A is dangerously inaccurate; Option B disables free-threading (`PYTHON_GIL=1`) while "
            "paying `3.13t` overhead; Option C is false (`await` yields coroutines, it doesn't disable "
            "the GIL). Today, sharing a 6GB read-only embedding index is cleanest via `mmap` / Apache "
            "Arrow shared memory across Gunicorn workers or isolating search in a dedicated Qdrant/"
            "FAISS/Triton C++ service queried asynchronously via gRPC/HTTP."
        ),
        "tradeoffs": (
            "Moving the 6GB index into a dedicated vector/inference service adds 1-2ms IPC/network "
            "latency per lookup, but decouples FastAPI web scaling from GPU/high-RAM index nodes."
        ),
        "followup_probe": (
            "What is the difference between Python 3.12+ Per-Interpreter GIL (PEP 684 subinterpreters) "
            "and Python 3.13t Free-Threading (PEP 703) for CPU-bound FastAPI workloads?"
        ),
    },
    {
        "id": "FASTAPI-39",
        "section": "fastapi",
        "number": 39,
        "title": "Async Pytest Isolation, Event Loop Mismatch & Dependency Overrides",
        "domain_tag": "Testing & Quality",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Your FastAPI + `pytest-asyncio` test suite passes test #1, then fails tests #2-#200 with "
            "`RuntimeError: Task ... got Future attached to a different loop` and `asyncpg.exceptions."
            "InterfaceError: another operation is in progress`. Developers used synchronous `TestClient(app)` "
            "alongside a module-scoped `AsyncEngine` and function-scoped `pytest-asyncio` event loops."
        ),
        "options": [
            "Use `httpx.AsyncClient(transport=ASGITransport(app=app), base_url='http://test')` in `async def` tests with `asgi-lifespan` (or aligned `asyncio_default_fixture_loop_scope = 'session'` / per-test engine disposal), isolate DB state via an outer transaction + `join_transaction_mode='create_savepoint'` rollback per test, and swap external clients cleanly via `app.dependency_overrides`.",
            "Set `poolclass=QueuePool` with `pool_size=1` and reuse a single global `AsyncSession` across all parallel `pytest-xdist` workers.",
            "Call `asyncio.set_event_loop(asyncio.new_event_loop())` inside every test function without closing the SQLAlchemy `AsyncEngine`.",
            "Disable `lifespan` in tests and mock out SQLAlchemy entirely with `unittest.mock.MagicMock` for all repository integration tests."
        ],
        "correct_index": 0,
        "architect_answer": (
            "`TestClient(app)` creates its own private AnyIO portal/event loop in a background thread! "
            "Mixing `TestClient` (or creating a new function-scoped `pytest-asyncio` loop per test) with "
            "a module-scoped `AsyncEngine`/`asyncpg` pool binds `asyncpg` sockets to the first loop, "
            "causing `attached to a different loop` on test #2. Using `httpx.AsyncClient(transport="
            "ASGITransport(app=app))` runs tests on the exact same asyncio loop as FastAPI; aligning "
            "`pytest-asyncio`'s `loop_scope='session'` (or creating the `AsyncEngine` per test/loop and "
            "disposing it in fixture teardown) guarantees loop affinity. Using SQLAlchemy 2.0's "
            "`join_transaction_mode='create_savepoint'` rolls back every test's commits cleanly in <2ms "
            "without truncating tables, and `app.dependency_overrides[get_stripe] = fake_stripe` swaps "
            "external boundaries deterministically. Option B causes cross-test corruption; Option C "
            "creates the exact loop-mismatch bug; Option D misses real SQL/Postgres constraint bugs."
        ),
        "tradeoffs": (
            "Session-scoped transaction savepoint rollbacks run 10-50x faster than recreating schemas "
            "per test, but cannot test multi-connection isolation levels (`SERIALIZABLE` conflicts or "
            "detached `BackgroundTasks` sessions) without a dedicated cleanup/truncate fixture."
        ),
        "followup_probe": (
            "Why does `httpx.AsyncClient(transport=ASGITransport(app=app))` NOT automatically trigger "
            "FastAPI's `lifespan` startup/shutdown events unless you wrap `app` with `LifespanManager`?"
        ),
    },
    {
        "id": "FASTAPI-40",
        "section": "fastapi",
        "number": 40,
        "title": "Structured Logging, PII Redaction & Non-Blocking Async Log I/O",
        "domain_tag": "Observability & Security",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A PCI-compliant FastAPI service logs structured JSON via `structlog` to `stdout` (which "
            "FluentBit tails from container files) and also writes to a local `RotatingFileHandler`. "
            "During a 3x traffic burst, p99 latency spikes from 40ms to 700ms when disk I/O saturates, "
            "AND security discovers raw `Authorization` headers and SSNs logged inside `ValidationError` "
            "exception payloads."
        ),
        "options": [
            "Disable all application logging in production (`logging.disable(logging.CRITICAL)`).",
            "Write logs synchronously inside `async def` using `open('/var/log/app.log', 'a')` to avoid `RotatingFileHandler` lock overhead.",
            "Offload log emission via stdlib `QueueHandler` -> dedicated `QueueListener` background thread writing JSON to `stdout` ONLY (dropping local `RotatingFileHandler` disk I/O), bind `request_id`/`trace_id`/`tenant_id` via `structlog.contextvars`, and enforce a mandatory `structlog` PII-scrubbing processor + custom `RequestValidationError` handler omitting raw sensitive inputs.",
            "Encrypt every log line with RSA-4096 synchronously on the event loop before printing to `stdout`."
        ],
        "correct_index": 2,
        "architect_answer": (
            "Synchronous Python `logging` handlers acquire `threading.RLock()` and perform blocking "
            "`write()` syscalls directly on the FastAPI event loop thread! Under container disk pressure "
            "or `stdout` pipe backpressure (when FluentBit lags), `logger.info()` blocks every coroutine "
            "in the worker. Additionally, FastAPI's default `RequestValidationError` handler (or logging "
            "`exc.errors()` with `input` values in Pydantic v2) can reflect raw secrets/PII into logs! "
            "Routing logs through `logging.handlers.QueueHandler` (non-blocking in-memory bounded queue "
            "with drop-oldest/metrics on overflow) + a background `QueueListener` thread writing JSON to "
            "`stdout` decouples event-loop latency from disk/pipe stalls. Using `structlog` processors "
            "with `contextvars` automatically attaches correlation IDs while scrubbing keys (`password`, "
            "`authorization`, `ssn`, regex PANs) centrally before serialization."
        ),
        "tradeoffs": (
            "A bounded `QueueHandler` protects p99 API latency during severe FluentBit/stdout stalls by "
            "dropping excess debug/info logs once full (or blocking only on `AUDIT` events routed to a "
            "durable stream), and a sudden `SIGKILL`/OOM may lose the last few milliseconds of queued logs."
        ),
        "followup_probe": (
            "In Pydantic v2 `ValidationError`, why can `e.errors(include_input=False)` prevent secret "
            "leakage compared to default `str(e)` or `e.errors()`?"
        ),
    },
    {
        "id": "FASTAPI-41",
        "section": "fastapi",
        "number": 41,
        "title": "CORS Preflight Storms, Vary Headers & Reverse Proxy Spoofing",
        "domain_tag": "Edge & HTTP Security",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Your public FastAPI API is fronted by CloudFront -> AWS ALB -> Uvicorn (`--proxy-headers "
            "--forwarded-allow-ips='*'`). Two problems surface: (1) browser SPA traffic triggers an "
            "`OPTIONS` preflight before every `POST`, doubling origin RPS and intermittently returning "
            "wrong `Access-Control-Allow-Origin` headers cached by CloudFront; (2) an attacker bypasses "
            "IP allowlists by sending `X-Forwarded-For: 10.0.0.5`."
        ),
        "options": [
            "Set `allow_origins=['*']` with `allow_credentials=True` so CloudFront caches one universal CORS header for every domain.",
            "Set `Access-Control-Max-Age` (`max_age=86400`) on `CORSMiddleware`, ensure `Vary: Origin` is emitted (and configured in CloudFront cache policy) whenever specific origins are echoed, and lock `--forwarded-allow-ips` strictly to your ALB/VPC CIDR (never `'*'` if pods are ever reachable bypassing ALB) or terminate CORS at API Gateway/CloudFront.",
            "Remove `CORSMiddleware` from FastAPI and return `200 OK` from every `GET` endpoint for `OPTIONS`.",
            "Disable `--proxy-headers` and read `request.headers['X-Forwarded-For'].split(',')[0]` directly in FastAPI dependencies for IP allowlisting."
        ],
        "correct_index": 1,
        "architect_answer": (
            "Three critical edge issues here: (1) Without `max_age=86400` (browser-capped ~2h in Chrome/"
            "24h in Firefox) and CloudFront caching `OPTIONS` properly, every authenticated `POST`/`PUT` "
            "fires an uncached `OPTIONS` preflight to FastAPI, doubling RPS. (2) Echoing a dynamic "
            "`Access-Control-Allow-Origin: https://app.example.com` without `Vary: Origin` lets CDNs "
            "cache Origin A's header and serve it to Origin B (breaking B's browser CORS!). Note Option A "
            "is illegal per Fetch spec (`*` + `Access-Control-Allow-Credentials: true` is rejected by "
            "browsers). (3) `--forwarded-allow-ips='*'` tells Uvicorn to blindly trust client-supplied "
            "`X-Forwarded-For` / `X-Forwarded-Proto` headers, and Option D (`.split(',')[0]`) is even "
            "more trivially spoofable (clients prepend `10.0.0.5,` to the leftmost slot)! Restricting "
            "`--forwarded-allow-ips` to the trusted proxy/VPC CIDR (or parsing rightmost untrusted hop) "
            "prevents IP spoofing."
        ),
        "tradeoffs": (
            "Setting a long `Access-Control-Max-Age` reduces `OPTIONS` RPS dramatically, but means if you "
            "revoke an allowed origin or tighten allowed headers, existing browser tabs retain cached "
            "preflight permissions until their `max_age` expires."
        ),
        "followup_probe": (
            "Why does reading the RIGHTMOST non-proxy IP in `X-Forwarded-For` defeat header spoofing "
            "compared to reading the LEFTMOST IP (`split(',')[0]`)?"
        ),
    },
    {
        "id": "FASTAPI-42",
        "section": "fastapi",
        "number": 42,
        "title": "Liveness vs Readiness Probes & Cascading Kubernetes Restart Loops",
        "domain_tag": "Kubernetes & Reliability",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A team wired `/healthz` (used for Kubernetes `livenessProbe` AND `readinessProbe`) to run "
            "`await db.execute(text('SELECT 1'))` and `await redis.ping()`. During a 4-second AWS RDS "
            "Multi-AZ failover, every FastAPI pod fails `/healthz`. Kubernetes immediately kills and "
            "restarts ALL 80 pods simultaneously (`CrashLoopBackOff`), turning a 4-second DB blip into "
            "a 6-minute total platform outage from cold-start thundering herds."
        ),
        "options": [
            "Keep `SELECT 1` inside `livenessProbe` and reduce `failureThreshold=1` and `timeoutSeconds=1` so Kubernetes restarts pods even faster.",
            "Remove both `livenessProbe` and `readinessProbe` completely so Kubernetes never removes or restarts pods.",
            "Separate probes cleanly: `/livez` (`livenessProbe`) checks ONLY process/event-loop responsiveness (no external DB/Redis calls!) plus `startupProbe` for slow cold starts; `/readyz` (`readinessProbe`) verifies critical local readiness/dependency reachability with cached or tight-timeout checks so transient DB blips stop traffic routing without killing healthy pods.",
            "Make `/healthz` execute `SELECT COUNT(*) FROM orders` so Kubernetes validates both DB connectivity and table integrity."
        ],
        "correct_index": 2,
        "architect_answer": (
            "Checking external dependencies (Postgres, Redis, upstream APIs) inside a Kubernetes "
            "`livenessProbe` is a classic distributed-systems anti-pattern! Restarting a healthy FastAPI "
            "pod cannot fix an RDS failover—instead, killing all 80 pods simultaneously destroys warm "
            "pools/caches and triggers a massive cold-start CPU & connection storm against the newly "
            "promoted RDS primary. Liveness (`/livez`) should ONLY verify the FastAPI process isn't "
            "deadlocked (e.g., an event-loop watchdog or lightweight `200 OK`). Readiness (`/readyz`) "
            "tells the Service/ALB whether to route traffic to the pod—and even there, avoid hammering "
            "Postgres every 2s * 80 pods or failing readiness across ALL pods simultaneously if the app "
            "can still serve degraded/cached routes or recover pools faster when DB returns."
        ),
        "tradeoffs": (
            "If `/readyz` fails on all 80 pods during a brief Redis/DB blip, Kubernetes removes all "
            "endpoints, which can cause Ingress controllers to fall back or drop keep-alive pools; for "
            "non-critical caches (Redis rate limiter), keep `/readyz` passing in degraded mode while "
            "alerting via metrics."
        ),
        "followup_probe": (
            "If a FastAPI worker has a genuine event-loop deadlock (e.g. accidental infinite sync loop "
            "or C-extension deadlock), why does a `def livez()` route STILL return 200 OK while `async "
            "def livez()` catches the deadlock?"
        ),
    },
    {
        "id": "FASTAPI-43",
        "section": "fastapi",
        "number": 43,
        "title": "SSRF Protection, DNS Rebinding TOCTOU & IPv6-Mapped Metadata Attacks",
        "domain_tag": "Security & AppSec",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Your FastAPI service includes an `import-from-url` endpoint (`POST /assets/fetch`) that "
            "fetches user-provided webhook/image URLs via `httpx.AsyncClient`. A developer blocked "
            "`localhost` and `169.254.169.254` by string-matching `urlparse(url).hostname`. Penetration "
            "testers still exfiltrated AWS EC2 IAM credentials via `http://[::ffff:169.254.169.254]/`, "
            "`302` redirects from `https://evil.com`, and a DNS rebinding attack (`rebind.evil.com` -> "
            "public IP on first lookup, `169.254.169.254` on second)."
        ),
        "options": [
            "Expand the regex blocklist to also reject `127.0.0.1` and `::ffff:` substrings in the URL string.",
            "Run `socket.getaddrinfo(hostname)` in a FastAPI validator, check `ip.is_private`, and then pass the original URL string to `httpx.AsyncClient(follow_redirects=True)`.",
            "Switch from `httpx` to `aiohttp` because `aiohttp` blocks RFC1918 and link-local metadata IPs by default.",
            "Enforce egress isolation (IMDSv2 hop-limit=1 + VPC egress proxy/firewall denying `169.254.169.254` & RFC1918) AND implement an `httpx` custom `AsyncBaseTransport`/socket hook that disables automatic redirects (`follow_redirects=False`), resolves DNS once, unwraps IPv6-mapped IPv4 (`ip.ipv4_mapped`), rejects non-global IPs (`not ip.is_global`), and pins the TCP connection to that exact validated IP with SNI/Host preserved."
        ],
        "correct_index": 3,
        "architect_answer": (
            "URL string checks fail against decimal/octal IPs (`http://2852039166`), IPv6-mapped IPv4 "
            "(`::ffff:169.254.169.254`), URL parser differentials, and HTTP `302` redirects. Even Option B "
            "(resolve-then-call `httpx(url)`) fails due to DNS rebinding TOCTOU: the OS/httpx resolver "
            "queries DNS a second time inside `httpx` and receives `169.254.169.254` (TTL=0)! Option C "
            "is false. Defense-in-depth requires BOTH network-layer controls (IMDSv2 with `HttpPutResponse"
            "HopLimit=1` blocking container hops + isolated egress proxy/NetworkPolicy blocking private "
            "CIDRs) AND application-layer SSRF hardening: `follow_redirects=False` (re-validating every "
            "`Location` hop explicitly), resolving IP once, normalizing `ip.ipv4_mapped or ip`, checking "
            "`ip.is_global and not ip.is_multicast`, and connecting directly to the pinned IP while "
            "passing `Host` and TLS `sni_hostname`."
        ),
        "tradeoffs": (
            "Routing outbound user-supplied fetches through a dedicated egress proxy (like Smokescreen/"
            "Envoy in an isolated subnet) adds an extra network hop (~2ms), but protects all microservices "
            "uniformly without duplicating subtle socket/TLS SNI pinning logic in Python."
        ),
        "followup_probe": (
            "Why does connecting to a pinned IP string `https://93.184.216.34/` with `Host: example.com` "
            "fail TLS certificate validation unless you explicitly configure `sni_hostname` in `httpx`?"
        ),
    },
    {
        "id": "FASTAPI-44",
        "section": "fastapi",
        "number": 44,
        "title": "Keyset/Cursor Pagination vs Offset Performance & Duplicate Drift",
        "domain_tag": "Database & API Design",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Your `GET /v1/audit-logs?page=5000&limit=50` endpoint uses `SELECT ... ORDER BY created_at "
            "DESC OFFSET 250000 LIMIT 50` on a 100M-row Postgres table. Deep-page queries take 4.8 "
            "seconds (scanning and discarding 250,000 rows), and under 500 writes/sec, users scrolling "
            "pages see duplicate rows and skipped records."
        ),
        "options": [
            "Replace `OFFSET` with Keyset (Cursor) Pagination using a deterministic tie-breaker index `(created_at DESC, id DESC)` and row-value comparison `(created_at, id) < (:cursor_ts, :cursor_id)`, encoding the cursor as an opaque base64url + HMAC-signed token (and avoiding `COUNT(*)` total counts on every page).",
            "Add an in-memory Redis cache of `page=1..10000` updated on every single audit log insert.",
            "Increase `work_mem` in PostgreSQL to 4GB so `OFFSET 250000` sorts instantaneously in RAM.",
            "Switch `OFFSET` to `LIMIT 50` without an `ORDER BY` clause so Postgres uses sequential scan order."
        ],
        "correct_index": 0,
        "architect_answer": (
            "`OFFSET N` forces PostgreSQL to walk and discard `N` index/heap entries on every request "
            "(`O(N)` cost) and shifts row boundaries whenever new rows insert at the top (`created_at "
            "DESC`), causing duplicates when scrolling forward. Keyset pagination with a composite "
            "index `(created_at DESC, id DESC)` and tuple comparison `(created_at, id) < (:ts, :id)` "
            "seeks directly in `O(log N)` (<2ms even at row 99,000,000!) and remains immune to new "
            "inserts. Including a unique tie-breaker (`id`) prevents skipping rows with identical "
            "timestamps, and wrapping the cursor in an opaque base64url payload (optionally HMAC-signed "
            "to prevent client tampering/SQL type errors) hides internal schema details. Also drop "
            "`SELECT COUNT(*)` from every page response (which itself full-scans millions of visible "
            "tuples) and fetch `limit + 1` rows to compute `has_more`."
        ),
        "tradeoffs": (
            "Keyset pagination does not natively support jumping arbitrarily to 'Page 47' or 'Total "
            "Pages: 12,400'; if UI requires jump-to-page, pair with approximate counts (`reltuples`) "
            "or dedicated search engines (Elasticsearch/OpenSearch) for limited windows."
        ),
        "followup_probe": (
            "Why must you write `(created_at, id) < (:ts, :id)` (row-value tuple comparison) instead of "
            "`created_at < :ts AND id < :id` in PostgreSQL, and how does `NULL` handling affect the index?"
        ),
    },
    {
        "id": "FASTAPI-45",
        "section": "fastapi",
        "number": 45,
        "title": "GZipMiddleware CPU Bottlenecks & BREACH Side-Channel Risk",
        "domain_tag": "Security & Compression",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A team enabled FastAPI's `GZipMiddleware(minimum_size=500, compresslevel=9)` across all "
            "routes. Two issues appear: (1) compressing large 5MB JSON responses at level 9 freezes the "
            "Uvicorn event loop for 280ms per response; (2) a security review flags BREACH vulnerability "
            "on `/api/search?q=...` which reflects user query input alongside CSRF tokens/secrets in "
            "the same compressed HTTPS response."
        ),
        "options": [
            "Increase `compresslevel` to 9 only on `StreamingResponse` routes because zlib streams asynchronously.",
            "Remove `GZipMiddleware` from Python API workers: offload compression (Brotli/zstd/gzip level 4-5) to the edge reverse proxy/CDN (Nginx/Envoy/CloudFront) to free Python's event loop, and disable HTTP compression on endpoints that reflect untrusted user input alongside secret tokens (or use per-request masked secrets / `Cache-Control: no-transform`).",
            "Lower `minimum_size` to `1` byte so even `204 No Content` and small auth responses are compressed.",
            "Use `GZipMiddleware` inside `ThreadPoolExecutor` without addressing the reflected secret + user-input endpoint."
        ],
        "correct_index": 1,
        "architect_answer": (
            "Starlette's `GZipMiddleware` runs pure-CPU `gzip.compress` (zlib level 9) synchronously on "
            "the single-threaded asyncio event loop, holding the GIL and stalling all concurrent requests. "
            "Worse, HTTP-level compression (gzip/Brotli) over TLS leaks length-oracle side channels "
            "(BREACH attack) whenever an endpoint combines attacker-controlled reflected input (`?q=`) "
            "and a static secret (CSRF token, API key, session secret) in the same compressed body. "
            "Offloading compression to C/Rust edge proxies (Nginx, Envoy, CloudFront) with sane levels "
            "(gzip 4-5 / Brotli 4) saves Python event-loop CPU, while excluding sensitive/reflected "
            "endpoints from compression (or randomizing/separating secrets) mitigates BREACH."
        ),
        "tradeoffs": (
            "Moving compression from FastAPI to an Envoy/Nginx sidecar means uncompressed traffic crosses "
            "localhost (negligible) or internal VPC (slightly higher intra-cluster bandwidth between "
            "ALB and pod if compression happens only at CloudFront/ALB)."
        ),
        "followup_probe": (
            "Why does Starlette's `GZipMiddleware` wrap `BaseHTTPMiddleware`-style responder logic, and "
            "what happens to `Content-Length` vs `Transfer-Encoding: chunked` when streaming responses "
            "pass through it?"
        ),
    },
    {
        "id": "FASTAPI-46",
        "section": "fastapi",
        "number": 46,
        "title": "Long-Running Operations: RFC 7231 202 Accepted vs Gateway 29s Hard Timeouts",
        "domain_tag": "API Design & Async Jobs",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A compliance PDF-bundle generator endpoint `POST /exports/compliance` takes 35-90 seconds "
            "to assemble and sign 500 documents. AWS API Gateway (hard 29s integration timeout) and "
            "Cloudflare (100s timeout) terminate the connection with `504 Gateway Timeout`, causing client "
            "SDKs to retry and trigger duplicate expensive jobs."
        ),
        "options": [
            "Switch from AWS API Gateway to direct EC2 NodePorts so clients can hold HTTP connections open for 10 minutes.",
            "Return `200 OK` immediately with an empty PDF and tell users to guess when the file appears in S3.",
            "Adopt the Asynchronous Request-Reply pattern: `POST /exports/compliance` (with `Idempotency-Key`) durably enqueues the job and returns `202 Accepted` in <50ms with `Location: /exports/jobs/{job_id}` and `Retry-After: 5`; clients poll `/exports/jobs/{job_id}` (or subscribe via SSE/webhook), receiving `303 See Other` / presigned S3 URL upon completion.",
            "Stream fake space characters `' '` every 5 seconds inside `StreamingResponse` until the PDF is ready, then emit the PDF binary."
        ],
        "correct_index": 2,
        "architect_answer": (
            "Holding synchronous HTTP connections open for 35-90 seconds across API gateways, mobile "
            "proxies, and Uvicorn workers wastes socket slots, breaks at API Gateway's non-negotiable "
            "29s cap, and triggers duplicate retries on timeout. Option D corrupts binary PDF headers "
            "and still ties up FastAPI workers for 90s. The RFC 7231 `202 Accepted` pattern cleanly "
            "decouples HTTP ingress (<50ms) from durable worker execution: `POST` creates a `Job` row "
            "(idempotency-keyed) and returns `202 Accepted` with a `Location` status resource + `Retry-"
            "After` backoff hint (or optional SSE/webhook notification), and upon `SUCCEEDED`, redirects/returns "
            "a short-lived S3 presigned URL for direct download."
        ),
        "tradeoffs": (
            "Async `202 Accepted` adds client state-machine complexity (polling with exponential backoff "
            "or SSE fallback) and requires job TTL cleanup for abandoned exports."
        ),
        "followup_probe": (
            "In Kubernetes, if a client polls `GET /exports/jobs/{job_id}` every 2 seconds across 10,000 "
            "concurrent exports, how do you protect Postgres from 5,000 QPS of polling reads?"
        ),
    },
    {
        "id": "FASTAPI-47",
        "section": "fastapi",
        "number": 47,
        "title": "Asyncio Fire-and-Forget Task Garbage Collection Bug & TaskGroup",
        "domain_tag": "Asyncio Internals",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Inside a FastAPI route, a developer triggers a non-blocking audit push via "
            "`asyncio.create_task(emit_audit_event(payload))` without `await`ing it and without keeping "
            "the returned `Task` reference. Under heavy load, ~8% of audit events silently vanish "
            "mid-coroutine without any error logged, and uncaught exceptions in `emit_audit_event` "
            "never surface until garbage collection."
        ),
        "options": [
            "Never create unreferenced fire-and-forget tasks: for request-scoped concurrent fan-out, use structured concurrency (`async with asyncio.TaskGroup()` / `anyio.create_task_group()`); for genuine post-response in-process tasks, store strong references in a lifespan-managed `background_tasks: set[asyncio.Task]` with `task.add_done_callback` (removing from set + logging exceptions) and drain them during `lifespan` shutdown.",
            "Wrap `asyncio.create_task()` inside `try/except Exception` at the call site inside the route handler.",
            "Switch from `uvloop` to `asyncio.DefaultEventLoopPolicy` because `uvloop` aggressively garbage-collects idle tasks.",
            "Pass `daemon=True` to `asyncio.create_task(emit_audit_event(payload), daemon=True)`."
        ],
        "correct_index": 0,
        "architect_answer": (
            "In CPython's `asyncio` (documented explicitly in Python docs!), the event loop holds ONLY "
            "WEAK references to running `Task` objects! If the caller doesn't retain a strong reference "
            "to `task = asyncio.create_task(...)`, Python's refcounting/cyclic GC can destroy the task "
            "mid-execution at any `await` suspension point when memory pressure triggers GC—silently "
            "dropping the task! Option B (`try/except` around `create_task`) catches nothing because "
            "`create_task` only schedules the coroutine. Option C is false (both CPython asyncio and "
            "uvloop hold weak refs). Option D doesn't exist (`create_task` has no `daemon` parameter). "
            "For concurrent sub-operations whose result/completion is needed within the request, use "
            "`asyncio.TaskGroup()` (Python 3.11+) / `anyio.create_task_group()` for structured "
            "concurrency and automatic sibling cancellation; for true fire-and-forget, track strong "
            "references in a `set` via `task.add_done_callback(bg_set.discard)` + exception logging and "
            "await pending tasks on `lifespan` shutdown (or better, use a durable queue for critical audits)."
        ),
        "tradeoffs": (
            "Draining a lifespan `set` of in-process tasks on shutdown delays pod termination up to "
            "`timeout-graceful-shutdown`; critical audit trails still require an Outbox/durable broker "
            "to survive OOMKills."
        ),
        "followup_probe": (
            "How does `asyncio.TaskGroup()` handle exceptions differently from `asyncio.gather(..., "
            "return_exceptions=False)`, and why does `TaskGroup` wrap failures in `ExceptionGroup`?"
        ),
    },
    {
        "id": "FASTAPI-48",
        "section": "fastapi",
        "number": 48,
        "title": "Dynamic Feature Flags & Atomic Config Reloading Across Async Workers",
        "domain_tag": "Configuration & Operations",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Your FastAPI pricing engine uses `pydantic_settings.BaseSettings` loaded via `@lru_cache "
            "def get_settings()`. Changing a kill-switch or canary percentage currently requires a "
            "12-minute Kubernetes rolling restart of 150 pods. An engineer suggests mutating fields on "
            "the singleton `settings` object in place from a background polling coroutine."
        ),
        "options": [
            "Mutate `settings.canary_pct` and `settings.max_discount` fields in place inside a background coroutine without validation.",
            "Keep static env/boot infrastructure config (`DATABASE_URL`, secrets) immutable in `BaseSettings` (`frozen=True`), and manage runtime-mutable kill switches/canary weights via a dedicated Feature Flag / dynamic config provider (LaunchDarkly/Unleash/Redis-backed atomic snapshot swap) validated via Pydantic and replaced atomically (`app.state.runtime_cfg = new_cfg`) so in-flight requests see a consistent snapshot.",
            "Clear `get_settings.cache_clear()` on every single HTTP request so `BaseSettings` re-reads `.env` from disk 10,000 times/sec.",
            "Send `SIGKILL` to Uvicorn workers whenever a flag changes so Gunicorn respawns them with new env vars."
        ],
        "correct_index": 1,
        "architect_answer": (
            "Mutating attributes in place on a shared config object (Option A) causes torn reads across "
            "coroutines (`max_discount` updated while `tier_rules` is still old) and bypasses Pydantic "
            "validation. Option C turns every request into blocking disk/env parsing. Option D drops "
            "in-flight requests and causes fleet-wide restart storms. Separating immutable boot config "
            "(`frozen=True` `BaseSettings` for DB URLs/ports) from dynamic runtime flags (pushed/streamed "
            "from Unleash/LaunchDarkly/Redis pub-sub), validating incoming flag bundles with Pydantic, "
            "and performing an atomic reference swap (`state.flags = new_frozen_flags`, where each "
            "request captures `flags = request.app.state.flags` once at entry) guarantees both sub-second "
            "rollout and per-request snapshot consistency."
        ),
        "tradeoffs": (
            "An external flag service SDK (SSE/streaming) adds a lightweight background connection per "
            "pod and requires safe local default fallbacks if the flag control plane is unreachable at "
            "pod startup."
        ),
        "followup_probe": (
            "Why should a request handler capture `flags = request.app.state.flags` ONCE into a local "
            "variable at the start of the request rather than reading `request.app.state.flags` repeatedly "
            "across multiple `await` points?"
        ),
    },
    {
        "id": "FASTAPI-49",
        "section": "fastapi",
        "number": 49,
        "title": "Serverless FastAPI (AWS Lambda + Mangum) Cold Starts & RDS Connection Storms",
        "domain_tag": "Serverless & Cloud",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "You deployed a spiky FastAPI webhook API on AWS Lambda (via `Mangum(app)`) backed by "
            "Aurora PostgreSQL (`max_connections=300`). During a morning traffic burst, Lambda scales "
            "to 600 concurrent execution environments. Even with `pool_size=2`, Aurora immediately hits "
            "`FATAL: remaining connection slots are reserved`, and p99 latency jumps to 4.5s due to "
            "cold-start `lifespan` imports."
        ),
        "options": [
            "Increase `AsyncEngine` `pool_size=20` inside each Lambda so warm invocations never wait for connections.",
            "Set `Mangum(app, lifespan='on')` and open 5 persistent `asyncpg` connections per Lambda inside `lifespan`.",
            "Replace Aurora PostgreSQL with an embedded SQLite file inside `/tmp` on each Lambda container.",
            "Route Lambda DB traffic through AWS RDS Proxy (or PgBouncer/Aurora Data API) using `NullPool` or `pool_size=1` with `statement_cache_size=0`, slim Python imports / use Provisioned Concurrency (or move sustained spiky APIs to ECS Fargate/EKS), and ensure `Mangum(app, lifespan='auto')` initializes reusable clients outside the per-invocation path cleanly."
        ],
        "correct_index": 3,
        "architect_answer": (
            "In AWS Lambda, each concurrent invocation runs in an isolated Firecracker microVM; 600 "
            "concurrent Lambdas x `pool_size=2` = 1,200 Postgres connections -> instant `max_connections` "
            "exhaustion (Option A and B make this 10x worse!). Furthermore, frozen Lambda microVMs "
            "keep TCP sockets open while paused, leaking idle connections until RDS times them out. "
            "Option C loses data across ephemeral microVMs and breaks multi-writer consistency. Placing "
            "RDS Proxy in front of Aurora multiplexes thousands of short-lived Lambda connections onto "
            "a small warm backend Postgres pool (paired with `NullPool` or `pool_size=1` + `statement_"
            "cache_size=0`), while slimming heavy dependencies / using Provisioned Concurrency (or "
            "evaluating Fargate/EKS once sustained RPS makes Lambda >3x costlier) tames cold starts."
        ),
        "tradeoffs": (
            "RDS Proxy adds ~1-2ms intra-AZ latency, fixed hourly vCPU cost, and pins connections to "
            "session mode if you execute `SET` session variables or prepared statements—so enforce "
            "`statement_cache_size=0` and transaction-scoped `set_config(..., true)`."
        ),
        "followup_probe": (
            "What happens inside `Mangum(app, lifespan='on')` if your `lifespan` creates an `AsyncEngine` "
            "and Lambda freezes the microVM for 10 minutes before the next invocation?"
        ),
    },
    {
        "id": "FASTAPI-50",
        "section": "fastapi",
        "number": 50,
        "title": "Multi-Region Active-Active FastAPI, GDPR Residency & Global Consistency",
        "domain_tag": "Distributed Systems & Global Scale",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "You are architecting a global FastAPI SaaS platform across `us-east-1`, `eu-central-1`, and "
            "`ap-southeast-1` with three hard constraints: (1) EU customer PII must never leave EU "
            "databases (GDPR); (2) global p95 read latency <120ms; (3) regional outage RTO <60 seconds."
        ),
        "options": [
            "Run active-active FastAPI pods in all 3 regions writing directly over cross-ocean VPN to a single primary PostgreSQL instance in `us-east-1`.",
            "Replicate 100% of EU customer PII synchronously to `us-east-1` and `ap-southeast-1` read replicas so every region serves local reads.",
            "Partition tenants by home region (Geo-Pinned Cells / Data Residency Pods): Route53/Anycast + tenant-routing edge middleware forwards/pins EU tenants strictly to `eu-central-1` (with intra-EU multi-AZ HA for <60s RTO), US/APAC tenants to their home cells, validate JWTs locally via replicated regional JWKS caches, and replicate only non-PII global control-plane metadata (tenant->region directory) globally.",
            "Use synchronous 2-Phase Commit (2PC) across all 3 regions on every FastAPI `POST` request."
        ],
        "correct_index": 2,
        "architect_answer": (
            "Option A incurs 80-250ms cross-ocean RTT per SQL query (an endpoint with 5 queries blows past "
            "500-1,200ms!) and violates EU GDPR residency. Option B directly violates GDPR by copying EU "
            "PII to US/APAC servers. Option D (cross-ocean 2PC) kills availability during any WAN jitter "
            "and adds 300ms+ write latency. Cell-based / Geo-Sharded architecture solves all three "
            "constraints: every tenant belongs to a home regional cell (`eu-central-1` for EU tenants, "
            "using multi-AZ active-standby RDS or regional CockroachDB within EU for <60s RTO without "
            "leaving EU borders). A tiny non-PII global directory (`tenant_id -> home_region_url`) "
            "cached at CloudFront/Edge Workers + FastAPI JWKS validation locally per region ensures "
            "EU data stays in Frankfurt, global reads hit local region (<50ms), and a US outage has "
            "zero blast radius on EU/APAC cells."
        ),
        "tradeoffs": (
            "Cross-tenant global analytics or users belonging to BOTH an EU org and a US org require "
            "federated scatter-gather queries (returning aggregated non-PII metrics) or explicit per-org "
            "session switching (`eu.api.example.com` vs `us.api.example.com`), adding client routing "
            "complexity."
        ),
        "followup_probe": (
            "If a user signs in via a global `auth.example.com` login endpoint before you know their "
            "home region, how do you design the OAuth2/OIDC flow and JWT claims so subsequent FastAPI "
            "requests route directly to the right regional cell without an extra lookup hop?"
        ),
    },
]
