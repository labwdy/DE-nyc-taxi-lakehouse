# NYC Yellow Taxi End-to-End ELT Lakehouse

An end-to-end modern data engineering pipeline ingesting real NYC Yellow Taxi trip data (January 2024, Parquet) into a cloud data lake, loading into a serverless cloud data warehouse, transforming into a star schema with automated data quality testing, and orchestrating with Apache Airflow in Docker.

Designed with a **zero-credit-card modern data stack** suitable for reproducible learning and portfolio deployment.

## Architecture

```mermaid
flowchart LR
    A[NYC TLC CloudFront<br/>Parquet Jan 2024] -->|Python / requests| B[Backblaze B2<br/>S3-Compatible Data Lake]
    B -->|DuckDB httpfs| C[MotherDuck<br/>nyc_taxi_dw Raw Layer]
    C -->|dbt Core / dbt-duckdb| D[Staging View<br/>Deduplicated & Cleaned]
    D --> E[Star Schema Marts<br/>dim_payment_types · fct_trips<br/>mart_daily_revenue]
    E -->|dbt test| F[14/14 Quality Tests]
    G[Apache Airflow 2.10.5<br/>Docker] -. Orchestrates .-> B
    G -. Orchestrates .-> C
    G -. Orchestrates .-> D
    G -. Orchestrates .-> F
```

## Tech Stack

| Layer | Tool |
|---|---|
| **Ingestion** | Python, `requests`, `boto3` (S3v4 API) |
| **Data Lake** | Backblaze B2 (private S3-compatible bucket) |
| **Data Warehouse** | MotherDuck (DuckDB Cloud + `httpfs`) |
| **Transformation & Testing** | dbt Core `1.12.8` & `dbt-duckdb` `1.12.0` |
| **Orchestration** | Apache Airflow `2.10.5` (Docker Compose, isolated virtualenv) |

## Data Models & Results

Running against **NYC Yellow Taxi Trip Data (`2024-01`)**:

- **`analytics.stg_yellow_tripdata`** (`view`) — filters invalid timestamps, negative fares/distances, and deduplicates records using `QUALIFY ROW_NUMBER()` with MD5 surrogate `trip_id`.
- **`analytics.dim_payment_types`** (`table`, **7 rows**) — reference dimension for payment codes.
- **`analytics.fct_trips`** (`table`, **2,926,983 rows**) — cleaned trip-level fact table enriched with trip duration and payment method names.
- **`analytics.mart_daily_revenue`** (`table`, **155 rows**) — daily aggregated trips, distance, average duration, fare, tips, and total revenue by payment type.

**Latest dbt Run & Quality Check:**
- `dbt run`: **4/4 models passed** (`19.50s`)
- `dbt test`: **14/14 tests passed** (`11.49s`), covering `not_null`, `unique`, and custom singular test `assert_valid_trip_amounts.sql`.

## Project Structure

```text
DE-nyc-taxi-lakehouse/
├── dags/
│   └── nyc_taxi_lakehouse_dag.py   # Airflow DAG (daily at 06:00 UTC)
├── dbt/
│   ├── dbt_project.yml
│   ├── profiles.yml                # Reads MOTHERDUCK_TOKEN from env
│   ├── models/
│   │   ├── staging/
│   │   └── marts/
│   └── tests/
│       └── assert_valid_trip_amounts.sql
├── extract_load_lakehouse.py       # NYC TLC -> Backblaze B2 -> MotherDuck
├── Dockerfile.airflow              # Airflow 2.10.5 + isolated pipeline venv
├── docker-compose.yml
├── requirements.txt
├── .env.example
└── .gitignore
```

## How to Run

1. **Clone & configure environment**
   ```bash
   git clone [https://github.com/labwdy/DE-nyc-taxi-lakehouse.git](https://github.com/labwdy/DE-nyc-taxi-lakehouse.git)
   cd DE-nyc-taxi-lakehouse
   cp .env.example .env
   ```
   Fill in your Backblaze B2 credentials and `MOTHERDUCK_TOKEN` inside `.env`.

2. **Start Airflow & run the pipeline**
   ```bash
   docker compose build --progress=plain
   docker compose up -d
   ```
   Open `http://localhost:8080` (`admin` / `admin`), unpause **`nyc_taxi_lakehouse_pipeline`**, and trigger it manually. The DAG executes:
   `extract_load_to_b2_and_motherduck` → `dbt_run_models` → `dbt_test_quality`.

3. **(Optional) Explore dbt Docs & Lineage locally**
   ```bash
   cd dbt
   dbt docs generate --profiles-dir .
   dbt docs serve --profiles-dir .
   ```