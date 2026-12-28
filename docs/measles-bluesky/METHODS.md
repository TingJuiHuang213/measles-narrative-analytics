# Methods and reproducibility — Bluesky research extension

## Source data, unit and calendar

These are the methods of the already delivered December 26–28 updates. No scientific results have been recomputed or replaced. Collection used query `measles`, latest sort, 100 records per request, cursor pagination, daily UTC windows. The requested 2025 dates are 2025-01-05 through 2025-12-06 (336 windows); 2026 collection dates are 2026-09-01 through 2026-12-21 (112 windows). A completed window is a successful query run, not complete historical recall. 2025 reported hit totals exceeded within-day retrieved unique counts on 333/336 dates; diagnostics are not recall estimates. Comparable hit-total diagnostics were not recorded in 2026.

Deduplicate by URI; use UTC record.createdAt, excluding missing/invalid or out-of-window timestamps. 444 retrieved 2025 records and one 2026 record were outside the specified creation window. Assign each calendar date to its Sunday-start week: date minus (weekday + 1) mod 7 days. Primary counts use case-insensitive standalone word `measles`; this is keyword attention, not clinical or semantic classification. The exact-body sensitivity counts unique exact text strings (or hashes locally) within a week, not semantic deduplication. English-tagged means a primary language subtag en; PA mention means Pennsylvania or Philadelphia as a standalone word, not residence or location.

## Aligned comparison

2025: 48 Sunday-start weeks, Jan 5–Nov 30 inclusive as week starts. Prior recovered 2025 weekly baseline and later CDC snapshot are both preserved; 20 matched weekly counts differ (totals 1,758 versus 1,935), both peak Mar 30. The 2025 baseline is not verified as exact published dataset. 2026: prior 14 matched full weeks, Sep 6–Dec 6 inclusive as week starts; Dec 13 excluded because prior CDC week was treated as potentially incomplete. No missing weeks imputed. Additional comparison is the 13 approximately calendar-matched weeks (Sep 7–Nov 30, 2025 vs Sep 6–Nov 29, 2026) and early 2025 Feb 2–Apr 6. Google Trends normalization is period-specific. No equal-population or cross-year raw-volume interpretation.

Descriptive Pearson and Spearman level correlations, first-difference Pearson, peak separations and lag-grid results are retained. Positive peak separation indicates X peaked earlier, not confirmed predictive value. Different lag-grid maxima are observed across periods. These are descriptive analyses, not forecasts.

## Content investigation

The original 2026 corpus remains unchanged. Fixed nonexclusive regex cues mark surface indications of experience, questions, outbreak updates, attribution, interpretation, reaction, institutional/political discussion and source links, plus topic terms. They are not verified clinical facts, unique intentions or novel information. Cue shares overlap. Exploratory TF-IDF unigrams/bigrams on distinct normalized English-tagged literal texts (50,111 distinct texts, 49,800 nonzero vectors; 8,381 features), MiniBatchKMeans with eight clusters, seed 417, batch 2048, n_init 5, max_iter 100. 52,892 English literal records assigned, 719 English records unassigned. Names are exploratory; C8 is diffuse. The sample AI judgments are separate, not corpus-wide labels. See the included codebook and summary; record-level labels and sample records are omitted from public release. Limited human review covers only 20 of 64 pilot items: 8 PA, 8 Nov11–13 and 4 Nov14. One reviewer, no second review, no adjudication, no positive example for experience or genuine question in paired labels. Exact matches and Jaccard estimate agreement on this subset, not classification accuracy.

The matched 2026 table retains prior API and literal counts and content features. Three fixed analysis windows: all 14 weeks; excluding Nov15; excluding Nov8 and Nov15. First differences only across consecutive weeks; no differences bridged across exclusions. Partial correlations residualize against US Google Trends. Leave-one-week-out OLS compares GT-only with GT plus signal; additional prior-case sensitivity uses retrospective prior CDC values, not known-at-time case counts. The reported errors are retrospective contemporaneous reconstructions, not forecasts; unsupervised features were fitted on all observed text. Small sample, influential peaks, multiple comparisons and retrospective feature inspection prevent a stable predictive claim.

## Reproduce selected calculations (authorized local inputs only)

Use Python 3.10+, pandas, scipy, numpy, scikit-learn (content run used 1.8.0), threadpoolctl, matplotlib. Scripts are unchanged copies of the previously delivered analysis code. Set paths from the repository root. Do not place raw inputs, generated private samples, record-level labels, full model vocabulary, or working outputs within a Git checkout. The release contains selected aggregates, not independently downloadable raw data. Keep outputs outside the repo.

```bash
D=data/processed/measles-bluesky
S=scripts/measles-bluesky
python "$S/baseline-2026/build_bluesky_weekly.py" \
  --posts /secure/path/bluesky_measles.jsonl \
  --log /secure/path/collection_log.jsonl \
  --baseline "$D/baseline-2026/baseline_2026_aligned.csv" \
  --out /secure/path/reproduced-2026
python "$S/comparison-2025-2026/compare_bluesky_years.py" \
  --zip2025 /secure/path/Bluesky_Measles_2025.zip \
  --baseline2025 "$D/comparison-2025-2026/inputs/2025_baseline.csv" \
  --cdc "$D/comparison-2025-2026/inputs/MeaslesCasesWeekly.csv" \
  --baseline2026 "$D/comparison-2025-2026/inputs/2026_prior_aligned_weekly.csv" \
  --out /secure/path/reproduced-comparison
python "$S/content-2026/content_analysis.py" \
  --posts /secure/path/Bluesky_Measles.zip \
  --baseline "$D/content-2026/inputs/2026_prior_aligned_weekly.csv" \
  --out /secure/path/reproduced-content
```

The private content script can emit additional outputs not suitable for public distribution. Never use --private-dir within the repository. The human-review scorer is retained for authorized collaborators with the frozen pilot and manual inputs; public release does not contain those inputs and cannot independently reproduce record-level agreement. Published aggregate summaries are unchanged. Plot scripts read tables from their own directory: copy scripts and their aggregate inputs into separate temporary working directories before running; do not overwrite existing reports. The prior plots are included without regenerating them.

Run only unit tests (from the repository root):
```bash
(cd scripts/measles-bluesky/baseline-2026 && python -m unittest -v test_week_start)
(cd scripts/measles-bluesky/comparison-2025-2026 && python -m unittest -v test_week_start)
(cd scripts/measles-bluesky/content-2026 && python -m unittest -v test_content_analysis)
```

Calendar alignment, query coverage limits, geographic limitations, raw-vs-differentiated definitions and CDC vintage discrepancy remain explicit. No new source, result, or analysis is supplied for the missing 2026 Reddit cell. No generalization to forecast readiness.

The content-stage inputs also preserve the previously checked public-source event ledger (`source_timeline.csv`), event-window aggregate metrics, publication-window aggregate counts and date-audit summary. Publication dates and epidemiological event dates are distinct; exact official release times were not always recovered. The source ledger is copied from the earlier report, not newly independently verified for this release. No hourly/post-level evidence or raw source logs are distributed.
