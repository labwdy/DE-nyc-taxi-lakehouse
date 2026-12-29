import os
import boto3
from botocore.config import Config
import duckdb
import requests
from dotenv import load_dotenv

# Muat kredensial dari file .env di folder utama proyek
load_dotenv()


def get_required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ValueError(f"Variabel '{name}' belum diisi di file .env.")
    return value


# ==========================================
# KONFIGURASI BACKBLAZE B2 & MOTHERDUCK
# ==========================================
B2_ENDPOINT = (
    get_required_env("B2_ENDPOINT")
    .replace("https://", "")
    .replace("http://", "")
    .strip("/")
)
B2_REGION = get_required_env("B2_REGION")
B2_BUCKET_NAME = get_required_env("B2_BUCKET_NAME")
B2_KEY_ID = get_required_env("B2_KEY_ID")
B2_APPLICATION_KEY = get_required_env("B2_APPLICATION_KEY")
MOTHERDUCK_TOKEN = get_required_env("MOTHERDUCK_TOKEN")

# Konfigurasi dataset NYC Taxi & target warehouse
YEAR_MONTH = "2024-01"
FILE_NAME = f"yellow_tripdata_{YEAR_MONTH}.parquet"
URL = f"https://d37ci6vzurychx.cloudfront.net/trip-data/{FILE_NAME}"
LOCAL_PATH = os.path.join("data", FILE_NAME)
B2_OBJECT_KEY = f"raw/yellow_taxi/{FILE_NAME}"
S3_URI = f"s3://{B2_BUCKET_NAME}/{B2_OBJECT_KEY}"

MD_DATABASE = "nyc_taxi_dw"
MD_TABLE = "raw_yellow_tripdata"


def download_parquet():
    os.makedirs("data", exist_ok=True)
    if os.path.exists(LOCAL_PATH) and os.path.getsize(LOCAL_PATH) > 0:
        size_mb = os.path.getsize(LOCAL_PATH) / (1024 * 1024)
        print(f"[1/3] File {LOCAL_PATH} sudah ada ({size_mb:.1f} MB), lewati unduhan.")
        return

    print(f"[1/3] Mengunduh {FILE_NAME} dari NYC TLC...")
    response = requests.get(URL, stream=True, timeout=60)
    response.raise_for_status()
    with open(LOCAL_PATH, "wb") as f:
        for chunk in response.iter_content(chunk_size=1024 * 1024):
            f.write(chunk)
    print(f"      Berhasil diunduh ke {LOCAL_PATH}")


def upload_to_b2():
    print(f"[2/3] Mengunggah ke Backblaze B2: {S3_URI} ...")
    s3_client = boto3.client(
        "s3",
        endpoint_url=f"https://{B2_ENDPOINT}",
        region_name=B2_REGION,
        aws_access_key_id=B2_KEY_ID,
        aws_secret_access_key=B2_APPLICATION_KEY,
        config=Config(
            signature_version="s3v4",
            # Menghindari error checksum multipart boto3 pada storage S3-compatible (B2)
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )
    s3_client.upload_file(LOCAL_PATH, B2_BUCKET_NAME, B2_OBJECT_KEY)
    print("      Berhasil diunggah ke Backblaze B2!")


def load_b2_to_motherduck():
    print(f"[3/3] Memuat data dari B2 ke MotherDuck ({MD_DATABASE}.{MD_TABLE})...")

    # DuckDB otomatis membaca MOTHERDUCK_TOKEN dari environment variable
    os.environ["MOTHERDUCK_TOKEN"] = MOTHERDUCK_TOKEN
    con = duckdb.connect("md:")

    try:
        con.execute("INSTALL httpfs; LOAD httpfs;")

        def esc(val: str) -> str:
            return val.replace("'", "''")

        # Konfigurasi akses S3 ke Backblaze B2 secara lokal di sesi ini
        con.execute(f"""
            CREATE OR REPLACE SECRET b2_s3 (
                TYPE S3,
                KEY_ID '{esc(B2_KEY_ID)}',
                SECRET '{esc(B2_APPLICATION_KEY)}',
                REGION '{esc(B2_REGION)}',
                ENDPOINT '{esc(B2_ENDPOINT)}',
                URL_STYLE 'path',
                USE_SSL true
            );
        """)

        # Baca Parquet langsung dari B2 ke staging lokal (kredensial B2 tetap aman di lokal)
        con.execute(f"""
            CREATE OR REPLACE TEMP TABLE staging_yellow_taxi AS
            SELECT * FROM read_parquet('{esc(S3_URI)}');
        """)

        # Buat database di MotherDuck (jika belum ada) lalu salin tabel secara idempotent
        con.execute(f"CREATE DATABASE IF NOT EXISTS {MD_DATABASE};")
        con.execute(f"""
            CREATE OR REPLACE TABLE {MD_DATABASE}.main.{MD_TABLE} AS
            SELECT * FROM temp.main.staging_yellow_taxi;
        """)

        row_count = con.execute(
            f"SELECT COUNT(*) FROM {MD_DATABASE}.main.{MD_TABLE};"
        ).fetchone()[0]
        print(f"      Selesai! Total baris di MotherDuck: {row_count:,} baris.")
    finally:
        con.close()


if __name__ == "__main__":
    download_parquet()
    upload_to_b2()
    load_b2_to_motherduck()