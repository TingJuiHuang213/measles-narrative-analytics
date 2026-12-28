# Measles I / II — Bluesky narrative analytics (2025–2026)

Research extension, 28 December 2026. This directory documents the previously delivered Bluesky research updates, separate from the original measles study and influenza V3. The package contains selected aggregate outputs and analytical code, not a new scientific analysis or a manuscript.

## Study scope and results

| Study period | Bluesky | Reddit |
|---|---|---|
| Measles I (2025) | Historical comparison completed: 336 requested daily windows, 321,020 distinct retrieved URIs; 320,576 in-range, 256,354 literal measles matches. | Original study; existing repository and published study remain unchanged. |
| Measles II (2026) | Initial baseline and content investigation completed: 112 requested daily windows, 80,802 unique retrieved records; 80,801 in-range, 63,638 literal matches. | No authorized current-period dataset obtained; missing, not zero. |

Both sets use a literal, case-insensitive standalone measles match on unique Bluesky URIs, UTC creation dates and Sunday-start weeks. Direct posts and replies are included; repost-only activity is not measured. The 2025 analysis uses 48 full weeks from Jan 5 through Dec 6; the 2026 matched comparison uses 14 full weeks from Sep 6 through Dec 12. Data acquisition and analysis windows are distinct. The available 2026 CDC week beginning Dec 13 was excluded from the paired comparison, as in the prior report.

The observed 2025 Bluesky and US Google Trends peaks both fell in the week beginning Feb 23, with the CDC case peak on Mar 30 (both retained CDC vintages). In 2026 both Bluesky and US Trends peaked in the week beginning Nov 15, and the CDC case peak fell on Nov 29. These are descriptive retrospective peak separations, not validated warning periods. Correlations depend on the period, definition and CDC vintage. The 2025 recovered baseline is not verified to be the exact published paper input.

The Measles II content extension examines fixed surface cues, exploratory TF-IDF clusters and a separate AI-coded pilot. Its limited human review covers 20 of 64 pilot records (first 20 sequential records, not a representative sample): 10/20 exact AI–human label-set matches and 3/20 cue–human matches, mean AI–human set Jaccard 0.7858. One reviewer, no adjudicated gold standard, 44 not reviewed; no positive experience/question examples in the paired labels. Agreement is not classifier accuracy. Results do not establish a stable incremental predictive signal over search interest. All analyses remain retrospective; no causal or prospective prediction claim.

The original influenza V3 conclusion remains unchanged: broadly contemporaneous February timing, seasonal coupling, and no reproducible predictive lead. No new Reddit, RedNote or influenza analysis is included.

## Data and supporting analysis

- [2026 baseline aggregates](../../data/processed/measles-bluesky/baseline-2026/)
- [2025–2026 matched comparison aggregates](../../data/processed/measles-bluesky/comparison-2025-2026/)
- [2026 content and limited human-review summaries](../../data/processed/measles-bluesky/content-2026/)
- [Analysis scripts and tests](../../scripts/measles-bluesky/)
- [Methods and limitations](METHODS.md)
- [Figures](figures/)

Public release candidate contains only selected aggregate tables, figures, documentation and scripts. No original post text, post identifiers, author handles, raw logs, private classification worksheet, record-level annotations, credentials or manuscript PDF. Source data access and reuse are subject to applicable platform, provider and research permissions. Data and figures are attributed below; no blanket redistribution license is asserted. Private inputs must be retained securely outside the repository.

## Attribution

- Bluesky public search results, via authenticated `app.bsky.feed.searchPosts`, gathered December 2026; see methods for coverage limits. [Bluesky Terms](https://bsky.social/about/support/tos).
- Google Trends (https://www.google.com/trends), previously exported weekly normalized search interest, independently normalized by study period. [Reuse and attribution guidance](https://support.google.com/trends/answer/4365538).
- US CDC measles surveillance, two retained 2025 snapshots and prior 2026 weekly baseline; [CDC measles data](https://www.cdc.gov/measles/data-research/index.html). Epidemiological data are retrospective snapshots, not known-at-time reports.
- Original project analysis remains separately documented in the repository; see repository citation file and original measles materials.

Release requires confirmation of applicable data usage rights and collaborator approval. Do not interpret a missing Reddit cell as absence of activity.
