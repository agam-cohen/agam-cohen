# US Flight Delays 2024 - when, from where, and which airline is most reliable?

Visual analytics final project, course 237.1.4962 (Dr. Peter Bak). Team: Agam Cohen, Roni London.

* **Live dashboard:** https://analytics-project.streamlit.app/
* **Code:** https://github.com/agam-cohen/agam-cohen/tree/main/analytics-project
* **Final report:** [docs/final-report.md](docs/final-report.md) · [PDF](docs/final-report.pdf)
* **Verification:** [docs/verification-summary.md](docs/verification-summary.md)

All 7,079,061 US domestic flights of 2024 (BTS On-Time Performance, with aircraft tail numbers), linked into
aircraft rotations to measure how a delay propagates through a plane's day (the "snowball effect"), plus hourly
ASOS weather for the 10 busiest airports.

## Views

| View | Question |
|---|---|
| Snowball effect | Does one late flight make the same plane's next flights late? How much does ground time absorb? |
| Airline reliability | Which airline is reliable, and does the ranking depend on the measure? |
| When to fly | Which hour / weekday / month / airline / airport is riskiest? |
| Causes | What are delays made of? Which choice changes the risk most? Does weather matter? |
| Airports & routes | Where do delays start? Which airline is best on my route? |
| Unusual days | Which days of 2024 broke the system? |
| Compare A vs B | Verification: any claim re-checked on a second slice with the same scales |

Every chart header states its task (action → target · why a chart), n, what was excluded and why, the aggregation
unit, the normalisation or threshold in force, and which filters do not apply to it. The active filters of slice A
are listed under the KPIs.

## View state, sharing and verification

* Filters, the view and selections (highlighted airline, heatmap cell, calendar day, example aircraft, route) live
  in the URL. **🔗 Copy link** reproduces the exact view; **↺ Reset view** returns to defaults. Every URL field is
  validated (an edited or stale link falls back to the default), and values the app picks automatically are not
  written into the link.
* **Compare A vs B**: slice A = sidebar filters, slice B = its own filters; both slices are described with their n.
* **Analytical episodes** (sidebar toggle): 9 episodes in `data/episodes.json` (question, expectation, observed
  numbers, interpretation, alternative explanations, uncertainty) with **▶ Reproduce this view**.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

The app only needs `data/agg/` (≈9 MB, in the repo).

## Reproduce the data from scratch

```bash
# 1. download the 12 monthly zips of 2024 (Reporting Carrier On-Time Performance, PREZIP) from
#    https://www.transtats.bts.gov/ and hourly ASOS data for ATL DFW ORD DEN CLT LAX PHX LAS MCO LGA from
#    https://mesonet.agron.iastate.edu/request/download.phtml (saved as asos.csv) into one folder
python pipeline/build_data.py <folder>   # -> data/work/flights_2024.pkl (7.08 M cleaned rows; not in git)
python pipeline/make_tables.py           # -> data/agg/*.csv.gz (additive tables read by the app)
python scripts/build_episodes.py         # -> data/episodes.json (numbers recomputed from data/agg)
python scripts/data_audit.py             # -> docs/data-audit.md + docs/img/audit_*.png (needs data/work)
```

## Checks

```bash
python scripts/verify_numbers.py         # recompute every number cited in the report -> docs/verification-numbers.md
python tests/smoke_views.py all          # every view in 6 modes, offline (Streamlit/Plotly stubbed)
python tests/test_episodes.py            # Reproduce -> exact state for all 9 episodes (every state field)
python scripts/precheck.py               # files, JSON, compilation, placeholders, secrets, links
```

## 10× stress test

```bash
python scripts/scale_10x.py              # writes data/stress/*_x10.csv.gz (every table x10; not in git)
python scripts/benchmark_10x.py          # times the views' data work at 1x / 10x -> docs/benchmark-10x.md
```

In the app: sidebar toggle **10× stress test**. Every view then reads 10 replicas of every aggregate table
(5,983,646 rows instead of 600,611; rates unchanged, counts ×10, badges tagged "×10 synthetic counts"); the
sidebar footer shows the server render time of the last run. What this does not test (70.8 M raw rows through the
pipeline) is listed in `docs/benchmark-10x.md`.

## Report figures

`docs/img/capture_spec.json` (URL, crop, annotations per figure) → `scripts/capture_screens.py` (Playwright) →
`docs/img/raw/` → `scripts/annotate_screens.py` → `docs/img/report/` → `scripts/report_pdf.py`. See
[docs/screenshots.md](docs/screenshots.md).

## Docs

* [docs/data-audit.md](docs/data-audit.md) - sources, schema, types, missing values, distributions, populations
* [docs/design-space.md](docs/design-space.md) - alternatives per view, labelling rules, revision history
* [docs/benchmark-10x.md](docs/benchmark-10x.md) - scalability test and what remains unverified
* [docs/verification-numbers.md](docs/verification-numbers.md) - every cited number, recomputed
* [docs/verification-summary.md](docs/verification-summary.md) - audit fixes and open manual items
* [docs/usability-notes.md](docs/usability-notes.md) - observation protocol and session template
* [docs/ai-usage-log.md](docs/ai-usage-log.md) - AI use
* [docs/screenshots.md](docs/screenshots.md) - how the report figures are captured

## Repository layout

```
app.py                  Streamlit entry point (filters, URL state, navigation, 10x, episodes)
dashboard/              data.py (tables, slices, rates) · state.py (URL state) · theme.py (palette, helpers) · views.py
pipeline/               build_data.py (clean + aircraft rotations + weather) · make_tables.py (additive tables)
scripts/                episodes, audit, verification, 10x, screenshots, report PDF, precheck
tests/                  offline smoke test of all views; episode round-trip test
data/agg/               aggregate tables read by the app        data/episodes.json   analytical episodes
docs/                   report (md + pdf), audit, design space, benchmark, verification, usability, AI log, images
```

## Data sources

* U.S. Department of Transportation, Bureau of Transportation Statistics - Reporting Carrier On-Time Performance, 2024.
* Iowa Environmental Mesonet (Iowa State University) - ASOS hourly observations, 2024.
