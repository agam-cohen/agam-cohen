# US Flight Delays 2024 - when, from where, and which airline is most reliable?

Visual analytics final project, course 237.1.4962 (Dr. Peter Bak).
Team: Agam Cohen, Roni London.

* **Live dashboard:** https://analytics-project.streamlit.app/
* **Code:** https://github.com/agam-cohen/agam-cohen/tree/main/analytics-project
* **Final report:** [docs/final-report.md](docs/final-report.md) · [PDF](docs/final-report.pdf)

All 7,079,061 US domestic flights of 2024 (BTS On-Time Performance, with aircraft tail numbers), linked into
aircraft rotations to measure how a delay propagates through a plane's day (the "snowball effect"), plus hourly
ASOS weather for the 10 busiest airports.

## Views

| View | Question |
|---|---|
| Snowball effect | Does one late flight make the same plane's next flights late? How much does ground time absorb? |
| Airline reliability | Which airline is reliable, and does the ranking depend on the measure? |
| When to fly | Which hour / weekday / month / airport is riskiest? |
| Causes | What are delays made of? Which choice changes the risk most? Does weather matter? |
| Airports & routes | Where do delays start? Which airline is best on my route? |
| Unusual days | Which days of 2024 broke the system? |
| Compare A vs B | Verification: any claim re-checked on a second slice with the same scales |

Every chart shows its sample size (n), what was excluded and the aggregation unit; every view states its task
(action → target) and why a chart is needed.

## View state, sharing and verification

* All filters, the view and chart selections are stored in the URL query string - **🔗 Copy link** reproduces the
  exact view; **↺ Reset view** returns to defaults.
* **Compare A vs B**: slice A = sidebar filters, slice B = its own filters; KPI table with B − A, hour profile,
  snowball profile and cause composition on shared axes.
* **Analytical episodes** (sidebar toggle): 9 recorded episodes (`data/episodes.json`) with question, expectation,
  observed numbers, interpretation, alternative explanations, uncertainty and a **Reproduce this view** button.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

The app only needs `data/agg/` (≈9 MB, in the repo).

## Reproduce the data from scratch

```bash
# 1. download the 12 monthly zips of 2024 from https://www.transtats.bts.gov/ (Reporting Carrier On-Time Performance,
#    PREZIP) and hourly ASOS data for ATL DFW ORD DEN CLT LAX PHX LAS MCO LGA from
#    https://mesonet.agron.iastate.edu/request/download.phtml (save as asos.csv) into one folder
python pipeline/build_data.py <folder>      # -> data/work/flights_2024.pkl (cleaned, 7.08 M rows; not in git)
python pipeline/make_tables.py              # -> data/agg/*.csv.gz (additive aggregate tables used by the app)
python scripts/build_episodes.py            # -> data/episodes.json (numbers recomputed from data/agg)
python scripts/data_audit.py                # -> docs/data-audit.md + docs/img/audit_*.png
```

## 10× stress test

```bash
python scripts/scale_10x.py                 # writes data/stress/cube_x10.csv.gz (3.8 M rows, 70.8 M flights)
python scripts/benchmark_10x.py             # times the views' data work at 1x / 10x -> docs/benchmark-10x.md
```

In the app: sidebar toggle **10× stress test**; the sidebar footer shows render time, rows in memory and active rows.

## Pre-submission check

```bash
python scripts/precheck.py                  # files, JSON, compilation, placeholders, links
```

## Docs

* [docs/data-audit.md](docs/data-audit.md) - sources, schema, types, missing values, distributions
* [docs/design-space.md](docs/design-space.md) - alternatives per view and the revision history
* [docs/benchmark-10x.md](docs/benchmark-10x.md) - scalability test
* [docs/usability-notes.md](docs/usability-notes.md) - observation protocol and session template
* [docs/ai-usage-log.md](docs/ai-usage-log.md) - AI use

## Data sources

* U.S. Department of Transportation, Bureau of Transportation Statistics - Reporting Carrier On-Time Performance, 2024.
* Iowa Environmental Mesonet (Iowa State University) - ASOS hourly observations, 2024.
