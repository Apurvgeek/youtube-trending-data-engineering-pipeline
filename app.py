import math
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

PARQUET_PATH = Path("data/processed/trending_videos.parquet")

# Basic YouTube category mapping (extend as needed)
YOUTUBE_CATEGORY_MAP = {
    1: "Film & Animation",
    2: "Autos & Vehicles",
    10: "Music",
    15: "Pets & Animals",
    17: "Sports",
    19: "Travel & Events",
    20: "Gaming",
    22: "People & Blogs",
    23: "Comedy",
    24: "Entertainment",
    25: "News & Politics",
    26: "Howto & Style",
    27: "Education",
    28: "Science & Technology",
}


def format_number_indian(n):
    """Format number using K for thousands and L for lakhs. Safe for NaN/None."""
    if n is None:
        return ""

    try:
        n = float(n)
    except Exception:
        return str(n)

    if math.isnan(n) or math.isinf(n):
        return ""

    abs_n = abs(n)
    if abs_n >= 100000:  # 1 lakh
        return f"{n / 100000:.1f}L"
    elif abs_n >= 1000:
        return f"{n / 1000:.1f}K"
    else:
        return f"{int(round(n)):,}"


def format_duration(seconds):
    """Convert seconds into H:MM:SS format."""
    try:
        seconds = int(seconds)
    except Exception:
        return ""
    if seconds < 0:
        return ""
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    if h > 0:
        return f"{h:d}:{m:02d}:{s:02d}"
    else:
        return f"{m:d}:{s:02d}"


