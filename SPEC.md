# mex-open-data-eda · BIG SPEC

> Automated Exploratory Data Analysis for every dataset in the
> `mex-open-data` catalog. Reads from the same Postgres + S3 (LocalStack)
> the pipeline writes to, generates per-dataset profile JSONs, and feeds
> the dynamic EDA tab in `mex-open-data-frontend-react`.

---

## 0. Why this exists

The frontend currently parses CSV files in the browser with PapaParse. That works
for ad-hoc inspection but it has hard limits:

1. **CORS** kills it for most upstream hosts (`repodatos.atdt.gob.mx`).
2. **Encoding** — latin-1 CSVs often render garbage on the client.
3. **No statistics richer than histograms**: no PCA, no clustering, no
   cross-tabs, no narrative — because doing it client-side on every visit
   would re-spend the work for every reader of every dataset.
4. **Can't be indexed or compared across datasets** — there's no place to ask
   "which datasets have the most missing values?" or "which datasets cluster
   together by schema?".

The cleanest answer is a separate, scheduled, idempotent **EDA engine** that
profiles every dataset once, persists the result as JSON, and exposes it via the
existing backend so the frontend just renders.

---

## 1. Goals

| | Goal |
|---|---|
| G1 | Profile **every dataset** in the catalog, one CSV resource per dataset. |
| G2 | Persist the result deterministically at `s3://mex-open-data-dev/eda/{slug}/profile.json`. |
| G3 | Surface the profile via a new backend route `GET /datasets/{slug}/eda`. |
| G4 | Render rich, dynamic visuals in the frontend EDA tab: histograms, top categories, correlation heatmap, cross-tabs, narrative, clustering when applicable. |
| G5 | Idempotent + resumable: skip datasets whose profile is fresh; re-profile when the source `last_updated` changes. |
| G6 | Polite: respect a concurrency cap, cap downloads at 8 MB, skip oversized resources gracefully. |
| G7 | Schedulable: a single command runs the whole sweep and a future cron can re-run it. |
| G8 | Observable: every dataset emits a one-line log; a final summary is published at `s3://.../eda/_index.json`. |

## 2. Non-goals

- Not a generic notebook tool. We do not let users upload data.
- Not a streaming engine. Profiles are static snapshots refreshed on a cadence.
- Not feature-engineering. We compute statistics over raw columns only; no
  derived columns.
- Not predictive. The clustering + PCA we produce are descriptive only.
- Not concerned with privacy redaction — datos.gob.mx datasets are already public.

## 3. Volumes

After the pipeline rerun with library 1.2.2 the catalog reaches ≈ 5 300 datasets
across 28 categories. About 97 % of resources are CSV. Reasonable working
estimates:

| Item | Estimate |
|---|---:|
| Datasets to profile | 4 000 – 5 300 |
| CSV resources averaged per dataset | ~ 1.3 |
| Mean CSV size (we sample) | < 1 MB after the 8 MB cap |
| Wall clock per dataset (download + profile) | 1 – 4 s |
| Total wall clock at concurrency 8 | 1 – 3 hours |
| Output size per profile JSON | 8 – 60 kB |
| Total EDA bucket footprint | 50 – 200 MB |

