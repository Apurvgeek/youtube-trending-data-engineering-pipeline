# 🎬 YouTube Trending Data Engineering Pipeline (Dockerized)

An end-to-end **Data Engineering pipeline** that extracts trending YouTube videos using the **YouTube Data API v3**, transforms the data into structured analytics tables, and loads it into a **DuckDB mini data warehouse** — all **fully Dockerized** for easy deployment and reproducibility.

---

## 🚀 Project Overview

This pipeline follows a traditional ETL process:

| Stage      | Description |
|------------|-------------|
| Extract    | Fetches trending YouTube videos (for regions like IN, US). Saves raw JSON data in `data/raw/`. |
| Transform  | Cleans and flattens JSON into tabular format using `pandas`, stored as `Parquet` in `data/processed/`. |
| Load       | Loads cleaned data into DuckDB, creating dimension and fact tables for analytics. |
| Orchestrate | `run_pipeline.sh` automates all steps and is fully containerized with Docker. |

---

## 🧠 Architecture

```text
          YouTube Data API v3
                    ↓
              (Extract.py)
            Raw JSON Files
              data/raw/
                    ↓
            (Transform.py)
     Parquet Analytics Dataset
         data/processed/
                    ↓
              (Load.py)
      DuckDB Mini Data Warehouse
         data/warehouse/
├── mart.dim_channel
├── mart.dim_date
└── mart.fact_trending_video


⸻

🛠️ Tech Stack

Component	Technology
Language	Python 3.11
Data Extraction	YouTube Data API, requests
Processing	pandas, pyarrow
Warehouse	DuckDB
Configuration	YAML (PyYAML)
Secret Handling	.env + python-dotenv
Containerization	Docker, docker-compose
Orchestration	Shell (run_pipeline.sh)


⸻

📂 Directory Structure

youtube-trending-pipeline/
├── Dockerfile
├── docker-compose.yml
├── .dockerignore
├── .gitignore
├── .env.example
├── requirements.txt
├── run_pipeline.sh
│
├── config/
│   └── config.yaml
│
├── src/
│   ├── __init__.py
│   ├── config_loader.py
│   ├── utils.py
│   ├── extract_youtube.py
│   ├── transform_youtube.py
│   └── load_warehouse.py
│
└── data/
    ├── raw/         # raw JSON (not committed to git)
    ├── processed/   # parquet files (analytics-ready)
    └── warehouse/   # DuckDB database (fact/dim tables)

📝 Note: .env, data/ folder, and API keys are excluded from Git tracking for security.

⸻

🔐 YouTube API Key Setup

1️⃣ Create API Key from Google Cloud Console
	1.	Visit https://console.cloud.google.com/
	2.	Create new project → Enable YouTube Data API v3
	3.	Go to APIs & Services → Credentials → Create API key
	4.	Copy the generated API key

2️⃣ Create .env file (based on .env.example):

YOUTUBE_API_KEY=YOUR_ACTUAL_API_KEY_HERE


⸻

🧪 Local Run (Without Docker)

🔹 Create virtual environment

python3 -m venv .venv
source .venv/bin/activate     # macOS/Linux
# .venv\Scripts\activate.bat  # Windows

🔹 Install dependencies

pip install -r requirements.txt

🔹 Run ETL steps manually

python -m src.extract_youtube
python -m src.transform_youtube
python -m src.load_warehouse

Or run all steps at once:

./run_pipeline.sh

🎯 Output files will appear under data/

⸻

🐳 Dockerized Deployment (Recommended)

🔹 Build Docker image

docker compose build

🔹 Run full pipeline inside Docker

docker compose up

🗂 Output files will be generated in:

data/raw/         # raw JSON from YouTube API
data/processed/   # cleaned Parquet file
data/warehouse/   # DuckDB database file


⸻

📊 Example Analytical Queries (DuckDB)

📌 Open DuckDB in Python or CLI:

import duckdb
con = duckdb.connect("data/warehouse/youtube_warehouse.duckdb")

# 1. How many trending records?
print(con.execute("""
    SELECT COUNT(*) AS total_records
    FROM mart.fact_trending_video;
""").fetchdf())

# 2. Top 10 channels by views
print(con.execute("""
    SELECT c.channel_title, SUM(f.view_count) AS total_views
    FROM mart.fact_trending_video f
    JOIN mart.dim_channel c ON f.channel_id = c.channel_id
    GROUP BY 1
    ORDER BY total_views DESC
    LIMIT 10;
""").fetchdf())

# 3. Views by region
print(con.execute("""
    SELECT region_code, SUM(view_count) AS total_views
    FROM mart.fact_trending_video
    GROUP BY region_code
    ORDER BY total_views DESC;
""").fetchdf())


⸻

🚀 Future Enhancements

Feature	Benefit
Airflow/Prefect orchestration	Production-grade scheduling
Cloud warehouse (Snowflake/BigQuery/Postgres)	Scalable analytics
Data retention (daily snapshots)	Trend analysis over time
Streamlit or Power BI dashboard	Visualization for business insights


⸻

🧑‍💻 Author

Apurv Siwach
💼 Data Engineer | Python | ETL | Docker | SQL
🔗 LinkedIn, GitHub

⸻

⭐ Want to Support?

If you found this helpful, please star this repo ⭐
It motivates me to share more real data engineering projects!

---
