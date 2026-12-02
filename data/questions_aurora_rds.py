"""Interview-grade Principal Solution Architect scenario questions for Amazon Aurora & Amazon RDS."""

QUESTIONS: list[dict] = [
    {
        "id": "AURORA-01",
        "section": "aurora_rds",
        "number": 1,
        "title": "Aurora Storage 6-Way Quorum Survival During Overlapping AZ and Node Failures",
        "domain_tag": "Aurora Storage Architecture",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A Tier-0 core banking ledger runs on Amazon Aurora PostgreSQL (db.r6g.8xlarge) handling 42,000 TPS "
            "with a 99.995% availability SLA and zero RPO tolerance. During a regional power brownout, Availability Zone "
            "us-east-1c becomes completely unreachable (losing 2 of the 6 storage copies of a 10 GiB Protection Group). "
            "Twelve minutes later, while Aurora's storage control plane is still rebuilding the lost segments, a single "
            "storage node in us-east-1a suffers an NVMe controller panic, taking a third copy of that Protection Group "
            "offline. Application teams escalate asking whether the primary writer will halt writes or suffer split-brain."
        ),
        "options": [
            "Aurora halts all reads and writes immediately because losing 3 of 6 storage copies violates both the 4/6 write quorum and 3/6 read quorum simultaneously.",
            "Aurora continues servicing reads via the 3 surviving copies (3/6 read quorum) but blocks writes on that Protection Group until peer-to-peer storage gossip repairs a 4th copy (usually within seconds for a 10 GiB segment).",
            "Aurora automatically degrades the write quorum to 3/6 in single-AZ emergencies so ledger transactions continue without interruption while logging asynchronous repair deltas.",
            "Aurora promotes a read replica in us-east-1b with a fresh local EBS volume to bypass the degraded storage cluster and restore 4/6 write quorum."
        ],
        "correct_index": 1,
        "architect_answer": (
            "Aurora's shared distributed storage volume stripes data into 10 GiB Protection Groups replicated 6 ways across "
            "3 Availability Zones (2 copies per AZ). Writes require a 4-of-6 quorum (V_w = 4) and reads require a 3-of-6 "
            "quorum (V_r = 3), satisfying V_w + V_r > 6 so every read quorum intersects at least one node from the latest "
            "write quorum. Losing an entire AZ drops available copies to 4/6—meaning Aurora can absorb a full AZ outage PLUS "
            "still maintain write availability. However, losing a 3rd copy (1 full AZ + 1 additional storage node = 3 copies "
            "remaining) leaves 3/6 copies alive: reads can still satisfy the 3/6 quorum, while writes to that specific "
            "Protection Group stall until Aurora's storage nodes perform parallel peer-to-peer repair from healthy segments "
            "(10 GiB segments repair in seconds over 10+ Gbps links) to re-establish 4/6. Option A is wrong because read quorum "
            "(3/6) is still met (and Aurora only fetches from storage on buffer-pool misses anyway, using log sequence numbers "
            "for point-in-time consistency). Option C is false—Aurora never silently weakens quorum below 4/6 because doing "
            "so would break V_w + V_r > 6 linearizability. Option D is architecturally wrong because Aurora readers share the "
            "exact same distributed storage volume and do not possess independent EBS volumes."
        ),
        "tradeoffs": (
            "Aurora's 4/6 write quorum across 3 AZs eliminates single-AZ write unavailability and avoids expensive two-phase "
            "commit across instances, at the cost of 6x logical-to-physical storage fan-out (mitigated because Aurora only "
            "ships redo log records over the network, not dirty 8 KiB/16 KiB data pages) and a brief write stall if AZ+1 "
            "failures hit the exact same 10 GiB Protection Group simultaneously."
        ),
        "followup_probe": (
            "Why does Aurora only need to transmit redo log records to storage nodes instead of full dirty pages, and how "
            "does that affect network bandwidth and crash recovery time compared to standard RDS PostgreSQL?"
        ),
    },
    {
        "id": "AURORA-02",
        "section": "aurora_rds",
        "number": 2,
        "title": "Aurora I/O-Optimized vs. Aurora Standard TCO Crossover Analysis",
        "domain_tag": "FinOps & Storage Pricing",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An e-commerce order-management cluster runs Aurora MySQL (1 writer + 3 readers, all db.r6g.4xlarge in us-east-1) "
            "on Aurora Standard storage. Monthly CloudWatch metrics show: compute instance cost ~$6,400/mo, storage footprint "
            "18 TB (~$1,800/mo at $0.10/GB-mo), and 46 billion billed I/O requests/mo (~$9,200/mo at $0.20 per million I/Os) "
            "driven by unindexed analytics queries and heavy binlog/undo churn. Total monthly bill is $17,400. FinOps demands "
            "a 20%+ cost reduction within 30 days without sacrificing failover SLAs or requiring an instance downgrade."
        ),
        "options": [
            "Convert the cluster to Aurora Serverless v2 so unused I/O credits carry over during off-peak hours.",
            "Migrate the cluster to RDS Multi-AZ DB Instance on gp3 storage because gp3 includes unlimited free I/Os up to 16,000 IOPS.",
            "Switch the cluster configuration in-place to Aurora I/O-Optimized, eliminating the $9,200/mo per-request I/O bill in exchange for ~30% higher compute and ~2.25x storage rates.",
            "Increase shared_buffers / innodb_buffer_pool_size to 95% of host RAM via a custom parameter group to eliminate storage reads."
        ],
        "correct_index": 2,
        "architect_answer": (
            "Aurora I/O-Optimized charges zero per-request I/O fees in exchange for roughly a 30% uplift on DB instance compute "
            "and ~2.25x on storage ($0.225/GB-mo vs $0.10/GB-mo in us-east-1). The mathematical break-even point occurs when "
            "monthly I/O charges exceed ~25% of total Aurora database spend (compute + storage + I/O). Here, I/O is $9,200 / "
            "$17,400 = 52.9% of total spend—well past the 25% crossover. Under I/O-Optimized: compute rises ~$6,400 * 1.30 = "
            "$8,320; storage rises 18,000 * $0.225 = $4,050; I/O drops to $0. New total = ~$12,370—an immediate ~28.9% monthly "
            "savings with zero downtime and zero instance downgrade! Option A is wrong because Serverless v2 costs more per ACU "
            "for steady-state workloads and still bills I/O under Standard. Option B breaks failover SLA and loses Aurora's 3-reader "
            "shared storage (requiring 4 separate EBS volumes and losing sub-minute storage-level replication). Option D risks "
            "Linux OOM kills on the DB host (InnoDB buffer pool should stay ~70-75% RAM)."
        ),
        "tradeoffs": (
            "Aurora I/O-Optimized locks you into a 30-day billing configuration cooldown (you can switch Standard -> I/O-Optimized "
            "at any time, once per 30 days, and back once per 30 days). If you later fix the missing indexes and drop I/O below "
            "25% of spend, I/O-Optimized becomes more expensive than Standard until you revert."
        ),
        "followup_probe": (
            "If the engineering team subsequently adds covering indexes that slash billed I/Os from 46B to 4B/month, at what "
            "exact cost ratio should you switch back to Aurora Standard, and how do Reserved Instances interact with I/O-Optimized?"
        ),
    },
    {
        "id": "AURORA-03",
        "section": "aurora_rds",
        "number": 3,
        "title": "Aurora Serverless v2 ACU Scaling Limits and Buffer Pool Eviction Traps",
        "domain_tag": "Aurora Serverless v2",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A B2B SaaS analytics platform migrated from provisioned db.r6g.4xlarge (128 GiB RAM) to Aurora Serverless v2 "
            "configured with MinCapacity = 0.5 ACU (1 GiB RAM) and MaxCapacity = 64 ACU (128 GiB RAM) to save overnight costs. "
            "Every morning at 08:00 UTC when 1,200 enterprise users log in simultaneously, p99 query latency spikes from 18 ms "
            "to 4.2 seconds for 12 minutes, Performance Insights shows massive IO:DataFileRead waits, and `max_connections` "
            "rejections occur even though the cluster eventually scales up to 48 ACUs."
        ),
        "options": [
            "MinCapacity = 0.5 ACU shrinks the working buffer pool to <1 GiB overnight and ties max_connections to current ACU memory; raising MinCapacity to a warm baseline (e.g., 8-16 ACU) and fronting with RDS Proxy eliminates cold-cache storms and connection caps.",
            "Aurora Serverless v2 scales ACUs only once every 5 minutes via CloudWatch alarms; switching to Provisioned Aurora with Auto Scaling policies fixes the 12-minute ramp lag.",
            "MaxCapacity = 64 ACU exceeds the single-AZ limit for Serverless v2; splitting the workload across four 16-ACU Serverless v2 clusters is required.",
            "Serverless v2 stores data on S3 Glacier overnight when at 0.5 ACU, causing 12-minute rehydration latency every morning."
        ],
        "correct_index": 0,
        "architect_answer": (
            "Aurora Serverless v2 scales compute and memory fine-grained in 0.5-ACU increments (each ACU = ~2 GiB RAM) within "
            "fractions of a second—unlike Provisioned Auto Scaling which adds full reader instances over minutes. However, when "
            "idle overnight at 0.5 ACU (1 GiB RAM), Aurora must evict the hot working set from `shared_buffers` / InnoDB buffer "
            "pool so memory fits within 1 GiB. At 08:00 UTC, even though ACUs scale up rapidly, the buffer pool starts nearly "
            "empty, forcing millions of storage reads (`IO:DataFileRead`) until the cache re-warms over ~12 minutes. Simultaneously, "
            "default `max_connections` scales dynamically with instance memory (at 0.5 ACU it may be ~45-170 connections, far "
            "below the 1,200 login burst before scale-up finishes). Setting a warm `MinCapacity` floor (e.g., 16 ACU = 32 GiB RAM "
            "sufficient for the hot index working set) and placing RDS Proxy in front absorbs connection bursts cleanly. Option B "
            "confuses Serverless v2 (sub-second vertical scaling) with Serverless v1 / Provisioned Auto Scaling. Option C is false "
            "(Serverless v2 supports up to 256 ACUs). Option D is fabricated."
        ),
        "tradeoffs": (
            "Keeping MinCapacity at 16 ACU instead of 0.5 ACU sacrifices ~$1,100-$1,400/mo in idle overnight savings in exchange "
            "for preserving the hot working set in RAM and guaranteeing deterministic p99 morning login SLAs."
        ),
        "followup_probe": (
            "How does Aurora Serverless v2 behave when a buffer pool is actively pinned with hot pages—does it scale down "
            "aggressively during brief 2-minute dips, and how does `scale-down` hysteresis protect cache warmth?"
        ),
    },
    {
        "id": "AURORA-04",
        "section": "aurora_rds",
        "number": 4,
        "title": "Aurora Global Database Unplanned Regional Failover vs. Managed Switchover",
        "domain_tag": "Multi-Region DR",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A global fintech runs Aurora Global Database with a primary cluster in us-east-1 and a secondary cluster in "
            "eu-west-1 (replication lag ~450 ms, RPO SLA < 5 seconds, RTO SLA < 2 minutes). During an unannounced us-east-1 "
            "control-plane outage where us-east-1 APIs are degraded and the primary region is unreachable from eu-west-1, "
            "the on-call SRE attempts to run `switchover-global-cluster` from eu-west-1 to move the writer role cleanly. "
            "The CLI call fails because the primary cluster cannot acknowledge quiescence."
        ),
        "options": [
            "Wait up to 15 minutes for Aurora Global Database automatic regional failover to promote eu-west-1 autonomously.",
            "Take a manual snapshot of the eu-west-1 secondary cluster and restore it into a brand-new standalone cluster.",
            "Modify the eu-west-1 cluster parameter group to set `read_only=0` directly on the secondary writer.",
            "Execute `failover-global-cluster` (or `remove-from-global-cluster` + promote in older APIs) targeting the eu-west-1 secondary cluster to perform an unplanned detach-and-promote within ~60 seconds, accepting potential loss of the last <1 second of in-flight transactions."
        ],
        "correct_index": 3,
        "architect_answer": (
            "Aurora Global Database distinguishes strictly between Managed Planned Switchover (`switchover-global-cluster`) and "
            "Unplanned Failover (`failover-global-cluster`, formerly `remove-from-global-cluster`). Planned switchover requires "
            "both regions to be healthy so Aurora can pause writes on the primary, drain 100% of replication redo logs (zero RPO), "
            "and swap roles while preserving the Global Database topology. When the primary region is unreachable, planned "
            "switchover refuses to proceed specifically to prevent split-brain. In a true regional disaster, the SRE must invoke "
            "`failover-global-cluster` (with `--allow-data-loss`), which forcefully detaches the secondary from the dead primary "
            "and promotes the eu-west-1 head node to full read-write status in under ~60 seconds, bounding data loss to the physical "
            "replication lag (~450 ms). Option A is wrong because Aurora Global Database deliberately NEVER triggers automatic "
            "cross-region failover (to prevent catastrophic split-brain on WAN partitions). Option B blows the 2-minute RTO SLA "
            "(snapshot restore takes minutes to hours). Option C fails because read-only state on a Global secondary is enforced "
            "at the cluster topology/storage-forwarding layer."
        ),
        "tradeoffs": (
            "Unplanned `failover-global-cluster` meets the <2 minute RTO SLA but incurs an RPO equal to the replication lag at "
            "the moment of failure and breaks the replication link from the old primary—requiring rebuilding or re-attaching the "
            "old primary once us-east-1 recovers (with reconciliation of any uncommitted/orphaned transactions)."
        ),
        "followup_probe": (
            "After us-east-1 recovers 3 hours later, how do you prevent split-brain clients in us-east-1 from continuing to "
            "write to the zombie primary, and how do you inspect/reconcile transactions that committed in us-east-1 during the "
            "450 ms window before failover?"
        ),
    },
    {
        "id": "AURORA-05",
        "section": "aurora_rds",
        "number": 5,
        "title": "Aurora Global Database Write Forwarding Latency & Consistency Modes",
        "domain_tag": "Aurora Global Database",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A travel booking platform deploys Aurora MySQL Global Database with the writer in us-east-1 and a secondary "
            "cluster in ap-southeast-1 (round-trip WAN latency 210 ms). To avoid building separate read/write endpoints in "
            "the Singapore microservices, engineers enable Aurora Global Database Write Forwarding on the ap-southeast-1 "
            "cluster using `aurora_replica_read_consistency = 'GLOBAL'`. Under a 1,500 req/sec regional burst where each "
            "API request executes 1 `INSERT` and 4 `SELECT`s, Singapore API p95 latency degrades to 1.8 seconds and local "
            "reader CPU spikes."
        ),
        "options": [
            "Write forwarding routes writes synchronously over the WAN (210 ms each), and `GLOBAL` consistency forces every subsequent SELECT in the Singapore cluster to wait until storage LSN catches up globally; switch to `SESSION` consistency for read-your-own-writes and eliminate unnecessary write-forwarding chattiness.",
            "Write forwarding uses asynchronous SQS queues under the hood, causing 1.8-second queuing delays when `GLOBAL` consistency is set.",
            "`GLOBAL` consistency forces all 4 SELECTs to execute physically on the us-east-1 writer over TCP, saturating the Singapore NAT Gateway.",
            "Write forwarding is only supported with Aurora Serverless v1; switching the Singapore cluster to Provisioned r6g instances resolves the latency."
        ],
        "correct_index": 0,
        "architect_answer": (
            "Global Database Write Forwarding allows secondary clusters to accept DML statements and transparently forward them "
            "over AWS's private backbone to the primary writer in us-east-1 (paying at least 1 WAN RTT = 210 ms per write). "
            "More importantly, `aurora_replica_read_consistency` controls what happens on reads: `EVENTUAL` reads immediately "
            "from the secondary (risking stale reads right after your own write), `SESSION` blocks only until the secondary "
            "receives the LSN of the last write made by *that specific client session*, whereas `GLOBAL` forces *every* read query "
            "to query the primary's latest LSN and wait until the secondary storage catches up to that global LSN—adding a full "
            "210 ms WAN round-trip penalty to *each* of the 4 SELECTs (4 * 210 ms + 210 ms write = >1,050 ms base network wait!). "
            "Switching to `SESSION` (and batching writes or routing write-heavy workflows directly or via async queues) cuts the "
            "read penalty on non-mutating sessions completely. Options B, C, and D misrepresent Aurora's internal mechanics: "
            "reads still execute locally on the secondary node (waiting on LSN watermark, not shipping result sets from primary), "
            "and write forwarding is a core feature of provisioned/Serverless v2 Aurora Global DB."
        ),
        "tradeoffs": (
            "Write Forwarding trades higher per-write latency (+1 WAN RTT) and primary writer connection overhead for dramatically "
            "simpler single-endpoint application code in secondary regions. Using `SESSION` consistency guarantees read-your-own-writes "
            "within a session without penalizing read-only traffic, though cross-user visibility remains eventually consistent (~<1s)."
        ),
        "followup_probe": (
            "What happens to an open explicit transaction (`BEGIN ... UPDATE ... SELECT ... COMMIT`) on a write-forwarded "
            "connection if the primary writer in us-east-1 hits `max_connections`?"
        ),
    },
    {
        "id": "AURORA-06",
        "section": "aurora_rds",
        "number": 6,
        "title": "Zero-Overhead 28 TB Production Clones via Aurora Fast Clone",
        "domain_tag": "Aurora Fast Clone",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Data Science and QA teams need a fresh, production-identical copy of a 28 TB Aurora PostgreSQL cluster every "
            "morning at 06:00 UTC to run heavy ML feature-extraction jobs and destructive schema migration dry-runs. Currently, "
            "restoring from an automated snapshot takes 5.5 hours, creates an independent 28 TB volume costing ~$2,800/mo per "
            "environment, and still triggers lazy-loading I/O latency spikes for hours after the DB becomes available."
        ),
        "options": [
            "Attach an Aurora Read Replica for Data Science and grant `CREATE SCHEMA` permissions on a separate database inside the production cluster.",
            "Provision an AWS Backup cross-account copy and run `pg_restore -j 16` into a smaller `db.r6g.large` target.",
            "Use Aurora Fast Clone (`create-db-cluster --restore-type copy-on-write`) to spin up an isolated cluster in ~10 minutes, paying storage only for diverging/modified pages while completely isolating compute from production.",
            "Configure Aurora Backtrack to rewind a secondary reader to 06:00 UTC daily for QA isolation."
        ],
        "correct_index": 2,
        "architect_answer": (
            "Aurora Fast Clone uses a copy-on-write (CoW) protocol at the distributed storage layer. Instead of physically copying "
            "28 TB of blocks, Aurora creates a new cluster metadata pointer referencing the exact same 10 GiB storage segments "
            "at the clone timestamp. Creation completes in ~5-15 minutes regardless of database size (28 TB takes nearly the "
            "same time as 100 GB). Both production and the clone share unmodified pages with zero additional storage cost and "
            "zero CPU/buffer impact on the production writer/readers; new pages are allocated only when either cluster writes "
            "or modifies blocks. You can even attach a smaller instance class (or Serverless v2) to the clone if QA needs less "
            "RAM, or scale it up independently for ML scans. Option A violates isolation—a runaway ML query or `CREATE` on a "
            "read-only replica isn't even possible (replicas are read-only, and heavy reads on shared storage/head node impact "
            "prod if sharing a node). Option B takes 12+ hours for 28 TB logical restore and doubles storage cost. Option D fails "
            "because Backtrack rewinds the live cluster in-place (Aurora MySQL only) and isn't an isolated clone."
        ),
        "tradeoffs": (
            "Because the clone shares underlying unmodified storage segments with production, you should still run an automated "
            "anonymization/PII-masking pass (note: masking updates will allocate CoW pages for modified blocks) and be aware "
            "that cross-account clones require KMS key sharing and cannot be created directly across regions (must stay in the "
            "same region as the source cluster)."
        ),
        "followup_probe": (
            "If QA runs a `VACUUM FULL` or bulk `UPDATE` across 80% of the cloned 28 TB database, what happens to your AWS "
            "storage bill and to the production cluster's I/O performance?"
        ),
    },
    {
        "id": "AURORA-07",
        "section": "aurora_rds",
        "number": 7,
        "title": "Aurora MySQL Backtrack Window Sizing and Write Amplification Trade-Offs",
        "domain_tag": "Backup & Recovery",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "During a Friday evening hotfix on an Aurora MySQL 3.x (MySQL 8.0) e-commerce cluster (14 TB, 12,000 writes/sec), "
            "a migration script executes `UPDATE orders SET status = 'CANCELLED'` without a `WHERE` clause, corrupting 4.2M "
            "rows. The team enabled Aurora Backtrack with a 72-hour target window last year. The VP of Engineering wants the "
            "fastest possible recovery (< 15 minutes) and asks why Backtrack was previously criticized by the DBA team for "
            "inflating storage costs."
        ),
        "options": [
            "Backtrack rewinds the existing cluster in-place to 1 minute before the bad UPDATE in ~5-10 minutes without restoring 14 TB; its cost comes from retaining change records (redo/undo history) in Aurora storage proportional to write volume times the 72-hour window.",
            "Backtrack requires spinning up a brand-new 14 TB cluster and DNS cutover, taking ~4 hours, which is why DBAs prefer PITR snapshots.",
            "Backtrack only works on Aurora PostgreSQL via MVCC dead tuples; Aurora MySQL must use binary log replay from S3.",
            "Enabling a 72-hour Backtrack window synchronously writes a duplicate full copy of every modified 16 KiB page to S3 Glacier, tripling write latency."
        ],
        "correct_index": 0,
        "architect_answer": (
            "Aurora Backtrack (available on Aurora MySQL) allows near-instantaneous in-place rewinding of a cluster to a specific "
            "timestamp within the configured backtrack window (up to 72 hours) without creating a new cluster or restoring 14 TB "
            "from S3. During the backtrack operation, Aurora pauses queries briefly, closes open connections, rewinds cluster "
            "state using retained change records, and resumes—typically completing in minutes, even for multi-terabyte clusters. "
            "Furthermore, you can even backtrack *forward* if you overshot the target timestamp. The DBA's cost concern is "
            "accurate: Aurora charges per million change-records stored per hour (`BacktrackChangeRecords`). At 12,000 writes/sec "
            "over a 72-hour window, retaining ~3.1 billion change records continuously adds noticeable monthly storage/change-log "
            "charges (and if the change-record buffer fills up under extreme write bursts, the actual achievable backtrack window "
            "can shrink below 72 hours). Option B describes PITR, not Backtrack. Option C is backwards—Backtrack is Aurora MySQL "
            "only (not Aurora PostgreSQL). Option D is incorrect."
        ),
        "tradeoffs": (
            "Backtrack delivers sub-15-minute in-place recovery for logical human errors (`DROP`/`UPDATE` without `WHERE`) at the "
            "cost of continuous change-record retention fees and brief connection drops during rewind. Unlike PITR, Backtrack "
            "rewinds the live cluster destructively (though you can backtrack forward again before the window expires)."
        ),
        "followup_probe": (
            "If you accidentally `DROP DATABASE prod` or execute a non-logged operation, can Backtrack recover it—and why "
            "can't you enable Backtrack after-the-fact on an existing Aurora MySQL cluster without cloning or restoring?"
        ),
    },
    {
        "id": "AURORA-08",
        "section": "aurora_rds",
        "number": 8,
        "title": "RDS Proxy Connection Pinning Exhaustion Under Transaction Multiplexing",
        "domain_tag": "RDS Proxy & Connection Pooling",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An AWS Lambda-based microservices platform (2,500 concurrent invocations) connects through Amazon RDS Proxy to "
            "an Aurora PostgreSQL `db.r6g.xlarge` (`max_connections = 1,700`). Suddenly, Lambda functions receive "
            "`FATAL: remaining connection slots are reserved` errors. CloudWatch shows `ClientConnections = 2,400`, "
            "`DatabaseConnections = 1,695` (almost 1:1 with clients!), and `DatabaseConnectionsCurrentlyPinned = 1,690`. "
            "Engineers swear they don't use temporary tables."
        ),
        "options": [
            "RDS Proxy only multiplexes MySQL; PostgreSQL connections always map 1:1 to backend processes.",
            "The Lambda runtime is bypassing RDS Proxy because `MaxConnectionsPercent` defaults to 100%, which disables multiplexing.",
            "A driver or ORM (such as Prisma/Hibernate/pgBouncer-incompatible middleware) is executing session-altering statements like `SET TIME ZONE`, `SET statement_timeout`, or server-side `PREPARE`, forcing RDS Proxy to pin each backend DB connection for the entire client session lifetime.",
            "Aurora PostgreSQL `db.r6g.xlarge` supports only 100 multiplexed proxy connections; upgrading to `db.r6g.4xlarge` is mandatory."
        ],
        "correct_index": 2,
        "architect_answer": (
            "RDS Proxy performs transaction-level multiplexing: it can pool thousands of client connections onto a small pool of "
            "reusable backend PostgreSQL processes *only* when session state stays clean. Any command that mutates session-level "
            "state—including `SET` (like `SET TIME ZONE`, `SET search_path`, `SET statement_timeout`), prepared statements (`PREPARE` "
            "or extended query protocol named statements in some drivers), `CREATE TEMP TABLE`, `LISTEN/NOTIFY`, or session-level "
            "advisory locks—causes RDS Proxy to *pin* that backend database connection exclusively to that client until the client "
            "disconnects. Because Lambda containers keep pooled DB connections open across invocations, `DatabaseConnectionsCurrentlyPinned` "
            "climbs to 100% of `MaxConnectionsPercent`, completely defeating multiplexing! The fix is inspecting `Pinning` metrics "
            "and PostgreSQL logs (`log_statement`), replacing `SET` with transaction-scoped `SET LOCAL` (or `InitQuery` in Proxy "
            "if static across all clients), disabling named server-side prepared statements in the driver, and capping "
            "`MaxConnectionsPercent` (e.g., 75-80%) while enforcing `IdleClientTimeout`. Options A, B, and D are factually wrong."
        ),
        "tradeoffs": (
            "Removing session-level `SET` and prepared statements restores 10:1 to 50:1 multiplexing efficiency, at the minor cost "
            "of re-sending query plans or wrapping per-tenant context in `SET LOCAL` inside explicit transactions."
        ),
        "followup_probe": (
            "How does `InitQuery` on an RDS Proxy target group solve global `SET TIME ZONE` or `search_path` requirements "
            "without triggering session pinning, and when does `InitQuery` NOT help (e.g., multi-tenant RLS)?"
        ),
    },
    {
        "id": "AURORA-09",
        "section": "aurora_rds",
        "number": 9,
        "title": "Defeating JVM DNS Caching During Aurora Failover with RDS Proxy",
        "domain_tag": "High Availability & Failover",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A Java 17 Spring Boot payment service runs on EKS using HikariCP pointing directly to Aurora PostgreSQL's cluster "
            "writer endpoint. During a planned writer failover (`failover-db-cluster`), Aurora promotes a reader in 22 seconds, "
            "yet 40% of EKS pods throw `PSQLException: ERROR: cannot execute INSERT in a read-only transaction` for 9 minutes "
            "after failover until pods are manually restarted."
        ),
        "options": [
            "Aurora failed to update its Route 53 CNAME for 9 minutes due to AWS DNS propagation delays.",
            "The JVM caches positive DNS lookups indefinitely by default (`networkaddress.cache.ttl=-1` when a SecurityManager is set, or HikariCP holds TCP sockets open to the demoted old writer which is now a read-only replica); placing RDS Proxy in front preserves client TCP sockets and routes seamlessly to the new writer, while setting JVM DNS TTL to 1-5s and configuring AWS JDBC Driver fast failover resolves direct connections.",
            "HikariCP uses UDP rather than TCP for PostgreSQL connections, causing packets to hit the stale writer.",
            "Aurora readers accept writes for 10 minutes during failover until `pg_is_in_recovery()` flips to false."
        ],
        "correct_index": 1,
        "architect_answer": (
            "Two classic production failure modes occur during Aurora failover: (1) Even though Aurora updates the cluster writer "
            "DNS record with a short TTL (~5 seconds), older/misconfigured JVMs cache DNS indefinitely (`networkaddress.cache.ttl`) "
            "or for 30+ seconds, and (2) existing HikariCP pooled TCP connections remain open or reconnect to the old IP, which "
            "is now a restarted *read replica* (`read_only` / `in_recovery = true`). Because the old IP still responds on port "
            "5432, the driver thinks the connection is healthy—only to fail on every DML statement with `cannot execute INSERT in "
            "a read-only transaction` until `maxLifetime` expires (often 10-30 minutes!). Putting RDS Proxy in front keeps client "
            "TCP connections alive to the proxy endpoint while RDS Proxy actively polls cluster topology (`aurora_replica_status`) "
            "and drains/re-routes writes to the promoted writer in ~2-5 seconds (bypassing DNS TTL completely). Additionally, "
            "using the AWS Advanced JDBC Wrapper (`aws-advanced-jdbc-wrapper`) with Failover Plugin + `networkaddress.cache.ttl=1` "
            "solves this at the driver layer if RDS Proxy isn't used. Options A, C, and D are false."
        ),
        "tradeoffs": (
            "RDS Proxy adds ~1-2 ms of proxy hop latency and per-vCPU hourly cost on the underlying DB, whereas the AWS Advanced "
            "JDBC Wrapper adds zero infrastructure cost/latency hop—but cannot multiplex 5,000 serverless Lambda connections "
            "like RDS Proxy can."
        ),
        "followup_probe": (
            "If you use RDS Proxy, why do you still need `hikari.maximumPoolSize` tuned carefully, and what happens to "
            "in-flight uncommitted transactions when RDS Proxy fails over behind the scenes?"
        ),
    },
    {
        "id": "AURORA-10",
        "section": "aurora_rds",
        "number": 10,
        "title": "RDS Multi-AZ DB Cluster (2 Readable Standbys) vs. RDS Multi-AZ DB Instance vs. Aurora",
        "domain_tag": "Architecture Selection",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A logistics SaaS team runs standard RDS for PostgreSQL 16 (Multi-AZ DB Instance on `db.m6i.2xlarge` with `gp3`). "
            "They need: (1) write commit latency ~2x faster than their current synchronous EBS mirror, (2) 2 readable standbys "
            "to offload reporting queries, (3) automatic failover under 35 seconds, and (4) strict adherence to vanilla "
            "community PostgreSQL engine internals with local NVMe storage—without migrating to Aurora's proprietary storage engine."
        ),
        "options": [
            "Add two asynchronous RDS Read Replicas to the existing Multi-AZ DB Instance; asynchronous replicas cut write commit latency in half.",
            "Migrate to Aurora PostgreSQL with 2 readers because no vanilla RDS deployment supports readable Multi-AZ standbys.",
            "Deploy Amazon RDS Multi-AZ DB Cluster (1 writer + 2 readable standbys using local NVMe SSDs + EBS), which uses PostgreSQL semi-synchronous quorum commits (acknowledged once 1 of 2 standbys confirms to local NVMe) for up to 2x faster commits, readable standbys, and ~35s failover.",
            "Switch the existing Multi-AZ DB Instance from `gp3` to `io2` Block Express and enable `synchronous_commit = off`."
        ],
        "correct_index": 2,
        "architect_answer": (
            "Amazon RDS Multi-AZ DB Cluster (distinct from the classic Single-Standby Multi-AZ DB Instance) provisions 1 writer "
            "and 2 readable standby instances across 3 AZs (using `m6id`/`r6id`/`m6gd`/`r6gd` instances with local NVMe SSD "
            "caching/transaction logs backed by EBS). Unlike a classic Multi-AZ DB Instance—where the hidden standby cannot serve "
            "reads and uses synchronous storage-level block replication—Multi-AZ DB Cluster uses native engine semi-synchronous "
            "replication where a commit returns as soon as *at least one* of the two readable standbys acknowledges writing the "
            "WAL/binlog to its fast local NVMe SSD. This cuts write commit latency by up to 2x, gives you 2 readable standby "
            "endpoints for read scaling, and achieves ~35-second automated failover while keeping 100% vanilla PostgreSQL/MySQL "
            "engine behavior. Option A is wrong: adding async read replicas does nothing to reduce the synchronous Multi-AZ EBS "
            "mirror commit latency. Option B misses RDS Multi-AZ DB Cluster entirely and violates constraint (4). Option D "
            "`synchronous_commit = off` risks losing committed transactions on crash."
        ),
        "tradeoffs": (
            "RDS Multi-AZ DB Cluster costs ~50% more compute than a 2-node Multi-AZ DB Instance (3 instances vs 2) and is "
            "capped at 2 readable standbys (you can add separate async read replicas if needed), whereas Aurora scales up to 15 "
            "readers over shared storage with zero per-reader storage duplication."
        ),
        "followup_probe": (
            "How does storage scaling and backup I/O impact differ between an RDS Multi-AZ DB Cluster (3 independent EBS volumes) "
            "and Amazon Aurora (1 shared distributed volume) when the database reaches 30 TB?"
        ),
    },
    {
        "id": "AURORA-11",
        "section": "aurora_rds",
        "number": 11,
        "title": "PostgreSQL Read Replica Query Cancellations vs. Primary Table Bloat",
        "domain_tag": "PostgreSQL Replication & MVCC",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An Aurora PostgreSQL cluster serves OLTP writes on the primary and 45-minute analytical aggregations on a dedicated "
            "Read Replica. Analysts complain that queries randomly abort after 30 seconds with `ERROR: canceling statement due "
            "to conflict with recovery`. To fix it, a junior DBA sets `hot_standby_feedback = 1` on the replica and raises "
            "`max_standby_streaming_delay = -1`. Two weeks later, primary OLTP latency triples and table size balloons from "
            "400 GB to 2.1 TB."
        ),
        "options": [
            "`hot_standby_feedback = 1` tells the primary's VACUUM not to reclaim dead tuples needed by the replica's long-running snapshot, causing massive primary table/index bloat and sequential scan degradation; revert it and offload >5 min analytics to a Zero-ETL Redshift target or Aurora Fast Clone.",
            "`max_standby_streaming_delay = -1` caused the primary to pause all WAL writes whenever the replica runs a SELECT.",
            "Setting both parameters switched the replica from physical streaming to logical replication, duplicating every table 5x.",
            "Aurora PostgreSQL automatically disables `autovacuum` on the primary whenever a read replica is attached."
        ],
        "correct_index": 0,
        "architect_answer": (
            "In PostgreSQL physical streaming replication (including Aurora PostgreSQL), the primary's `VACUUM` aggressively "
            "removes dead tuple versions no longer needed by any *primary* transaction. When those WAL vacuum records arrive at "
            "the replica, if a long-running analytical query on the replica still holds a snapshot needing those tuples, the "
            "replica delays applying WAL up to `max_standby_streaming_delay` (default 30s) and then cancels the analytical query "
            "(`conflict with recovery`). Enabling `hot_standby_feedback = 1` fixes the cancellation by having the replica send its "
            "oldest active transaction XID (`xmin`) back to the primary—forcing the primary's `VACUUM` to *skip* cleaning dead "
            "tuples across the entire database for the duration of the 45-minute query! Under heavy OLTP `UPDATE`/`DELETE` churn, "
            "dead tuples pile up, bloating tables from 400 GB to 2.1 TB and destroying B-tree index density and buffer cache hit "
            "ratios. The Principal solution is disabling `hot_standby_feedback` (or bounding query runtime) and moving multi-minute "
            "analytics to an isolated Aurora Fast Clone, Zero-ETL to Redshift, or a dedicated analytical store. Options B, C, and "
            "D are mechanically incorrect."
        ),
        "tradeoffs": (
            "Keeping `hot_standby_feedback = 0` with `max_standby_streaming_delay = 30s` protects primary OLTP health and keeps "
            "replica lag bounded, at the cost of cancelling replica queries >30s that touch rapidly updated tables. Moving heavy "
            "BI to Zero-ETL Redshift adds slight E2E lag (seconds) but completely decouples OLAP snapshots from OLTP MVCC."
        ),
        "followup_probe": (
            "If you cannot immediately deploy Redshift Zero-ETL, why does an Aurora Fast Clone avoid this exact `conflict with "
            "recovery` vs. primary bloat dilemma whereas an Aurora Read Replica does not?"
        ),
    },
    {
        "id": "AURORA-12",
        "section": "aurora_rds",
        "number": 12,
        "title": "PostgreSQL Logical Replication Slot WAL Bloat Causing RDS StorageFull Lockup",
        "domain_tag": "CDC & Replication Slots",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An RDS PostgreSQL 15 instance (4 TB `gp3`, 1.2 TB used data) streams CDC events to Kafka via Debezium using a "
            "logical replication slot. On Friday night, the Debezium Kafka Connect cluster crashes silently due to an expired "
            "TLS certificate, and alerting fails to fire. By Sunday afternoon, `FreeStorageSpace` hits 0 bytes, RDS enters "
            "`STORAGE_FULL` state, and the primary database stops accepting all connections and writes."
        ),
        "options": [
            "Debezium buffered 2.8 TB of JSON messages inside PostgreSQL `shared_buffers`, overflowing the EBS volume.",
            "RDS automatically copied the entire 1.2 TB database into `/tmp` waiting for Kafka Connect to reconnect.",
            "PostgreSQL's logical replication slot retained every WAL segment generated since Friday so Debezium wouldn't miss events, filling the remaining 2.8 TB; you must scale EBS storage immediately to recover, drop the orphaned slot (`pg_drop_replication_slot`), and set `max_slot_wal_keep_size` + CloudWatch alarms on `OldestReplicationSlotLag`.",
            "Kafka Connect locked the PostgreSQL `pg_wal` directory via NFS until the TLS certificate is renewed."
        ],
        "correct_index": 2,
        "architect_answer": (
            "PostgreSQL physical and logical replication slots guarantee durability for downstream consumers by preventing the "
            "primary from recycling any WAL segment until the consumer confirms LSN flush (`confirmed_flush_lsn`). When Debezium "
            "died on Friday, the logical slot remained `active = false`, pinning all generated WAL files in `pg_wal` for 40+ hours "
            "until the remaining 2.8 TB of EBS space hit zero—freezing the entire primary DB (`STORAGE_FULL`). Immediate recovery: "
            "modify the RDS instance to add storage (note: if the 6-hour EBS cooldown isn't blocking, or wait/contact AWS support "
            "if stuck), connect, inspect `pg_replication_slots`, drop the dead slot (`SELECT pg_drop_replication_slot(...)`), and "
            "re-snapshot Debezium. Permanent Principal guardrails: configure `max_slot_wal_keep_size` (available in PG 13+, e.g., "
            "200 GB) so PostgreSQL invalidates an abandoned slot rather than crashing the primary OLTP database, and alert on "
            "CloudWatch `OldestReplicationSlotLag` / `TransactionLogsDiskUsage`. Options A, B, and D are nonsensical."
        ),
        "tradeoffs": (
            "Setting `max_slot_wal_keep_size` protects primary OLTP availability by sacrificing the CDC consumer if it falls too "
            "far behind—meaning if Debezium is down longer than the WAL cap allows, you must perform an incremental/full CDC "
            "re-snapshot to catch up."
        ),
        "followup_probe": (
            "Why doesn't RDS Storage Autoscaling always save you from an unchecked replication slot runaway, and what happens "
            "to `autovacuum` and XID horizon when a logical replication slot stays stuck on an old `catalog_xmin`?"
        ),
    },
    {
        "id": "AURORA-13",
        "section": "aurora_rds",
        "number": 13,
        "title": "PostgreSQL XID Wraparound Emergency Shutdown in High-Churn Billing DB",
        "domain_tag": "PostgreSQL Internals",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A high-throughput ad-tech attribution cluster on Aurora PostgreSQL processes 18,000 small `INSERT`/`DELETE` "
            "transactions per second (over 1.5 billion XIDs/day). A long-running ETL transaction (`BEGIN` left `idle in "
            "transaction` for 36 hours by an abandoned Python script) plus conservative `autovacuum_vacuum_cost_limit = 200` "
            "prevents tuple freezing. Suddenly, the primary rejects all writes with: `ERROR: database is not accepting commands "
            "to avoid wraparound data loss in database \"adtech\"`."
        ),
        "options": [
            "Increase `max_connections` and restart the cluster to reset PostgreSQL's 32-bit transaction counter back to zero.",
            "Convert all `INTEGER` primary keys to `BIGINT` (`int8`) to switch PostgreSQL internal XIDs to 64-bit.",
            "Terminate the orphaned `idle in transaction` session (and any stale prepared transactions/replication slots holding back `xmin`), boost `maintenance_work_mem` and `autovacuum_vacuum_cost_limit` (or run manual `VACUUM FREEZE` with `vacuum_cost_delay=0` on the highest-`age(relfrozenxid)` tables in single-user/admin session or after clearing the blocker), and monitor `MaximumUsedTransactionIDs`.",
            "Enable Aurora Fast Clone on the frozen cluster; the clone automatically resets `relfrozenxid` to 0."
        ],
        "correct_index": 2,
        "architect_answer": (
            "PostgreSQL assigns a 32-bit Transaction ID (`xid`) modulo 2^32 (~4.29B), with ~2B in the past and ~2B in the future. "
            "When `age(datfrozenxid)` approaches ~2 billion (specifically within 1M-3M transactions of wraparound—Aurora triggers "
            "wraparound protection around ~2.1B), PostgreSQL halts writes completely to prevent old committed rows from appearing "
            "in the future and vanishing! Two root causes combined here: (1) an abandoned `idle in transaction` session pinned the "
            "global `xmin` horizon so `autovacuum` couldn't freeze tuples newer than that session, and (2) default `autovacuum` I/O "
            "throttling (`autovacuum_vacuum_cost_limit=200`, `cost_delay=20ms` in older configs) is far too slow for 1.5B XIDs/day. "
            "Resolution: kill the blocking `idle in transaction` (and check `pg_prepared_xacts` / `pg_replication_slots`), then "
            "run targeted unthrottled `VACUUM FREEZE` (`SET vacuum_cost_delay = 0; VACUUM FREEZE <table_ordered_by_age>;`) on "
            "the oldest tables (note: Aurora/RDS provides admin connections/maintenance slots—if completely locked out, AWS Support "
            "or RDS maintenance intervention may be needed if superuser connection fails, which is why alerting at `MaximumUsedTransactionIDs > 500M` "
            "and setting `idle_in_transaction_session_timeout` is mandatory). Option A is false (restart doesn't reset XIDs). Option B "
            "confuses column PK types with internal 32-bit tuple `xmin`/`xmax` headers. Option D is false (Fast Clone copies the exact XID state)."
        ),
        "tradeoffs": (
            "Running aggressive `VACUUM FREEZE` with `vacuum_cost_delay = 0` and high `autovacuum_max_workers` consumes significant "
            "IOPS and CPU (and generates substantial WAL/Aurora storage writes if `hint bits`/freeze flags dirty many pages), "
            "potentially raising OLTP latency during catch-up—far better than a multi-hour hard outage."
        ),
        "followup_probe": (
            "Why do read-only `SELECT` queries NOT consume a PostgreSQL XID, whereas a failed/rolled-back `INSERT` inside a "
            "subtransaction (`SAVEPOINT`) DOES burn XIDs—and how can subtransaction abuse trigger wraparound and `SubtransSLRU` stalls?"
        ),
    },
    {
        "id": "AURORA-14",
        "section": "aurora_rds",
        "number": 14,
        "title": "pgvector HNSW Indexing, Filtered Recall Collapse, and Aurora Optimized Reads",
        "domain_tag": "pgvector & AI Workloads",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A semantic product-search microservice stores 40 million 1536-dimensional `float32` embeddings (~245 GB raw vector "
            "data + HNSW index totaling ~420 GB) in Aurora PostgreSQL 16 with `pgvector` on `db.r6g.8xlarge` (256 GiB RAM). "
            "Two failures appear in production: (1) p99 vector similarity search latency jumps from 12 ms to 680 ms because the "
            "HNSW graph overflows `shared_buffers`, and (2) queries filtering `WHERE category_id = 42 AND in_stock = true` "
            "(matching 0.5% of rows) with `LIMIT 20` return only 2 or 0 results."
        ),
        "options": [
            "Switch from HNSW to an IVFFlat index with `lists = 100`; IVFFlat never requires RAM and automatically filters `WHERE` clauses before searching.",
            "Move to `db.r6gd` / `db.r6id` instances with Aurora Optimized Reads (local NVMe tiered cache) to hold the 420 GB HNSW index without scaling RAM to 512 GiB, quantize vectors (`halfvec` / `bit`) where accuracy permits, and upgrade to pgvector 0.8+ with `hnsw.iterative_scan = relaxed_order` (or partitioned HNSW by category) to fix empty filtered results.",
            "Set `hnsw.ef_search = 1` to force PostgreSQL to use sequential index scans before vector distance calculation.",
            "Disable HNSW completely and rely on Aurora Parallel Query, which accelerates cosine-distance scans on Aurora PostgreSQL."
        ],
        "correct_index": 1,
        "architect_answer": (
            "40M x 1536d `float32` vectors plus HNSW graph pointers easily exceed 256 GiB RAM. When the HNSW graph spills out of "
            "RAM, random graph-traversal hops trigger hundreds of synchronous network storage reads (`IO:DataFileRead`), spiking "
            "latency to 680 ms. Aurora Optimized Reads (`db.r6gd`/`db.r6id`) attaches up to several TB of ultra-fast local NVMe "
            "storage as a Tier-2 read cache (and temp-file store), absorbing the HNSW working set at a fraction of the cost of "
            "`db.r6g.16xlarge` (512 GiB RAM); additionally, `halfvec` (float16) halves memory footprint with negligible recall loss. "
            "For the second issue: classic HNSW (post-filtering) retrieves top `ef_search` (default 40) nearest neighbors *globally* "
            "and *then* applies `WHERE category_id = 42 AND in_stock = true`; when selectivity is 0.5%, 40 * 0.005 = 0.2 expected "
            "matches—returning 0-2 rows! Upgrading to `pgvector` 0.8.0+ enables `SET hnsw.iterative_scan = relaxed_order` (or "
            "`strict_order`), which iteratively expands the graph traversal until `LIMIT 20` filtered rows are found (or "
            "partitioning by `category_id` if cardinality is low). Option A is false (IVFFlat also suffers post-filter recall "
            "collapse and has worse recall/latency tradeoffs). Option C (`ef_search=1`) destroys recall. Option D is false (Aurora "
            "Parallel Query is an Aurora MySQL feature, not Aurora PostgreSQL)."
        ),
        "tradeoffs": (
            "Using `halfvec` + Aurora Optimized Reads reduces compute cost by ~40-50% vs pure-RAM sizing and delivers sub-20ms "
            "p99 reads, though cold NVMe cache after failover still needs warm-up and `hnsw.iterative_scan` increases tail latency "
            "on ultra-rare filter predicates (0.01% selectivity) unless paired with partial indexes or B-tree fallback."
        ),
        "followup_probe": (
            "Why can building an HNSW index on 40M vectors take 14+ hours if `maintenance_work_mem` is left at 64 MB, and what "
            "exact `maintenance_work_mem` + `max_parallel_maintenance_workers` tuning avoids graph-build spills?"
        ),
    },
    {
        "id": "AURORA-15",
        "section": "aurora_rds",
        "number": 15,
        "title": "RDS/Aurora Blue/Green Deployments for Major Version Upgrade & Breaking DDL",
        "domain_tag": "Zero-Downtime Upgrades",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A healthcare SaaS runs RDS for PostgreSQL 13 (12 TB, 8,500 TPS) and must upgrade to PostgreSQL 16 while also "
            "widening an `INTEGER` primary key column to `BIGINT` on a 3-billion-row `claims` table (`ALTER TABLE` holds an "
            "`ACCESS EXCLUSIVE` lock for ~4 hours in place). Their contractual maintenance window is strictly < 5 minutes "
            "on Sunday night."
        ),
        "options": [
            "Use Amazon RDS Blue/Green Deployments to provision a staged PostgreSQL 16 Green environment synced via logical replication, execute the `ALTER TABLE` / schema changes on Green (or upgrade Green cleanly after DDL prep—noting logical replication schema constraints), validate performance, and switch over endpoints in ~30-60 seconds.",
            "Run an in-place RDS Major Version Upgrade (`modify-db-instance --engine-version 16.4`), which executes `pg_upgrade --link` in under 90 seconds regardless of table count.",
            "Use Aurora Backtrack to revert any failed `ACCESS EXCLUSIVE` lock cleanly during the 5-minute window.",
            "Deploy RDS Proxy in front of PostgreSQL 13; RDS Proxy buffers writes in memory for 4 hours while the in-place `ALTER TABLE` runs."
        ],
        "correct_index": 0,
        "architect_answer": (
            "An in-place major version upgrade on a 12 TB RDS instance typically takes 15-45+ minutes (and `pg_upgrade` cannot "
            "perform `INTEGER -> BIGINT` table rewrites, which alone take 4 hours under `ACCESS EXCLUSIVE` lock). Amazon RDS "
            "Blue/Green Deployments creates a fully managed, physically separated Green copy, upgrades Green to PostgreSQL 16, "
            "and continuously syncs data from Blue using PostgreSQL logical replication. You can test PG 16 query plans on Green "
            "safely; once caught up, `switchover-blue-green-deployment` blocks writes briefly, drains remaining WAL, verifies sync, "
            "renames endpoints so existing apps reconnect without DNS/endpoint changes, and typically completes in < 60 seconds "
            "(leaving the old Blue environment intact for fast fallback verification—though not auto-reverse-replicated). IMPORTANT "
            "architectural caveat for `INTEGER -> BIGINT`: PostgreSQL logical replication requires identical or compatible target "
            "column types (actually PG logical replication *can* replicate `int4` into an `int8` column on Green if the table already "
            "exists on Green before subscription or widened safely, whereas DDL itself does *not* replicate from Blue to Green!). "
            "Option B underestimates major upgrade outage and ignores the 4-hr DDL. Option C/D are false (RDS Proxy cannot buffer "
            "4 hours of writes)."
        ),
        "tradeoffs": (
            "Blue/Green Deployments doubles compute and storage spend while both environments exist, requires every replicated "
            "table to have a Primary Key or `REPLICA IDENTITY`, and does not auto-sync sequences on switchover—you must ensure "
            "sequences or DDL divergence are handled (note: RDS Blue/Green handles sequence sync during switchover for standard "
            "upgrades, or requires verification when schema differs)."
        ),
        "followup_probe": (
            "What happens during an RDS Blue/Green switchover if a 2-billion-row table on Blue lacks a Primary Key and uses "
            "`REPLICA IDENTITY DEFAULT`, or if Blue executes `CREATE TABLE` after Green is already created?"
        ),
    },
    {
        "id": "AURORA-16",
        "section": "aurora_rds",
        "number": 16,
        "title": "Aurora Zero-ETL to Redshift vs. DMS CDC Constraints",
        "domain_tag": "Zero-ETL & Analytics",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An executive dashboard team wants near-real-time (< 15 seconds) analytics in Amazon Redshift Serverless from an "
            "Aurora MySQL 3.x OLTP cluster without managing Kafka or AWS DMS EC2 replication instances. However, 12% of the "
            "legacy tables in Aurora lack Primary Keys, several tables store 80 MB `LONGBLOB` PDF documents, and Aurora "
            "currently has `binlog_format = STATEMENT`."
        ),
        "options": [
            "Enable Aurora Zero-ETL immediately; it reads Aurora distributed storage blocks directly without binlogs, supports tables without Primary Keys, and automatically strips `LONGBLOB` columns.",
            "Zero-ETL only works from RDS PostgreSQL to Redshift Provisioned, so they must migrate Aurora MySQL to RDS PostgreSQL first.",
            "Use AWS Glue Spark jobs on a 1-minute cron schedule, which meets the < 15 second SLA with zero primary DB overhead.",
            "Before enabling Aurora Zero-ETL to Redshift, you must switch to `binlog_format = ROW` (with `binlog_row_image = FULL`) which impacts Aurora crash recovery, ensure all included tables have Primary Keys (or use data filtering to exclude PK-less/80 MB LOB tables—since Redshift `SUPER`/column limits apply and huge LOBs degrade replication), and account for initial snapshot seed load."
        ],
        "correct_index": 3,
        "architect_answer": (
            "Aurora MySQL Zero-ETL integration with Redshift eliminates DMS/Kafka ETL pipelines and typically delivers sub-10-to-15-second "
            "replication latency, *but* it relies on Aurora MySQL enhanced binary logging (`binlog_format = ROW`, `binlog_row_image = FULL`, "
            "`binlog_row_metadata = FULL`). Furthermore, tables without a Primary Key cannot be replicated cleanly (Zero-ETL requires "
            "Primary Keys for idempotent CDC apply; PK-less tables fail/skip replication unless you add PKs or exclude them via "
            "table filtering), and Redshift enforces strict column/row size limits (e.g., VARCHAR 65,535 bytes; `LONGBLOB` 80 MB "
            "documents will fail or must be excluded/moved to S3). Additionally, turning on `binlog_format = ROW` adds write "
            "overhead and slows Aurora MySQL crash recovery compared to binlog-off setups (though Aurora's Enhanced Binlog mitigates "
            "much of the write penalty). Option A is false (Zero-ETL uses binlog/logical CDC, requires PKs, and doesn't magically "
            "ingest 80 MB blobs into Redshift). Option B is backwards (Aurora MySQL Zero-ETL was actually first!). Option C fails "
            "the <15s SLA."
        ),
        "tradeoffs": (
            "Aurora Zero-ETL trades away DMS transformation flexibility (custom SQL mapping, PK-less table workarounds, cross-engine "
            "filtering) for zero-infrastructure operational simplicity and ~10-second end-to-end CDC latency into Redshift."
        ),
        "followup_probe": (
            "How does Aurora MySQL Enhanced Binlog (`aurora_enhanced_binlog`) reduce the write-amplification and crash-recovery "
            "penalty traditionally caused by `binlog_format = ROW`?"
        ),
    },
    {
        "id": "AURORA-17",
        "section": "aurora_rds",
        "number": 17,
        "title": "AWS DMS CDC Oracle-to-Aurora PostgreSQL LOB Truncation and Cutover Validation",
        "domain_tag": "Database Migration (DMS/SCT)",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A financial insurer is migrating a 9 TB on-premises Oracle 19c database to Aurora PostgreSQL 16 using AWS SCT and "
            "AWS DMS (Full Load + CDC) with a strict 15-minute weekend cutover window. The database contains an `underwriting_notes` "
            "table with `CLOB` payloads ranging from 4 KB up to 12 MB. During dress rehearsal, DMS Full Load takes 38 hours "
            "when `FullLobMode = true`, and when the team tries `LimitedLobMode = true` with `LobMaxSize = 32` KB, DMS runs "
            "10x faster but silently truncates 18% of underwriting notes."
        ),
        "options": [
            "Keep `FullLobMode = true` globally and upgrade the DMS replication instance to `dms.r6i.8xlarge`—Oracle CLOB fetching is purely CPU-bound on DMS.",
            "Split `underwriting_notes` (or LOB-heavy tables) into a dedicated DMS task using `InlineLobMaxSize` (e.g., 64 KB) + `FullLobMode` or parallelized PK-range table partitions while keeping non-LOB tables in a high-speed `LimitedLobMode` task, enable Oracle Supplemental Logging (`ADD SUPPLEMENTAL LOG DATA`) on PKs/LOB columns, and run DMS Data Validation + sequence advancement before cutover.",
            "Convert `CLOB` to `VARCHAR(32767)` in AWS SCT so DMS skips LOB lookup calls completely without data loss.",
            "Disable Oracle ArchiveLog mode during DMS Full Load + CDC so DMS reads directly from Oracle Datafiles without redo overhead."
        ],
        "correct_index": 1,
        "architect_answer": (
            "`FullLobMode` forces DMS to issue an extra network round-trip per row back to Oracle to fetch LOB locators sequentially, "
            "making 9 TB migrations crawl at ~38+ hours; conversely, `LimitedLobMode` with a 32 KB cap silently truncates any "
            "CLOB >32 KB! The Principal pattern is task segmentation + Inline LOB optimization: (1) Separate non-LOB tables into "
            "fast parallel DMS tasks (`MaxFullLoadSubTasks=8+`), (2) For `underwriting_notes`, use `InlineLobMaxSize` (which transfers "
            "small LOBs <= e.g. 64 KB inline inside the main row fetch—eliminating 82% of extra round-trips—and falls back to "
            "Full LOB lookup only for the 18% larger rows) combined with `ParallelLoadThreads` / range segmentation by PK, "
            "(3) Ensure Oracle minimal + PK supplemental logging is enabled so CDC updates capture full row identity, and (4) Enable "
            "DMS Data Validation (`EnableValidation=true`) and explicitly advance PostgreSQL `SEQUENCE` values (`nextval`) post-cutover "
            "because CDC does not replicate sequence state. Option A fails because FullLobMode bottleneck is per-row Oracle round-trip "
            "latency, not DMS CPU. Option C destroys data >32 KB. Option D breaks Oracle CDC completely (DMS LogMiner/Binary Reader "
            "requires ArchiveLogs)."
        ),
        "tradeoffs": (
            "Splitting tables across multiple DMS tasks and enabling `InlineLobMaxSize` + DMS Validation increases DMS instance "
            "memory/CPU usage and source Oracle read I/O during initial load, requiring careful throttling (`CommitRate`) during "
            "business hours to protect on-prem Oracle."
        ),
        "followup_probe": (
            "During cutover from Oracle to Aurora PostgreSQL, why do DMS CDC tasks often fail or miss `UPDATE`s on tables "
            "that have nullable columns in Oracle, and how do `pg_stat_user_tables` and sequence resets prevent PK collisions?"
        ),
    },
    {
        "id": "AURORA-18",
        "section": "aurora_rds",
        "number": 18,
        "title": "Static vs. Dynamic Parameter Groups and Pending-Reboot Outage Traps",
        "domain_tag": "Operations & Configuration",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An operations team modifies `shared_preload_libraries` (adding `pgAudit`) and `max_connections` in a custom DB "
            "Cluster Parameter Group attached to a production Aurora PostgreSQL cluster at 14:00 UTC using `ApplyMethod = pending-reboot` "
            "so nothing restarts mid-day. Three weeks later, during a routine Tuesday failover test or minor reader scale-out, "
            "half the fleet runs with `pgAudit` loaded and different `max_connections` than the writer, and a subsequent writer "
            "failover fails to promote a reader cleanly."
        ),
        "options": [
            "Dynamic parameters like `work_mem` always require a cluster reboot, whereas `shared_preload_libraries` applies immediately without reboot.",
            "Aurora ignores `pending-reboot` flags on Cluster Parameter Groups and rolls them back after 7 days automatically.",
            "Static parameters (`shared_preload_libraries`, `max_connections`, `max_worker_processes`) sit in `pending-reboot` state until each instance restarts—meaning newly launched auto-scaled readers boot *with* the new parameters while existing instances keep the old ones, causing parameter drift across nodes; schedule a coordinated rolling restart (readers first, then writer failover) and enforce IaC drift checks.",
            "You should attach a separate Parameter Group to each reader instance so the writer never shares `max_connections` with readers."
        ],
        "correct_index": 2,
        "architect_answer": (
            "In RDS/Aurora, parameters are classified as `dynamic` (applied immediately in memory) or `static` (require an instance "
            "reboot, e.g., `shared_preload_libraries`, `max_connections`, `shared_buffers`, `max_locks_per_transaction`). Leaving "
            "static changes in `pending-reboot` for weeks creates a dangerous split configuration: any newly provisioned Auto-Scaling "
            "reader or replacement node boots *with* the new parameters, while older running nodes keep old values in RAM. Worse, "
            "in PostgreSQL physical replication, if a standby has a *lower* `max_connections`, `max_locks_per_transaction`, or "
            "`max_worker_processes` than the primary, the standby can refuse WAL replay or fail promotion! Even for `pgAudit`, "
            "inconsistent extension loading causes differing audit/log behavior across failover boundaries. Best practice: treat "
            "static parameter changes as a formal change event—apply in staging first, then execute a planned rolling reboot "
            "(reboot readers first, verify `ParameterApplyStatus == in-sync`, then perform a controlled writer failover). Options "
            "A, B, and D are incorrect (in fact, having readers with lower `max_connections` than the writer causes PG hot-standby "
            "startup failures)."
        ),
        "tradeoffs": (
            "Rebooting readers first and failing over the writer incurs a brief (<30-60s) writer blip during the controlled window, "
            "which is vastly safer than discovering mismatched static parameters during an unplanned production crash."
        ),
        "followup_probe": (
            "In Aurora PostgreSQL, what is the critical difference between a DB **Cluster** Parameter Group and a DB **Instance** "
            "Parameter Group, and what happens if you set `max_connections` lower on a reader's Instance Parameter Group than on the writer?"
        ),
    },
    {
        "id": "AURORA-19",
        "section": "aurora_rds",
        "number": 19,
        "title": "IAM Database Authentication Connection-Rate Bottleneck Under Serverless Spikes",
        "domain_tag": "Security & IAM Auth",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "To eliminate static database passwords, a security architect mandates AWS IAM Database Authentication (15-minute "
            "STS-signed tokens) across all 1,800 AWS Lambda functions connecting directly to an Aurora MySQL `db.r6g.large` "
            "cluster. During a flash sale generating 600 new Lambda cold-start connections per second, IAM authentication "
            "starts failing with `Access denied` and Aurora CPU spikes to 100% due to TLS handshakes and token verification."
        ),
        "options": [
            "Aurora enforces a strict hard ceiling on IAM authentication new-connection rates (historically ~20-200 new IAM connections/sec depending on engine/instance, and high TLS + SHA256/token verification overhead burns writer CPU); place RDS Proxy in front with IAM Auth enabled so RDS Proxy authenticates Lambda via IAM and maintains persistent TLS/SCRAM/Secrets-Manager-backed backend DB connections.",
            "Increase the IAM DB token TTL from 15 minutes to 24 hours via the cluster parameter group so Lambdas cache tokens all day.",
            "Disable TLS on the Aurora cluster (`require_secure_transport=0`); IAM authentication tokens work over plaintext TCP without CPU overhead.",
            "Switch from Aurora MySQL to RDS MySQL `t4g.micro`; RDS MySQL has no IAM connection rate limit."
        ],
        "correct_index": 0,
        "architect_answer": (
            "AWS IAM Database Authentication enforces strict new-connection-per-second limits on direct DB connections (documented "
            "in AWS RDS limits—historically capped around 20-200 new IAM-authenticated connections/sec depending on instance size "
            "and engine, plus every IAM handshake requires TLS setup and signature verification on the DB head node). A 600 conn/sec "
            "Lambda cold-start burst overwhelms both the IAM handshake rate limit and writer CPU. Putting Amazon RDS Proxy in front "
            "solves both problems: Lambda functions authenticate to RDS Proxy using IAM Auth (no hardcoded passwords in Lambda), "
            "while RDS Proxy maintains warm, pre-authenticated TLS connections to Aurora using a Secrets Manager credential—offloading "
            "TLS/auth storms and multiplexing 1,800 Lambdas onto ~50 backend connections. Option B is false (IAM DB auth token validity "
            "is fixed at 15 minutes). Option C is false (IAM DB auth strictly *requires* TLS/SSL). Option D is false (`t4g.micro` "
            "has an even tighter IAM auth rate limit and far less CPU)."
        ),
        "tradeoffs": (
            "Using RDS Proxy with IAM Auth shifts database-level user attribution to the Proxy role (unless you configure distinct "
            "Secrets Manager users per microservice role on the Proxy) and requires Secrets Manager for the Proxy-to-Aurora leg, "
            "meaning you still need automated Secrets Manager rotation rather than pure passwordless IAM on the backend leg."
        ),
        "followup_probe": (
            "If compliance demands per-microservice audit trails inside `pgAudit` showing *which* Lambda role ran a query, "
            "how does RDS Proxy's shared Secrets Manager backend user affect audit attribution, and how do you preserve caller identity?"
        ),
    },
    {
        "id": "AURORA-20",
        "section": "aurora_rds",
        "number": 20,
        "title": "Encrypting an Unencrypted Legacy Cluster and Cross-Region KMS DR Replication",
        "domain_tag": "Encryption & KMS",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Following a SOC 2 audit, a company must (1) encrypt a legacy unencrypted 6 TB RDS PostgreSQL production database "
            "using a customer-managed KMS key (CMK), and (2) replicate encrypted automated backups and snapshots continuously "
            "to `us-west-2` for regional DR. The engineering lead suggests running `modify-db-instance --kms-key-id ...` online "
            "at midnight."
        ),
        "options": [
            "`modify-db-instance` encrypts the EBS volume in-place online with zero downtime in about 20 minutes.",
            "Attach an encrypted Read Replica directly to the unencrypted primary, promote it, and delete the old primary.",
            "Enable `aws:kms` default EBS encryption at the AWS Account level; RDS automatically re-encrypts all existing instances on next minor patch.",
            "RDS/Aurora does not support in-place encryption of an existing unencrypted instance or attaching encrypted replicas to an unencrypted primary; you must take a snapshot, copy it with a CMK (`copy-db-snapshot`), restore into a new encrypted cluster (using DMS/Blue-Green-like CDC to minimize cutover downtime), and for `us-west-2` DR, re-encrypt snapshots during cross-region copy using a destination-region KMS CMK (or KMS Multi-Region Key)."
        ],
        "correct_index": 3,
        "architect_answer": (
            "You cannot enable KMS encryption in-place on an existing unencrypted RDS instance or Aurora cluster, nor can you "
            "attach an encrypted Read Replica to an unencrypted primary (encryption state must match). The standard conversion path "
            "for a 6 TB database is: (1) take a manual snapshot, (2) run `copy-db-snapshot` specifying your Customer Managed Key "
            "(CMK) to produce an encrypted snapshot, and (3) restore a new encrypted RDS instance from that snapshot. Because a "
            "6 TB snapshot + copy + restore takes hours, to achieve a sub-minute/few-minute production cutover you combine a "
            "baseline restore with AWS DMS (or logical replication CDC) to keep the new encrypted DB synced up to cutover. For "
            "cross-region DR backups in `us-west-2`, KMS CMKs are regional—so cross-region snapshot copy (`copy-db-snapshot` or "
            "Cross-Region Automated Backups) must re-encrypt the data key under a `us-west-2` KMS CMK (using either a separate "
            "regional CMK or a KMS Multi-Region Key replica) with proper IAM key-policy grants in both regions. Options A, B, and "
            "C are all impossible in AWS RDS."
        ),
        "tradeoffs": (
            "Using DMS/logical replication into the restored encrypted instance reduces cutover downtime from ~6 hours to ~2 minutes, "
            "at the cost of temporary dual-database compute/storage spend and strict CDC validation before flipping DNS."
        ),
        "followup_probe": (
            "Why should you NEVER use the AWS-managed `aws/rds` KMS key if you plan to share snapshots with another AWS account "
            "for staging/DR isolation, and what happens if a KMS CMK is scheduled for deletion while backups still exist?"
        ),
    },
    {
        "id": "AURORA-21",
        "section": "aurora_rds",
        "number": 21,
        "title": "Amazon RDS Custom Support Perimeter Breaches and OS-Level Customization",
        "domain_tag": "Amazon RDS Custom",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A legacy ERP relies on an Oracle 19c database requiring custom `UTL_FILE` OS-level directory plugins, third-party "
            "C++ shared libraries, and root-level monitoring agents—capabilities blocked on standard Amazon RDS for Oracle. "
            "The team deploys Amazon RDS Custom for Oracle. Three weeks later, an admin logs in via SSM Session Manager to tune "
            "Linux kernel hugepages, accidentally restarts the `orarac` / DB listener service manually without pausing RDS "
            "automation, and the RDS console flags the instance as `INCOMPATIBLE-STATUS` (`support perimeter breached`)."
        ),
        "options": [
            "RDS Custom never allows OS access; any SSM login immediately voids the AWS SLA permanently.",
            "RDS Custom grants full EC2 OS/sysadmin access via SSM/SSH, *provided* you pause RDS Custom automation (`automation-mode = all-paused`) during maintenance and do not modify protected AWS agent directories, EBS mounts, or network configs; breaching the support perimeter disables automated backups/patching until reverted or restored from the last valid snapshot.",
            "Standard RDS for Oracle supports C++ OS shared libraries via Parameter Groups, making RDS Custom unnecessary.",
            "Re-running `aws rds reboot-db-instance` automatically clears `INCOMPATIBLE-STATUS` and restores AWS automated backups."
        ],
        "correct_index": 1,
        "architect_answer": (
            "Amazon RDS Custom (for Oracle and SQL Server) bridges the gap between standard RDS and self-managed EC2 by giving "
            "DBAs host OS access (SSM/SSH/RDP) and full SYSDBA/sysadmin privileges to install custom C++ libraries, legacy ERP "
            "agents, and TDE/OS hooks. However, AWS enforces a strict **Support Perimeter**: AWS automation monitors critical "
            "mounts, instance roles, security groups, and agent processes. Before performing OS/DB maintenance that restarts "
            "the database or alters OS components, admins *must* pause RDS Custom automation (`modify-db-instance --automation-mode "
            "all-paused`, max 24h) and resume it afterward. Modifying protected resources or breaking automation health pushes "
            "the instance into an unsupported/incompatible state where AWS suspends automated backups, Multi-AZ failover, and "
            "patching until the perimeter breach is fixed (or you restore from a pre-breach snapshot). Option A is wrong (OS access "
            "is the entire point of RDS Custom). Option C is false. Option D does not clear a configuration perimeter violation."
        ),
        "tradeoffs": (
            "RDS Custom saves the engineering cost of building EC2 backup/patching/Multi-AZ orchestration from scratch for legacy "
            "Oracle/SQL Server ERPs, at the cost of a shared operational perimeter where careless OS edits immediately halt AWS "
            "managed backups and DR guarantees."
        ),
        "followup_probe": (
            "How does an RDS Custom Engine Version (CEV) work for Oracle, and why can't you use RDS Custom for Oracle to bypass "
            "BYOL (Bring Your Own License) Oracle processor licensing compliance?"
        ),
    },
    {
        "id": "AURORA-22",
        "section": "aurora_rds",
        "number": 22,
        "title": "Aurora Limitless Database Horizontal Write Scaling vs. Single-Writer Ceiling",
        "domain_tag": "Aurora Limitless Database",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A global gaming telemetry and wallet backend on Aurora PostgreSQL has reached `db.r6g.16xlarge` (64 vCPU) and is "
            "hitting 92% writer CPU at 140,000 write TPS. Read replicas don't help because 85% of traffic is `INSERT`/`UPDATE` "
            "keyed by `player_id`. The team wants horizontal write sharding across multiple writer nodes while keeping standard "
            "PostgreSQL SQL semantics, distributed transactions, and automated shard rebalancing without rewriting the app to "
            "manage 16 separate RDS clusters."
        ),
        "options": [
            "Adopt Amazon Aurora PostgreSQL Limitless Database, which introduces managed Transaction Routers and horizontally scaled Shard Groups (using clock-synchronized distributed transactions) to scale writes far beyond a single writer behind one SQL endpoint, selecting `player_id` as the shard key.",
            "Add 8 Aurora Read Replicas and enable Global Database Write Forwarding on all 8 replicas to distribute write CPU across 8 nodes.",
            "Upgrade to `db.x2iedn.32xlarge` with Aurora I/O-Optimized; Aurora supports 16 active writers on any standard cluster once I/O-Optimized is enabled.",
            "Migrate to RDS Multi-AZ DB Cluster, which shards writes automatically across its 3 instances."
        ],
        "correct_index": 0,
        "architect_answer": (
            "Single-writer Aurora PostgreSQL hits a vertical scale ceiling at the largest instance size (~64-128 vCPU depending on "
            "family) because all writes funnel through one head node. Aurora Limitless Database solves this transparently for "
            "PostgreSQL: clients connect to a single endpoint backed by stateless **Transaction Routers** that parse queries, push "
            "single-shard queries directly to the right **Shard** (in a Serverless-based Shard Group), and coordinate multi-shard "
            "distributed transactions using Amazon Time Sync Service hardware clock synchronization—supporting automated data "
            "splitting/rebalancing as throughput or storage grows. Choosing `player_id` as the shard key ensures 95%+ of wallet "
            "transactions are fast single-shard operations, avoiding cross-shard 2PC overhead. Option B is wrong: Write Forwarding "
            "still sends 100% of writes to the *single* primary writer! Option C is false (standard Aurora is strictly single-writer; "
            "only legacy Aurora MySQL v1/v2 had limited Multi-Master, which was deprecated/retired in favor of Limitless/DSQL patterns). "
            "Option D is false (RDS Multi-AZ DB Cluster has 1 writer + 2 read-only standbys)."
        ),
        "tradeoffs": (
            "Aurora Limitless Database eliminates manual application-level sharding code and cross-shard transaction logic, at the "
            "cost of higher baseline Serverless compute spend for routers/shards, schema constraints (foreign keys/unique constraints "
            "must align with the shard key, cross-shard joins add network latency), and careful shard-key selection upfront."
        ),
        "followup_probe": (
            "If an analytics query does `SELECT COUNT(*) FROM wallets` without `player_id` in Aurora Limitless Database, how "
            "do Transaction Routers execute it—and what happens to OLTP tail latency if you allow frequent cross-shard updates?"
        ),
    },
    {
        "id": "AURORA-23",
        "section": "aurora_rds",
        "number": 23,
        "title": "Amazon Aurora DSQL Active-Active Multi-Region Architecture & OCC Conflicts",
        "domain_tag": "Aurora DSQL",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A multinational payment-authorization gateway requires active-active multi-region SQL writes across `us-east-1` "
            "and `us-west-2` with zero RPO, automated regional resilience, PostgreSQL-wire compatibility, and zero cluster "
            "instance management. They evaluate Amazon Aurora DSQL, but their legacy schema relies heavily on database triggers, "
            "`SERIAL` sequences, foreign keys, and long-running pessimistic `SELECT ... FOR UPDATE` locks on a single global "
            "`daily_ledger_counter` row."
        ),
        "options": [
            "Aurora DSQL uses pessimistic two-phase locking across WAN regions, so `SELECT ... FOR UPDATE` on a hot counter row scales linearly across regions.",
            "Aurora DSQL is identical to Aurora Global Database with Write Forwarding enabled, supporting all PostgreSQL triggers and foreign keys natively.",
            "Aurora DSQL provides serverless active-active multi-region PostgreSQL-compatible SQL using Optimistic Concurrency Control (OCC) and Amazon Time Sync clocks—making it ideal for partitioned/idempotent payments, *provided* you eliminate unsupported features (triggers, foreign keys) and redesign the single hot `daily_ledger_counter` row (which causes high OCC retry/abort rates) using sharded counters or UUIDs.",
            "Aurora DSQL requires provisioning `db.r6g.16xlarge` writers in three regions with a witness node in `eu-west-1`."
        ],
        "correct_index": 2,
        "architect_answer": (
            "Amazon Aurora DSQL is a serverless, distributed SQL database offering active-active multi-region reads and writes "
            "with strong consistency (snapshot isolation via hardware-synchronized clocks across regions) and zero server/cluster "
            "patching. Because it decouples query processing, transaction adjudicators, and distributed storage using **Optimistic "
            "Concurrency Control (OCC)** rather than distributed pessimistic locks, transactions execute without locking and validate "
            "write-set conflicts at commit time. Consequently: (1) a single hot `daily_ledger_counter` row updated by concurrent "
            "global writers will suffer massive OCC serialization/abort retries, requiring a sharded-counter or event-aggregation "
            "pattern; (2) `SERIAL` auto-increment sequences create global contention—UUIDv4/v7 or distributed IDs are preferred; "
            "and (3) Aurora DSQL intentionally omits certain traditional single-node PG features (such as triggers, foreign keys in "
            "initial releases, and long-lived pessimistic lock semantics) to preserve distributed horizontal scale. Options A, B, "
            "and D misrepresent Aurora DSQL's architecture."
        ),
        "tradeoffs": (
            "Aurora DSQL delivers true active-active multi-region strong consistency and serverless zero-ops scaling, trading away "
            "some PostgreSQL surface features (triggers, FKs, stored procedures) and requiring application-level OCC retry logic "
            "and hot-key avoidance."
        ),
        "followup_probe": (
            "In Aurora DSQL multi-region clusters (2 primary write regions + 1 witness region), what exact role does the 3rd "
            "witness region play during a full regional outage, and why does it hold storage logs without serving queries?"
        ),
    },
    {
        "id": "AURORA-24",
        "section": "aurora_rds",
        "number": 24,
        "title": "Aurora MySQL Parallel Query Offload vs. Buffer Pool Eviction",
        "domain_tag": "Aurora MySQL Query Engine",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An Aurora MySQL 3.x cluster (`db.r6g.4xlarge`, 128 GiB RAM) processes 9,000 OLTP TPS. Twice an hour, compliance "
            "runs an ad-hoc aggregation scanning 1.8 TB of cold historical rows in `audit_events` on a dedicated `db.r6g.4xlarge` "
            "reader. Even on the reader, the scan takes 24 minutes, saturates 100% of reader network/CPU, and evicts the entire "
            "100 GiB hot `InnoDB` buffer pool—causing a 10-minute latency spike for dashboard users hitting that reader."
        ),
        "options": [
            "Increase `innodb_buffer_pool_size` on the reader to 1.8 TB using Linux swap space on EBS.",
            "Force the compliance query to run on the primary writer instead so the reader stays warm.",
            "Disable `innodb_buffer_pool_dump_at_shutdown` and set `innodb_lru_scan_depth = 100` to speed up buffer eviction.",
            "Enable `aurora_parallel_query = ON`, which pushes predicates, projections, and aggregations down to Aurora's distributed storage layer across hundreds of storage nodes, returning only filtered rows, bypassing the InnoDB buffer pool, and cutting the 24-min scan to ~1-2 minutes (for supported query shapes)."
        ],
        "correct_index": 3,
        "architect_answer": (
            "Normally, a 1.8 TB full table scan forces the MySQL head node to pull 115+ million 16 KiB pages over the network "
            "from Aurora storage into the reader's 100 GiB InnoDB buffer pool, thrashing the cache and saturating head-node CPU. "
            "Aurora MySQL **Parallel Query** (`aurora_parallel_query = ON`, available on supported Aurora MySQL versions/instance "
            "classes) pushes `WHERE` predicates, column projections, and aggregation/join steps directly down to the distributed "
            "Aurora storage nodes! Because hundreds of storage nodes scan their local 10 GiB segments in parallel and ship back "
            "only matching tuples—bypassing the InnoDB buffer pool—the scan finishes an order of magnitude faster while leaving "
            "the reader's hot OLTP buffer pool intact. Note: Parallel Query automatically falls back to standard head-node execution "
            "for queries with uncommitted dirty pages exceeding thresholds, `FOR UPDATE`/`LOCK IN SHARE MODE`, `TEXT`/`BLOB` "
            "heavy predicates, or custom UDFs. Option A (swap) destroys latency, Option B wrecks the OLTP writer, and Option C "
            "does not prevent the 1.8 TB scan from flushing the 100 GiB buffer pool."
        ),
        "tradeoffs": (
            "Aurora Parallel Query accelerates cold analytical scans without needing a separate ETL pipeline, though under Aurora "
            "Standard pricing scanning terabytes across storage nodes still incurs standard read I/O charges (unless on Aurora "
            "I/O-Optimized) and isn't supported on Aurora PostgreSQL or tiny instance classes."
        ),
        "followup_probe": (
            "Why does Aurora Parallel Query silently fall back to single-node buffer-pool execution if you run the query against "
            "a table that just underwent a massive uncommitted bulk `INSERT` or has heavy `undo` log versions?"
        ),
    },
    {
        "id": "AURORA-25",
        "section": "aurora_rds",
        "number": 25,
        "title": "Aurora PostgreSQL Optimized Reads (NVMe Tiered Cache) for Temp-Spill & Working Set Relief",
        "domain_tag": "Aurora Optimized Reads",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A risk-scoring platform on Aurora PostgreSQL 15 (`db.r6g.8xlarge`, 256 GiB RAM) runs complex multi-way hash joins "
            "and window functions over a 900 GB hot working set. Upgrading to `db.r6g.16xlarge` (512 GiB RAM) doubles monthly "
            "compute cost, yet currently `work_mem` temp files (`pgsql_tmp`) and buffer-pool misses write/read heavily against "
            "Aurora's network storage—generating $4,200/mo in I/O charges and 180 ms p95 query latency."
        ),
        "options": [
            "Set `work_mem = 4 GB` globally on `db.r6g.8xlarge` so PostgreSQL never creates temporary files.",
            "Switch the instance class to `db.r6gd.8xlarge` (or `db.r6id.8xlarge`) to enable Aurora Optimized Reads, which uses the instance's local NVMe SSDs as a high-speed Tiered Cache for `shared_buffers` evictions and stores ephemeral `pgsql_tmp` sort/hash spill files locally rather than over network storage.",
            "Enable `enable_hashjoin = off` and `enable_sort = off` in the Cluster Parameter Group.",
            "Move `pgsql_tmp` to Amazon EFS mounted inside the Aurora DB instance."
        ],
        "correct_index": 1,
        "architect_answer": (
            "Aurora Optimized Reads (available on `r6gd`, `r6id`, `r7gd`, and `x2gd` family instances in Aurora PostgreSQL) "
            "harnesses the fast, physically attached local NVMe SSDs in two ways: (1) **Temporary objects**: `pgsql_tmp` files "
            "from large sorts, hash joins, CTEs, and index builds are written to local NVMe instead of Aurora's shared distributed "
            "storage—eliminating network round-trips and billed write/read I/Os on temp spills; and (2) **Tiered Cache**: pages "
            "evicted from `shared_buffers` are cached in the local NVMe SSD (often 1-2+ TB), delivering ~5-8x faster read latency "
            "than network storage and zero billed Aurora I/O on Tiered Cache hits! This lets the team stay on an `8xlarge` compute "
            "tier rather than doubling compute to `16xlarge` just for RAM. Option A causes immediate Linux OOM kills when concurrent "
            "queries allocate multiple 4 GB hash tables. Option C forces catastrophic nested-loop joins. Option D is impossible "
            "(managed Aurora has no EFS mount)."
        ),
        "tradeoffs": (
            "`db.r6gd` costs ~15-20% more per hour than `db.r6g` (much cheaper than doubling to `16xlarge`), and because local "
            "NVMe is ephemeral, an instance restart or failover loses the Tiered Cache warm state—causing a temporary read latency "
            "bump until the NVMe cache re-populates (unless paired with Cluster Cache Management or gradual traffic warming)."
        ),
        "followup_probe": (
            "How does Aurora Optimized Reads interact with **Aurora I/O-Optimized** pricing—does combining both make sense, or "
            "can Optimized Reads alone drop Standard I/O charges enough to avoid I/O-Optimized's 30% compute uplift?"
        ),
    },
    {
        "id": "AURORA-26",
        "section": "aurora_rds",
        "number": 26,
        "title": "Aurora Storage Volume Non-Shrinking After Massive `DELETE` Purge",
        "domain_tag": "Storage Management",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An Aurora PostgreSQL cluster grew to 32 TB because an audit table accumulated 26 TB of unpartitioned log rows. "
            "To slash the $3,200/mo storage bill, engineers run `DELETE FROM audit_logs WHERE created_at < NOW() - INTERVAL '90 days'` "
            "in batches, removing 80% of the rows, followed by a standard `VACUUM audit_logs`. A month later, `VolumeBytesUsed` "
            "in CloudWatch is still 32 TB and the AWS bill hasn't dropped by a single dollar."
        ),
        "options": [
            "Aurora Dynamic Volume Shrinking only reclaims empty 10 GiB segments back to AWS billing when pages/extents are physically freed (`TRUNCATE`, `DROP TABLE`, `VACUUM FULL`, or `pg_repack`—and on Aurora PostgreSQL, dynamic resizing must be supported/triggered via table rewrite/drop); standard `DELETE` + `VACUUM` only marks free space internally inside existing table files for reuse.",
            "Aurora bills based on the all-time high-water mark (`VolumeBytesUsed` never decreases under any operation, even `DROP TABLE`).",
            "You must stop and start the Aurora cluster to trigger S3 garbage collection on deleted PostgreSQL tuples.",
            "Standard `VACUUM` (without `FULL`) automatically shrinks Aurora storage segments after 30 days of retention."
        ],
        "correct_index": 0,
        "architect_answer": (
            "In PostgreSQL (and InnoDB), `DELETE` + standard `VACUUM` marks dead tuple slots inside existing 8 KiB pages as reusable "
            "space for future inserts—it almost never truncates the physical heap/index files back to the OS/storage layer (except "
            "rare trailing completely empty pages). Consequently, the 26 TB sparse file stays allocated in Aurora's 10 GiB storage "
            "segments, and you keep paying $0.10/GB-mo for all 32 TB! Aurora *does* support dynamic storage shrinking (since Aurora "
            "MySQL/PostgreSQL dynamic resizing updates) when space is physically returned to the storage engine—such as `DROP TABLE`, "
            "`TRUNCATE`, `DROP PARTITION`, `VACUUM FULL` (takes an `ACCESS EXCLUSIVE` lock!), or online table rewrite via `pg_repack`. "
            "The Principal architecture fix is: (1) use `pg_repack` (or create a new partitioned table via `pg_partman`, backfill "
            "the 90 days of retained data, swap names, and `DROP` the old 26 TB table) so segments are freed without a multi-hour "
            "`ACCESS EXCLUSIVE` outage. Options B, C, and D are misconceptions (Aurora *used* to never shrink years ago before dynamic "
            "resizing was introduced, which still trips up engineers, and standard `VACUUM` does not shrink mid-file holes)."
        ),
        "tradeoffs": (
            "Using `pg_repack` or partition-table replacement reclaims 26 TB online without locking writes, at the cost of temporary "
            "parallel storage allocation during the copy (~6 TB) and heavy write I/O while copying surviving rows before the `DROP`."
        ),
        "followup_probe": (
            "On an **RDS** (non-Aurora) instance using EBS `gp3` allocated at 32 TB, why wouldn't even `DROP TABLE` or `VACUUM FULL` "
            "reduce your monthly EBS bill, and what is the only way to shrink an EBS-backed RDS instance?"
        ),
    },
    {
        "id": "AURORA-27",
        "section": "aurora_rds",
        "number": 27,
        "title": "Aurora Reader Endpoint DNS Round-Robin Imbalance With Persistent Pools",
        "domain_tag": "Load Balancing & Endpoints",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An Aurora PostgreSQL cluster runs 1 writer and 2 `db.r6g.2xlarge` readers serving a Node.js ECS service (40 tasks, "
            "each holding a persistent `pg.Pool` of 15 connections) via the Aurora Reader Endpoint (`*.cluster-ro-*.rds.amazonaws.com`). "
            "During a traffic surge, Aurora Auto Scaling adds 2 more readers (total 4 readers). Thirty minutes later, the 2 original "
            "readers sit at 96% CPU while the 2 newly added readers sit at 2% CPU."
        ),
        "options": [
            "Aurora Auto Scaling adds new readers in `offline` state until you manually add their hostnames to the Reader Endpoint.",
            "The Aurora Reader Endpoint uses DNS round-robin with a ~5s TTL; persistent connection pools (`pg.Pool`) established TCP sockets before scale-out and never re-resolve DNS or rebalance existing sockets, leaving 100% of pooled connections pinned to the original 2 readers.",
            "Aurora automatically routes 100% of queries to the two oldest readers until the new readers finish a mandatory 60-minute buffer warm-up.",
            "Node.js `pg.Pool` prefers the lowest IP address in DNS A-records."
        ],
        "correct_index": 1,
        "architect_answer": (
            "The Aurora Reader Endpoint (`cluster-ro`) is *not* a TCP layer-4/7 load balancer—it is simply a Route 53 DNS record "
            "returning the IP of one healthy reader per DNS query in round-robin fashion. Once an ECS task's `pg.Pool` resolves DNS "
            "and opens 15 persistent TCP connections, those TCP sockets stay pinned to whichever reader IP they connected to until "
            "closed. When Auto Scaling launches Reader #3 and Reader #4, zero existing connections move to them! Only brand-new "
            "tasks or recycled connections hit the new DNS IPs. Production fixes include: (1) configuring bounded connection "
            "`maxLifetime` / periodic connection rotation (e.g., 5-15 min) combined with `networkaddress.cache` / fresh DNS lookups "
            "on reconnect, (2) routing read traffic through an RDS Proxy Read-Only Endpoint (which manages backend pools across "
            "readers dynamically as Aurora topology changes), or (3) using the AWS Advanced Driver / smart read-write splitter. "
            "Options A, C, and D are false."
        ),
        "tradeoffs": (
            "Shorter `maxLifetime` on client pools ensures gradual rebalancing within 5-15 minutes when readers scale out, at a "
            "tiny TLS handshake cost on reconnect; RDS Proxy RO endpoints rebalance even faster but add ~$0.015/vCPU-hr proxy cost "
            "and a ~1-2 ms hop."
        ),
        "followup_probe": (
            "If you also have a heavy BI reporting tool that shouldn't share CPU with customer-facing API reads, how do **Aurora "
            "Custom Endpoints** isolate those workloads, and what happens if all readers in that Custom Endpoint fail?"
        ),
    },
    {
        "id": "AURORA-28",
        "section": "aurora_rds",
        "number": 28,
        "title": "Aurora Failover Promotion Tiers (`tier-0` to `tier-15`) Preventing Micro-Reader Promotion",
        "domain_tag": "High Availability & Failover",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A production Aurora MySQL cluster has a `db.r6g.8xlarge` writer (`us-east-1a`), a `db.r6g.8xlarge` hot-standby "
            "reader (`us-east-1b`) configured by a junior engineer as `tier-2` (assuming higher numbers meant higher priority), "
            "and two `db.r6g.large` readers (`us-east-1b`, `us-east-1c`) dedicated to internal admin portals left at the default "
            "promotion priority (`tier-1`). When the writer suffers a hardware fault at peak traffic, Aurora fails over in 28 "
            "seconds, yet application error rates immediately jump to 80% with `Too many connections` and OOM crashes for 20 minutes."
        ),
        "options": [
            "Aurora selects the lowest numerical Promotion Tier (`tier-0` highest, `tier-15` lowest), so it promoted a `tier-1` `db.r6g.large` admin reader over the `tier-2` `8xlarge` standby; assign `tier-0` to the `db.r6g.8xlarge` standby reader and `tier-15` to the `db.r6g.large` admin readers so Aurora deterministically promotes the sized standby.",
            "Aurora always promotes the reader with the *lowest* CPU utilization at the moment of failure regardless of tier.",
            "Setting `tier-0` makes a reader synchronous, which caused the 28-second failover.",
            "Aurora cannot promote `db.r6g.8xlarge` readers automatically; cross-AZ failover only supports `large` or `xlarge` instances."
        ],
        "correct_index": 0,
        "architect_answer": (
            "During an automated Aurora failover, Aurora selects the replacement writer strictly by **Promotion Tier** in ascending "
            "numerical order (`tier-0` is highest priority down to `tier-15` lowest priority), breaking ties *within the same tier* "
            "by choosing the largest instance size (and arbitrarily among equal-size nodes). Because the engineer mistakenly set "
            "the `db.r6g.8xlarge` standby to `tier-2` while the tiny `db.r6g.large` admin readers stayed at default `tier-1`, "
            "Aurora deterministically promoted a `db.r6g.large` instance—which immediately hit connection limits and OOM under "
            "production load! Always assign `tier-0` to your production-sized standby reader(s) in secondary AZs and `tier-15` "
            "to undersized BI/admin readers. Options B, C, and D are factually wrong."
        ),
        "tradeoffs": (
            "Dedicated `tier-0` `db.r6g.8xlarge` standby capacity across a second AZ guarantees zero capacity regression on failover, "
            "at the cost of paying for full-sized standby compute 24/7 (or using Aurora Serverless v2 as a `tier-0` reader with "
            "low `MinCapacity` that scales up rapidly upon promotion—though still needing cache warm-up)."
        ),
        "followup_probe": (
            "If you want to avoid paying for an idle `db.r6g.8xlarge` standby 24/7, what happens if you make an Aurora Serverless v2 "
            "reader `tier-0` with `MinCapacity = 2 ACU` and `MaxCapacity = 64 ACU` during a sudden failover?"
        ),
    },
    {
        "id": "AURORA-29",
        "section": "aurora_rds",
        "number": 29,
        "title": "Aurora MySQL Binary Log (`binlog_format=ROW`) Crash Recovery Penalty",
        "domain_tag": "Aurora MySQL Internals",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An Aurora MySQL 3.x cluster (`db.r6g.8xlarge`) historically recovered from writer crashes in 8-12 seconds because "
            "Aurora storage handles redo replay continuously. After a data team enables `binlog_format = ROW` in the Cluster "
            "Parameter Group for an external Kafka Debezium connector, the writer experiences an unexpected OOM crash during a "
            "bulk batch job and remains offline for **14 minutes** during crash recovery before accepting connections."
        ),
        "options": [
            "Debezium locked the Aurora writer remotely via MySQL `FLUSH TABLES WITH READ LOCK` during crash recovery.",
            "Enabling MySQL binary logging forces InnoDB + Binlog two-phase XA recovery on the head node upon crash (scanning uncommitted/in-flight binlog events against storage redo), bypassing Aurora's instant storage-level recovery; enabling Aurora Enhanced Binlog (`aurora_enhanced_binlog = 1`) restores sub-minute recovery and reduces write amplification.",
            "Setting `binlog_format = ROW` automatically disables Aurora's 6-way quorum and switches the cluster to single-AZ EBS.",
            "Aurora MySQL buffers binary logs exclusively in `/tmp`, requiring a 14-minute fsck check on reboot."
        ],
        "correct_index": 1,
        "architect_answer": (
            "Without binary logging, Aurora MySQL crash recovery is virtually instantaneous (~5-15 seconds) because storage nodes "
            "continuously apply redo log records asynchronously—the head node never replays giant redo/undo logs from scratch on "
            "startup. However, enabling traditional MySQL binary logging (`binlog_format = ROW`) introduces a second log stream that "
            "must stay transactionally consistent with InnoDB via internal XA two-phase commit. After an unclean crash, the MySQL "
            "head node must read and reconcile the active binlog file against InnoDB storage transactions before opening port 3306—"
            "taking 10-20+ minutes under heavy write/long-transaction workloads! Enabling **Aurora Enhanced Binlog** "
            "(`aurora_enhanced_binlog = 1` + `binlog_format = ROW` on supported Aurora MySQL 3.x versions) writes binlogs directly "
            "and in parallel to Aurora distributed storage, cutting write overhead by up to 40%+ and reducing post-crash recovery "
            "times by up to 99% (back to seconds). Options A, C, and D are false."
        ),
        "tradeoffs": (
            "Aurora Enhanced Binlog solves the binlog crash-recovery and write-I/O bottleneck, though it requires supported Aurora "
            "MySQL 3.03+ versions, a cluster reboot to activate, and specific binlog retention/storage configuration."
        ),
        "followup_probe": (
            "Why does a single un-committed 2-hour batch transaction make binlog crash recovery vastly worse than 100,000 tiny "
            "1-ms transactions, and how does `binlog_replication_globaldb` interact with Global Database failover?"
        ),
    },
    {
        "id": "AURORA-30",
        "section": "aurora_rds",
        "number": 30,
        "title": "PostgreSQL `pgAudit` / `log_statement=all` Log Storm & CloudWatch Cost Explosion",
        "domain_tag": "Observability & Security Auditing",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A compliance mandate requires auditing DDL and sensitive table access on a 25,000 QPS Aurora PostgreSQL cluster. "
            "An engineer enables `log_statement = 'all'` and `pgAudit` (`pgaudit.log = 'all'`) globally in the Cluster Parameter "
            "Group and exports PostgreSQL logs to CloudWatch Logs. Within 48 hours, writer CPU rises by 22%, write latency spikes "
            "sporadically, and the AWS CloudWatch Logs ingestion bill jumps to $48,000/month."
        ),
        "options": [
            "`log_statement = 'all'` + `pgaudit.log = 'all'` logs every single SELECT/DML statement and sub-statement (~25,000+ log lines/sec) synchronously to local disk and CloudWatch ($0.50/GB ingestion); scope `pgaudit.log` strictly to `ddl, role` (or object-level auditing via `pgaudit.role` on PII tables only) and disable global `log_statement = 'all'`.",
            "Disable CloudWatch Logs export completely and store 25,000 lines/sec in Aurora `mysql.general_log` equivalent tables inside the database.",
            "Switch `log_destination` to `csvlog` in RDS; CloudWatch Logs does not charge ingestion fees for CSV-formatted database logs.",
            "Move `pgAudit` to a Read Replica; `pgAudit` on a replica automatically captures and logs all writer `INSERT`/`UPDATE` statements."
        ],
        "correct_index": 0,
        "architect_answer": (
            "Logging every statement (`log_statement = 'all'` and `pgaudit.log = 'all'`) on a 25,000 QPS OLTP system generates "
            "~2-3+ TB/day of log text (~60-90 TB/month -> $30,000-$50,000/mo in CloudWatch Logs ingestion alone, plus local DB "
            "root-volume I/O saturation and CPU formatting overhead). Furthermore, `log_statement='all'` + `pgaudit.log='all'` "
            "double-logs queries! Principal compliance architecture uses **surgical auditing**: set `log_statement = 'ddl'` (or "
            "`none` if `pgAudit` covers DDL), configure `pgaudit.log = 'ddl, role'` globally, and use `pgAudit` **Object Auditing** "
            "(`pgaudit.role = 'rds_pgaudit'`) granted *only* on sensitive PII tables/columns (e.g., `ssn`, `bank_accounts`) so "
            "high-volume non-sensitive catalog/session queries aren't logged—plus CloudWatch retention + S3 export lifecycle rules. "
            "Option B destroys DB storage and performance. Option C is false (CloudWatch bills per GB regardless of format). Option D "
            "is false (writer DML doesn't execute as SQL statements on replicas)."
        ),
        "tradeoffs": (
            "Object-level `pgAudit` (`pgaudit.role`) slashes log volume and CloudWatch spend by >95% while satisfying PCI/HIPAA "
            "auditing of sensitive PII access, at the cost of maintaining explicit `GRANT SELECT/INSERT ON sensitive_table TO rds_pgaudit` "
            "statements as new PII tables are created."
        ),
        "followup_probe": (
            "On standard RDS (non-Aurora) PostgreSQL, what happens to the DB instance's local `/rdsdbdata/log` space if verbose "
            "logging outpaces log rotation (`rds.log_retention_period`)?"
        ),
    },
    {
        "id": "AURORA-31",
        "section": "aurora_rds",
        "number": 31,
        "title": "RDS for SQL Server Multi-AZ Always On AGs, `tempdb`, and MSDTC Pitfalls",
        "domain_tag": "Amazon RDS for SQL Server",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An enterprise migrates a legacy .NET financial system to Amazon RDS for SQL Server (Enterprise Edition, Multi-AZ "
            "using Always On Availability Groups). After an automated Multi-AZ failover, scheduled SQL Agent jobs fail, a cross-DB "
            "distributed transaction using MSDTC aborts, and queries relying on a global `##temp_lookup` table crash."
        ),
        "options": [
            "Always On AGs replicate SQL Agent jobs and `msdb` automatically, so the failure proves the Multi-AZ standby had a corrupted EBS volume.",
            "Enabling `READ_COMMITTED_SNAPSHOT` automatically replicates `tempdb` global temp tables across Availability Group replicas.",
            "RDS SQL Server Always On AGs only replicate user databases inside the AG—`msdb` (SQL Agent jobs), server-level logins/linked servers, and `tempdb` are local to each node (though RDS syncs logins/jobs periodically, fast failover or custom objects/global temp tables don't survive), and cross-instance MSDTC has specific version/engine limits; move state out of `##tempdb` and replicate jobs/custom server objects cleanly.",
            "Switch from Multi-AZ Always On AG to SQL Server Database Mirroring, which replicates `master`, `msdb`, and `tempdb` synchronously."
        ],
        "correct_index": 2,
        "architect_answer": (
            "In SQL Server Always On Availability Groups (and Mirroring) on RDS, replication happens strictly at the *user database* "
            "level. System databases (`master`, `msdb`, `tempdb`) are NOT replicated natively by the AG: `tempdb` is recreated "
            "fresh on the newly promoted primary (destroying any global temp tables `##temp_lookup` or cached state), and while "
            "RDS runs background automation to copy SQL Server logins and SQL Agent jobs between primary and secondary, jobs "
            "created seconds before failover or custom server-level permissions/linked-server/CLR quirks can drift—and in-flight "
            "Agent jobs abort on failover without idempotent restart logic. Additionally, MSDTC distributed transactions across "
            "heterogeneous/cross-DB boundaries face strict constraints in managed RDS SQL Server Multi-AZ (supported only on "
            "specific modern SQL Server versions/configurations within the same AG or requiring redesign to Saga/Outbox patterns). "
            "Options A, B, and D are factually wrong about SQL Server internals."
        ),
        "tradeoffs": (
            "Keeping user databases in RDS SQL Server Multi-AZ Always On AGs gives <60s automated HA and license inclusion, while "
            "requiring applications to treat `tempdb` as ephemeral, make SQL Agent jobs idempotent (or migrate orchestration to "
            "EventBridge/Step Functions), and avoid cross-server MSDTC."
        ),
        "followup_probe": (
            "On RDS for SQL Server Enterprise Edition, when can you use the Multi-AZ secondary as a **Readable Secondary** "
            "(unlike Standard Edition Mirroring), and what licensing/read-only routing constraints apply?"
        ),
    },
    {
        "id": "AURORA-32",
        "section": "aurora_rds",
        "number": 32,
        "title": "RDS for Oracle Cross-Region Read Replicas (Active Data Guard) Licensing & DR",
        "domain_tag": "Amazon RDS for Oracle",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A capital-markets firm runs RDS for Oracle 19c Enterprise Edition (`db.r6i.4xlarge`, BYOL) in `us-east-1` and wants "
            "a live Read Replica in `us-west-2` to offload reporting *and* serve as a sub-5-minute warm DR failover target. "
            "Their Oracle SAM (Software Asset Management) auditor warns them during design review."
        ),
        "options": [
            "RDS for Oracle Read Replicas are free of Oracle licensing fees as long as they remain read-only.",
            "Cross-Region Automated Backups provide an active readable SQL endpoint in `us-west-2` with zero additional Oracle Enterprise or Active Data Guard licenses.",
            "Standard Edition 2 (SE2) on RDS supports Physical Standby Read Replicas natively without Data Guard.",
            "RDS for Oracle Read Replicas require Enterprise Edition AND an **Oracle Active Data Guard** license (plus processor/vCPU BYOL coverage for the replica's vCPUs) if opened read-only; if you only need DR without read queries, a mounted standby or Cross-Region Automated Backups avoids Active Data Guard licensing (though Cross-Region Backups carry minutes-to-hours RTO/RPO)."
        ],
        "correct_index": 3,
        "architect_answer": (
            "Oracle licensing is one of the sharpest Principal Architect traps on AWS. In RDS for Oracle, a **Mounted Standby** "
            "(used internally for Multi-AZ) or a Replica kept in `MOUNTED` mode (not open read-only) requires Enterprise Edition + "
            "base processor licenses for the replica, whereas opening a physical standby read-only as a **Read Replica** explicitly "
            "triggers Oracle's **Active Data Guard** option license—an expensive per-core add-on on top of Enterprise Edition BYOL! "
            "(Note: RDS for Oracle Read Replicas are only supported on Enterprise Edition BYOL). If the firm only needs regional "
            "DR without read offloading, using Cross-Region Automated Backups (streaming redo + snapshots to `us-west-2` with "
            "RPO ~5 min) and restoring on disaster avoids running 24/7 Active Data Guard compute/licenses—at the cost of a "
            "longer restore RTO. Options A, B, and C violate Oracle licensing and engine rules."
        ),
        "tradeoffs": (
            "Running a live RDS Oracle Cross-Region Read Replica gives <5-minute DR promotion and offloads `us-west-2` reads, "
            "at the steep financial cost of 2x Oracle EE + Active Data Guard core licensing; Cross-Region Automated Backups slash "
            "licensing cost but push RTO to snapshot-restore duration (tens of minutes to hours)."
        ),
        "followup_probe": (
            "How does disabling hyperthreading (`CpuOptions: ThreadsPerCore=1`) on RDS for Oracle BYOL instances cut Oracle "
            "core licensing costs without reducing physical core count, and what is AWS's 2-vCPU-per-Oracle-Processor-License rule?"
        ),
    },
    {
        "id": "AURORA-33",
        "section": "aurora_rds",
        "number": 33,
        "title": "RDS EBS `gp2` Burst Balance Depletion vs. `gp3` and `io2` Block Express",
        "domain_tag": "RDS Storage & IOPS",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A payment processor runs RDS PostgreSQL (`db.m6i.4xlarge`) on a 500 GB `gp2` EBS volume. Every Monday morning at "
            "09:00 UTC during batch settlement, `WriteLatency` shoots from 1.2 ms to 45 ms, `DiskQueueDepth` hits 180, and "
            "CloudWatch `BurstBalance` drops flat to 0%. The team is debating upgrading to 3 TB `gp2` vs `gp3` vs `io2` Block Express."
        ),
        "options": [
            "500 GB `gp2` only provides 1,500 baseline IOPS (3 IOPS/GB) and throttles hard once the 5.4M I/O burst credit bucket hits 0%; migrating online to `gp3` immediately unlocks 3,000+ baseline IOPS (scalable up to 64,000 IOPS independently of size) at lower $/GB cost, while `io2` Block Express should be chosen only if sub-millisecond tail latency, >64,000 IOPS, or 99.999% volume durability is required.",
            "Upgrade `gp2` to 3 TB because `gp2` provides lower latency and higher durability (99.999%) than `io2` Block Express.",
            "`gp3` volumes still rely on a 5.4M I/O burst credit bucket, so moving to `gp3` will still hit `BurstBalance = 0%` on Monday.",
            "Increase `db.m6i.4xlarge` to `db.m6i.8xlarge` while keeping 500 GB `gp2`; EBS burst credits scale with EC2 vCPU count."
        ],
        "correct_index": 0,
        "architect_answer": (
            "Legacy `gp2` ties baseline IOPS strictly to volume size (3 IOPS/GB -> 1,500 IOPS for 500 GB) and relies on burst "
            "credits (up to 3,000 IOPS) until `BurstBalance` hits 0%, at which point RDS violently throttles down to 1,500 IOPS "
            "and queues soar! Over-provisioning `gp2` to 3 TB just to buy 9,000 IOPS wastes $300+/mo on empty disk. Switching "
            "online (zero downtime) to **`gp3`** decouples storage capacity from performance: you get 3,000 baseline IOPS and "
            "125 MB/s throughput included free (with zero burst-bucket depletion!) and can independently provision up to 64,000 "
            "IOPS and 4,000 MB/s on RDS PostgreSQL/MySQL at ~20% lower base $/GB than `gp2`. If the payment settlement SLA requires "
            "ultra-consistent sub-millisecond latency, >64,000 IOPS (up to 256,000 IOPS on Nitro), or 99.999% durability (0.001% "
            "AFR vs `gp3`'s 99.8%-99.9%), choose **`io2` Block Express**. Options B, C, and D are false."
        ),
        "tradeoffs": (
            "`gp3` delivers 80%+ of `io2` performance at a fraction of the price for most OLTP workloads, trading away `io2` Block "
            "Express's 99.999% durability (critical only if Single-AZ, less critical under Multi-AZ) and extreme >64k IOPS / sub-ms "
            "tail-latency guarantees."
        ),
        "followup_probe": (
            "Why does RDS `gp3` switch from 3,000 baseline IOPS to **12,000 baseline IOPS** automatically once you allocate >= 400 GB "
            "(on PostgreSQL/MySQL/MariaDB), and how does EBS instance bandwidth (`EBSBandwidth`) cap your provisioned IOPS?"
        ),
    },
    {
        "id": "AURORA-34",
        "section": "aurora_rds",
        "number": 34,
        "title": "RDS Storage Autoscaling 6-Hour Cooldown & `MaximumStorageThreshold` Trap",
        "domain_tag": "RDS Operations & Scaling",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An RDS PostgreSQL 15 instance (`AllocatedStorage = 1,000 GB`, `MaxAllocatedStorage = 2,000 GB`) has Storage "
            "Autoscaling enabled. At 10:00 UTC, an unthrottled backfill job ingests 600 GB of data in 90 minutes. Autoscaling "
            "triggers once (+100 GB to 1,100 GB) at 10:15 UTC, then stops expanding, and at 11:10 UTC the instance crashes into "
            "`STORAGE_FULL`—even though `MaxAllocatedStorage` is 2,000 GB."
        ),
        "options": [
            "RDS Storage Autoscaling enforces a mandatory **6-hour EBS modification cooldown** after any storage increase (and only increments by max(10%, 5 GB, or predicted 7-hr growth) when free space <10% for 5 minutes); rapid backfills must pre-allocate sufficient `AllocatedStorage` upfront before starting the load.",
            "RDS Storage Autoscaling only triggers at 00:00 UTC daily; manual modifications are required during daytime hours.",
            "`MaxAllocatedStorage = 2,000 GB` is a soft warning; PostgreSQL stops writing once `AllocatedStorage` crosses 1,024 GB.",
            "Storage Autoscaling cannot operate while `autovacuum` is running on PostgreSQL."
        ],
        "correct_index": 0,
        "architect_answer": (
            "AWS EBS allows modifying an underlying volume's size or performance only once every **6 hours** (while the volume "
            "transitions through `StorageOptimization`). RDS Storage Autoscaling checks whether free space has been <10% for 5 "
            "minutes and increases storage by the larger of 10 GB, 10% of current allocated storage (100 GB here!), or 7 hours of "
            "projected growth. Once that +100 GB increase occurs at 10:15 UTC, the EBS volume enters a 6-hour modification lock! "
            "When the backfill dumps another 500 GB over the next 55 minutes, RDS *cannot* expand storage again until 16:15 UTC, "
            "hitting `STORAGE_FULL`. Therefore, Principal Architects NEVER rely on RDS Storage Autoscaling for bulk migrations or "
            "backfills—you must manually pre-allocate `AllocatedStorage` (plus 30% headroom for WAL/temp/indexes) *before* starting "
            "the job (or use Aurora, which auto-expands in 10 GiB increments seamlessly up to 128 TiB with zero EBS cooldown!). "
            "Options B, C, and D are false."
        ),
        "tradeoffs": (
            "Pre-allocating `AllocatedStorage` upfront eliminates `STORAGE_FULL` outages during rapid growth, at the cost of "
            "paying for unused EBS headroom immediately—and remember that EBS-backed RDS allocated storage can NEVER be shrunk "
            "in-place afterward."
        ),
        "followup_probe": (
            "Why does Amazon Aurora avoid the 6-hour EBS cooldown problem entirely during a sudden 600 GB/hr data load, and "
            "what happens if you hit Aurora's 128 TiB ceiling?"
        ),
    },
    {
        "id": "AURORA-35",
        "section": "aurora_rds",
        "number": 35,
        "title": "Aurora Serverless v2 `MinCapacity = 0` Auto-Pause Cold-Start vs. 0.5 ACU",
        "domain_tag": "Aurora Serverless v2",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A multi-tenant dev/test and low-traffic API platform deploys 120 isolated Aurora PostgreSQL Serverless v2 clusters "
            "(one per enterprise sandbox/staging environment). To cut compute bills, the FinOps team sets `MinCapacity = 0` ACU "
            "with a 5-minute auto-pause timeout (`SecondsUntilAutoPause = 300`). Two customer-facing demo sandboxes complain "
            "that their first API call after a 10-minute coffee break times out at the 5-second API Gateway / Lambda client limit."
        ),
        "options": [
            "Aurora Serverless v2 does not support `MinCapacity = 0`; the cluster actually paused permanently and requires manual CLI start.",
            "Setting `MinCapacity = 0` triggers a 25-minute snapshot restore from S3 Glacier upon every connection.",
            "Auto-pausing to 0 ACUs shuts down compute completely and drops the buffer pool; waking up (`0 -> >=0.5 ACU`) takes several seconds (~5-15+ seconds depending on engine/state), breaching a 5-second API Gateway timeout—use `MinCapacity = 0.5` ACU for user-facing/low-latency environments and reserve `0` ACU for batch/non-interactive dev/CI sandboxes (or increase client connect timeouts + retry).",
            "Attach RDS Proxy with `MinCapacity = 0`; RDS Proxy prevents the underlying Serverless v2 instance from ever pausing."
        ],
        "correct_index": 2,
        "architect_answer": (
            "Aurora Serverless v2 supports scaling down to **0 ACUs** (`MinCapacity = 0`, auto-pause after configurable inactivity, "
            "default 300s), dropping compute billing to $0 while paused (you only pay for storage). However, resuming from 0 ACUs "
            "requires spinning up compute capacity, initializing the database engine, and accepting connections—typically taking "
            "roughly 5-15+ seconds (and starting with an empty buffer pool). Any synchronous HTTP caller with an aggressive 3-5s "
            "connection/API timeout will fail on the first wake-up attempt! For user-facing demo or low-latency environments, "
            "`MinCapacity = 0.5` ACU (~$44/mo) keeps compute awake with <1 ms wake latency; reserve `0` ACU for async batch jobs, "
            "CI/CD preview environments, or apps built with connection retry + 20-30s wake timeouts. Option A/B are wrong. Option D "
            "actually creates a nuance: RDS Proxy's periodic health-check pings or open idle backend pools CAN inadvertently keep "
            "the DB active or fail wake-up differently depending on Proxy idle settings, and doesn't magically make a paused DB "
            "wake in 0 ms."
        ),
        "tradeoffs": (
            "`MinCapacity = 0` can slash non-prod fleet compute costs by 70-90%, trading away sub-second first-request wake latency "
            "and warm cache retention."
        ),
        "followup_probe": (
            "If you put RDS Proxy in front of a `MinCapacity = 0` Serverless v2 cluster, what specific RDS Proxy pooling/keepalive "
            "behavior might prevent the cluster from ever auto-pausing?"
        ),
    },
    {
        "id": "AURORA-36",
        "section": "aurora_rds",
        "number": 36,
        "title": "Multi-Tenant SaaS Isolation on Aurora PostgreSQL: Schema-Per-Tenant Collapse",
        "domain_tag": "Multi-Tenant Architecture",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A B2B SaaS platform started on Aurora PostgreSQL using a **Schema-per-Tenant** model (each tenant gets 45 tables "
            "and 90 indexes inside `tenant_XXXX.*`). At 150 tenants, everything ran smoothly. Today, at 4,500 tenants (202,500 "
            "tables and 405,000 indexes in one database), `pg_class` and `pg_attribute` bloat has exploded, query planning times "
            "spiked 10x, `autovacuum` can't keep up, and Flyway schema migrations take 6 hours and fail halfway."
        ),
        "options": [
            "Increase `autovacuum_max_workers` to 500 and add 8 more Aurora Read Replicas to distribute `pg_class` writes.",
            "Convert all 4,500 schemas into 4,500 separate `CREATE DATABASE` databases inside the same Aurora cluster; PostgreSQL shares `pg_class` globally across databases.",
            "Enable Aurora Parallel Query on PostgreSQL to parallelize Flyway DDL across all 4,500 schemas simultaneously.",
            "Migrate to a **Shared-Schema with `tenant_id` + PostgreSQL Row-Level Security (RLS)** (enforced via `SET LOCAL app.current_tenant` in explicit transactions) and composite/list **partitioning** for top whale tenants or noisy-neighbor isolation across siloed cell clusters (each capped at e.g. 500-1,000 tenants or siloed for Tier-1 whales)."
        ],
        "correct_index": 3,
        "architect_answer": (
            "Schema-per-tenant in PostgreSQL hits a catastrophic **system catalog wall** around ~1,000-2,000 schemas (tens to "
            "hundreds of thousands of relations): (1) every backend connection caches relation metadata (`relcache`/`catcache`) "
            "in private RAM—causing massive memory bloat across hundreds of connections; (2) `autovacuum` iterates over 200k+ "
            "tables sequentially per worker; (3) `pg_dump`/upgrade/`pg_catalog` scans crawl; and (4) DDL migrations loop O(N) "
            "times! Moving to a **Shared-Schema + Row-Level Security (RLS)** model (`tenant_id` as leading PK/index column, "
            "enforced by mandatory PostgreSQL RLS policies using transaction-local `SET LOCAL app.tenant_id` so RDS Proxy "
            "multiplexing isn't broken!) reduces 202,500 tables to 45 tables—making Flyway DDL O(1) instant! To handle noisy "
            "neighbors, massive tenants, or compliance isolation, combine RLS with **partitioning** (e.g., hash/list partitions) "
            "and a **Cell/Pod architecture** (multiple Aurora clusters capping blast radius + dedicated clusters for Tier-1 whales). "
            "Option A makes lock/CPU contention worse (`pg_class` is single-writer). Option B doesn't fix `autovacuum`/connection-per-DB "
            "fragmentation (and `pg_class` is per-DB, not shared, while `pg_database` + separate pools per DB explodes connections). "
            "Option C is false."
        ),
        "tradeoffs": (
            "Shared-schema + RLS fixes catalog bloat and O(N) migrations but introduces cross-tenant blast-radius risk if a developer "
            "connects with a `BYPASSRLS` role or forgets an index on `tenant_id`—requiring strict non-superuser app roles, `FORCE "
            "ROW LEVEL SECURITY`, and automated CI checks."
        ),
        "followup_probe": (
            "Why must your application use `SET LOCAL app.tenant_id` (not session-level `SET`) when pairing PostgreSQL RLS with "
            "RDS Proxy or PgBouncer transaction pooling, and what subtle bug happens if a pooled connection omits `RESET`?"
        ),
    },
    {
        "id": "AURORA-37",
        "section": "aurora_rds",
        "number": 37,
        "title": "PostgreSQL `work_mem` + High Connection Count Causing Linux OOM Kills",
        "domain_tag": "PostgreSQL Memory Tuning",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An Aurora PostgreSQL `db.r6g.2xlarge` (64 GiB RAM) runs with default `shared_buffers` (~48 GiB = 75% RAM) and "
            "allows 900 direct connections from microservices without RDS Proxy. To eliminate sort spills to disk, a DBA raises "
            "`work_mem` from 4 MB to 64 MB in the Cluster Parameter Group. Two days later, the writer suddenly crashes and fails "
            "over every few hours with `server process was terminated by signal 9: Killed` (Linux OOM killer)."
        ),
        "options": [
            "`shared_buffers` (48 GiB) leaves only ~16 GiB for Linux OS + 900 backend processes + `work_mem`; unlike `shared_buffers`, `work_mem` is allocated *per sort/hash operator per query* (a complex query with 4 joins x 900 connections x 64 MB can demand >100 GiB!), triggering OOM kills; cap active DB connections via RDS Proxy/PgBouncer to <=100-150, revert global `work_mem` to 8-16 MB, and tune `work_mem` higher only inside specific batch sessions.",
            "`shared_buffers` should be raised to 95% of RAM (61 GiB) so `work_mem` borrows pages directly from `shared_buffers`.",
            "Signal 9 indicates an Aurora Storage Quorum loss, not memory exhaustion; switching to Aurora I/O-Optimized resolves it.",
            "PostgreSQL allocates `work_mem` only once globally across the entire cluster, so 64 MB cannot cause an OOM."
        ],
        "correct_index": 0,
        "architect_answer": (
            "In Aurora PostgreSQL, `shared_buffers` defaults to ~75% of instance RAM (48 GiB on a 64 GiB `db.r6g.2xlarge`), leaving "
            "only ~16 GiB for the OS page cache, PostgreSQL per-connection backend overhead (~5-10 MB each -> ~4.5-9 GiB for 900 "
            "connections!), `maintenance_work_mem`, and query `work_mem`. Crucially, `work_mem` is **not** a per-cluster or even "
            "per-connection cap—it is allocated *per sort, hash join, or CTE node* inside every active query (and multiplied by "
            "`max_parallel_workers_per_gather`!). Even 150 concurrent queries each running 2 hash joins at 64 MB consumes `150 * 2 "
            "* 64 MB = 19.2 GiB`, pushing total RAM past 64 GiB and prompting the Linux kernel OOM killer (`signal 9`) to kill "
            "`postgres`, forcing an ungraceful cluster restart/failover! Fix: (1) use RDS Proxy to shrink active backend connections "
            "from 900 down to ~80-120, (2) keep global `work_mem` conservative (e.g., 8-16 MB), and (3) use `SET LOCAL work_mem = "
            "'128MB'` selectively on a few known analytical transactions (or lower `shared_buffers` slightly if heavy concurrent "
            "sorts require more headroom). Options B, C, and D are factually wrong."
        ),
        "tradeoffs": (
            "Keeping global `work_mem` at 8-16 MB protects cluster stability against OOM failovers at the cost of occasional temp-file "
            "spills on rare mega-sorts—which can be absorbed cleanly by Aurora Optimized Reads (local NVMe) or session-scoped overrides."
        ),
        "followup_probe": (
            "If you enable `max_parallel_workers_per_gather = 4` on queries using `work_mem = 64 MB`, how much memory can a "
            "*single* multi-join query allocate—and how does `hash_mem_multiplier` (PG 13+) double that limit?"
        ),
    },
    {
        "id": "AURORA-38",
        "section": "aurora_rds",
        "number": 38,
        "title": "Aurora MySQL Lock Contention vs. Thread/Buffer Latch Scaling on 64-vCPU Writers",
        "domain_tag": "Aurora MySQL Concurrency",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A high-volume ticket-reservation platform upgraded its Aurora MySQL 3.x writer from `db.r6g.4xlarge` (16 vCPU) "
            "to `db.r6g.16xlarge` (64 vCPU) hoping to scale checkout throughput 4x. Instead, at 2,000 concurrent threads updating "
            "popular `event_inventory` rows, throughput actually *drops* by 25% compared to `4xlarge`, while Performance Insights "
            "shows massive `synch/mutex/innodb/trx_sys_mutex` and `wait/lock/table/sql/handler` / row-lock waits."
        ),
        "options": [
            "Adding vCPUs cannot scale serialized contention on hot rows (`SELECT ... FOR UPDATE` on the same inventory row) or internal mutex thrashing from 2,000 runnable threads; cap active concurrency via RDS Proxy + `innodb_thread_concurrency` / queueing, shard hot inventory rows into sub-buckets (e.g., 20 sub-rows per event), and disable Adaptive Hash Index (`innodb_adaptive_hash_index=0`) if AHI rw-lock waits appear.",
            "Upgrade to `db.r6g.24xlarge` and disable InnoDB row-level locking by converting the table to MyISAM.",
            "Enable `innodb_flush_log_at_trx_commit = 0` on Aurora MySQL to double row-lock release speed.",
            "Distribute the `UPDATE event_inventory` writes across 10 Aurora Read Replicas using the Reader Endpoint."
        ],
        "correct_index": 0,
        "architect_answer": (
            "Amdahl's Law strikes hard on 64-vCPU writers: throwing 2,000 concurrent threads at a serialized hotspot (`event_inventory` "
            "row locks) or internal InnoDB spinlocks (`trx_sys_mutex`, `lock_sys`, or Adaptive Hash Index `btr_search_latch`) "
            "causes **retrograde scaling**—threads spend CPU spinning on mutexes and context-switching rather than doing useful "
            "work! Solutions: (1) **Reduce hot-row lock contention**: shard popular inventory rows (e.g., split `event_id=99` into "
            "20 `bucket_id` rows `0..19` and pick one randomly/per-shard on decrement, reducing row contention 20x), or move "
            "short-lived reservations to Redis/SQS before async ledger commit; (2) **Bound active thread concurrency**: front with "
            "RDS Proxy or tune thread concurrency so fewer threads thrash InnoDB mutexes simultaneously; and (3) check Performance "
            "Insights for `btr_search_latch`—disabling `innodb_adaptive_hash_index` often recovers 15-30% throughput on write-heavy "
            "high-core Aurora MySQL workloads. Option B is catastrophic (MyISAM is non-transactional and unsupported for Aurora "
            "replication/durability). Option C is irrelevant (Aurora already bypasses standard local redo flush semantics). Option D "
            "is impossible (readers are read-only)."
        ),
        "tradeoffs": (
            "Row-sharding `event_inventory` into 20 buckets eliminates lock serialization and unlocks 64-vCPU throughput, at the "
            "cost of slightly more complex `SUM(available)` queries and handling edge cases when one bucket hits zero while another "
            "bucket still has 1 ticket left."
        ),
        "followup_probe": (
            "In Aurora MySQL 3 (MySQL 8.0), how do `NOWAIT` and `SKIP LOCKED` (`SELECT ... FOR UPDATE SKIP LOCKED`) solve seat-map "
            "and queue-table contention without sharding rows?"
        ),
    },
    {
        "id": "AURORA-39",
        "section": "aurora_rds",
        "number": 39,
        "title": "Immutable Ransomware Protection via AWS Backup Vault Lock & Cross-Account Copy",
        "domain_tag": "Security & Ransomware DR",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A Chief Information Security Officer (CISO) reviews the database DR plan for an Aurora PostgreSQL production "
            "account. Currently, the team relies solely on RDS Automated Backups (35-day retention) plus manual snapshots in the "
            "same AWS account. The CISO rejects the plan, citing that a compromised IAM Admin role in the production account "
            "could delete both the Aurora cluster (which wipes automated backups!) and every manual snapshot in seconds."
        ),
        "options": [
            "Enable `DeletionProtection = true` on the Aurora cluster; IAM Administrators cannot override `DeletionProtection`.",
            "Increase RDS Automated Backup retention from 35 days to 365 days; automated backups are immutable even if the cluster is deleted.",
            "Use **AWS Backup** to copy Aurora snapshots automatically into a dedicated, isolated **Security/Backup AWS Account** protected by **AWS Backup Vault Lock in Compliance Mode** (WORM—Write-Once-Read-Many), combined with an SCP denying `backup:DeleteRecoveryPoint` and `rds:DeleteDBClusterSnapshot` in the production account.",
            "Export Aurora snapshots to S3 and rely on S3 Standard-IA; S3 automatically prevents bucket deletion by IAM Admins."
        ],
        "correct_index": 2,
        "architect_answer": (
            "Relying on in-account automated backups and manual snapshots fails ransomware/rogue-admin threat modeling completely: "
            "(1) RDS **Automated Backups** are capped at 35 days AND are permanently deleted the moment the DB cluster is deleted "
            "(unless you explicitly opt into retaining automated backups post-deletion, which a rogue admin can still skip or delete "
            "immediately via `delete-db-cluster-automated-backup`!), and (2) an admin with `rds:*` can disable `DeletionProtection` "
            "and purge manual snapshots. The Principal defense-in-depth pattern is **Air-Gapped Cross-Account Immutable Backup**: "
            "use AWS Backup to replicate Aurora snapshots (encrypted with a cross-account KMS CMK) into a separate locked-down "
            "Backup AWS Account whose Backup Vault has **AWS Backup Vault Lock in Compliance Mode** enabled. Once the grace "
            "period passes, *nobody*—not even the root user of the Backup Account or AWS Support—can delete or shorten the retention "
            "of locked recovery points until their retention timer expires. Options A, B, and D are false."
        ),
        "tradeoffs": (
            "Compliance-mode Vault Lock guarantees true WORM immutability against credential compromise, at the cost of zero ability "
            "to prematurely purge unneeded snapshots (if someone accidentally locks a 10 TB snapshot for 7 years, you pay for it "
            "for 7 years!) and cross-account KMS/IAM setup overhead."
        ),
        "followup_probe": (
            "Why should the KMS Customer Managed Key used to encrypt the cross-account immutable backups reside in (or have key "
            "policies preventing deletion by) the Backup Account rather than solely controlled by the compromised Production Account?"
        ),
    },
    {
        "id": "AURORA-40",
        "section": "aurora_rds",
        "number": 40,
        "title": "Eliminating Post-Failover Brownouts Using Aurora Cluster Cache Management (CCM)",
        "domain_tag": "Aurora PostgreSQL HA",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An Aurora PostgreSQL `db.r6g.8xlarge` cluster has a 180 GiB hot `shared_buffers` working set delivering 3 ms p95 "
            "query latency. Although writer failover completes in 24 seconds, application teams experience a severe 12-minute "
            "**latency brownout** (p95 spikes to 350 ms, timeouts cascade) after *every* failover because the newly promoted "
            "reader was previously serving only lightweight admin traffic and its `shared_buffers` cache is nearly empty."
        ),
        "options": [
            "Enable `pg_prewarm` on a 1-minute cron job on the writer; `pg_prewarm` automatically copies RAM pages to all readers.",
            "Increase `AuroraReplicaLag` alarm threshold so failover takes 5 minutes instead of 24 seconds.",
            "Set `synchronous_commit = all` on Aurora PostgreSQL to force readers to mirror the writer's RAM.",
            "Enable **Aurora PostgreSQL Cluster Cache Management (CCM)** (`apg_ccm_enabled = 1`) and place the designated standby reader in `tier-0`; CCM continuously streams the writer's hot buffer-pool page addresses to the `tier-0` reader so its `shared_buffers` stays warm in real time."
        ],
        "correct_index": 3,
        "architect_answer": (
            "Fast 24-second failover doesn't equal fast *recovery* if the promoted reader starts with a cold `shared_buffers` cache "
            "(requiring millions of storage-layer page fetches under peak production load—a classic failover brownout). Aurora "
            "PostgreSQL **Cluster Cache Management (CCM)** (`apg_ccm_enabled = 1`) eliminates this by having the writer continually "
            "send a lightweight stream of its in-memory buffer-pool block addresses (not the full pages—just which pages are hot!) "
            "to the designated `tier-0` standby reader. The `tier-0` reader pre-fetches those exact blocks from shared Aurora "
            "storage into its own `shared_buffers` in the background. When failover occurs, the promoted `tier-0` reader already "
            "holds the 180 GiB hot working set in RAM, cutting post-failover latency recovery from 12 minutes down to near-zero! "
            "(Note: `tier-0` reader should be sized identically to the writer and kept free of heavy conflicting BI scans that would "
            "evict the synced cache.) Options A, B, and C are false (`pg_prewarm` only warms local RAM, not remote readers)."
        ),
        "tradeoffs": (
            "CCM requires dedicating an identically sized `tier-0` standby reader (you shouldn't run heavy ad-hoc BI scans on it "
            "that pollute its buffer pool) and adds minor background storage-read I/O on the standby to keep pages synced—well "
            "worth it for latency-sensitive Tier-0 OLTP SLAs."
        ),
        "followup_probe": (
            "What happens if you run a 500 GB analytical table scan on a `tier-0` reader that has CCM enabled—does CCM protect "
            "the warm OLTP pages or do they get evicted?"
        ),
    },
    {
        "id": "AURORA-41",
        "section": "aurora_rds",
        "number": 41,
        "title": "PostgreSQL `REPLICA IDENTITY FULL` & PK-Less Tables Breaking Blue/Green CDC",
        "domain_tag": "PostgreSQL Logical Replication",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "During an RDS PostgreSQL 13 -> 16 Blue/Green Deployment cutover prep, engineers notice that the Green replica's "
            "replication lag grows steadily to 45 minutes and CPU hits 100% on a single core (`logical replication worker`). "
            "Investigation reveals a 400-million-row `event_audit` table has **no Primary Key**, so someone altered it to "
            "`ALTER TABLE event_audit REPLICA IDENTITY FULL` to unblock logical replication, and the app issues 500 `UPDATE`s/sec on it."
        ),
        "options": [
            "With `REPLICA IDENTITY FULL` and no PK/unique index, every `UPDATE`/`DELETE` forces the Green logical apply worker to perform a **full sequential scan** across 400M rows on Green to locate the matching row; add a Primary Key (or non-null unique index + `REPLICA IDENTITY USING INDEX`) before starting Blue/Green sync.",
            "`REPLICA IDENTITY FULL` forces Blue to replicate all 400M rows repeatedly on every `INSERT` statement.",
            "PostgreSQL logical replication uses 64 parallel apply workers automatically when `REPLICA IDENTITY FULL` is set, saturating Green CPU.",
            "Switch Green to `synchronous_commit = off` and the sequential scan disappears."
        ],
        "correct_index": 0,
        "architect_answer": (
            "PostgreSQL logical replication needs a way to uniquely identify the target row on the subscriber during `UPDATE` and "
            "`DELETE` operations. If a table lacks a Primary Key, `REPLICA IDENTITY DEFAULT` blocks `UPDATE`/`DELETE` entirely. "
            "Setting `REPLICA IDENTITY FULL` logs the *entire before-image* of the row in WAL—which unblocks replication, **but** "
            "if the subscriber table has no Primary Key or non-null B-tree unique index, the single-threaded logical apply worker "
            "on Green must execute a **sequential scan** over all 400 million rows for *every single `UPDATE` or `DELETE`*! At "
            "500 updates/sec, Green is crushed immediately and falls hours behind. The fix is creating a Primary Key (or `CREATE "
            "UNIQUE INDEX CONCURRENTLY` on non-null columns + `ALTER TABLE ... REPLICA IDENTITY USING INDEX ...`) so the Green "
            "apply worker performs O(log N) index lookups. (Also note: `REPLICA IDENTITY FULL` inflates WAL volume on Blue for "
            "wide rows.) Options B, C, and D are false."
        ),
        "tradeoffs": (
            "Adding a unique index/PK concurrently on a 400M-row table consumes temporary CPU/IOPS and storage during build, yet "
            "is mandatory for O(log N) logical CDC performance across Blue/Green, DMS, and pglogical."
        ),
        "followup_probe": (
            "What happens to PostgreSQL `SEQUENCE` objects during an RDS Blue/Green Deployment switchover vs. a custom DMS/logical "
            "replication migration, and why can't DDL (`CREATE TABLE`, `ALTER TABLE`) be replicated automatically by native PG logical replication?"
        ),
    },
    {
        "id": "AURORA-42",
        "section": "aurora_rds",
        "number": 42,
        "title": "Single-Writer Aurora Global DB vs. Active-Active Multi-Region Requirements",
        "domain_tag": "Multi-Region Architecture",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A product VP demands 'true active-active multi-region writes' across `us-east-1`, `eu-central-1`, and `ap-northeast-1` "
            "with < 25 ms local write latency in all three continents for a user-profile and shopping-cart service. An architect "
            "proposes Aurora Global Database with Write Forwarding enabled in Europe and Tokyo."
        ),
        "options": [
            "Approve Aurora Global Database with Write Forwarding; storage replication runs at the speed of light so writes commit in 12 ms locally in Tokyo.",
            "Reject Aurora Global Database Write Forwarding for the < 25 ms local write SLA—Write Forwarding still routes every write over the WAN to the single primary writer (150-240 ms RTT); instead, evaluate **Aurora DSQL** (active-active multi-region SQL, noting regional distance constraints on commit RTT), **DynamoDB Global Tables** (true local <10 ms async multi-active writes with LWW), or **geo-sharded independent Aurora clusters** partitioned by user home region.",
            "Enable `aurora_multi_master = ON` on Aurora PostgreSQL 16 to turn all 3 regions into independent local writers.",
            "Deploy three RDS Multi-AZ DB Clusters and link them with AWS DMS bi-directional CDC—DMS guarantees zero conflicts and < 25 ms synchronous global consistency."
        ],
        "correct_index": 1,
        "architect_answer": (
            "Physics (speed of light in fiber) and Aurora's single-writer topology make <25 ms global writes via Aurora Global "
            "Database impossible: Write Forwarding forwards every DML statement synchronously across the WAN to the single primary "
            "region (150-240+ ms RTT from Tokyo/Frankfurt to Virginia). Even **Aurora DSQL** multi-region active-active uses "
            "cross-region consensus/commit protocols bounded by the RTT between its paired regions (typically deployed across "
            "lower-RTT regional pairs like `us-east-1`/`us-east-2` or `us-east-1`/`us-west-2`—you cannot beat speed-of-light "
            "across 3 continents for synchronous strong consistency!). Therefore, to achieve **< 25 ms local writes** across US, "
            "EU, and APAC, you must either: (1) relax strong cross-region consistency and use **DynamoDB Global Tables** (local "
            "<10 ms writes with async replication & Last-Writer-Wins conflict resolution—ideal for shopping carts!), or (2) **geo-shard** "
            "independent regional Aurora clusters by user home region (`eu` users write locally in `eu-central-1`, etc., also "
            "aiding GDPR residency!). Options A, C, and D are false (bi-directional DMS introduces split-brain conflict hell)."
        ),
        "tradeoffs": (
            "Geo-sharding independent Aurora clusters preserves relational SQL and <10 ms local writes while isolating regional "
            "blast radius, at the cost of cross-region routing logic and complex cross-continent user travel/relocation handling; "
            "DynamoDB Global Tables is effortless operationally but trades away relational joins and strong cross-region linearizability."
        ),
        "followup_probe": (
            "If you adopt geo-sharded independent Aurora clusters by user home region, how do you handle a Tokyo user who flies "
            "to London and updates their profile, or global uniqueness checks like `email` across all three continents?"
        ),
    },
    {
        "id": "AURORA-43",
        "section": "aurora_rds",
        "number": 43,
        "title": "PostgreSQL TOAST & JSONB Write Amplification Driving Aurora I/O Bill Shock",
        "domain_tag": "Schema & Storage Optimization",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A workflow engine on Aurora PostgreSQL (Aurora Standard storage) stores each workflow execution state in a single "
            "`JSONB` column averaging 120 KB per row. Every step transition updates a single 10-byte `status` timestamp inside "
            "that `JSONB` document (`jsonb_set`). At 2,000 workflow updates/sec, the Aurora billed I/O count explodes to 95 billion "
            "I/Os/month ($19,000/mo in I/O fees alone) and `autovacuum` falls chronically behind."
        ),
        "options": [
            "PostgreSQL treats a 120 KB `JSONB` column via **TOAST** (`pg_toast`), and *any* `UPDATE` modifying even 1 byte of a TOASTed value rewrites a brand-new 120 KB compressed TOAST chunk (~15-60x write amplification, WAL bloat, and dead TOAST tuples); extract hot mutable fields (`status`, `updated_at`, `step_id`) into standard narrow columns, split append-only step logs into a child table, or offload immutable payloads >10 KB to S3.",
            "Switch the column type from `JSONB` to `JSON`; `JSON` supports partial in-place byte updates inside Aurora storage.",
            "Set `TOAST_TUPLE_THRESHOLD = 1 MB` in the Aurora Parameter Group so PostgreSQL stores 120 KB rows inline without TOAST.",
            "Enable `wal_compression = off` to stop PostgreSQL from rewriting TOAST chunks during `UPDATE`."
        ],
        "correct_index": 0,
        "architect_answer": (
            "PostgreSQL rows cannot span 8 KiB pages. Any variable-length column (`JSONB`, `TEXT`, `BYTEA`) pushing row width "
            "past ~2 KB is compressed and moved out-of-line into a secondary `pg_toast` table chunked into ~2 KB segments. "
            "Crucially, PostgreSQL MVCC does **not** perform partial in-place updates on `JSONB` or TOASTed values: calling "
            "`jsonb_set` on a 120 KB `JSONB` column copies, re-serializes, and inserts a *brand-new* ~120 KB TOAST chain (60+ "
            "TOAST rows + index entries + full-page WAL images) while leaving the old 120 KB dead in `pg_toast` for `VACUUM`! "
            "At 2,000 updates/sec, that produces ~240 MB/sec of churn and billions of Aurora storage I/Os. Normalizing hot mutable "
            "scalars (`status`, `current_step`, `updated_at`) into plain columns means updating `status` leaves the untouched "
            "120 KB TOAST pointer intact (PostgreSQL reuses the exact same `toast_value_id` without rewriting the TOAST chunks!). "
            "Alternatively, store immutable large JSON blobs in S3 or an append-only `workflow_events` table. Options B, C, and D "
            "are false (page size is compiled at 8 KiB)."
        ),
        "tradeoffs": (
            "Extracting hot mutable fields into standard relational columns (or an append-only event table) drops write I/O by "
            "90%+ and unlocks clean B-tree indexing, at the minor cost of explicit schema columns for frequently mutated attributes."
        ),
        "followup_probe": (
            "Wait: why does updating a *non-TOAST* column (e.g., `UPDATE workflows SET status = 'DONE' WHERE id = 123`) NOT rewrite "
            "the 120 KB `payload` TOAST chunks, yet *still* creates a new heap tuple version in the main table (unless HOT applies)?"
        ),
    },
    {
        "id": "AURORA-44",
        "section": "aurora_rds",
        "number": 44,
        "title": "Zero-Downtime RDS/Aurora TLS Certificate Authority (CA) Rotation",
        "domain_tag": "Security & Certificates",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "AWS announces the upcoming expiration of the RDS Certificate Authority (`rds-ca-2019`), and 180 production "
            "microservices enforce `sslmode=verify-full` against `rds-ca-2019` bundled in their Docker images. If you rotate "
            "the RDS/Aurora instance certificate to `rds-ca-rsa2048-g1` before updating all 180 services, apps will fail "
            "with TLS handshake errors; if you wait past expiration, connections fail anyway. You have zero tolerance for downtime."
        ),
        "options": [
            "Disable `sslmode=verify-full` permanently across all 180 microservices and switch to `sslmode=disable`.",
            "Rotate the DB instance certificate to `rds-ca-rsa2048-g1` first, then roll out new Docker images over the next 2 weeks; RDS automatically falls back to `rds-ca-2019` for older clients.",
            "First deploy updated **AWS RDS regional/global CA truststore bundles** (which contain *both* old `rds-ca-2019` and new `rds-ca-rsa2048-g1`/`ecc384-g1` root CAs) across all 180 microservice containers/JVMs, verify zero errors, and *then* rotate the DB cluster/instance CA certificate via rolling reader-then-writer restart (or `ApplyImmediately` during maintenance).",
            "Upload a custom Let's Encrypt certificate directly into the RDS Cluster Parameter Group."
        ],
        "correct_index": 2,
        "architect_answer": (
            "An RDS/Aurora DB instance can only present **one** server certificate signed by one CA at a time (either the old "
            "`rds-ca-2019` or the new `rds-ca-rsa2048-g1` / `rds-ca-ecc384-g1`). However, client **truststores** (PEM bundles or "
            "Java JKS/PKCS12 truststores downloaded from AWS RDS) hold *multiple* root/intermediate CAs simultaneously! The zero-downtime "
            "sequence is strictly two-phase: **Phase 1**: Update every client microservice truststore to the latest AWS RDS global/regional "
            "CA bundle (which trusts *both* the legacy CA and the new `rsa2048-g1`/`ecc384-g1` CAs). Roll out containers cleanly with "
            "zero disruption. **Phase 2**: Once 100% of clients trust both CAs (verify via DB/network telemetry or deployment tracking), "
            "rotate the DB CA certificate on readers first (or schedule cluster/instance reboot)—clients seamlessly validate the new "
            "cert with zero TLS drops. Option A destroys transport security and MITM protection. Option B is false (a server only "
            "presents one cert; clients lacking the new root CA immediately fail `verify-full`). Option D is unsupported on RDS."
        ),
        "tradeoffs": (
            "The two-phase CA bundle rollout adds one extra container deployment cycle across 180 services, yet completely eliminates "
            "flag-day coordination risk and preserves strict `verify-full` MITM protection."
        ),
        "followup_probe": (
            "Why does `rds-ca-rsa2048-g1` (valid ~40 years) vs `rds-ca-ecc384-g1` matter for older Java 8 / legacy OpenSSL clients, "
            "and why does rotating the CA certificate on RDS require a brief DB restart on non-hot-swap engines?"
        ),
    },
    {
        "id": "AURORA-45",
        "section": "aurora_rds",
        "number": 45,
        "title": "PostgreSQL Partition Pruning Failure and `DROP PARTITION` Foreign-Key Blockers",
        "domain_tag": "PostgreSQL Partitioning",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A telemetry database on Aurora PostgreSQL 15 stores 45 TB in a `metrics` table range-partitioned by day (`created_at`). "
            "Engineers complain about two issues: (1) executing `ALTER TABLE metrics DETACH PARTITION metrics_2025_01_01` to purge "
            "90-day-old data fails or blocks OLTP writes for 10 minutes with `ACCESS EXCLUSIVE` lock waits, and (2) queries passing "
            "`WHERE created_at >= current_timestamp - interval '1 day'` scan all 90 partitions instead of 1."
        ),
        "options": [
            "`DETACH PARTITION` (without `CONCURRENTLY`) takes an `ACCESS EXCLUSIVE` lock on the parent—use `DETACH PARTITION ... CONCURRENTLY` (PG 14+) and ensure no incoming Foreign Keys reference `metrics` (or drop/avoid FKs referencing partitioned tables); for pruning, ensure query filters use exact partition-key expressions without wrapping `created_at` in non-immutable casts/functions and verify `enable_partition_pruning = on` (noting `current_timestamp` requires **run-time** pruning during `InitPlan`/execution, not just `EXPLAIN` plan-time).",
            "PostgreSQL range partitioning only supports pruning on `INTEGER` keys, never `TIMESTAMPTZ`.",
            "Use `DELETE FROM metrics_2025_01_01` instead of `DETACH PARTITION`; `DELETE` automatically drops empty partitions in PG 15.",
            "Convert `metrics` from declarative partitioning to legacy PG 9 inheritance triggers to make `DETACH` lock-free."
        ],
        "correct_index": 0,
        "architect_answer": (
            "Two classic PostgreSQL partitioning traps appear together here: (1) **`DETACH PARTITION`**: Standard `ALTER TABLE ... "
            "DETACH PARTITION` acquires an `ACCESS EXCLUSIVE` lock on the *parent* partitioned table—blocking behind any long "
            "reporting `SELECT` and piling up every subsequent OLTP `INSERT` behind it! In PG 14+, `DETACH PARTITION ... CONCURRENTLY` "
            "uses two lightweight transactions (`SHARE UPDATE EXCLUSIVE`) to detach without blocking OLTP queries (note: `CONCURRENTLY` "
            "cannot be run inside a transaction block and is blocked if another table holds a **Foreign Key referencing** the "
            "partitioned table, which is why high-scale time-series tables avoid inbound FKs). Once detached, `DROP TABLE` is "
            "instantaneous and returns 10 GiB segments cleanly to Aurora! (2) **Partition Pruning**: `current_timestamp` / `NOW()` "
            "is `STABLE` (not `IMMUTABLE`), so static plan-time pruning cannot prune partitions during `PREPARE`—run-time pruning "
            "prunes during execution (`Subplans Removed: 89` in `EXPLAIN ANALYZE`), *unless* the column is `TIMESTAMP` (without TZ) "
            "compared to `TIMESTAMPTZ` (`current_timestamp`) or wrapped in `DATE(created_at)`—a type/expression mismatch disables "
            "pruning completely! Options B, C, and D are false."
        ),
        "tradeoffs": (
            "Omitting inbound Foreign Keys to `metrics` and using `DETACH PARTITION ... CONCURRENTLY` sacrifices database-enforced "
            "referential integrity from child tables in exchange for lock-free daily partition lifecycle management and instant "
            "Aurora storage reclamation."
        ),
        "followup_probe": (
            "How does `pg_partman` automate partition pre-creation and retention on Aurora PostgreSQL, and what happens to `INSERT`s "
            "at 00:00:01 UTC if the cron job creating tomorrow's partition failed and no `DEFAULT` partition exists?"
        ),
    },
    {
        "id": "AURORA-46",
        "section": "aurora_rds",
        "number": 46,
        "title": "Diagnosing Wait Events in RDS Performance Insights (`Lock:transactionid` vs. `IO:DataFileRead`)",
        "domain_tag": "Performance Diagnostics",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "During a checkout spike on Aurora PostgreSQL (`db.r6g.4xlarge`, 16 vCPUs), API latency jumps from 15 ms to 1.9 "
            "seconds. CPU utilization is only **28%**, yet RDS Performance Insights shows **Average Active Sessions (AAS) = 42** "
            "(2.6x vCPU capacity) with 36 of those active sessions stacked vertically in a single red/orange bar labeled "
            "`Lock:transactionid` (and `Lock:tuple`) all executing `UPDATE wallets SET balance = balance - $1 WHERE user_id = $2`."
        ),
        "options": [
            "AAS = 42 with 28% CPU indicates severe Aurora storage throttling; upgrade to `db.r6g.16xlarge` to get 4x more storage network bandwidth.",
            "`Lock:transactionid` wait events mean transactions are blocked waiting for *another* uncommitted transaction holding a row lock on the same `user_id` (e.g., an external payment API call held open *inside* the DB `BEGIN ... COMMIT` transaction); scaling vCPUs won't help—fix the app to never hold DB transactions open across external HTTP calls and order/shorten lock scopes.",
            "`Lock:transactionid` indicates XID wraparound vacuum blocking; run `VACUUM FULL wallets` immediately.",
            "Increase `max_locks_per_transaction` to 4,096 in the Cluster Parameter Group so rows don't wait on each other."
        ],
        "correct_index": 1,
        "architect_answer": (
            "This is the textbook signature of **application-induced row lock serialization** vs hardware saturation. CPU is only "
            "28% because 36 of the 42 active database sessions are **asleep waiting**—specifically on `Lock:transactionid` (waiting "
            "for a peer transaction holding a row lock to commit or roll back) and `Lock:tuple` (queueing behind the first waiter "
            "for the same row). Throwing bigger instances (`16xlarge`) or more IOPS does *nothing* because serialized updates to "
            "a single `wallet` row execute at `1 / lock_hold_duration` TPS! The classic root cause is holding a PostgreSQL transaction "
            "open across slow synchronous external HTTP calls (e.g., Stripe/fraud API taking 800 ms while holding the `wallets` row "
            "lock) or unbatched `UPDATE` contention on a single merchant/escrow wallet. Fix: move external API calls *outside* the "
            "DB transaction (reserve funds via short <5 ms transaction, call Stripe, finalize/compensate in a second short transaction) "
            "and enforce `lock_timeout` + `idle_in_transaction_session_timeout`. Options A, C, and D misdiagnose the wait event."
        ),
        "tradeoffs": (
            "Splitting a single long transaction around an external HTTP call into reserve -> HTTP -> finalize (Saga/Outbox) "
            "eliminates row-lock pileups and unlocks horizontal throughput, at the cost of implementing explicit idempotency keys "
            "and compensation/expiration for abandoned reservations."
        ),
        "followup_probe": (
            "If Performance Insights instead showed 36 active sessions waiting on **`LWLock:BufferContent`** or **`IPC:BufferIO`** "
            "(rather than `Lock:transactionid`), what completely different bottleneck would that diagnose?"
        ),
    },
    {
        "id": "AURORA-47",
        "section": "aurora_rds",
        "number": 47,
        "title": "When Aurora Is the Wrong Choice: High-Churn Ephemeral State vs. RDS/DynamoDB",
        "domain_tag": "Architecture Trade-offs",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An IoT telemetry ingestion pipeline writes 35,000 small 500-byte device heartbeat updates/sec (no complex joins, "
            "simple key-value lookup by `device_id`, 24-hour TTL retention) into an Aurora MySQL cluster using **Aurora Standard** "
            "storage. The team is shocked to find their I/O bill alone exceeds $18,000/month and `DELETE` TTL sweeps cause "
            "constant secondary-index churn."
        ),
        "options": [
            "Aurora Standard bills per storage I/O (including index splits, undo, and TTL delete churn) while DynamoDB or a local-EBS `gp3` RDS instance / ElastiCache handles high-churn ephemeral key-value state with built-in TTL (free TTL expiration on DynamoDB!) at a fraction of the cost; migrate ephemeral heartbeats to **DynamoDB** (with native TTL) or **ElastiCache Valkey/Redis**.",
            "Keep Aurora Standard and enable `Aurora Backtrack = 72h` to suppress I/O billing on `DELETE` statements.",
            "Add 5 Aurora Read Replicas so the 35,000 writes/sec spread across 5 storage volumes.",
            "Convert the table to `MEMORY` engine inside Aurora MySQL; Aurora replicates `MEMORY` tables across all 3 AZs durably."
        ],
        "correct_index": 0,
        "architect_answer": (
            "A 20-year Principal Architect knows when *not* to use Aurora! Aurora shines for relational OLTP needing HA, shared "
            "storage, fast clones, and read scaling—not high-churn ephemeral key-value telemetry with 24-hour TTLs. In Aurora "
            "Standard, 35,000 updates/sec + 35,000 TTL deletes/sec + secondary index maintenance generates tens of billions of "
            "storage I/Os/month ($18k+/mo), or forces expensive Aurora I/O-Optimized compute uplift, while B-tree fragmentation and "
            "purge threads struggle with constant deletes. By contrast, **Amazon DynamoDB** is purpose-built for single-key "
            "`device_id` lookups at 35k WCU, offers **free automatic TTL expiration** (zero write-unit cost for TTL deletes!), and "
            "scales seamlessly—or **ElastiCache Valkey/Redis** if sub-millisecond ephemeral caching suffices (or RDS `gp3` if relational "
            "SQL with predictable flat storage pricing is mandatory and Aurora's shared-storage features aren't needed). Options B, "
            "C, and D are false (`MEMORY` engine is non-durable and unsupported across Aurora failover)."
        ),
        "tradeoffs": (
            "Moving ephemeral device state to DynamoDB slashes TCO and eliminates B-tree vacuum/TTL pain, at the cost of losing "
            "ad-hoc SQL joins against relational device metadata (easily solved by joining/enriching downstream in analytics or "
            "keeping static device metadata in Aurora)."
        ),
        "followup_probe": (
            "If compliance forces them to keep the 24-hour heartbeat log in PostgreSQL for SQL joins, how does **UNLOGGED** tables "
            "or **daily `DROP PARTITION`** on RDS `gp3` / Aurora I/O-Optimized change the TCO?"
        ),
    },
    {
        "id": "AURORA-48",
        "section": "aurora_rds",
        "number": 48,
        "title": "RDS Proxy + Secrets Manager Automatic Password Rotation Strategy",
        "domain_tag": "Secrets Management & Rotation",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A compliance audit mandates 7-day automatic password rotation via AWS Secrets Manager for an Aurora PostgreSQL "
            "cluster accessed by both (a) 400 serverless Lambdas via RDS Proxy, and (b) 12 legacy EC2 batch workers that connect "
            "directly to Aurora using cached credentials read at boot time. When Secrets Manager rotates the single `app_user` "
            "password on Day 7, the EC2 workers immediately fail with `password authentication failed` until restarted."
        ),
        "options": [
            "RDS Proxy automatically intercepts direct connections to port 5432 on the Aurora cluster and injects the new password for EC2 workers.",
            "Secrets Manager single-user rotation resets the password directly in PostgreSQL (`ALTER USER`) every 7 days, breaking any long-lived direct client that doesn't re-fetch the secret; use Secrets Manager's **Alternating Users (`SecretsManagerRDSPostgreSQLRotationMultiUser`)** rotation strategy (giving both old and new secret versions grace until next rotation) OR route the EC2 workers through RDS Proxy (with IAM auth) / AWS Secrets Manager JDBC/SDK caching hooks.",
            "Enable `password_encryption = md5` in Aurora; MD5 hashes allow both the old and new passwords to stay valid simultaneously for 30 days.",
            "Disable Secrets Manager rotation and grant the EC2 Instance Profile `rds-db:connect` without enabling IAM Auth on the cluster."
        ],
        "correct_index": 1,
        "architect_answer": (
            "With Secrets Manager **Single-User** rotation, the rotation Lambda executes `ALTER USER app_user WITH PASSWORD '...'` "
            "inside PostgreSQL. While RDS Proxy updates its cached secret cleanly and keeps Lambda connections alive, any direct "
            "EC2 client that opens a *new* connection (or reconnects after a transient blip) using the old boot-time cached password "
            "immediately fails authentication! Switching to the **Alternating Users (`MultiUser`)** rotation strategy creates two "
            "cloned DB roles (`app_user` and `app_user_clone`) with identical privileges: during each rotation, Secrets Manager "
            "rotates the *inactive* user's password and updates the secret's `AWSCURRENT` label, leaving the previous user's "
            "credentials valid in PostgreSQL until the *next* 7-day rotation cycle! Even better: migrate the 12 EC2 batch workers "
            "to connect through **RDS Proxy with IAM Auth** (zero DB passwords on EC2) or use the official Secrets Manager "
            "caching/rotation-aware driver wrapper. Options A, C, and D are false."
        ),
        "tradeoffs": (
            "Alternating-user rotation eliminates rotation-window connection failures for direct clients, at the cost of requiring "
            "role-inheritance (`GRANT app_role TO app_user, app_user_clone`) so objects created by either alternating user remain "
            "accessible to both—whereas moving all apps behind RDS Proxy + IAM Auth eliminates alternating-user ownership complexity."
        ),
        "followup_probe": (
            "In PostgreSQL, if `app_user` creates a new table while active and 7 days later `app_user_clone` logs in and tries "
            "`ALTER TABLE` on it, why can `permission denied` occur unless `SET ROLE` or shared group ownership is configured?"
        ),
    },
    {
        "id": "AURORA-49",
        "section": "aurora_rds",
        "number": 49,
        "title": "Aurora MySQL Cross-Account Fast Clone vs. Snapshot Copy Boundaries",
        "domain_tag": "Security & Cross-Account Ops",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A regulated enterprise isolates Production and QA in **separate AWS accounts** (`prod-acct` and `qa-acct`) within "
            "the same AWS Region (`us-east-1`). The QA team wants to spin up a 22 TB Aurora PostgreSQL copy in `qa-acct` using "
            "**Aurora Fast Clone** directly from the production cluster in `prod-acct` every morning in 10 minutes without "
            "copying 22 TB of data or exposing production PII."
        ),
        "options": [
            "Use AWS Resource Access Manager (RAM) to share the production Aurora cluster with `qa-acct`, create the Fast Clone directly inside `qa-acct` (using a shared customer-managed KMS CMK!), and immediately run an automated PII-anonymization job on the `qa-acct` clone before granting QA developers access.",
            "Aurora Fast Clone strictly forbids cross-account cloning; you must take a 22 TB snapshot, share it, and wait 5 hours to restore in `qa-acct`.",
            "Share the `prod-acct` AWS-managed `aws/rds` KMS key with `qa-acct` so `qa-acct` can restore Fast Clones faster.",
            "Create a Read Replica of `prod-acct` directly inside `qa-acct` and promote it every morning."
        ],
        "correct_index": 0,
        "architect_answer": (
            "Aurora **does** support cross-account Fast Clones within the same AWS Region using **AWS Resource Access Manager "
            "(RAM)**! You share the source Aurora DB cluster from `prod-acct` to `qa-acct` via RAM (and crucially, share access "
            "to the **customer-managed KMS CMK** encrypting the production cluster—because AWS-managed `aws/rds` keys *cannot* "
            "be shared across accounts!). `qa-acct` then creates a copy-on-write Fast Clone in ~10 minutes, inheriting shared "
            "storage segments without touching prod compute. Security best practice: launch the clone initially into an isolated "
            "staging/scrubbing security group inside `qa-acct`, execute an automated deterministic PII-masking pipeline (e.g., "
            "Step Functions + Lambda/SQL), and only open QA developer security groups once scrubbing succeeds (or run the Fast Clone "
            "+ scrub in `prod-acct`, snapshot the scrubbed clone, and share the *scrubbed* snapshot to `qa-acct` if compliance "
            "forbids raw PII blocks ever existing in `qa-acct`'s storage pointer!). Option B is outdated/false. Option C is impossible "
            "(`aws/rds` cannot be shared). Option D is unsupported across accounts."
        ),
        "tradeoffs": (
            "Cross-account Fast Clone via RAM cuts QA refresh time from 5 hours to 10 minutes and saves ~$2,200/mo in duplicate "
            "storage, though strict compliance regimes (PCI/HIPAA) may still forbid sharing raw unmasked storage pointers across "
            "account boundaries—in which case scrub in a prod staging clone first and share a scrubbed snapshot."
        ),
        "followup_probe": (
            "If `prod-acct` deletes the original production cluster after `qa-acct` has already created a cross-account Fast Clone, "
            "does the QA clone vanish too, or how does Aurora reference-count the shared 10 GiB storage segments?"
        ),
    },
    {
        "id": "AURORA-50",
        "section": "aurora_rds",
        "number": 50,
        "title": "Testing Aurora Global Database DR Drills Without Breaking Production or Causing Split-Brain",
        "domain_tag": "DR Testing & Chaos Engineering",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Regulators require quarterly live Disaster Recovery (DR) proof that an Aurora PostgreSQL Global Database (`us-east-1` "
            "primary, `us-west-2` secondary) can take full production traffic in `us-west-2` within an RTO < 5 minutes. Last "
            "year, a chaotic failover drill caused a 40-minute outage because the team ran `remove-from-global-cluster`, couldn't "
            "easily re-attach `us-east-1`, and accidentally left two batch jobs writing to the old primary."
        ),
        "options": [
            "Run `failover-global-cluster` with `--allow-data-loss` during every quarterly drill—rebuilding the `us-east-1` 10 TB cluster from scratch is the only valid DR test.",
            "Use Aurora Global Database **Managed Planned Switchover** (`switchover-global-cluster`) for quarterly drills: Aurora cleanly pauses primary writes, drains 100% of replication lag (zero RPO), swaps the `us-west-2` secondary to the global writer while keeping the Global Database topology intact (demoting `us-east-1` to a read-only secondary), and lets you switch back just as cleanly afterward—while separately validating the unplanned failover runbook in a cloned non-prod Global DB.",
            "Promote a `us-west-2` Aurora Fast Clone from the secondary cluster and point production Route 53 DNS at it for 1 hour, then discard it.",
            "Disable Global Database replication for 1 hour during the drill, run writes in `us-west-2`, and re-enable replication—Aurora merges diverging writes automatically."
        ],
        "correct_index": 1,
        "architect_answer": (
            "Using destructive unplanned failover (`remove-from-global-cluster` or `failover-global-cluster --allow-data-loss`) "
            "for routine quarterly DR drills forces a full re-provision/re-sync of the old primary afterward and risks data loss "
            "or split-brain. **Managed Planned Switchover** (`switchover-global-cluster`) was engineered specifically for live "
            "zero-data-loss DR drills and regional maintenance: Aurora orchestrates draining all pending redo logs from `us-east-1` "
            "to `us-west-2` (RPO = 0), promotes `us-west-2` to the single Global writer, **automatically demotes `us-east-1` to a "
            "read-only secondary** (preventing those batch jobs from writing to `us-east-1`—zero split-brain!), and preserves the "
            "Global Database cluster so you can run production in `us-west-2` for hours/days and switch back seamlessly. To also "
            "verify your *unplanned* break-glass script (`failover-global-cluster`), execute that destructive test against a Fast "
            "Clone / staging Global Database cluster. Options A, C, and D either cause unnecessary destructive rebuilds, lose "
            "production writes during the drill, or fabricate auto-merge capabilities."
        ),
        "tradeoffs": (
            "Managed Planned Switchover typically completes in ~30-90 seconds with zero RPO and eliminates re-seeding the old "
            "region, though it requires both regions to be healthy during the drill (which is why pairing it with an isolated "
            "staging test of unplanned `failover-global-cluster` covers both compliance proof and true outage muscle memory)."
        ),
        "followup_probe": (
            "During a Planned Switchover from `us-east-1` to `us-west-2`, why should you also check **Parameter Group parity** "
            "and **IAM/Secrets/KMS endpoints** in `us-west-2` *before* running the drill?"
        ),
    },
]
