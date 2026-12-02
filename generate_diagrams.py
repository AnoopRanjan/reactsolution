"""
Generates crisp dark-mode architectural blueprint & DFD PNG plates in `static/images/`
using Matplotlib patches for inclusion in the study portal and README.
"""

from __future__ import annotations

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle


BG = "#0b1120"
PANEL = "#111827"
TEXT = "#f8fafc"
MUTED = "#94a3b8"


def _box(ax, x, y, w, h, title, subtitle="", color="#38bdf8", fill="#172554"):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.12,rounding_size=0.18",
        linewidth=1.8, edgecolor=color, facecolor=fill, zorder=3
    )
    ax.add_patch(patch)
    if subtitle:
        ax.text(x + w / 2, y + h * 0.65, title, color=TEXT, fontsize=9.5, fontweight="bold",
                ha="center", va="center", zorder=4, family="DejaVu Sans")
        ax.text(x + w / 2, y + h * 0.30, subtitle, color="#cbd5e1", fontsize=7.6,
                ha="center", va="center", zorder=4, family="DejaVu Sans")
    else:
        ax.text(x + w / 2, y + h / 2, title, color=TEXT, fontsize=9.5, fontweight="bold",
                ha="center", va="center", zorder=4, family="DejaVu Sans")


def _arrow(ax, x1, y1, x2, y2, label="", color="#38bdf8", rad=0.0):
    arr = FancyArrowPatch(
        (x1, y1), (x2, y2),
        connectionstyle=f"arc3,rad={rad}",
        arrowstyle="-|>,head_length=6,head_width=3.5",
        linewidth=1.5, color=color, zorder=2
    )
    ax.add_patch(arr)
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2 + 0.18
        ax.text(mx, my, label, color="#e2e8f0", fontsize=7.2, ha="center", va="center",
                bbox=dict(boxstyle="round,pad=0.15", facecolor=BG, edgecolor="none", alpha=0.85), zorder=5)


