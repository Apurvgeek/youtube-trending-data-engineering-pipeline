#!/usr/bin/env bash
set -e

echo "=== Running YouTube Trending Data Pipeline ==="

echo "[1/3] Extracting raw data from YouTube API..."
python -m src.extract_youtube

echo "[2/3] Transforming raw JSON to processed Parquet..."
python -m src.transform_youtube

echo "[3/3] Loading processed data into DuckDB warehouse..."
python -m src.load_warehouse

echo "=== Pipeline finished successfully ==="