import csv
from datetime import datetime, timezone, timedelta
from collections import defaultdict

INFILE = "output_measles/posts.csv"
OUTFILE = "SM_raw_measles_weekly.csv"

def week_start_date(ts):
    dt = datetime.fromtimestamp(float(ts), tz=timezone.utc)
    dt = dt.replace(hour=0, minute=0, second=0, microsecond=0)

    # Sunday as week start
    days_since_sun = (dt.weekday() + 1) % 7
    week_start = dt - timedelta(days=days_since_sun)

    return week_start.strftime("%Y-%m-%d")

counts = defaultdict(int)

with open(INFILE, "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)

    for row in reader:
        ws = week_start_date(row["created_utc"])
        counts[ws] += 1

weeks = sorted(counts.items())

with open(OUTFILE, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["week_start_date", "SM_raw_measles"])

    for w in weeks:
        writer.writerow(w)

print("Wrote:", OUTFILE, f"({len(weeks)} weeks)")
