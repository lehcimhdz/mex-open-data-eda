from mex_open_data_eda.db import DatasetRow, ResourceRow
from mex_open_data_eda.pick import pick_resource


def _ds(*rs: ResourceRow) -> DatasetRow:
    return DatasetRow(
        slug="x", title="x", category_slug="x", organization=None,
        last_updated=None, ingested_at=None, resources=list(rs),
    )


def test_picks_csv_over_pdf():
    chosen = pick_resource(_ds(
        ResourceRow("r1", "doc", "pdf", "http://x/d.pdf", None),
        ResourceRow("r2", "tabla", "csv", "http://x/d.csv", None),
    ))
    assert chosen and chosen.format == "csv"


def test_skips_when_no_download_url():
    chosen = pick_resource(_ds(
        ResourceRow("r1", "x", "csv", None, None),
    ))
    assert chosen is None


def test_prefers_smallest_known_size():
    chosen = pick_resource(_ds(
        ResourceRow("r1", "big", "csv", "u", 100_000_000),
        ResourceRow("r2", "small", "csv", "u", 1_000),
    ))
    assert chosen and chosen.resource_id == "r2"


def test_returns_none_when_empty():
    chosen = pick_resource(_ds())
    assert chosen is None
