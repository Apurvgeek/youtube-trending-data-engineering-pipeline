import json
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv
import os

from src.config_loader import load_config
from src.utils import ensure_dir, get_logger


API_URL = "https://www.googleapis.com/youtube/v3/videos"


def fetch_trending_videos(api_key: str, region_code: str, max_results: int = 50) -> dict:
    """
    Call YouTube Data API v3 'videos.list' with chart=mostPopular
    for a given region. Returns raw JSON.
    """
    params = {
        "part": "snippet,contentDetails,statistics",
        "chart": "mostPopular",
        "regionCode": region_code,
        "maxResults": max_results,
        "key": api_key,
    }
    resp = requests.get(API_URL, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()


def main():
    logger = get_logger(__name__)

    load_dotenv()
    config = load_config()

    api_key_env = config["youtube"]["api_key_env_var"]
    api_key = os.getenv(api_key_env)
    if not api_key:
        raise RuntimeError(f"Environment variable {api_key_env} is not set")

    regions = config["youtube"]["regions"]
    max_results = int(config["youtube"].get("max_results", 50))
    raw_dir = Path(config["paths"]["raw_dir"])

    ensure_dir(raw_dir)

    now_utc = datetime.now(timezone.utc).replace(microsecond=0)
    fetched_at_iso = now_utc.isoformat()

    for region in regions:
        logger.info(f"Fetching trending videos for region: {region}")
        data = fetch_trending_videos(api_key, region, max_results)

        # Wrap raw response with some metadata
        wrapped = {
            "region_code": region,
            "fetched_at": fetched_at_iso,
            "api_url": API_URL,
            "items": data.get("items", []),
        }

        timestamp_str = now_utc.strftime("%Y%m%dT%H%M%SZ")
        out_path = raw_dir / f"yt_trending_{region}_{timestamp_str}.json"
        with out_path.open("w", encoding="utf-8") as f:
            json.dump(wrapped, f, ensure_ascii=False)

        logger.info(f"Saved raw data: {out_path}")


if __name__ == "__main__":
    main()