@st.cache_data
def load_data():
    if not PARQUET_PATH.exists():
        return None

    df = pd.read_parquet(PARQUET_PATH)

    # Ensure datetime types
    if "trending_capture_ts" in df.columns:
        df["trending_capture_ts"] = pd.to_datetime(df["trending_capture_ts"], utc=True)
    if "published_at" in df.columns:
        df["published_at"] = pd.to_datetime(df["published_at"], errors="coerce")

    # Category name
    if "category_id" in df.columns:
        df["category_id"] = pd.to_numeric(df["category_id"], errors="coerce")
        df["category_name"] = df["category_id"].map(YOUTUBE_CATEGORY_MAP).fillna(
            "Other/Unknown"
        )
    else:
        df["category_name"] = "Unknown"

    # Numeric counts
    for col in ["view_count", "like_count", "comment_count", "duration_seconds"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    # Engagement score (likes + comments per 1K views)
    df["engagement_score"] = 0.0
    if "view_count" in df.columns:
        mask_valid = df["view_count"] > 0
        df.loc[mask_valid, "engagement_score"] = (
            (df.loc[mask_valid, "like_count"] + df.loc[mask_valid, "comment_count"])
            / df.loc[mask_valid, "view_count"]
            * 1000.0
        )

    # YouTube URL
    if "video_id" in df.columns:
        df["youtube_url"] = "https://www.youtube.com/watch?v=" + df["video_id"].astype(
            str
        )

    return df


def main():
    st.set_page_config(
        page_title="YouTube Trending Analytics",
        page_icon="🎬",
        layout="wide",
    )

    st.title("🎬 YouTube Trending Analytics Dashboard")
    st.markdown(
        """
        **End-to-end data engineering project**:

        - **Extract**: YouTube Data API v3 (trending videos)
        - **Transform**: Python + pandas → Parquet (with metadata)
        - **Load**: DuckDB warehouse
        - **Visualize**: Streamlit + Altair

        Use the filters on the left to explore **regions, categories, channels, engagement, and trends over time**.
        """
    )

    df = load_data()
    if df is None:
        st.error(
            "No processed data found.\n\n"
            "Please run the pipeline first (locally or via Docker) so that "
            "`data/processed/trending_videos.parquet` is created."
        )
        st.stop()

    # ======================
    # Sidebar - Filters
    # ======================
    st.sidebar.header("Filters")

    # Region filter
    regions = sorted(df["region_code"].dropna().unique())
    selected_regions = st.sidebar.multiselect(
        "Region(s)", options=regions, default=regions
    )
    filtered = df[df["region_code"].isin(selected_regions)]

    # Category filter
    categories = sorted(filtered["category_name"].dropna().unique())
    selected_categories = st.sidebar.multiselect(
        "Category", options=categories, default=categories
    )
    filtered = filtered[filtered["category_name"].isin(selected_categories)]

    # Date filter (trending capture)
    if "trending_capture_ts" in filtered.columns and not filtered.empty:
        min_date = filtered["trending_capture_ts"].min().date()
        max_date = filtered["trending_capture_ts"].max().date()
        date_range = st.sidebar.date_input(
            "Trending capture date range",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
        )
        if isinstance(date_range, tuple) and len(date_range) == 2:
            start, end = date_range
            filtered = filtered[
                (filtered["trending_capture_ts"].dt.date >= start)
                & (filtered["trending_capture_ts"].dt.date <= end)
            ]

    # Min views filter
    if "view_count" in filtered.columns and not filtered.empty:
        min_views = int(filtered["view_count"].min())
        max_views = int(filtered["view_count"].max())
        selected_min_views = st.sidebar.slider(
            "Minimum views", min_value=min_views, max_value=max_views, value=min_views
        )
        filtered = filtered[filtered["view_count"] >= selected_min_views]

    # Simple search by channel or title
    search_text = st.sidebar.text_input(
        "Search in title / channel",
        value="",
        placeholder="e.g. cricket, music, vlog, channel name",
    )
    if search_text:
        s = search_text.lower()
        filtered = filtered[
            filtered["title"].str.lower().str.contains(s, na=False)
            | filtered["channel_title"].str.lower().str.contains(s, na=False)
        ]

    if filtered.empty:
        st.warning("No data after applying filters. Try relaxing the filters.")
        st.stop()

    # Duplicate handling
    st.sidebar.markdown("---")
    st.sidebar.subheader("Duplicate Handling")

    dedupe_mode = st.sidebar.selectbox(
        "Multiple rows for same video:",
        [
            "Show all snapshots",
            "Keep latest per video (any region)",
            "Keep latest per video per region",
        ],
    )

    if "trending_capture_ts" in filtered.columns:
        filtered = filtered.sort_values("trending_capture_ts")

    if dedupe_mode == "Keep latest per video (any region)":
        filtered = filtered.drop_duplicates(subset=["video_id"], keep="last")
    elif dedupe_mode == "Keep latest per video per region":
        if "region_code" in filtered.columns:
            filtered = filtered.drop_duplicates(
                subset=["video_id", "region_code"], keep="last"
            )

    if filtered.empty:
        st.warning("No data after deduplication. Try a different mode or filter.")
        st.stop()

    # ======================
    # KPIs
    # ======================
    total_videos = len(filtered)
    total_views = filtered["view_count"].sum()
    total_likes = filtered["like_count"].sum()
    total_comments = filtered["comment_count"].sum()
    avg_views = total_views / total_videos if total_videos > 0 else 0
    avg_engagement = (
        filtered["engagement_score"].mean() if total_videos > 0 else 0
    )  # per 1K views

    kpi1, kpi2, kpi3, kpi4, kpi5 = st.columns(5)
    kpi1.metric("Trending Records", f"{total_videos:,}")
    kpi2.metric("Total Views", format_number_indian(total_views))
    kpi3.metric("Total Likes", format_number_indian(total_likes))
    kpi4.metric("Total Comments", format_number_indian(total_comments))
    kpi5.metric("Avg Views / Video", format_number_indian(avg_views))

    kpi6, kpi7 = st.columns(2)
    kpi6.metric(
        "Avg Engagement (likes+comments per 1K views)",
        f"{avg_engagement:.2f}",
    )
    if "region_code" in filtered.columns:
        region_counts = filtered["region_code"].value_counts()
        top_region = region_counts.index[0]
        kpi7.metric(
            "Most Frequent Region (current filter)",
            f"{top_region} ({region_counts.iloc[0]} videos)",
        )

    st.markdown("---")

    # ======================
    # Row 1: Time series + category bar
    # ======================
    row1_col1, row1_col2 = st.columns(2)

    # Views over time by region
    if "trending_capture_ts" in filtered.columns:
        row1_col1.subheader("📈 Views Over Time by Region")

        ts_df = (
            filtered.assign(date=filtered["trending_capture_ts"].dt.date)
            .groupby(["date", "region_code"])["view_count"]
            .sum()
            .reset_index()
        )

        if not ts_df.empty:
            line_chart = (
                alt.Chart(ts_df)
                .mark_line(point=True)
                .encode(
                    x=alt.X("date:T", title="Date"),
                    y=alt.Y("view_count:Q", title="Total Views"),
                    color=alt.Color("region_code:N", title="Region"),
                    tooltip=["date:T", "region_code:N", "view_count:Q"],
                )
                .properties(height=300)
            )
            row1_col1.altair_chart(line_chart, use_container_width=True)
        else:
            row1_col1.info("Not enough data to plot views over time.")
    else:
        row1_col1.info("No trending_capture_ts field available for time-series.")

    # Views by category
    row1_col2.subheader("🎭 Views by Category")

    cat_df = (
        filtered.groupby("category_name")["view_count"]
        .sum()
        .sort_values(ascending=False)
        .reset_index()
    )
    if not cat_df.empty:
        cat_df["views_formatted"] = cat_df["view_count"].apply(format_number_indian)
        bar_chart = (
            alt.Chart(cat_df)
            .mark_bar()
            .encode(
                x=alt.X("view_count:Q", title="Total Views"),
                y=alt.Y("category_name:N", sort="-x", title="Category"),
                tooltip=["category_name:N", "views_formatted:N"],
            )
            .properties(height=300)
        )
        row1_col2.altair_chart(bar_chart, use_container_width=True)
    else:
        row1_col2.info("No category data available.")

    st.markdown("---")

    # ======================
    # Emerging categories (simple prediction)
    # ======================
    st.subheader("🔥 Emerging Categories (last 7 days trend)")

    if "trending_capture_ts" in filtered.columns:
        trend_df = (
            filtered.assign(date=filtered["trending_capture_ts"].dt.normalize())
            .groupby(["date", "category_name"])["view_count"]
            .sum()
            .reset_index()
        )
        if not trend_df.empty:
            last_date = trend_df["date"].max()
            window_days = 7
            start_date = last_date - pd.Timedelta(days=window_days)
            recent_trend = trend_df[trend_df["date"] >= start_date].copy()

            def compute_slope(group: pd.DataFrame) -> float:
                group_sorted = group.sort_values("date")
                first = group_sorted["view_count"].iloc[0]
                last = group_sorted["view_count"].iloc[-1]
                days = max(
                    (group_sorted["date"].iloc[-1] - group_sorted["date"].iloc[0])
                    .days,
                    1,
                )
                return (last - first) / days

            slopes = (
                recent_trend.groupby("category_name")
                .apply(compute_slope)
                .reset_index(name="views_change_per_day")
            )

            emerging = slopes.sort_values(
                "views_change_per_day", ascending=False
            ).head(5)
            emerging["trend_per_day (K/L)"] = emerging["views_change_per_day"].apply(
                format_number_indian
            )

            st.dataframe(
                emerging[["category_name", "trend_per_day (K/L)"]],
                use_container_width=True,
            )
        else:
            st.info("Not enough time-series data to detect emerging categories.")
    else:
        st.info("Trending capture timestamps not available for trend analysis.")

    st.markdown("---")

    # ======================
    # Row 2: Top channels + scatter
    # ======================
    row2_col1, row2_col2 = st.columns(2)

    # Top channels
    row2_col1.subheader("📺 Top Channels (Filtered Data)")
    metric_option = row2_col1.selectbox(
        "Ranking metric:",
        ["Views", "Likes", "Comments", "Engagement Score (per 1K views)"],
        index=0,
    )

    metric_map = {
        "Views": "view_count",
        "Likes": "like_count",
        "Comments": "comment_count",
        "Engagement Score (per 1K views)": "engagement_score",
    }
    metric_col = metric_map[metric_option]

    channel_agg = (
        filtered.groupby("channel_title", dropna=True)[metric_col]
        .sum()
        .sort_values(ascending=False)
        .head(10)
        .reset_index()
    )

    if not channel_agg.empty:
        if metric_col != "engagement_score":
            channel_agg["metric_formatted"] = channel_agg[metric_col].apply(
                format_number_indian
            )
        else:
            channel_agg["metric_formatted"] = channel_agg[metric_col].map(
                lambda x: f"{x:.2f}"
            )

        c_chart = (
            alt.Chart(channel_agg)
            .mark_bar()
            .encode(
                x=alt.X(f"{metric_col}:Q", title=metric_option),
                y=alt.Y("channel_title:N", sort="-x", title="Channel"),
                tooltip=["channel_title:N", "metric_formatted:N"],
            )
            .properties(height=350)
        )
        row2_col1.altair_chart(c_chart, use_container_width=True)
    else:
        row2_col1.info("No channel-level data to display.")

    # Scatter: views vs likes
    row2_col2.subheader("📊 Views vs Likes (Bubble = Comments)")

    scatter_df = filtered.copy()
    if not scatter_df.empty:
        sample_df = scatter_df.sample(min(len(scatter_df), 1000), random_state=42)
        scatter_chart = (
            alt.Chart(sample_df)
            .mark_circle(opacity=0.7)
            .encode(
                x=alt.X("view_count:Q", title="Views", scale=alt.Scale(type="log")),
                y=alt.Y("like_count:Q", title="Likes", scale=alt.Scale(type="log")),
                size=alt.Size(
                    "comment_count:Q",
                    title="Comments",
                    scale=alt.Scale(range=[10, 500]),
                ),
                color=alt.Color("region_code:N", title="Region"),
                tooltip=[
                    "title:N",
                    "channel_title:N",
                    "region_code:N",
                    "view_count:Q",
                    "like_count:Q",
                    "comment_count:Q",
                ],
            )
            .properties(height=350)
        )
        row2_col2.altair_chart(scatter_chart, use_container_width=True)
    else:
        row2_col2.info("Not enough data for scatter plot.")

    st.markdown("---")

    # ======================
    # Row 3: Distribution + Channel drilldown
    # ======================
    row3_col1, row3_col2 = st.columns(2)

    # Distribution of views
    row3_col1.subheader("📦 Distribution of Views (log scale)")

    dist_df = filtered[filtered["view_count"] > 0].copy()
    if not dist_df.empty:
        dist_df["log_views"] = dist_df["view_count"].map(lambda x: math.log10(x))
        hist = (
            alt.Chart(dist_df)
            .mark_bar()
            .encode(
                x=alt.X("log_views:Q", bin=True, title="log10(Views)"),
                y=alt.Y("count():Q", title="Number of videos"),
                tooltip=["count():Q"],
            )
            .properties(height=300)
        )
        row3_col1.altair_chart(hist, use_container_width=True)
    else:
        row3_col1.info("Not enough view data to show distribution.")

    # Channel drilldown
    row3_col2.subheader("🔍 Channel Drilldown")

    channels = sorted(filtered["channel_title"].dropna().unique())
    selected_channel = row3_col2.selectbox(
        "Select a channel", options=["(None)"] + channels
    )

    if selected_channel != "(None)":
        ch_df = filtered[filtered["channel_title"] == selected_channel].copy()
        if not ch_df.empty:
            row3_col2.markdown(
                f"**{selected_channel}** – {len(ch_df)} trending records in current filter."
            )
            ch_df = ch_df.sort_values("view_count", ascending=False)
            preview_cols = [
                "title",
                "region_code",
                "category_name",
                "view_count",
                "like_count",
                "comment_count",
                "duration_seconds",
                "engagement_score",
                "trending_position",
                "youtube_url",
            ]
            preview_cols = [c for c in preview_cols if c in ch_df.columns]
            preview = ch_df[preview_cols].copy()

            for col in ["view_count", "like_count", "comment_count"]:
                if col in preview.columns:
                    preview[col] = preview[col].apply(format_number_indian)
            if "duration_seconds" in preview.columns:
                preview["duration"] = preview["duration_seconds"].apply(format_duration)
                preview.drop(columns=["duration_seconds"], inplace=True)
            if "engagement_score" in preview.columns:
                preview["engagement_score"] = preview["engagement_score"].map(
                    lambda x: f"{x:.2f}"
                )
            if "youtube_url" in preview.columns:
                preview["youtube_url"] = preview["youtube_url"].apply(
                    lambda x: f"[Open video]({x})"
                )
            row3_col2.dataframe(preview, use_container_width=True, height=300)
        else:
            row3_col2.info("No data for this channel with current filters.")

    st.markdown("---")

    # ======================
    # Top videos + download
    # ======================
    st.subheader("🏆 Top 10 Videos by Views (Current Filter)")

    top_videos = filtered.sort_values("view_count", ascending=False).head(10).copy()

    if not top_videos.empty:
        display_cols = [
            "title",
            "channel_title",
            "region_code",
            "category_name",
            "view_count",
            "like_count",
            "comment_count",
            "duration_seconds",
            "engagement_score",
            "trending_position",
            "youtube_url",
        ]
        display_cols = [c for c in display_cols if c in top_videos.columns]

        top_videos_display = top_videos[display_cols].copy()
        for col in ["view_count", "like_count", "comment_count"]:
            if col in top_videos_display.columns:
                top_videos_display[col] = top_videos_display[col].apply(
                    format_number_indian
                )
        if "duration_seconds" in top_videos_display.columns:
            top_videos_display["duration"] = top_videos_display[
                "duration_seconds"
            ].apply(format_duration)
            top_videos_display.drop(columns=["duration_seconds"], inplace=True)
        if "engagement_score" in top_videos_display.columns:
            top_videos_display["engagement_score"] = top_videos_display[
                "engagement_score"
            ].map(lambda x: f"{x:.2f}")
        if "youtube_url" in top_videos_display.columns:
            top_videos_display["youtube_url"] = top_videos_display["youtube_url"].apply(
                lambda x: f"[Open video]({x})"
            )

        st.dataframe(top_videos_display, use_container_width=True, height=400)
    else:
        st.info("No videos available for current filter.")

    # Download filtered data
    st.markdown("### ⬇️ Download Filtered Data")
    csv_data = filtered.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download filtered data as CSV",
        data=csv_data,
        file_name="youtube_trending_filtered.csv",
        mime="text/csv",
    )


if __name__ == "__main__":
    main()