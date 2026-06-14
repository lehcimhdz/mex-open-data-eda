"""Polite resource downloader with size cap + encoding + delimiter sniff."""

from __future__ import annotations

import csv as csvmod
import io
import logging
from dataclasses import dataclass

import httpx
import pandas as pd

log = logging.getLogger(__name__)


@dataclass
class Download:
    raw_bytes: int
    truncated: bool
    delimiter: str
    df: pd.DataFrame


def _decode(raw: bytes) -> str:
    for enc in ("utf-8", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _sniff_delim(sample: str) -> str:
    try:
        return csvmod.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csvmod.Error:
        return ","


async def download_csv(
    url: str,
    *,
    cap_bytes: int,
    cap_rows: int,
) -> Download:
    """Stream the CSV until cap_bytes, then parse into a DataFrame.

    Raises httpx errors on transport failures so the caller can decide to retry.
    """
    buf = bytearray()
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(45.0, connect=10.0),
        follow_redirects=True,
        verify=False,  # datos.gob.mx chain still trips certifi
    ) as http:
        async with http.stream("GET", url) as resp:
            resp.raise_for_status()
            async for chunk in resp.aiter_bytes(chunk_size=64 * 1024):
                buf.extend(chunk)
                if len(buf) >= cap_bytes:
                    break
    raw = bytes(buf)
    text = _decode(raw)
    sample = text[:4096]
    delim = _sniff_delim(sample)

    df = pd.read_csv(
        io.StringIO(text),
        sep=delim,
        nrows=cap_rows,
        low_memory=False,
        encoding_errors="replace",
        on_bad_lines="skip",
    )
    return Download(
        raw_bytes=len(raw),
        truncated=len(raw) >= cap_bytes,
        delimiter=delim,
        df=df,
    )
