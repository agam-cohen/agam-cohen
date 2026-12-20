# Design space, alternatives and revisions

Each view answers one question from the report. For every view: the task (action → target), the chosen idiom,
alternatives that were considered, and why they lost. The second part records real revisions made during the
project, with the trigger for each change.

## 1. Snowball effect - "Does one late flight make the same plane's next flights late?"

| | |
|---|---|
| Task | Discover a trend along an ordered sequence (aircraft rotation) |
| Chosen | Line + markers: % late (or mean delay) by n-th flight of the day; split by *how late the first flight was* or by airline; animated build-up (Play / slider) |
| Encoding | position (x = order, y = rate), colour hue = group (Okabe-Ito), direct n in tooltip |
| Alternatives | (a) Sankey of on-time→late transitions between legs: shows flows but hides the rate trend and becomes unreadable beyond 4 legs. (b) Bar chart per leg: same information, weaker sense of progression. (c) Scatter of previous arrival delay vs next departure delay (5.2 M points): over-plotted; binned version kept as the heatmap below. |
| Second chart | Heatmap previous-landing delay × scheduled ground time → % next departure late or minutes absorbed. Alternative: small multiples of lines per buffer bin (7 panels) - rejected as heavier to scan. |
| Third chart | Gantt "one airplane, one day" (scheduled vs actual bars). Grounds the aggregate in a concrete case. |

## 2. Airline reliability - "Which airline is reliable, and does it depend on the measure?"

| | |
|---|---|
| Task | Compare entities on several quantitative attributes; detect rank changes |
| Chosen | Bubble scatter (x / y / colour selectable, size = flights, click to highlight) + slope chart of two rankings |
| Alternatives | (a) Sorted bar per measure (4 bar charts): easy, but rank disagreement must be found by eye across charts. (b) Parallel coordinates for 5 measures: powerful, but hard for novices. (c) Table with conditional formatting: precise but no pattern. The slope chart is a reduced parallel-coordinates plot with only the two axes the user picks. |

## 3. When to fly - "When is the risk highest?"

| | |
|---|---|
| Task | Locate extremes over hour × second dimension |
| Chosen | Heatmap (Cividis), rows switchable (weekday / month / airline / airport), click a cell for exact numbers and the best airline in that cell |
| Alternatives | Line chart per weekday (7 lines - spaghetti); polar/radial clock (cyclic but angle comparison is less accurate than position). |

## 4. Causes - "What are delays made of / which choice matters most / does weather matter?"

| | |
|---|---|
| Task | Part-to-whole composition; compare ranges; correlate |
| Chosen | Stacked bars (share / minutes per flight / hours) split by a selectable dimension; dumbbell of best-to-worst value per factor; bubble chart of weather frequency (log x) vs risk |
| Alternatives | Pie/donut per group (angle comparison across 24 groups is not possible); streamgraph over hour (aesthetic, but baseline wiggle hides shares). |

## 5. Airports & routes - "Where do delays start / which airline on my route?"

| | |
|---|---|
| Chosen | Proportional-symbol map of the 40 busiest airports (colour = measure, size = flights); route planner bar chart with route-average reference |
| Alternatives | Choropleth by state (airports ≠ states, misleading area weighting); flow map of 300 routes (cluttered). |

## 6. Unusual days - "Which days broke the system?"

| | |
|---|---|
| Chosen | Calendar heatmap (week × weekday), colour = % cancelled / % late / z-score per airline; click a day → airline comparison for that day |
| Alternatives | Daily line chart (366 points): outliers visible but weekday rhythm lost. |

## 7. Comparator A vs B (verification)

Every claim can be re-checked on another slice (period, airline, airport, weekday, hour) with the same scales:
KPI table with B − A, hour profile, snowball profile and cause composition, A in blue and B in orange.

## Colour

Okabe-Ito categorical palette (validated with a CVD simulator script: adjacent-pair ΔE ≥ 8 under protan/deutan/tritan;
orange and sky blue have low contrast on white, so every series also has a legend or direct label and tooltips).
Sequential scales use Cividis (perceptually uniform, readable with colour-vision deficiency). Diverging (z-score
calendar) uses blue–grey–vermillion with a neutral midpoint.

## Real revisions (chronological)

| # | Version | Change | Trigger |
|---|---|---|---|
| 1 | v1 | Hebrew dashboard built on an 8,837-flight Kaggle sample | first prototype |
| 2 | v2 | Data replaced by all 7.08 M BTS flights of 2024 + ASOS weather | sample had no tail numbers, so the snowball could only be tested at day level (ρ = 0.07, inconclusive) |
| 3 | v2 | Plotly frame animation of the snowball replaced by a Play button that redraws the chart step by step | user feedback: "the interactive snowball shows nothing" - frames did not render on Streamlit Cloud |
| 4 | v3 | Whole UI in English; one view per report question; airline and weekday filters | user feedback |
| 5 | v3 | Gantt chart fixed (`DataFrame.tail` attribute clash with the column `tail`) | user feedback: "A day in the life of one airplane shows nothing" |
| 6 | v4 | Fewer, richer charts: each chart has several interaction types (axis choice, measure choice, split, click highlight, tooltips); explanatory insight text removed so the chart must speak for itself | user feedback: "less cluttered, more interactive, no insight texts" |
| 7 | v4 | Palette switched to Okabe-Ito / Cividis | colour-blind accessibility requirement |
| 8 | v4 | Slope-chart axis range widened | airline names were clipped (seen on the live site) |
| 9 | v5 | Click handling switched to `point_index` / `curve_number`; transparent marker overlay on heatmaps; map made hover-only | clicks reran the app but highlighted nothing on Streamlit 1.68 (heatmaps and geo traces do not emit point selections) |
| 10 | v5 | Data tab removed from the app (moved to the report and docs/data-audit.md) | user decision |
| 11 | v5 | URL view state, copy link, reset, A/B comparator, n badges, task labels, 10× stress mode, episodes layer | course rubric |