def build_end_to_end_blueprint(out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(14, 7.6), dpi=160)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 9.2)
    ax.axis("off")

    ax.text(8, 8.75, "END-TO-END FULLSTACK SOLUTION ARCHITECT REFERENCE BLUEPRINT",
            color=TEXT, fontsize=14, fontweight="bold", ha="center")
    ax.text(8, 8.35, "React 19 Edge  |  FastAPI Async Tier  |  RDS Proxy & Aurora Global  |  AWS Landing Zone  |  Databricks Lakehouse & S3",
            color="#38bdf8", fontsize=9.2, ha="center")

    # Zone containers
    zones = [
        (0.3, 4.7, 3.1, 3.2, "EDGE & FRONTEND", "#38bdf8"),
        (3.8, 4.7, 4.2, 3.2, "COMPUTE & API TIER (VPC)", "#818cf8"),
        (8.4, 4.7, 3.6, 3.2, "OLTP & CACHE TIER", "#34d399"),
        (12.4, 4.7, 3.3, 3.2, "GOVERNANCE & SECURITY", "#f472b6"),
        (0.3, 0.5, 15.4, 3.7, "DATA LAKEHOUSE, STREAMING & AWS STORAGE INTEGRATION", "#fbbf24"),
    ]
    for zx, zy, zw, zh, ztitle, zcol in zones:
        p = FancyBboxPatch((zx, zy), zw, zh, boxstyle="round,pad=0.08,rounding_size=0.2",
                           linewidth=1.2, linestyle="--", edgecolor=zcol, facecolor=PANEL, alpha=0.75, zorder=1)
        ax.add_patch(p)
        ax.text(zx + 0.2, zy + zh - 0.25, ztitle, color=zcol, fontsize=8.2, fontweight="bold", ha="left")

    # Edge & Frontend
    _box(ax, 0.55, 6.45, 2.6, 0.95, "CloudFront + WAF", "Shield + Edge Cache + CSP", "#38bdf8", "#0c4a6e")
    _box(ax, 0.55, 5.0, 2.6, 1.0, "React 19 SPA / RSC", "TanStack Query + Suspense", "#38bdf8", "#1e3a8a")

    # Compute & API
    _box(ax, 4.05, 6.45, 3.7, 0.95, "ALB / API Gateway + Cognito", "mTLS / JWT JWKS + Rate Limit", "#818cf8", "#312e81")
    _box(ax, 4.05, 5.0, 3.7, 1.0, "FastAPI (Uvicorn / ECS Fargate)", "Asyncio + Pydantic v2 + OTel", "#818cf8", "#1e1b4b")

    # OLTP & Cache
    _box(ax, 8.65, 6.45, 3.1, 0.95, "RDS Proxy + ElastiCache", "Connection Pool + Redis Streams", "#34d399", "#064e3b")
    _box(ax, 8.65, 5.0, 3.1, 1.0, "Amazon Aurora Global DB", "6-Way Storage Quorum / Multi-AZ", "#34d399", "#065f46")

    # Governance & Security
    _box(ax, 12.65, 6.45, 2.8, 0.95, "IAM + KMS + Secrets Mgr", "Zero-Trust + Rotation + SCPs", "#f472b6", "#500724")
    _box(ax, 12.65, 5.0, 2.8, 1.0, "CloudWatch + X-Ray / OTel", "SLO Alerts + Audit Trail", "#f472b6", "#4c0519")

    # Lakehouse & Storage Layer
    _box(ax, 0.6, 2.45, 2.9, 1.1, "DMS / Debezium / Kinesis", "CDC Events + Real-Time Streams", "#fbbf24", "#451a03")
    _box(ax, 4.0, 2.45, 3.4, 1.1, "Amazon S3 + Auto Loader", "SQS File Events + Intelligent-Tier", "#fbbf24", "#78350f")
    _box(ax, 7.9, 2.45, 3.9, 1.1, "Databricks Delta Lakehouse", "Bronze -> Silver -> Gold + Photon", "#fbbf24", "#7c2d12")
    _box(ax, 12.3, 2.45, 3.1, 1.1, "Unity Catalog + Zero-ETL", "Lineage + RBAC + Vector Search", "#fbbf24", "#451a03")

    _box(ax, 0.6, 0.8, 4.6, 1.1, "AWS Block & File Storage", "EBS gp3/io2 (DB) | EFS (Shared) | FSx Lustre (ML)", "#f97316", "#431407")
    _box(ax, 5.6, 0.8, 4.8, 1.1, "RAG & ML Inference Engine", "pgvector + Databricks Model Serving + JSON DB", "#22d3ee", "#083344")
    _box(ax, 10.8, 0.8, 4.6, 1.1, "Multi-Region DR & FinOps", "Route53 Failover | S3 CRR | Spot + Graviton", "#a3e635", "#1a2e05")

    # Arrows
    _arrow(ax, 1.85, 6.45, 1.85, 6.02, "HTTPS", "#38bdf8")
    _arrow(ax, 3.15, 5.5, 4.05, 6.85, "REST/SSE", "#38bdf8")
    _arrow(ax, 5.9, 6.45, 5.9, 6.02, "ASGI", "#818cf8")
    _arrow(ax, 7.75, 5.5, 8.65, 6.85, "asyncpg", "#34d399")
    _arrow(ax, 10.2, 6.45, 10.2, 6.02, "Pool", "#34d399")
    _arrow(ax, 11.75, 5.5, 12.65, 5.5, "Metrics", "#f472b6")
    _arrow(ax, 10.2, 5.0, 2.05, 3.55, "WAL CDC", "#fbbf24", rad=0.08)
    _arrow(ax, 3.5, 3.0, 4.0, 3.0, "Parquet", "#fbbf24")
    _arrow(ax, 7.4, 3.0, 7.9, 3.0, "SQS", "#fbbf24")
    _arrow(ax, 11.8, 3.0, 12.3, 3.0, "ACL", "#fbbf24")
    _arrow(ax, 9.8, 2.45, 8.0, 1.9, "Embeddings", "#22d3ee")

    fig.tight_layout(pad=0.3)
    fig.savefig(out_path, facecolor=BG)
    plt.close(fig)


