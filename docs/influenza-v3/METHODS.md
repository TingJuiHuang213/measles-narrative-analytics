# Influenza Narrative Signature - V3 Methods

## 1. Scope and baseline

Version 3 is a scoped extension of the Version 2 influenza narrative-signature analysis. V2 remains the authoritative baseline for definitions, corrected methodology, figures/results terminology, and limitations. V3 extends CDC FluView through 2026 W8, evaluates the February Reddit increase relative to CDC activity, separates epidemiological time from public-information time, and documents the reproducible processing path.

No additional disease comparisons or forecasting models are introduced in this V3 finishing pass.

## 2. Authoritative Reddit source

The authoritative input for corrected Reddit aggregation is the post-level export:

```text
SM_raw_flu_expanded_2025-01-01_2026-02-28.csv
```

The raw file is used locally to derive processed weekly counts but should **not** be redistributed in the public/shareable repository when scraped-text redistribution or privacy rights are uncertain.

V3 audit quantities preserved from the verified analysis:

- 715 collected query-match rows
- 611 unique `post_id` values
- 104 duplicate query-match rows (14.5%)
- 233 unique posts from Feb. 2-28, 2026

## 3. Deduplication

Unique-post analyses deduplicate on:

```text
post_id
```

Deduplication occurs **before** computing the weekly unique-post series. Raw query-match row counts may also be retained as a separate processed quantity to quantify duplicate query matches.

## 4. UTC timestamp handling

`created_utc` is interpreted in UTC. Timestamps are normalized to calendar dates before the Sunday-start week is assigned.

The processing script expects `created_utc` in Unix seconds, matching the authoritative post-level export used for V3.

## 5. Corrected Sunday-start weekly aggregation

Weekly bins begin on Sunday. The corrected rule is:

```python
week_start = date - pd.to_timedelta((date.dt.weekday + 1) % 7, unit="D")
```

where pandas uses Monday = 0 through Sunday = 6.

The modulo is essential:

- Sunday: `(6 + 1) % 7 = 0` -> same Sunday
- Monday: `(0 + 1) % 7 = 1` -> previous Sunday
- Saturday: `(5 + 1) % 7 = 6` -> previous Sunday

The previously recovered expression without modulo shifted Sunday observations seven days backward. That week-boundary defect materially affected timing and therefore scientific interpretation.

The script includes an explicit sanity test for Sunday, Monday, and Saturday.

## 6. Weekly processed Reddit output

The shareable processed weekly table should be stored at:

```text
data/processed/influenza/Reddit_Weekly_Corrected_V3.csv
```

Minimum columns:

- `week_start`
- `raw_query_match_rows`
- `unique_posts`

The script constructs a continuous 7-day Sunday-start index between the first and last observed week and fills weeks with no collected rows as zero in the derived weekly count table.

## 7. CDC epidemiological alignment

CDC laboratory surveillance is aligned by **epidemiological/surveillance week**. The V2 historical FluView snapshot covering 2025 W40 through 2026 W5 is preserved for direct comparability with the report submitted to Andy.

V3 appends independently verified W6-W8 values rather than silently replacing the historical W40-W5 values with a later revised CDC snapshot.

The shareable CDC table should be stored at:

```text
data/processed/influenza/CDC_W40_W8_V3.csv
```

The processed CDC table includes the epidemiological-week dates, laboratory values, public-release dates, delay, official source, and verification note.

## 8. CDC public-information timeline

`PUBLIC_RELEASE_DATE` is stored separately from `EPI_WEEK_START` and `EPI_WEEK_END`.

This distinction represents two different timelines:

- **Epidemiological time:** the surveillance week to which CDC assigns the laboratory activity.
- **Public-information time:** when the corresponding FluView report became publicly available.

The W40-W8 release mapping was verified week-by-week using official CDC FluView weekly pages/archive. Release delays are not constant, including longer delays around holidays. Therefore V3 does **not** apply a universal fixed reporting shift to CDC and does not calculate a mechanically shifted second correlation.

## 9. V2 reproduction and V3 extension

Before extension, the V3 processing path reproduces the V2 W40-W5 unique-Reddit/CDC association to reported precision:

- Pearson `r = 0.789`
- Spearman `rho = 0.940`

For the extended W40-W8 window:

- Pearson `r = 0.652`
- p approximately `0.001007`
- Spearman `rho = 0.876`

The extended data weaken exact amplitude agreement while retaining strong seasonal/rank coupling.

## 10. Lead/lag convention

The convention is unchanged from V2:

> **Positive lag = digital signal leads CDC.**

The V3 unique-Reddit/CDC Pearson scan is:

| Lag | r |
|---:|---:|
| -4 | 0.478 |
| -3 | 0.547 |
| -2 | 0.657 |
| -1 | 0.707 |
| 0 | 0.652 |
| +1 | 0.512 |
| +2 | 0.377 |
| +3 | 0.337 |
| +4 | 0.314 |

The maximum remains at lag `-1`, meaning Reddit is approximately one week **later** than CDC at the retrospective correlation maximum, not earlier. This does not establish a reproducible predictive lead.

## 11. February interpretation

Corrected unique Reddit counts for W5-W8 are:

```text
49, 70, 62, 55
```

CDC percent positive for W5-W8 is:

```text
18.6%, 19.8%, 17.9%, 15.8%
```

Both series reach their February local maximum in W6 and decline afterward.

Evidence grading:

- **SUPPORTED:** the February Reddit surge is broadly contemporaneous with the secondary CDC rise.
- **SUGGESTIVE:** continued diagnosis/treatment/recovery/post-infection discussion may contribute to persistent Reddit activity in W7-W8.
- **UNRESOLVED:** the data do not establish a causal post-infection mechanism or prospective early-warning value.

## 12. Limitations

- Reddit query composition differs across earlier 2025 and later 2025-26 collection periods, limiting strong cross-season interpretation.
- Rule-based February narrative labels are overlapping descriptive triage rather than a definitive topic model.
- CDC surveillance data are preliminary and revisable.
- Retrospective correlation and lead/lag maxima do not establish causal direction or forecasting performance.
- Public-release timing is documented separately and is not used to manufacture a second correlation by applying a fixed shift.

## 13. Privacy, redistribution, and repository safety

The shareable repository should include the processed weekly outputs and reproducibility code, but should exclude:

- raw scraped Reddit text
- Reddit usernames
- credentials
- API keys
- `.env`
- passwords and secrets
- `.venv` or other virtual environments
- unrelated datasets

The reproducible flow is:

```text
local source data
-> cleaning / post_id deduplication
-> corrected Sunday-start weekly aggregation
-> epidemiological-week CDC alignment
-> analysis
-> figures / report
```
