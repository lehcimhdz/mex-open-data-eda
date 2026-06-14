"""Command-line interface."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from . import __version__
from .config import load_settings
from .runner import sweep_all, sweep_one


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="mex-open-data-eda")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    runp = sub.add_parser("run", help="Sweep every dataset (or one category).")
    runp.add_argument("--category", help="Only profile datasets in this category slug.")

    one = sub.add_parser("one", help="Profile a single dataset by slug.")
    one.add_argument("slug")

    sub.add_parser("stats", help="Rebuild the eda/_index.json manifest from existing profiles.")
    return p


async def _run(args: argparse.Namespace) -> int:
    settings = load_settings()
    if args.cmd == "run":
        if args.category:
            import os
            os.environ["EDA_CATEGORIES"] = args.category
            settings = load_settings()  # reload with override
        await sweep_all(settings)
        return 0
    if args.cmd == "one":
        result = await sweep_one(settings, args.slug)
        print(f"[one] {result}")
        return 0 if result.status in ("ok", "skipped_fresh") else 1
    if args.cmd == "stats":
        # rebuild manifest from S3 listing — left for v0.2
        print("stats: TODO — rebuild from existing eda/ keys")
        return 0
    return 1


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%H:%M:%S",
    )
    # datos.gob.mx serves a chain that breaks certifi 2026.05; we already disable
    # verification inside the downloader. Silence the noisy warnings.
    import urllib3

    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return asyncio.run(_run(args))
    except KeyboardInterrupt:
        print("aborted", file=sys.stderr)
        return 130


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
