"""Environment-driven configuration for the EDA engine."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _env(name: str, default: str | None = None) -> str:
    val = os.environ.get(name, default)
    if val is None:
        raise SystemExit(f"missing required env: {name}")
    return val


def _bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return default
    return raw in ("1", "true", "yes", "on")


def _csv(name: str) -> list[str]:
    raw = os.environ.get(name, "").strip()
    return [s.strip() for s in raw.split(",") if s.strip()] if raw else []


@dataclass(frozen=True)
class Settings:
    database_url: str
    endpoint_url: str
    bucket: str
    prefix: str
    max_bytes: int
    max_rows: int
    concurrency: int
    categories: list[str]
    force_refresh: bool
    dry_run: bool
    region: str
    access_key: str
    secret_key: str


def load_settings() -> Settings:
    return Settings(
        database_url=_env("DATABASE_URL"),
        endpoint_url=_env("AWS_ENDPOINT_URL"),
        bucket=os.environ.get("DATA_LAKE_BUCKET", "mex-open-data-dev"),
        prefix=os.environ.get("EDA_PREFIX", "eda/").rstrip("/") + "/",
        max_bytes=int(os.environ.get("EDA_MAX_BYTES", str(8 * 1024 * 1024))),
        max_rows=int(os.environ.get("EDA_MAX_ROWS", "100000")),
        concurrency=int(os.environ.get("EDA_CONCURRENCY", "8")),
        categories=_csv("EDA_CATEGORIES"),
        force_refresh=_bool("EDA_FORCE_REFRESH", False),
        dry_run=_bool("EDA_DRY_RUN", False),
        region=os.environ.get("AWS_DEFAULT_REGION", "us-east-1"),
        access_key=os.environ.get("AWS_ACCESS_KEY_ID", "test"),
        secret_key=os.environ.get("AWS_SECRET_ACCESS_KEY", "test"),
    )
