# mex-open-data-eda

Automated Exploratory Data Analysis for every dataset in the
[`mex-open-data`](https://github.com/lehcimhdz/mex-open-data-pipeline) catalog.

Reads the Postgres catalog + S3 raw bytes that the pipeline already produces,
profiles each dataset's primary CSV resource, and writes a rich JSON profile
to `s3://mex-open-data-dev/eda/{slug}/profile.json`. The companion FastAPI
backend exposes those profiles and the React frontend renders them as a
dynamic EDA tab with histograms, top-categories charts, a correlation
heatmap, cross-tabs and K-Means clusters.

> Full design: [`SPEC.md`](./SPEC.md).

## Quick start

```bash
pip install -e .

DATABASE_URL=postgresql://mexdata:mexdata@localhost:18432/mex_open_data \
AWS_ENDPOINT_URL=http://localhost:14566 \
AWS_ACCESS_KEY_ID=test \
AWS_SECRET_ACCESS_KEY=test \
python -m mex_open_data_eda run
```

## Output

| Path | Content |
|---|---|
| `eda/{slug}/profile.json` | Per-dataset profile (columns, stats, correlations, cross-tabs, clusters, narrative) |
| `eda/{slug}/sample.json` | First 50 rows for the frontend preview |
| `eda/_index.json` | Manifest + global stats (datasets profiled, by category, failures) |

See [`SPEC.md §6`](./SPEC.md#6-output-json-schema) for the schemas.

## CLI

```bash
mex-open-data-eda run                       # whole catalog
mex-open-data-eda run --category salud      # one category
mex-open-data-eda one incidencia_delictiva  # one dataset
mex-open-data-eda stats                     # rebuild eda/_index.json
```

## Configuration

| Env | Default |
|---|---|
| `DATABASE_URL` | required |
| `AWS_ENDPOINT_URL` | required |
| `DATA_LAKE_BUCKET` | `mex-open-data-dev` |
| `EDA_PREFIX` | `eda/` |
| `EDA_MAX_BYTES` | `8388608` |
| `EDA_CONCURRENCY` | `8` |
| `EDA_FORCE_REFRESH` | `false` |

## Docker

```bash
docker build -t mex-open-data-eda .
docker run --rm --network mexdata_mexdata-net \
  -e DATABASE_URL=postgresql://mexdata:mexdata@mexdata-postgres:5432/mex_open_data \
  -e AWS_ENDPOINT_URL=http://mexdata-localstack:4566 \
  mex-open-data-eda run
```

The lenovo stack already wires this as the `mexdata-eda` service under the
`eda` profile. Run with `docker compose --profile eda run --rm mexdata-eda`.
