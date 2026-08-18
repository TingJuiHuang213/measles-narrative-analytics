# Measles Narrative Analytics

A data collection and narrative-analysis pipeline for studying measles-related public discourse across online platforms and comparing social-media activity with weekly public-health signals.

This repository consolidates the data collection, preprocessing, aggregation, and exploratory analysis code developed for measles narrative analytics work at Innov8AI.

## Project Overview

The project organizes the workflow into three main stages:

1. **Data Collection** — collect measles-related public content from Reddit, YouTube, and Facebook.
2. **Preprocessing** — clean, merge, and aggregate collected data into analysis-ready datasets.
3. **Analysis** — examine temporal patterns and narrative structure using weekly trend analysis, TF-IDF, clustering, surge extraction, and word-cloud-based exploration.

The repository also includes processed weekly datasets used for comparison with external public-health and media signals.

## Repository Structure

```text
measles-narrative-analytics/
├── data/
│   └── processed/
│       ├── SM_raw_flu_expanded_weekly.csv
│       ├── SM_raw_measles_GA_weekly.csv
│       └── SM_raw_measles_weekly.csv
│
├── src/
│   ├── collection/
│   │   ├── facebook_measles_public_search.py
│   │   ├── reddit_measles_backscrape.py
│   │   ├── scraper_main.py
│   │   ├── scraper.py
│   │   └── youtube_scraper.py
│   │
│   ├── preprocessing/
│   │   ├── clean_reddit_csv.py
│   │   ├── make_weekly_measles.py
│   │   ├── merge_all_reddit_csv.py
│   │   └── merge_cleaned_with_measles.py
│   │
│   └── analysis/
│       ├── analyze_mom_trends.py
│       ├── analyze_typology.py
│       ├── analyze_weekly_wordcloud.py
│       ├── cluster_label_summary.py
│       ├── extract_surge_posts.py
│       ├── wordcloud_by_cluster.py
│       └── wordcloud_overall.py
│
├── figures/
├── docs/
├── requirements.txt
├── CITATION.cff
└── README.md
```

## Data Collection

The collection layer contains scripts for retrieving public measles-related content from multiple online sources.

### Reddit

The Reddit pipeline supports keyword-based collection and historical/back-scraping of posts and associated metadata.

Relevant scripts:

- `scraper.py`
- `scraper_main.py`
- `reddit_measles_backscrape.py`

### YouTube

`youtube_scraper.py` collects YouTube content associated with configured search terms for downstream narrative analysis.

### Facebook

`facebook_measles_public_search.py` supports collection of publicly accessible Facebook search results related to measles.

Credentials, API keys, local configuration files, and raw scraped data are intentionally excluded from version control.

## Preprocessing

The preprocessing layer transforms collected data into consistent analysis-ready datasets.

Key operations include:

- cleaning Reddit exports;
- combining multiple collection outputs;
- merging cleaned social-media records with measles-related data;
- aggregating observations into weekly time series.

Relevant scripts:

- `clean_reddit_csv.py`
- `merge_all_reddit_csv.py`
- `merge_cleaned_with_measles.py`
- `make_weekly_measles.py`

Processed weekly datasets are stored under `data/processed/`.

## Narrative and Temporal Analysis

The analysis layer supports exploratory investigation of how online narratives change over time.

The workflow includes:

- weekly trend analysis;
- month-over-month pattern analysis;
- TF-IDF feature extraction;
- K-means clustering;
- silhouette-based cluster evaluation;
- cluster-level narrative summaries;
- surge-period post extraction;
- overall and cluster-specific word clouds.

Relevant scripts are located under `src/analysis/`.

These analyses provide a structured way to examine changes in discussion volume and narrative composition alongside external epidemiological and media signals.

## Processed Data

The repository currently contains weekly processed datasets including:

- `SM_raw_measles_weekly.csv`
- `SM_raw_measles_GA_weekly.csv`
- `SM_raw_flu_expanded_weekly.csv`

These files provide compact analysis inputs without requiring the repository to distribute the full underlying raw scraped datasets.

## Installation

Create a Python environment and install the required dependencies:

```bash
pip install -r requirements.txt
```

Major dependencies include:

- pandas
- NumPy
- Matplotlib
- scikit-learn
- Selenium
- PRAW
- Requests
- python-dotenv
- tqdm
- WordCloud

## Configuration and Data Access

Some collection scripts depend on external APIs, credentials, browser automation, or local configuration files.

For security and privacy, credentials and local configuration files are not included in this repository. Raw scraped datasets are also excluded from version control.

Users wishing to rerun data collection must provide their own authorized credentials and configuration.

## Research Context

This repository documents code and analysis developed as part of work on social-media narrative analytics for public-health surveillance.

The broader research investigated whether changes in online discourse could provide useful complementary signals for understanding emerging disease activity and public-health narratives.

Related work contributed to:

> **A Lightweight Narrative-Analytics Framework for Early Outbreak Detection: Evidence from a Yearlong Measles Case Study**

Accepted for publication in the Proceedings of the 2026 International Conference on Medical and Health Informatics (ICMHI 2026); currently in press.

## Notes

This repository is intended primarily as a technical record of the data-engineering and analytical workflow. Raw platform data, credentials, and private configuration files are intentionally excluded.