def build_dfd_level1(out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(14, 7.6), dpi=160)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 9.2)
    ax.axis("off")

    ax.text(8, 8.75, "DATA FLOW DIAGRAM (DFD LEVEL-1) — FULLSTACK & LAKEHOUSE PLATFORM",
            color=TEXT, fontsize=14, fontweight="bold", ha="center")
    ax.text(8, 8.35, "External Entities [Rectangles]  |  Processes (Circles)  |  Data Stores [Open Bars]  |  Numbered Data Flows",
            color="#34d399", fontsize=9.2, ha="center")

    # External Entities
    _box(ax, 0.4, 6.4, 2.4, 1.1, "E1: End User", "React 19 Browser Client", "#38bdf8", "#0f172a")
    _box(ax, 0.4, 2.2, 2.4, 1.1, "E2: External SaaS", "IoT / Webhook Producers", "#38bdf8", "#0f172a")
    _box(ax, 13.1, 6.4, 2.5, 1.1, "E3: BI & Execs", "Databricks SQL / Dashboards", "#f472b6", "#0f172a")

    # Processes (Circles)
    procs = [
        (4.5, 6.9, "1.0\nEdge Auth &\nCDN Router", "#818cf8"),
        (8.0, 6.9, "2.0\nFastAPI Async\nCore API", "#818cf8"),
        (8.0, 4.1, "3.0\nCDC & Event\nIngestion", "#fbbf24"),
        (11.4, 4.1, "4.0\nDatabricks\nMedallion ETL", "#fbbf24"),
        (4.5, 1.7, "5.0\nRAG + ML\nInference Bot", "#22d3ee"),
    ]
    for px, py, plabel, pcol in procs:
        c = Circle((px, py), 1.05, facecolor="#1e293b", edgecolor=pcol, linewidth=2.2, zorder=3)
        ax.add_patch(c)
        ax.text(px, py, plabel, color=TEXT, fontsize=8.4, fontweight="bold", ha="center", va="center", zorder=4)

    # Data Stores (Open-ended style boxes)
    stores = [
        (11.3, 6.4, 1.5, 0.9, "D1: Aurora OLTP", "#34d399"),
        (7.2, 1.25, 2.2, 0.85, "D2: Redis + JSON DB", "#22d3ee"),
        (13.2, 3.65, 2.4, 0.9, "D3: S3 Delta Lake", "#fbbf24"),
        (10.5, 1.25, 2.7, 0.85, "D4: Unity Catalog + Vector", "#f472b6"),
    ]
    for sx, sy, sw, sh, slabel, scol in stores:
        rect = FancyBboxPatch((sx, sy), sw, sh, boxstyle="square,pad=0.05",
                              linewidth=1.8, edgecolor=scol, facecolor="#090d16", zorder=3)
        ax.add_patch(rect)
        ax.plot([sx, sx + sw], [sy + sh, sy + sh], color=scol, lw=2.5, zorder=4)
        ax.plot([sx, sx + sw], [sy, sy], color=scol, lw=2.5, zorder=4)
        ax.text(sx + sw / 2, sy + sh / 2, slabel, color=TEXT, fontsize=8.2, fontweight="bold", ha="center", va="center", zorder=4)

    # Flows
    _arrow(ax, 2.8, 6.95, 3.45, 6.95, "F1: JWT/HTTPS", "#38bdf8")
    _arrow(ax, 5.55, 6.95, 6.95, 6.95, "F2: Validated Req", "#818cf8")
    _arrow(ax, 9.05, 6.95, 11.3, 6.85, "F3: SQL Txn", "#34d399")
    _arrow(ax, 12.0, 6.4, 8.9, 4.65, "F4: WAL CDC", "#fbbf24")
    _arrow(ax, 2.8, 2.75, 7.0, 3.85, "F5: Webhook JSON", "#38bdf8")
    _arrow(ax, 9.05, 4.1, 10.35, 4.1, "F6: Bronze Stream", "#fbbf24")
    _arrow(ax, 12.45, 4.1, 13.2, 4.1, "F7: ACID Delta", "#fbbf24")
    _arrow(ax, 14.3, 4.55, 14.3, 6.4, "F8: Gold SQL", "#f472b6")
    _arrow(ax, 5.2, 2.55, 7.2, 6.15, "F9: RAG Context", "#22d3ee")
    _arrow(ax, 5.55, 1.7, 7.2, 1.7, "F10: Vector/Cache", "#22d3ee")
    _arrow(ax, 11.4, 3.05, 11.8, 2.1, "F11: Embeddings", "#f472b6")

    fig.tight_layout(pad=0.3)
    fig.savefig(out_path, facecolor=BG)
    plt.close(fig)


