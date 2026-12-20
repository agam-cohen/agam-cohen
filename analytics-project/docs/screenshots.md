# Report screenshots: how they are made

All figures in the report are screenshots of the **live** dashboard (https://analytics-project.streamlit.app/).
They are reproducible: every figure's view is encoded in its URL, and cropping/annotation is scripted.

| Step | File | What it does |
|---|---|---|
| 1. View state | `docs/img/capture_spec.json` | per figure: the URL that reopens the exact view (filters, view, selection), the section to scroll to, the crop box, and the annotations |
| 2. Raw capture | `scripts/capture_screens.py` → `docs/img/raw/*.jpg` | headless Chromium (Playwright), 1400 × 900 viewport, overlays hidden, sidebar collapsed, section scrolled to the top, saved 1280 px wide |
| 3. Figures | `scripts/annotate_screens.py` → `docs/img/report/*.png` | crop, ×2 upscale, outlined shapes and boxed labels placed in empty areas (never over data) |
| 4. Report | `scripts/report_pdf.py` | `docs/final-report.md` → `docs/final-report.pdf` |

```bash
pip install playwright && playwright install chromium   # once
python scripts/capture_screens.py                         # all figures (or --only 04_reliability_scatter)
python scripts/annotate_screens.py
python scripts/report_pdf.py
```

## Manual checklist (if Playwright is not available)

1. Open each figure's URL from `capture_spec.json` in a desktop browser at about 1400 × 900.
2. Hide the floating **Manage app** button (owner view only) and collapse the sidebar, except for `00_overview` and
   `16_stress_10x` (sidebar visible).
3. Scroll the section named in the spec to the top; wait until every chart has rendered (no grey placeholders).
4. Save a viewport screenshot as `docs/img/raw/<figure>.jpg`, resized to 1280 px wide.
5. Run `python scripts/annotate_screens.py` and check each image: annotations must sit in empty space and the crop
   must include the section title, its badges and the whole chart.

## Provenance of the committed captures

The raw captures in `docs/img/raw/` were taken on 20 Dec 2026 from the live app (commit `7a57dce` or later) in a
desktop browser following the checklist above. `capture_screens.py` automates the same steps; it was written for
re-captures and has not been run from this repository's build environment (no Playwright and no access to the app
host there).

## Still to capture manually

* External user-observation session(s): screenshots of the participant's path (see `docs/usability-notes.md`).
