"""Re-capture the report screenshots from the live dashboard (headless Chromium via Playwright).

For every figure in docs/img/capture_spec.json: open its URL (the URL state reproduces the exact view), wait for
the charts, hide Streamlit Cloud overlays ("Manage app", toolbar, header), collapse the sidebar (except the
overview / stress-test figures), scroll the figure's section to the top, and save a viewport screenshot resized to
1280 px wide (the coordinate system of the spec) into docs/img/raw/. Then run scripts/annotate_screens.py.

Setup (once):  pip install playwright && playwright install chromium
Usage:         python scripts/capture_screens.py [--only 04_reliability_scatter,05_rank_slope] [--headed]

Note: the raw captures committed in docs/img/raw/ were taken from the live app with the same steps in a desktop
browser (1400x900 viewport). After a re-capture, check the crop boxes in the spec still frame each section.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs" / "img" / "capture_spec.json"
RAW = ROOT / "docs" / "img" / "raw"
KEEP_SIDEBAR = {"00_overview", "16_stress_10x", "16b_stress_10x_caption"}

PREP_JS = """(keep) => {
  document.querySelectorAll('button').forEach(b => { if ((b.innerText || '').trim() === 'Manage app') b.style.display = 'none'; });
  const f = document.querySelector('iframe'); const d = f ? f.contentDocument : document;
  const sb = d.querySelector('[data-testid="stSidebar"]');
  if (!keep && sb && sb.getAttribute('aria-expanded') !== 'false') {
    const b = d.querySelector('[data-testid="stSidebarCollapseButton"] button, [data-testid="stSidebarHeader"] button');
    if (b) b.click();
  }
  const s = d.createElement('style');
  s.textContent = '[data-testid="stToolbar"],[data-testid="stDecoration"]{display:none!important}'
                + '[data-testid="stHeader"]{background:transparent!important}';
  d.head.appendChild(s);
  return d.body.innerText.includes('Traceback') ? 'ERROR' : 'ok';
}"""
SCROLL_JS = """(q) => {
  const f = document.querySelector('iframe'); const d = f ? f.contentDocument : document;
  const el = [...d.querySelectorAll('div.q')].find(e => e.innerText.includes(q));
  if (el) el.scrollIntoView({block: 'start'});
  return !!el;
}"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--headed", action="store_true")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright  # imported here so --help works without Playwright
    from PIL import Image

    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    vw, vh = spec["viewport"]
    only = set(filter(None, a.only.split(",")))
    RAW.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not a.headed)
        page = browser.new_page(viewport={"width": vw, "height": vh})
        for name, fig in spec["figures"].items():
            if only and name not in only:
                continue
            page.goto(fig["url"], wait_until="networkidle")
            page.wait_for_timeout(6000)  # Streamlit renders after the websocket connects
            status = page.evaluate(PREP_JS, name in KEEP_SIDEBAR)
            if status != "ok":
                print(f"{name}: app shows an error - skipped")
                continue
            page.wait_for_timeout(1500)  # sidebar animation
            if fig.get("section"):
                if not page.evaluate(SCROLL_JS, fig["section"]):
                    print(f"{name}: section '{fig['section']}' not found")
            page.wait_for_timeout(800)
            tmp = RAW / f"{name}.png"
            page.screenshot(path=str(tmp))
            im = Image.open(tmp).convert("RGB")
            w = spec["screenshot_width"]
            im.resize((w, round(im.height * w / im.width)), Image.LANCZOS).save(RAW / f"{name}.jpg", quality=92)
            tmp.unlink()
            print(f"{name}: captured")
            time.sleep(0.5)
        browser.close()
    print("now run: python scripts/annotate_screens.py")


if __name__ == "__main__":
    main()
