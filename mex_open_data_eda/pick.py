"""Pick the canonical resource for EDA per dataset."""

from __future__ import annotations

from .db import DatasetRow, ResourceRow

_GOOD_FORMATS = ("csv", "txt", "tsv")


def pick_resource(dataset: DatasetRow) -> ResourceRow | None:
    """Return the resource we'll profile, or None when none qualifies."""
    candidates = [
        r
        for r in dataset.resources
        if (r.format or "").lower().strip(".") in _GOOD_FORMATS
        and r.download_url
    ]
    if not candidates:
        return None
    # Prefer the one with the smallest known size (less likely to be capped).
    sized = [r for r in candidates if r.file_size and r.file_size > 0]
    if sized:
        return min(sized, key=lambda r: r.file_size or 0)
    return candidates[0]
