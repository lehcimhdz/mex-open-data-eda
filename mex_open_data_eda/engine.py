"""Per-dataset orchestration: pick → download → profile → upload."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone

from .config import Settings
from .db import DatasetRow
from .download import download_csv
from .pick import pick_resource
from .profile import build_profile
from .s3 import head_json, put_json

log = logging.getLogger(__name__)


@dataclass
class Result:
    slug: str
    status: str  # ok | skipped_no_csv | skipped_fresh | skipped_too_big | failed
    reason: str = ""
    rows: int = 0
    cols: int = 0
    bytes_read: int = 0
    elapsed_ms: int = 0


def profile_key(prefix: str, slug: str) -> str:
    return f"{prefix}{slug}/profile.json"


def sample_key(prefix: str, slug: str) -> str:
    return f"{prefix}{slug}/sample.json"


def is_fresh(settings: Settings, s3, slug: str, last_updated: datetime | None) -> bool:
    """Return True when the existing profile is newer than ``last_updated``."""
    if settings.force_refresh:
        return False
    meta = head_json(s3, settings.bucket, profile_key(settings.prefix, slug))
    if not meta:
        return False
    if not last_updated:
        return True  # we have a profile and no clear signal it's stale
    # boto3 returns aware datetime in LastModified
    profiled_at = meta.get("LastModified")
    if profiled_at is None:
        return False
    if last_updated.tzinfo is None:
        last_updated = last_updated.replace(tzinfo=timezone.utc)
    return profiled_at >= last_updated


async def process_dataset(settings: Settings, s3, dataset: DatasetRow) -> Result:
    t0 = time.monotonic()
    resource = pick_resource(dataset)
    if resource is None:
        return Result(slug=dataset.slug, status="skipped_no_csv")

    if is_fresh(settings, s3, dataset.slug, dataset.last_updated):
        return Result(slug=dataset.slug, status="skipped_fresh")

    try:
        download = await download_csv(
            resource.download_url or "",
            cap_bytes=settings.max_bytes,
            cap_rows=settings.max_rows,
        )
    except Exception as exc:
        return Result(
            slug=dataset.slug, status="failed", reason=f"download:{type(exc).__name__}:{exc}"
        )

    df = download.df
    if df.shape[1] == 0:
        return Result(slug=dataset.slug, status="failed", reason="no_columns_parsed")

    try:
        profile = build_profile(df)
    except Exception as exc:
        return Result(
            slug=dataset.slug, status="failed", reason=f"profile:{type(exc).__name__}:{exc}"
        )

    profile.update(
        {
            "version": 1,
            "dataset_slug": dataset.slug,
            "category_slug": dataset.category_slug,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "resource": {
                "id": resource.resource_id,
                "name": resource.name,
                "format": resource.format,
                "delimiter": download.delimiter,
                "byte_size": resource.file_size,
                "bytes_read": download.raw_bytes,
                "truncated": download.truncated,
                "source_url": resource.download_url,
            },
        }
    )

    sample = {
        "columns": list(df.columns.astype(str)),
        "rows": df.head(50).astype(str).where(df.head(50).notna(), None).values.tolist(),
    }

    if not settings.dry_run:
        put_json(s3, settings.bucket, profile_key(settings.prefix, dataset.slug), profile)
        put_json(s3, settings.bucket, sample_key(settings.prefix, dataset.slug), sample)

    return Result(
        slug=dataset.slug,
        status="ok",
        rows=profile["shape"]["rows"],
        cols=profile["shape"]["columns"],
        bytes_read=download.raw_bytes,
        elapsed_ms=int((time.monotonic() - t0) * 1000),
    )
