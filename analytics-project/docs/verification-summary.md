# Verification summary (pre-submission audit, 20 Dec 2026)

Scope: dashboard (`app.py`, `dashboard/`), episodes, docs and the final report, checked against the course rubric
for contradictions, visual occlusion and reproducibility. No data or user observations were invented; numbers come
from the scripts listed below.

## How it was verified

| Check | Command | Result |
|---|---|---|
| Every number cited in the report, recomputed from the data and found **next to its own label** in the report | `python scripts/verify_numbers.py` | 132 / 132 ([verification-numbers.md](verification-numbers.md)) |
| The checker catches errors | mutation test: old values put back into a copy of the report | 3 / 3 detected |
| All views, all modes, offline (stateful Streamlit/Plotly stub) | `python tests/smoke_views.py all` | default, click, narrow filters, 10×, URL restore, episodes: all pass |
| No URL drift: an untouched view writes nothing but its own name to the link | part of `smoke_views.py default` | pass for all 7 views, before and after visiting the others |
| Every episode's "Reproduce this view" restores the exact state, and its link decodes back to it | `python tests/test_episodes.py` | 9 / 9 episodes: 38 of the 39 state fields equal the episode state exactly; the 39th (example aircraft) is chosen automatically and not part of any episode |
| Label placement on the reliability scatter | offline geometry test, 20 axis combinations, default layout | 0 overlapping label pairs |
| Live site | every view opened on https://analytics-project.streamlit.app/ (1400 × 900) | renders; clicks, dropdown highlight, cell/day selection, reset, copy link, 10×, episodes work |

## Fixes

### Numbers and contradictions
* Report corrected: share of an aircraft's **2nd / 3rd / 5th** flight departing late = **18.2 % / 22.2 % / 29.1 %**
  (were 18.4 / 22.6 / 28.6, carried over from an earlier version); summer departures late in the comparator =
  **26.0 %** (was 25.9, misread from a screenshot). The 8+ value (29.0 %, n = 56,299) is now stated.
* The previous number check passed these because the same strings appeared elsewhere in the report; it now
  requires each value next to its label (anchored windows).
* Populations reconciled and stated in the report, the data audit and the chart badges: 7,079,061 flights;
  6,982,746 operated departures (snowball; all 20,152 flights without a tail number are cancelled ones);
  5,156,478 valid turns, of which 5,104,094 have both delays known (propagation heatmap; 52,384 excluded).
* Episode **E5** used arrival rates for airlines and departure rates for hours; it now uses the dashboard dumbbell's
  exact rule for all five factors. Episode **E7** described Dec–Feb but restored a Jan–Feb comparator; it now
  restores the season chart it describes.
* 10× banner said "every view" while only the hourly cube was scaled; now **every aggregate table** is replicated
  (600,611 → 5,983,646 rows; only the 500 example aircraft-days stay 1×), the banner states this, and every n badge
  is tagged "×10 synthetic counts". `scripts/scale_10x.py` and `scripts/benchmark_10x.py` cover all tables.
* Gantt day types now match their labels ("left 45+ min late" / "on time, ≤ 5 min late"). A sampling quirk in
  `pipeline/make_tables.py` (11 of 300 'late-start' examples actually start on time) is documented in the data
  audit; the dashboard classifies each example correctly.

### Badges, units, filters
* Every chart header: n; what was excluded and why; aggregation unit; normalisation / threshold in force; filters
  that do not apply to that table (e.g. hour filter on the weather table, airport/hour on rotations); 10× tag.
* Active filters of slice A listed under the KPIs; the comparator lists slice A and slice B with their n.
* Colour bars carry units in title and ticks; tick labels sit below their ticks (no collision with the title).

### Visual encodings and occlusion
* Reliability scatter: explicit axis bounds; airline labels placed by a deterministic greedy algorithm with leader
  lines (`theme.place_labels`); highlighted airline in bold dark orange.
* Map: labels only where no busier airport is within ~2.2°, placed on the free side (DCA below, SFO left); scroll
  zoom disabled on all charts.
* Selected heatmap cell and calendar day are outlined; route bars show value and n inside the bar, route average
  drawn below the bars with its value; day-comparison bars show values, legend on top; comparator legends below
  the chart titles; dumbbell labels show value and name.
* One-line "How to use" hints above charts (never inside the plot area).

### State and reproducibility
* All 39 URL fields validated (an edited or stale link falls back to the default instead of crashing).
* Values chosen automatically (example aircraft, route fallback) are not written into the link.
* Example-aircraft selection is part of the link.
* Clicks handled in callbacks with chart remount (a second click is no longer swallowed); dropdown alternative.
* Streamlit Cloud: changed dashboard modules are reloaded after a push (fixed an ImportError seen live).

### Screenshots and report
* All report figures re-captured from the live app after the fixes; crops and annotations are data
  (`docs/img/capture_spec.json`) applied by `scripts/annotate_screens.py`; annotations sit in empty areas.
* `scripts/capture_screens.py` (Playwright) automates re-capture; `docs/screenshots.md` has the manual checklist.
* PDF: Hebrew/English bidi fixed (number runs isolated left-to-right, e.g. "(96,315, 1.36%)"; Hebrew prefixes such
  as "ו-180" preserved); mixed English lists turned into tables; images embedded as 1600-px JPEG (2.8 MB PDF).
* README, data audit, design space (revisions 12–18), benchmark and AI log updated to the repository's current state.

## Measured, not recomputed
* Live render time (server, one run, shown in the sidebar): Causes view 0.52 s at 1×, 2.90 s at 10×; Snowball
  0.61 s at 10×. These vary between runs and with server load.
* Benchmark timings in `docs/benchmark-10x.md` are regenerated on each run of the script.

## Known limits (stated in the docs)
* Scatter label placement assumes the default plot size (~820 × 440 px plot area, wide layout); on much narrower
  screens labels can come closer together.
* The very first click on a chart in a freshly loaded page sometimes only focuses the chart; the dropdowns offer
  the same selections.
* `capture_screens.py` was not run from the build environment (no Playwright, no access to the app host there);
  the committed captures were taken from the live app with the same steps.

## Still to do manually before `git tag final-submission`
1. **External user observation**: run the sessions in `docs/usability-notes.md`, fill the two `[להשלמה]` blocks
   in the report (what each participant did, where they hesitated, time; implications for the design) and add a
   screenshot of a participant's path. Nothing has been written for these sessions.
2. Re-run `python scripts/report_pdf.py` after filling them, then `python scripts/precheck.py --full`.
3. Tag: `git tag final-submission && git push origin final-submission`.
