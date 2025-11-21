from pathlib import Path

import duckdb
from src.config_loader import load_config
from src.utils import ensure_dir, get_logger


def main():
    logger = get_logger(__name__)
    config = load_config()

    processed_dir = Path(config["paths"]["processed_dir"])
    warehouse_dir = Path(config["paths"]["warehouse_dir"])
    ensure_dir(warehouse_dir)

    processed_path = processed_dir / "trending_videos.parquet"
    if not processed_path.exists():
        logger.error(f"Processed file not found: {processed_path}")
        return

    db_path = warehouse_dir / "youtube_warehouse.duckdb"
    logger.info(f"Loading processed data into DuckDB warehouse: {db_path}")

    con = duckdb.connect(str(db_path))

    con.execute("CREATE SCHEMA IF NOT EXISTS staging;")
    con.execute("CREATE SCHEMA IF NOT EXISTS mart;")

    # Load parquet into staging
    con.execute(
        "CREATE OR REPLACE TABLE staging.trending_raw AS SELECT * FROM read_parquet(?);",
        [str(processed_path)],
    )

    # Channel dimension
    con.execute(
        """
        CREATE OR REPLACE TABLE mart.dim_channel AS
        SELECT DISTINCT
            channel_id,
            channel_title
        FROM staging.trending_raw
        WHERE channel_id IS NOT NULL;
        """
    )

    # Date dimension (based on trending_capture_ts)
    con.execute(
        """
        CREATE OR REPLACE TABLE mart.dim_date AS
        WITH dates AS (
            SELECT DISTINCT
                CAST(trending_capture_ts AS DATE) AS dt
            FROM staging.trending_raw
        )
        SELECT
            dt AS date,
            EXTRACT(year FROM dt)::INT AS year,
            EXTRACT(month FROM dt)::INT AS month,
            EXTRACT(day FROM dt)::INT AS day,
            STRFTIME(dt, '%w')::INT AS weekday,
            STRFTIME(dt, '%Y-%m') AS year_month
        FROM dates;
        """
    )

    # Fact table
    con.execute(
        """
        CREATE OR REPLACE TABLE mart.fact_trending_video AS
        SELECT
            r.video_id,
            r.channel_id,
            r.region_code,
            r.category_id,
            r.trending_capture_ts,
            r.published_at,
            r.view_count,
            r.like_count,
            r.comment_count,
            r.duration_seconds,
            r.tags,
            r.trending_position
        FROM staging.trending_raw r;
        """
    )

    logger.info("Data loaded into DuckDB warehouse successfully.")
    con.close()


if __name__ == "__main__":
    main()