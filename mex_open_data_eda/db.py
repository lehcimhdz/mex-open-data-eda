"""Postgres reads — datasets + resources, with no writes back."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterator

import psycopg2
import psycopg2.extras

from .config import Settings


@dataclass(frozen=True)
class ResourceRow:
    resource_id: str
    name: str | None
    format: str | None
    download_url: str | None
    file_size: int | None


@dataclass(frozen=True)
class DatasetRow:
    slug: str
    title: str
    category_slug: str | None
    organization: str | None
    last_updated: datetime | None
    ingested_at: datetime | None
    resources: list[ResourceRow]


def iter_datasets(settings: Settings) -> Iterator[DatasetRow]:
    """Yield every dataset in the catalog with its resources eagerly attached.

    Filters on ``EDA_CATEGORIES`` when provided.
    """
    query = """
        SELECT slug, title, category_slug, organization, last_updated, ingested_at
        FROM datasets
        {category_clause}
        ORDER BY category_slug, slug
    """
    res_query = """
        SELECT resource_id, name, format, download_url, file_size
        FROM resources
        WHERE dataset_slug = %s
        ORDER BY name
    """

    if settings.categories:
        clause = "WHERE category_slug = ANY(%s)"
        params: tuple = (settings.categories,)
    else:
        clause = ""
        params = ()

    with psycopg2.connect(settings.database_url) as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(query.format(category_clause=clause), params)
            ds_rows = cur.fetchall()

        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as rcur:
            for r in ds_rows:
                rcur.execute(res_query, (r["slug"],))
                resources = [
                    ResourceRow(
                        resource_id=rr["resource_id"],
                        name=rr["name"],
                        format=rr["format"],
                        download_url=rr["download_url"],
                        file_size=rr["file_size"],
                    )
                    for rr in rcur.fetchall()
                ]
                yield DatasetRow(
                    slug=r["slug"],
                    title=r["title"],
                    category_slug=r["category_slug"],
                    organization=r["organization"],
                    last_updated=r["last_updated"],
                    ingested_at=r["ingested_at"],
                    resources=resources,
                )


def get_dataset(settings: Settings, slug: str) -> DatasetRow | None:
    with psycopg2.connect(settings.database_url) as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                "SELECT slug, title, category_slug, organization, last_updated, ingested_at "
                "FROM datasets WHERE slug = %s",
                (slug,),
            )
            row = cur.fetchone()
            if not row:
                return None
            cur.execute(
                "SELECT resource_id, name, format, download_url, file_size FROM resources "
                "WHERE dataset_slug = %s ORDER BY name",
                (slug,),
            )
            resources = [
                ResourceRow(
                    resource_id=rr["resource_id"],
                    name=rr["name"],
                    format=rr["format"],
                    download_url=rr["download_url"],
                    file_size=rr["file_size"],
                )
                for rr in cur.fetchall()
            ]
            return DatasetRow(
                slug=row["slug"],
                title=row["title"],
                category_slug=row["category_slug"],
                organization=row["organization"],
                last_updated=row["last_updated"],
                ingested_at=row["ingested_at"],
                resources=resources,
            )