## 4. Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│  Postgres  ──┐                                                   │
│              │  catalog rows                                     │
│  S3 raw   ──┤  CSV bytes (already downloaded by pipeline in full │
│              │  mode; engine falls back to upstream URL otherwise)│
│              ▼                                                   │
│        ┌──────────────────┐                                      │
│        │   eda engine     │  per-dataset:                        │
│        │  (this repo)     │   • pick csv resource                │
│        │                  │   • download (cap 8 MB)              │
│        │                  │   • profile + cross-tabs + PCA       │
│        │                  │   • narrative                        │
│        └────────┬─────────┘                                      │
│                 │ profile.json                                   │
│                 ▼                                                │
│  S3 eda/  ──►  eda/{slug}/profile.json                           │
│                eda/{slug}/sample.json   (first 50 rows)          │
│                eda/_index.json          (manifest + global stats)│
│                                                                  │
│  backend ──►  GET /datasets/{slug}/eda                           │
│               GET /eda/stats                                     │
│  frontend ──►  consumes profile.json + renders                   │
└──────────────────────────────────────────────────────────────────┘
```

The engine has zero ownership over the catalog. It reads. It writes to a
separate prefix. Re-running it is always safe.

## 5. Code layout (`mex-open-data-eda` repo)

```
mex_open_data_eda/
├── __init__.py
├── __main__.py          python -m mex_open_data_eda
├── cli.py               argparse: run | one | stats
├── config.py            env-driven config (DB_URL, BUCKET, ENDPOINT, etc.)
├── s3.py                upload_json, get_csv, head_csv, list_eda
├── db.py                read datasets/resources, mark progress
├── pick.py              choose the canonical resource per dataset
├── download.py          fetch with size cap, encoding fallback, sniff delim
├── profile/
│   ├── __init__.py
│   ├── columns.py       per-column profile (type, null, distinct, topN)
│   ├── numeric.py       min/max/mean/median/std/p95 + histogram
│   ├── temporal.py      timeline buckets for date columns
│   ├── categorical.py   top values, value-count distribution
│   ├── correlation.py   pearson matrix over numeric columns
│   ├── crosstabs.py     2-D contingency for low-cardinality cat pairs
│   ├── clusters.py      standardize + PCA(2) + KMeans(4) when worthwhile
│   ├── outliers.py      z-score outlier flags per numeric col
│   └── narrative.py     spanish natural-language summary
├── engine.py            orchestrates a single dataset
├── runner.py            sweeps the whole catalog with concurrency
└── manifest.py          builds eda/_index.json

