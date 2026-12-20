# Flight Delays 2024 — When, From Where and With Which Airline?

Visual analytics course project (237.1.4962) · Agam Cohen & Roni London

An interactive Streamlit dashboard over **all 7,079,061 US domestic flights of 2024** (BTS),
with **every aircraft tracked by tail number** and **hourly weather** at the 10 busiest airports.

## Key findings
- **The snowball effect is real, and it travels through the aircraft.** An aircraft's first flight of the day departs 15+ min late 11.7% of the time; by its 7th flight that rises to 33.5%.
- If the plane **landed 15+ min late, its next departure is late 73% of the time** (vs. 11% after an on-time landing).
- **Ground time stops the snowball:** with under 45 min scheduled between landing and the next departure, over 90% of late arrivals stay late. With 90+ min, most of the delay is absorbed.
- First flight on time → 20% of the aircraft's later flights are late; first flight 1–3 h late → 67%.
- **Best departure hour: 06:00. Worst: 20:00.**
- Thunderstorms at the airport: 60% of departures late and 10% cancelled (vs. 22% / 1% in clear weather).
- July 19, 2024 (CrowdStrike outage): Delta cancelled 40–47% of its flights for four days.

## Run
```bash
pip install -r requirements.txt
streamlit run app.py
```
The dashboard reads only the summary tables in `data/agg/` (about 8 MB).

## Rebuild the data from scratch
1. Download the 12 monthly zips `On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2024_<m>.zip`
   from https://transtats.bts.gov/PREZIP/ into `data/raw/`.
2. Download the hourly weather (`asos.csv`) for ATL DFW ORD DEN CLT LAX PHX LAS MCO LGA, 2024, from the
   Iowa Environmental Mesonet ASOS service into `data/raw/`.
3. Run:
```bash
python pipeline/build_data.py   # clean + aircraft rotations + weather join  (~1 min, 7M rows)
python pipeline/make_tables.py  # additive summary tables -> data/agg/
```

## Structure
| Path | What it does |
|---|---|
| `pipeline/build_data.py` | Cleaning: cancelled/diverted handling, BTS cause columns only when reported, aircraft rotations (leg number, previous arrival delay, scheduled turn time), weather join in local time |
| `pipeline/make_tables.py` | Additive sums and counts per dimension, so every dashboard filter re-aggregates exactly |
| `app.py` | The dashboard (English, colour-blind-safe Okabe-Ito / Cividis palette): Snowball effect · Airline reliability · When to fly · Causes · Airports & routes (map + route planner) · Unusual days · Data. Sidebar filters (airline, airport, months, days of week, departure hour) apply everywhere; charts have measure/axis selectors and click interactions. |
| `data/agg/` | Summary tables used by the app |

## Data sources
- U.S. DOT Bureau of Transportation Statistics, *Reporting Carrier On-Time Performance (1987–present)*, Jan–Dec 2024.
- Iowa Environmental Mesonet, ASOS hourly observations (NOAA/FAA airport weather stations).
