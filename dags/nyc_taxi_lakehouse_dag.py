from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.bash import BashOperator

default_args = {
    "owner": "widya",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="nyc_taxi_lakehouse_pipeline",
    default_args=default_args,
    description="Automated ELT pipeline: NYC TLC -> Backblaze B2 -> MotherDuck -> dbt",
    start_date=datetime(2024, 1, 1),
    schedule="0 6 * * *",  # Terjadwal tiap 06:00 UTC (13:00 WIB)
    catchup=False,
    tags=["data-engineering", "lakehouse", "motherduck", "dbt"],
) as dag:

    extract_load_task = BashOperator(
        task_id="extract_load_to_b2_and_motherduck",
        bash_command=(
            "cd /opt/airflow/project && "
            "/home/airflow/pipeline_venv/bin/python extract_load_lakehouse.py"
        ),
    )

    dbt_run_task = BashOperator(
        task_id="dbt_run_models",
        bash_command=(
            "cd /opt/airflow/project/dbt && "
            "/home/airflow/pipeline_venv/bin/dbt run --profiles-dir ."
        ),
    )

    dbt_test_task = BashOperator(
        task_id="dbt_test_quality",
        bash_command=(
            "cd /opt/airflow/project/dbt && "
            "/home/airflow/pipeline_venv/bin/dbt test --profiles-dir ."
        ),
    )

    extract_load_task >> dbt_run_task >> dbt_test_task