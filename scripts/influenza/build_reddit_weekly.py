"""Build shareable Sunday-start Reddit weekly counts from a local post-level export.

The raw scraped Reddit export is intentionally treated as a local input and should
not be committed to the shareable repository.

Expected input columns:
    post_id
    created_utc   # Unix seconds, UTC

Output columns:
    week_start
    raw_query_match_rows
    unique_posts
"""

from __future__ import annotations

from pathlib import Path
import argparse
import pandas as pd


def sunday_start(created_utc: pd.Series) -> pd.Series:
    """Map Unix-second UTC timestamps to the Sunday beginning each week.

    pandas weekday numbering is Monday=0 ... Sunday=6, so
    (weekday + 1) % 7 gives the number of days to subtract:
      Sunday  -> 0
      Monday  -> 1
      Saturday-> 6
    """
    dt = (
        pd.to_datetime(created_utc, unit="s", utc=True)
        .dt.tz_convert(None)
        .dt.normalize()
    )
    return dt - pd.to_timedelta((dt.dt.weekday + 1) % 7, unit="D")


def run_sanity_tests() -> None:
    """Verify the critical Sunday-start boundary behavior."""
    dates = pd.to_datetime(
        [
            "2026-02-08 12:00:00+00:00",  # Sunday
            "2026-02-09 12:00:00+00:00",  # Monday
            "2026-02-14 12:00:00+00:00",  # Saturday
        ],
        utc=True,
    )
    unix_seconds = pd.Series(dates.astype("int64") // 10**9)
    got = sunday_start(unix_seconds).dt.strftime("%Y-%m-%d").tolist()
    expected = ["2026-02-08", "2026-02-08", "2026-02-08"]
    assert got == expected, f"Sunday-start sanity test failed: got {got}, expected {expected}"


def build_weekly(input_csv: str | Path, output_csv: str | Path) -> pd.DataFrame:
    """Create continuous Sunday-start raw-row and unique-post weekly counts."""
    input_csv = Path(input_csv)
    output_csv = Path(output_csv)

    df = pd.read_csv(input_csv)
    required = {"post_id", "created_utc"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required input columns: {sorted(missing)}")

    if df["post_id"].isna().any():
        raise ValueError("post_id contains missing values; resolve before deduplication")
    if df["created_utc"].isna().any():
        raise ValueError("created_utc contains missing values; resolve before aggregation")

    df = df.copy()
    df["week_start"] = sunday_start(df["created_utc"])

    # Unique-post analysis deduplicates before weekly aggregation.
    unique_posts = df.drop_duplicates(subset=["post_id"], keep="first")

    raw_counts = (
        df.groupby("week_start")
        .size()
        .rename("raw_query_match_rows")
    )
    unique_counts = (
        unique_posts.groupby("week_start")
        .size()
        .rename("unique_posts")
    )

    start = df["week_start"].min()
    end = df["week_start"].max()
    weekly = pd.DataFrame({"week_start": pd.date_range(start, end, freq="7D")})
    weekly = weekly.merge(raw_counts, on="week_start", how="left")
    weekly = weekly.merge(unique_counts, on="week_start", how="left")

    count_cols = ["raw_query_match_rows", "unique_posts"]
    weekly[count_cols] = weekly[count_cols].fillna(0).astype(int)

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    weekly.to_csv(output_csv, index=False, date_format="%Y-%m-%d")
    return weekly


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build corrected Sunday-start Reddit weekly counts from a local post-level CSV."
    )
    parser.add_argument(
        "input_csv",
        nargs="?",
        help="Local raw post-level CSV. Do not commit this file to the shareable repository.",
    )
    parser.add_argument(
        "--output",
        default="data/processed/influenza/Reddit_Weekly_Corrected_V3.csv",
        help="Processed weekly output path.",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run Sunday/Monday/Saturday sanity tests and exit unless input_csv is also provided.",
    )
    args = parser.parse_args()

    run_sanity_tests()
    if args.self_test:
        print("Sunday-start sanity tests passed.")

    if args.input_csv:
        result = build_weekly(args.input_csv, args.output)
        print(f"Wrote {len(result)} weekly rows to {args.output}")
    elif not args.self_test:
        parser.error("input_csv is required unless --self-test is used")


if __name__ == "__main__":
    main()
