# Influenza Narrative-Signature Analysis

## V3: February Extension, Reporting Timeline, and Reproducibility Update

This repository contains the reproducible, shareable artifacts for the Version 3 influenza narrative-signature update. V3 is a **scoped extension of the August 20 Version 2 analysis**. It preserves the V2 definitions, corrected methodology, results terminology, and limitations, and extends the matched CDC FluView window through 2026 W8.

### V3 scope

The V3 follow-up addresses three items:

1. Extend CDC FluView through February 2026 and compare the February Reddit increase with CDC activity.
2. Separate CDC **epidemiological/surveillance week** from the date the corresponding FluView information became public.
3. Make the workflow traceable from source data through cleaning/deduplication, weekly aggregation, analysis, and figures.

V3 does not add new diseases, forecasting models, or other analyses outside this scope.

## Authoritative V2/V3 relationship

V2 remains the authoritative baseline for methodology and interpretation. Before extending the analysis, the V3 rebuild reproduced the V2 W40-W5 unique-Reddit/CDC result to reported precision:

- Pearson `r = 0.789`
- Spearman `rho = 0.940`

The V3 extension through W8 reports:

- Pearson `r = 0.652`
- Spearman `rho = 0.876`
- lead/lag maximum at `lag = -1` under the unchanged convention that **positive lag means the digital signal leads CDC**

Thus, the extended data continue to support **seasonal coupling rather than a stable predictive social-media lead**.

## February 2026 update

Corrected, deduplicated Reddit unique-post counts:

| CDC week | W5 | W6 | W7 | W8 |
|---|---:|---:|---:|---:|
| Unique Reddit posts | 49 | 70 | 62 | 55 |

CDC FluView percent positive:

| CDC week | W5 | W6 | W7 | W8 |
|---|---:|---:|---:|---:|
| Percent positive | 18.6% | 19.8% | 17.9% | 15.8% |

Both series reach their **February local maximum in W6** and decline afterward. Reddit discussion remains substantial in W7-W8, so diagnosis/treatment/recovery/post-infection discussion remains a plausible interpretation, but it is **suggestive rather than causal**.

## Critical weekly aggregation rule

Reddit timestamps are interpreted in UTC and aggregated into **Sunday-start weeks**. The corrected rule is:

```python
week_start = date - pd.to_timedelta((date.dt.weekday + 1) % 7, unit="D")
```

The modulo is essential. Without it, Sunday observations can be shifted seven days backward.

The repository script includes explicit sanity checks:

- Sunday -> same Sunday
- Monday -> previous Sunday
- Saturday -> previous Sunday

See [`METHODS.md`](METHODS.md) and [`scripts/influenza/build_reddit_weekly.py`](../../scripts/influenza/build_reddit_weekly.py).

## Shareable processed outputs

Place the two existing processed CSVs at:

```text
data/processed/influenza/Reddit_Weekly_Corrected_V3.csv
data/processed/influenza/CDC_W40_W8_V3.csv
```

These processed outputs are appropriate for the repository. The raw scraped Reddit export is intentionally excluded.

## CDC timing

CDC laboratory surveillance is aligned by **epidemiological week**. Public FluView release dates are stored as a separate **public-information timeline**. The W40-W8 release mapping was verified from official weekly FluView pages; delays are not constant, especially around holidays. Therefore the CDC series is **not mechanically shifted by a fixed publication delay**.

## Repository layout

```text
docs/
  influenza-v3/
    README.md
    METHODS.md
scripts/
  influenza/
    build_reddit_weekly.py
data/
  processed/
    influenza/
      Reddit_Weekly_Corrected_V3.csv
      CDC_W40_W8_V3.csv
.gitignore  # merge safety rules only if needed
```

## Privacy and redistribution

Do **not** commit:

- raw scraped Reddit text
- Reddit usernames
- credentials
- API keys
- `.env` files
- passwords or secrets
- `.venv` / virtual environments
- unrelated datasets

The processed weekly Reddit counts and CDC table are sufficient to expose the shareable analysis outputs without redistributing scraped social-media content.

## Limitations

- Reddit query composition differs across earlier 2025 and later 2025-26 collection periods, limiting strong cross-season interpretation.
- February narrative categories are overlapping rule-based descriptive triage, not a definitive topic model.
- CDC surveillance values are preliminary and may be revised.
- Retrospective correlation and lag maxima do not establish causal direction or prospective forecasting value.
- Diagnosis/treatment/recovery/post-infection discussion is a plausible interpretation, not a demonstrated causal mechanism.
