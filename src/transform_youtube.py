import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from src.config_loader import load_config
from src.utils import ensure_dir, get_logger


def parse_iso8601_duration_to_seconds(duration_str: str) -> int:
    """
    Convert YouTube ISO8601 duration (e.g. 'PT4M13S', 'PT1H2M5S') to total seconds.
    """
    if not isinstance(duration_str, str):
        return 0

    pattern = re.compile(
        r"P(?:(?P<days>\d+)D)?"
        r"T"
        r"(?:(?P<hours>\d+)H)?"
        r"(?:(?P<minutes>\d+)M)?"
        r"(?:(?P<seconds>\d+)S)?"
    )
    match = pattern.match(duration_str)
    if not match:
        return 0

    parts = {name: int(value) if value else 0 for name, value in match.groupdict().items()}
    delta = timedelta(
        days=parts["days"],
        hours=parts["hours"],
        minutes=parts["minutes"],
        seconds=parts["seconds"],
    )
    return int(delta.total_seconds())


def main():
    logger = get_logger(__name__)
    config = load_config()

    raw_dir = Path(config["paths"]["raw_dir"])
    processed_dir = Path(config["paths"]["processed_dir"])
    ensure_dir(processed_dir)

    all_rows = []

    json_files = sorted(raw_dir.glob("*.json"))
    if not json_files:
        logger.warning(f"No raw JSON files found in {raw_dir}")
        return

    for fp in json_files:
        logger.info(f"Transforming raw file: {fp}")
        with fp.open("r", encoding="utf-8") as f:
            raw = json.load(f)

        region_code = raw.get("region_code")
        fetched_at = raw.get("fetched_at")

        if not region_code:
            # fallback from filename yt_trending_{REGION}_....
            parts = fp.stem.split("_")
            if len(parts) >= 3:
                region_code = parts[2]

        if fetched_at:
            try:
                trending_capture_ts = datetime.fromisoformat(fetched_at.replace("Z", "+00:00"))
            except Exception:
                trending_capture_ts = datetime.fromtimestamp(fp.stat().st_mtime, tz=timezone.utc)
        else:
            trending_capture_ts = datetime.fromtimestamp(fp.stat().st_mtime, tz=timezone.utc)

        for item in raw.get("items", []):
            snippet = item.get("snippet", {})
            stats = item.get("statistics", {})
            content = item.get("contentDetails", {})

            duration_iso = content.get("duration")
            duration_seconds = parse_iso8601_duration_to_seconds(duration_iso)

            tags = snippet.get("tags", [])
            if isinstance(tags, list):
                tags_str = ", ".join(tags)
            else:
                tags_str = ""

            row = {
                "video_id": item.get("id"),
                "region_code": region_code,
                "title": snippet.get("title"),
                "channel_id": snippet.get("channelId"),
                "channel_title": snippet.get("channelTitle"),
                "category_id": snippet.get("categoryId"),
                "published_at": snippet.get("publishedAt"),
                "view_count": int(stats.get("viewCount", 0) or 0),
                "like_count": int(stats.get("likeCount", 0) or 0),
                "comment_count": int(stats.get("commentCount", 0) or 0),
                "duration_seconds": duration_seconds,
                "tags": tags_str,
                "trending_capture_ts": trending_capture_ts,
            }
            all_rows.append(row)

    if not all_rows:
        logger.warning("No rows built from raw data.")
        return

    df = pd.DataFrame(all_rows)

    # Make sure types are correct
    if "trending_capture_ts" in df.columns:
        df["trending_capture_ts"] = pd.to_datetime(df["trending_capture_ts"], utc=True)
    if "published_at" in df.columns:
        df["published_at"] = pd.to_datetime(df["published_at"], errors="coerce")

    for col in ["view_count", "like_count", "comment_count", "duration_seconds"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)

    # Trending position per snapshot (region + capture time) by views
    if {"region_code", "trending_capture_ts", "view_count"}.issubset(df.columns):
        df = df.sort_values(
            ["region_code", "trending_capture_ts", "view_count"],
            ascending=[True, True, False],
        )
        df["trending_position"] = (
            df.groupby(["region_code", "trending_capture_ts"]).cumcount() + 1
        )

    processed_path = processed_dir / "trending_videos.parquet"
    df.to_parquet(processed_path, index=False)
    logger.info(f"Saved processed data to {processed_path}")


if __name__ == "__main__":
    main()