tests/
├── conftest.py
├── test_pick.py
├── test_columns.py
├── test_correlation.py
├── test_runner.py
└── fixtures/*.csv

Dockerfile
docker-entrypoint.sh
pyproject.toml
requirements.txt
SPEC.md
README.md
.gitignore
```

## 6. Output JSON schema

### 6.1 `eda/{slug}/profile.json`

```jsonc
{
  "version": 1,
  "dataset_slug": "incidencia_delictiva",
  "category_slug": "seguridad",
  "generated_at": "2026-06-14T07:50:00Z",

  "resource": {
    "id": "d9b2792a-…",
    "name": "Incidencia Delictiva Nacional Estatal",
    "format": "csv",
    "delimiter": ",",
    "byte_size": 1572864,
    "bytes_read": 1572864,
    "truncated": false,
    "source_url": "https://repodatos…"
  },

  "shape": {
    "rows": 12480,
    "rows_sampled": 12480,
    "columns": 18
  },

  "columns": [
    {
      "name": "homicidio_doloso",
      "type": "number",
      "non_null": 12350,
      "null_pct": 1.04,
      "distinct": 2103,
      "top_values": [],
      "numeric": {
        "min": 0, "max": 312, "mean": 18.4, "median": 12,
        "std": 24.3, "p95": 76,
        "histogram": [
          {"bin": "0–31", "count": 8400},
          {"bin": "31–62", "count": 2300},
          …
        ]
      }
    },
    {
      "name": "estado",
      "type": "string",
      "non_null": 12480,
      "null_pct": 0,
      "distinct": 32,
      "top_values": [
        {"value": "Estado de México", "count": 412},
        …
      ]
    },
    {
      "name": "fecha",
      "type": "date",
      "non_null": 12480,
      "null_pct": 0,
      "distinct": 84,
      "temporal": {
        "min": "2015-01-01",
        "max": "2025-12-01",
        "buckets": [
          {"period": "2015", "count": 1200},
          {"period": "2016", "count": 1200},
          …
        ]
      }
    }
  ],

  "correlations": [
    {"a": "homicidio_doloso", "b": "feminicidio", "r": 0.71}
  ],

  "cross_tabs": [
    {
      "x": "estado",
      "y": "anio",
      "x_labels": ["Aguascalientes", "Baja California", …],
      "y_labels": ["2015","2016",…],
      "matrix": [[1,1,…],[1,1,…]]
    }
  ],

  "clusters": {
    "k": 4,
    "feature_columns": ["homicidio_doloso","feminicidio",…],
    "projection": "PCA(2)",
    "centroids": [[…],[…],[…],[…]],
    "sample_points": [
      {"cluster": 0, "x": 0.5, "y": -0.2},
      …  // capped at 800 points
    ]
  },

  "narrative": "El dataset contiene 12 480 registros y 18 columnas. Las variables
                clave (homicidio_doloso, feminicidio) muestran correlación
                positiva (r = 0.71). El estado con más registros es Estado de
                México."
}
```

### 6.2 `eda/{slug}/sample.json`

```jsonc
{
  "columns": ["estado","fecha","homicidio_doloso", …],
  "rows": [
    ["Aguascalientes","2015-01-01",4, …],
    ["Baja California","2015-01-01",7, …]
  ]
}
```

Capped at 50 rows. Lets the frontend show a literal preview table without
re-downloading.

### 6.3 `eda/_index.json`

```jsonc
{
  "version": 1,
  "generated_at": "…",
  "totals": {
    "datasets": 5300,
    "with_eda": 4812,
    "skipped_no_csv": 320,
    "skipped_too_big": 90,
    "failed": 78
  },
  "by_category": [
    {"slug": "salud", "with_eda": 593, "total": 593, "pct": 100.0},
    …
  ],
  "failures": [
    {"slug": "…", "reason": "encoding"},
    …
  ]
}
```

## 7. Algorithms

### 7.1 Resource picking (`pick.py`)

For a dataset with multiple resources, choose:

1. The first resource whose `format` is `csv` or `txt` and whose `download_url`
   is set.
2. Prefer the smallest known size when `file_size` is populated.
3. If none match, return `None` → the dataset is skipped.

### 7.2 Download (`download.py`)

- 8 MB cap (configurable). When hit, the partial bytes are still profiled and
  `truncated: true` is set.
- Encoding: try utf-8, fall back to latin-1, then `errors="replace"`.
- Delimiter: `csv.Sniffer().sniff` with the candidates `, ; \t |` on the first
  4 kB. Fall back to comma.
- Concurrent download cap: 8 in-flight; one semaphore in `runner.py`.

### 7.3 Type inference (`profile/columns.py`)

```
sample = first 2 000 non-null values

if ≥ 95 % look like ISO dates  → date
elif ≥ 95 % parse as float     → number
elif ≥ 95 % match true/false   → bool
elif distinct ≤ 30 AND distinct ≤ 0.5 × non_null → categorical
else                          → string
```

### 7.4 Numeric profile

`min`, `max`, `mean`, `median`, `std`, `p95` via `statistics` (stdlib).
Histogram: 12 equal-width bins.

### 7.5 Categorical / string profile

`top_values`: top 20 by frequency.

### 7.6 Temporal profile

Bucket size adapts to the span:

| Span | Bucket |
|---|---|
| ≤ 90 days | day |
| ≤ 4 years | month |
| > 4 years | year |

### 7.7 Correlation

Pearson `r` over pairs of numeric columns. Skip if either column has fewer than
30 non-null values. Report only `|r| ≥ 0.3`.

### 7.8 Cross-tabs

For pairs `(x, y)` of categorical columns where both have `5 ≤ distinct ≤ 30`,
build a 2-D contingency matrix. Cap at 3 most informative pairs (highest
χ² test statistic). Frequencies only — no statistical hypothesis tests
beyond that ranking.

### 7.9 Clustering

When ≥ 3 numeric columns and ≥ 50 rows:

1. Standardize (z-score) each numeric column.
2. Run PCA → 2 components.
3. KMeans (k = 4) with kmeans++ init.
4. Emit centroids + up to 800 projected points.

### 7.10 Narrative

A small Spanish summary template:

```
"El dataset {slug} contiene {rows:,} registros y {cols} columnas. {numeric_lead}
{categorical_lead} {correlation_lead}"
```

Where:

- `numeric_lead`: "La variable numérica con mayor variabilidad es {col} (σ = {std})."
- `categorical_lead`: "La categórica más rica es {col} con {distinct} valores únicos."
- `correlation_lead`: "Las correlaciones más fuertes son {col1}↔{col2} (r = {r})."

Empty leads are omitted gracefully.

## 8. Configuration

| Env | Default | Notes |
|---|---|---|
| `DATABASE_URL` | required | `postgresql://mexdata:mexdata@mexdata-postgres:5432/mex_open_data` |
| `AWS_ENDPOINT_URL` | required | `http://mexdata-localstack:4566` |
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | `test`/`test` | LocalStack credentials |
| `DATA_LAKE_BUCKET` | `mex-open-data-dev` | Where raw + curated lives |
| `EDA_PREFIX` | `eda/` | Prefix under the bucket |
| `EDA_MAX_BYTES` | `8388608` | 8 MB per resource |
| `EDA_MAX_ROWS` | `100000` | Hard ceiling on parsed rows |
| `EDA_CONCURRENCY` | `8` | In-flight downloads |
| `EDA_CATEGORIES` | empty = all | Comma-separated allow-list |
| `EDA_FORCE_REFRESH` | `false` | Bypass freshness check |
| `EDA_DRY_RUN` | `false` | Profile but don't upload |

## 9. CLI

```bash
python -m mex_open_data_eda run             # the whole catalog
python -m mex_open_data_eda run --category salud
python -m mex_open_data_eda one incidencia_delictiva
python -m mex_open_data_eda stats           # rebuild eda/_index.json
```

## 10. Tests

- `test_pick.py`: prefers csv > txt, drops null url, picks smallest size.
- `test_columns.py`: type inference matrix (dates, ints, booleans, strings).
- `test_numeric.py`: histogram bin count, p95 correctness on uniform.
- `test_correlation.py`: identity matrix, perfect anti-corr.
- `test_runner.py`: end-to-end on a synthetic dataset, monkey-patched S3.

Coverage target ≥ 85 % (lower than the library because IO-heavy paths are
exercised by integration only).

## 11. Backend integration

Two new endpoints in `mex-open-data-backend-fastapi`:

### 11.1 `GET /datasets/{slug}/eda`

Streams the JSON straight from S3 (LocalStack). Response model is `application/json`
verbatim; we don't validate the shape on the server. Returns 404 when the
profile doesn't exist (yet). Cache 1 hour at the edge.

### 11.2 `GET /eda/stats`

Hands back `eda/_index.json`. Same caching.

### 11.3 `GET /datasets/{slug}/eda/sample`

`eda/{slug}/sample.json`. Optional. Used by the frontend "Vista previa" tab.

## 12. Frontend redesign — `/datasets/:slug?tab=eda`

```
┌────────────────────────────────────────────────────────────────────┐
│ EDA · Incidencia delictiva                  [↺ refrescar]         │
│ Generado · 2026-06-14T07:50Z  ·  18 columnas  ·  12 480 filas      │
│ Recurso · Incidencia Delictiva Nacional…  ·  1.5 MB                │
├────────────────────────────────────────────────────────────────────┤
│ ┃ Narrativa                                                       ┃ │
│ ┃ El dataset contiene 12 480 registros y 18 columnas. La          ┃ │
│ ┃ variable con mayor variabilidad es homicidio_doloso (σ=24.3).   ┃ │
│ ┃ La categórica más rica es estado (32 valores). r(homicidio,     ┃ │
│ ┃ feminicidio) = 0.71.                                            ┃ │
└────────────────────────────────────────────────────────────────────┘

┌─ KPIs ──────────────────────────────────────────────────────────┐
│ Filas │ Columnas │ % nulos │ Numéricas │ Categóricas │ Fecha     │
└─────────────────────────────────────────────────────────────────┘

┌─ Perfil por columna (tabla) ────────────────────────────────────┐
│ nombre · tipo · % null · distinct · sparkline (numeric/temporal)│
└─────────────────────────────────────────────────────────────────┘

┌─ Numéricas (small-multiples de histogramas) ────────────────────┐
│ 6 histogramas en grid                                            │
└─────────────────────────────────────────────────────────────────┘

┌─ Top categorías (las 5 con más distintos) ──────────────────────┐
│ bar charts horizontales con top-10 valores cada uno              │
└─────────────────────────────────────────────────────────────────┘

┌─ Línea de tiempo (cuando hay columna temporal) ─────────────────┐
│ multi-line / area chart por la mejor temporal                    │
└─────────────────────────────────────────────────────────────────┘

┌─ Correlación de Pearson ────────────────────────────────────────┐
│ heatmap                                                          │
└─────────────────────────────────────────────────────────────────┘

┌─ Tablas cruzadas ──────────────────────────────────────────────┐
│ tabbed: 3 cross-tabs sugeridas                                   │
└─────────────────────────────────────────────────────────────────┘

┌─ Clusters (K-Means k=4) ────────────────────────────────────────┐
│ scatter coloreado por cluster (PCA 2D)                           │
└─────────────────────────────────────────────────────────────────┘

┌─ Vista previa (sample.json) ────────────────────────────────────┐
│ tabla de 50 filas, sticky header                                 │
└─────────────────────────────────────────────────────────────────┘
```

Behavior:

- The tab fetches `/datasets/{slug}/eda` first.
  - 200 → render rich page.
  - 404 → falls back to the existing client-side CSV parser (so we don't lose
    anything for datasets without precomputed EDA).
- A small "Generado · {fecha}" timestamp tells the user how stale the profile
  is. Above 7 days → an amber "tal vez desactualizado" pill.
- Everything is lazy-rendered: charts under `Suspense`, only the section in
  view computes its Recharts tree.

## 13. Performance

- Sweep at concurrency 8 finishes in ~ 1 h for the current catalog (1 652
  datasets) and ~ 3 h after the rerun (5 300).
- Profiles are ~ 30 kB gzipped, S3 puts are fast.
- The narrative + cross-tabs are O(n × cols²) where n is small (we cap at
  2 000 rows). Negligible compared to download time.

## 14. Idempotency + freshness

A profile is regenerated when any of the following is true:

1. `EDA_FORCE_REFRESH=true`.
2. No profile JSON exists.
3. The catalog's `last_updated` (or `ingested_at`) is more recent than
   the profile's `generated_at`.

The engine reads `eda/{slug}/profile.json` HEAD before fetching the CSV to
decide. A skip log line is emitted, no further work happens.

## 15. Observability

- `INFO` line per dataset: `[eda] {slug:30s} cols=12 rows=2403 ms=812 status=ok`.
- Final summary: counts of ok, skipped (no-csv, too-big, encoding, http), failed.
- `eda/_index.json` carries the same totals so the frontend can render a
  "you've profiled 92 % of the catalog" badge.

## 16. Scheduling

Out of scope for v0.1, but the design supports an Airflow / cron job:

```
0 5 * * *  cd ~/mex-open-data && \
           docker compose --profile eda run --rm mexdata-eda run
```

Idempotency means re-running daily is cheap (most datasets are skipped).

## 17. Commit-by-commit roadmap

| # | Commit | Repo |
|---|---|---|
| 1 | `chore: bootstrap mex-open-data-eda repo (gitignore, pyproject, README, SPEC)` | new |
| 2 | `feat(config): env-driven settings + s3 + db helpers` | new |
| 3 | `feat(profile): column type, numeric, categorical, temporal, correlation` | new |
| 4 | `feat(profile): cross-tabs, clusters (PCA + KMeans), spanish narrative` | new |
| 5 | `feat(engine): single-dataset orchestration with cap + encoding fallback` | new |
| 6 | `feat(runner): sweep all datasets, concurrency cap, manifest builder` | new |
| 7 | `feat(cli): python -m mex_open_data_eda run/one/stats` | new |
| 8 | `build: Dockerfile + compose profile for the lenovo stack` | new + stack |
| 9 | `chore: tests + small fixtures` | new |
| 10 | `feat(api): /datasets/{slug}/eda + /eda/stats endpoints` | backend |
| 11 | `feat(eda): dynamic eda tab consumes backend, falls back to client parse` | frontend |
| 12 | `chore: deploy + run sweep on lenovo` | stack |

## 18. Definition of done

- `python -m mex_open_data_eda run` finishes without unhandled exceptions.
- `s3://mex-open-data-dev/eda/_index.json` exists and reports `with_eda ≥ 90 %`.
- `curl /api/eda/stats` returns ≥ 1 000 profiled datasets.
- `curl /api/datasets/incidencia_delictiva/eda` returns the JSON above.
- The frontend EDA tab loads in < 1 s for a profiled dataset and renders the 7
  sections (KPIs, profile table, histograms, top categories, timeline,
  correlation, cross-tabs, clusters, sample preview).
- The fallback to client-side parsing still works for datasets without precomputed EDA.
- Tests pass on CI (will be added when GitHub Actions is wired up).
