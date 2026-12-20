"""Pre-submission checklist. Exit code 1 if a required check fails.

Checks: required files, episodes JSON schema, Python compilation, data tables, report numbers
(scripts/verify_numbers.py), report figures present, open placeholders in docs, secrets, and (unless --offline)
that the live app and repo links answer. With --full also runs the offline test suites in tests/.
Usage:  python scripts/precheck.py [--offline] [--full]
"""
from __future__ import annotations

import json
import py_compile
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ["README.md", "app.py", "requirements.txt", "dashboard/state.py", "dashboard/views.py", "dashboard/data.py",
            "dashboard/theme.py", "data/episodes.json", "pipeline/build_data.py", "pipeline/make_tables.py",
            "scripts/scale_10x.py", "scripts/benchmark_10x.py", "scripts/build_episodes.py", "scripts/data_audit.py",
            "scripts/verify_numbers.py", "scripts/capture_screens.py", "scripts/annotate_screens.py",
            "scripts/report_pdf.py", "tests/smoke_views.py", "tests/test_episodes.py",
            "docs/data-audit.md", "docs/design-space.md", "docs/benchmark-10x.md", "docs/ai-usage-log.md",
            "docs/usability-notes.md", "docs/final-report.md", "docs/final-report.pdf", "docs/screenshots.md",
            "docs/verification-numbers.md", "docs/verification-summary.md", "docs/img/capture_spec.json"]
TABLES = ["cube", "routes", "daily", "legs", "propagation", "first_vs_rest", "weather", "aircraft_days"]
LINKS = ["https://analytics-project.streamlit.app/", "https://github.com/agam-cohen/agam-cohen/tree/main/analytics-project"]
EP_KEYS = {"id", "question", "expectation", "observed", "interpretation", "alternatives", "uncertainty", "state"}
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "", required: bool = True) -> None:
    results.append((name, ok or not required, detail if ok else ("FAIL " if required else "WARN ") + detail))


def main() -> None:
    offline = "--offline" in sys.argv
    missing = [f for f in REQUIRED if not (ROOT / f).exists()]
    check("Required files", not missing, ", ".join(missing) or f"{len(REQUIRED)} present")
    check("Aggregate tables", all((ROOT / "data/agg" / f"{t}.csv.gz").exists() for t in TABLES), "data/agg")
    try:
        eps = json.loads((ROOT / "data/episodes.json").read_text(encoding="utf-8"))
        bad = [e.get("id", "?") for e in eps if not EP_KEYS <= set(e) or not isinstance(e["state"], dict)]
        check("Episodes JSON", not bad and len(eps) > 0, f"{len(eps)} episodes" + (f", bad: {bad}" if bad else ""))
    except Exception as ex:  # noqa: BLE001
        check("Episodes JSON", False, str(ex))
    errs = []
    for p in list(ROOT.glob("*.py")) + list(ROOT.glob("dashboard/*.py")) + list(ROOT.glob("scripts/*.py")) + \
            list(ROOT.glob("pipeline/*.py")):
        try:
            py_compile.compile(str(p), doraise=True)
        except py_compile.PyCompileError as ex:
            errs.append(f"{p.name}: {ex.msg}")
    check("Python compiles", not errs, "; ".join(errs) or "all files")
    import subprocess
    vr = subprocess.run([sys.executable, "-W", "ignore", str(ROOT / "scripts" / "verify_numbers.py")],
                        capture_output=True, text=True)
    check("Report numbers = data (verify_numbers.py)", vr.returncode == 0, (vr.stdout.strip().splitlines() or ["?"])[-1])
    figs = set(re.findall(r"\(img/report/([^)]+)\)", (ROOT / "docs/final-report.md").read_text(encoding="utf-8")))
    missing_f = [f for f in figs if not (ROOT / "docs/img/report" / f).exists()]
    check("Report figures present", not missing_f, ", ".join(missing_f) or f"{len(figs)} figures")
    if "--full" in sys.argv:
        for t in ["tests/smoke_views.py", "tests/test_episodes.py"]:
            args = [sys.executable, "-W", "ignore", str(ROOT / t)] + (["all"] if "smoke" in t else [])
            tr = subprocess.run(args, capture_output=True, text=True)
            check(f"Test {t}", tr.returncode == 0, (tr.stdout.strip().splitlines() or ["?"])[-1])
    ph = []
    for p in list(ROOT.glob("docs/*.md")) + [ROOT / "README.md"]:
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"PLACEHOLDER|TODO|TBD|<!-- TEAM|\[למלא|\[להשלמה|To be completed", line):
                ph.append(f"{p.name}:{i}")
    check("Open placeholders (fill before submitting)", not ph, ", ".join(ph) or "none", required=False)
    secrets = [p.name for p in ROOT.rglob("*") if p.is_file() and p.suffix in {".py", ".md", ".json", ".toml"}
               and re.search(r"(password|passwd|api[_-]?key|secret)\s*[:=]\s*\S{6,}", p.read_text(errors="ignore"), re.I)]
    check("No secrets in files", not secrets, ", ".join(secrets) or "none")
    if not offline:
        for u in LINKS:
            try:
                code = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "precheck"}), timeout=20).status
                check(f"Link {u}", code < 400, f"HTTP {code}")
            except Exception as ex:  # noqa: BLE001
                check(f"Link {u}", False, str(ex)[:80], required=False)
    print("\nPRE-SUBMISSION CHECK\n")
    for n, ok, d in results:
        print(f"[{'x' if ok and not d.startswith('WARN') else ' '}] {n}: {d}")
    print("\nFinal step after all boxes are ticked:  git tag final-submission && git push origin final-submission")
    sys.exit(0 if all(ok for _, ok, _ in results) else 1)


if __name__ == "__main__":
    main()