def build_storage_flowchart(out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(14, 7.4), dpi=160)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 9.0)
    ax.axis("off")

    ax.text(8, 8.55, "AWS STORAGE & DATABRICKS INTEGRATION DECISION FLOWCHART",
            color=TEXT, fontsize=14, fontweight="bold", ha="center")
    ax.text(8, 8.15, "Principal Architect Decision Matrix: Access Pattern -> Latency -> Concurrency -> Lakehouse Ingestion",
            color="#fbbf24", fontsize=9.2, ha="center")

    _box(ax, 5.8, 6.9, 4.4, 0.9, "START: Classify Workload Access Pattern", "Object API vs POSIX File vs Raw Block vs Lakehouse", "#38bdf8", "#0c4a6e")

    _box(ax, 0.6, 4.8, 3.4, 1.0, "Object / Immutable / Lake", "HTTP REST, 11 9s Durability", "#fbbf24", "#451a03")
    _box(ax, 4.5, 4.8, 3.3, 1.0, "Shared POSIX File System", "Multi-EC2 / EKS / ECS RWX", "#34d399", "#064e3b")
    _box(ax, 8.3, 4.8, 3.4, 1.0, "Low-Latency Block Volume", "Single-AZ DB / Boot / IOPS", "#818cf8", "#1e1b4b")
    _box(ax, 12.2, 4.8, 3.3, 1.0, "High-Throughput ML / HPC", "Sub-ms POSIX + S3 Linked", "#f472b6", "#500724")

    _box(ax, 0.6, 2.8, 3.4, 1.25, "Amazon S3 Tiers", "Standard | Intelligent-Tiering\nS3 Express One Zone (<10ms)\nGlacier Deep Archive", "#fbbf24", "#78350f")
    _box(ax, 4.5, 2.8, 3.3, 1.25, "Amazon EFS / FSx ONTAP", "EFS: Elastic Serverless NFS\nFSx ONTAP: Multi-protocol SMB\n+ Snapshots + Dedupe", "#34d399", "#065f46")
    _box(ax, 8.3, 2.8, 3.4, 1.25, "Amazon EBS gp3 / io2", "gp3: Baseline 3000 IOPS\nio2 Block Express: 256k IOPS\n(Aurora abstracts EBS away!)", "#818cf8", "#312e81")
    _box(ax, 12.2, 2.8, 3.3, 1.25, "FSx for Lustre", "100s GB/s Scratch/Persistent\nBi-directional S3 Sync for\nDistributed GPU Training", "#f472b6", "#4c0519")

    _box(ax, 2.4, 0.7, 11.2, 1.25, "DATABRICKS UNITY CATALOG + DELTA LAKEHOUSE INTEGRATION",
         "Auto Loader (SQS/SNS File Events) -> Delta Liquid Clustering + Deletion Vectors -> Photon Engine -> Zero-Copy Delta Sharing",
         "#22d3ee", "#083344")

    _arrow(ax, 6.8, 6.9, 2.3, 5.8, "REST / S3 URI", "#fbbf24")
    _arrow(ax, 7.6, 6.9, 6.15, 5.8, "NFSv4", "#34d399")
    _arrow(ax, 8.4, 6.9, 10.0, 5.8, "NVMe Block", "#818cf8")
    _arrow(ax, 9.2, 6.9, 13.85, 5.8, "Parallel POSIX", "#f472b6")

    _arrow(ax, 2.3, 4.8, 2.3, 4.05, "", "#fbbf24")
    _arrow(ax, 6.15, 4.8, 6.15, 4.05, "", "#34d399")
    _arrow(ax, 10.0, 4.8, 10.0, 4.05, "", "#818cf8")
    _arrow(ax, 13.85, 4.8, 13.85, 4.05, "", "#f472b6")

    _arrow(ax, 2.3, 2.8, 5.0, 1.95, "cloudFiles + IAM Role", "#22d3ee")
    _arrow(ax, 13.85, 2.8, 11.0, 1.95, "ML Checkpoints -> S3", "#22d3ee")

    fig.tight_layout(pad=0.3)
    fig.savefig(out_path, facecolor=BG)
    plt.close(fig)


def generate_all(base_dir: Path) -> None:
    img_dir = base_dir / "static" / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    build_end_to_end_blueprint(img_dir / "fullstack_end_to_end_arch.png")
    build_dfd_level1(img_dir / "dfd_level1_dataflow.png")
    build_storage_flowchart(img_dir / "aws_storage_databricks_matrix.png")


if __name__ == "__main__":
    generate_all(Path(__file__).resolve().parent)
    print("Generated architectural PNG plates successfully.")
