"""Sweep the whole catalog with bounded concurrency, then build the manifest."""

from __future__ import annotations

import asyncio
import logging
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone

from .config import Settings
from .db import iter_datasets, get_dataset
from .engine import Result, process_dataset
from .s3 import make_client, put_json

log = logging.getLogger(__name__)


async def _bounded(sem: asyncio.Semaphore, settings: Settings, s3, ds):
    async with sem:
        try:
            res = await process_dataset(settings, s3, ds)
        except Exception as exc:
            res = Result(
                slug=ds.slug,
                status="failed",
                reason=f"unhandled:{type(exc).__name__}:{exc}",
            )
        return res, ds


async def sweep_all(settings: Settings) -> list[Result]:
    s3 = make_client(settings)
    sem = asyncio.Semaphore(max(settings.concurrency, 1))

    targets = list(iter_datasets(settings))
    log.info("[runner] %d datasets queued (concurrency=%d)", len(targets), settings.concurrency)

    results: list[Result] = []
    by_cat_counts: dict[str, Counter] = defaultdict(Counter)
    failures: list[dict] = []
    t0 = time.monotonic()
    done = 0

    coros = [_bounded(sem, settings, s3, ds) for ds in targets]

    for coro in asyncio.as_completed(coros):
        res, ds = await coro
        results.append(res)
        by_cat_counts[ds.category_slug or "—"][res.status] += 1
        if res.status == "failed":
            failures.append({"slug": res.slug, "reason": res.reason})
        done += 1

        log.info(
            "[eda] %-40s %-20s cols=%-3d rows=%-7d ms=%-5d  (%d/%d)",
            res.slug[:40],
            res.status,
            res.cols,
            res.rows,
            res.elapsed_ms,
            done,
            len(targets),
        )

    elapsed = time.monotonic() - t0
    log.info("[runner] sweep done in %.1fs · %d datasets", elapsed, len(results))

    write_manifest(settings, s3, results, by_cat_counts, failures)

    return results


async def sweep_one(settings: Settings, slug: str) -> Result:
    s3 = make_client(settings)
    dataset = get_dataset(settings, slug)
    if dataset is None:
        return Result(slug=slug, status="failed", reason="dataset_not_found")
    return await process_dataset(settings, s3, dataset)


def write_manifest(
    settings: Settings,
    s3,
    results: list[Result],
    by_cat: dict[str, Counter],
    failures: list[dict],
) -> None:
    counts = Counter(r.status for r in results)
    totals = {
        "datasets": len(results),
        "with_eda": int(counts.get("ok", 0)),
        "skipped_no_csv": int(counts.get("skipped_no_csv", 0)),
        "skipped_fresh": int(counts.get("skipped_fresh", 0)),
        "skipped_too_big": int(counts.get("skipped_too_big", 0)),
        "failed": int(counts.get("failed", 0)),
    }

    by_category = []
    for slug, c in sorted(by_cat.items()):
        total = sum(c.values())
        ok = c.get("ok", 0) + c.get("skipped_fresh", 0)
        pct = (ok / total * 100) if total else 0.0
        by_category.append(
            {
                "slug": slug,
                "total": total,
                "with_eda": ok,
                "pct": round(pct, 1),
                "breakdown": dict(c),
            }
        )

    manifest = {
        "version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "totals": totals,
        "by_category": by_category,
        "failures": failures[:200],
    }
    put_json(s3, settings.bucket, f"{settings.prefix}_index.json", manifest)
    log.info("[manifest] written: %s", totals)
