"""Render docs/final-report.md to docs/final-report.pdf (Hebrew, right-to-left) via headless Chrome.

Usage:  python scripts/report_pdf.py   (needs: markdown, google-chrome or chromium)
"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
body { direction: rtl; font-family: 'Open Sans', 'DejaVu Sans', sans-serif; font-size: 11pt; line-height: 1.5; color: #1f2933; }
h1 { font-size: 21pt; text-align: center; margin: 8mm 0 6mm; color: #0b3d63; }
h2 { font-size: 15pt; color: #0b3d63; border-bottom: 2px solid #0072B2; padding-bottom: 2px; margin-top: 9mm; page-break-after: avoid; }
h3 { font-size: 12.5pt; color: #0b3d63; margin-top: 6mm; page-break-after: avoid; }
p, li { text-align: right; }
a { color: #0072B2; direction: ltr; unicode-bidi: embed; }
code { direction: ltr; unicode-bidi: embed; font-family: 'DejaVu Sans Mono', monospace; font-size: 9pt; background: #f1f4f7; padding: 0 3px; border-radius: 3px; }
img { display: block; width: 100%; margin: 3mm auto 1mm; border: 1px solid #d7dde3; page-break-inside: avoid; }
figure { margin: 0 0 4mm; page-break-inside: avoid; }
figcaption { font-size: 9pt; color: #52606d; text-align: center; }
table { border-collapse: collapse; margin: 3mm auto; font-size: 10pt; page-break-inside: avoid; }
th, td { border: 1px solid #c5ced8; padding: 3px 9px; text-align: center; }
th { background: #eef3f8; }
blockquote { border-right: 4px solid #E69F00; border-left: none; margin: 3mm 0; padding: 2mm 4mm; background: #fff7e6; }
hr { border: none; border-top: 1px solid #d7dde3; margin: 6mm 0; }
"""


# a leading sign counts only if it is not the hyphen of a Hebrew prefix (ב-30, ו-180, ל-2024)
NUM_RUN = re.compile(r"(?:(?<![\u0590-\u05FF])[\u2212\-+])?\d(?:[\d.,:%/×\u2212–→ ]|-(?=\d))*[\d%][A-Za-z×]*"
                     r"|(?:(?<![\u0590-\u05FF])[\u2212\-+])?\d[A-Za-z×]*")  # unit letters stay attached (9MB, 10×)


def isolate_numbers(html: str) -> str:
    """Hebrew (RTL) text with embedded numbers: wrap every number run (e.g. "96,315, 1.36%", "−2", "7.7%–32.1%",
    "19:00–20:00") in <bdi dir="ltr"> so the bidi algorithm cannot reorder its parts. Tags and <code>/<a> content
    are left alone."""
    out, depth_code = [], 0
    for part in re.split(r"(<[^>]+>)", html.replace("\u200e", "")):
        if part.startswith("<"):
            tag = part[1:].split()[0].strip("/>").lower() if len(part) > 2 else ""
            if tag in ("code", "a", "pre"):
                depth_code += -1 if part.startswith("</") else 1
            out.append(part)
        elif depth_code > 0 or not part.strip():
            out.append(part)
        else:
            out.append(NUM_RUN.sub(lambda m: f'<bdi dir="ltr">{m.group(0)}</bdi>', part))
    return "".join(out)


def main() -> None:
    md = (DOCS / "final-report.md").read_text(encoding="utf-8")
    # Python-Markdown needs a blank line before a list / table (GitHub does not)
    lines, out = md.splitlines(), []
    for i, ln in enumerate(lines):
        starts = re.match(r"^(\s*[-*] |\s*\d+\. |\|)", ln)
        prev = lines[i - 1] if i else ""
        if starts and prev.strip() and not re.match(r"^(\s*[-*] |\s*\d+\. |\||\s{2,}\S)", prev):
            out.append("")
        out.append(ln)
    md = "\n".join(out)
    html = markdown.markdown(md, extensions=["tables"])
    # images with alt text -> figure + caption
    html = re.sub(r'<p><img alt="([^"]*)" src="([^"]+)" ?/?></p>',
                  r'<figure><img src="\2" alt="\1"><figcaption>\1</figcaption></figure>', html)
    html = re.sub(r'(https?://[^\s<"]+)(?![^<]*</a>)(?![^<]*">)', r'<a href="\1">\1</a>', html)
    html = isolate_numbers(html)
    # embed 1600-px JPEG copies of the figures to keep the PDF small (the PNGs stay in the repo)
    import tempfile
    from PIL import Image
    tmpdir = Path(tempfile.mkdtemp())

    def small(m):
        src = DOCS / m.group(1)
        if not src.exists():
            return m.group(0)
        im = Image.open(src).convert("RGB")
        if im.width > 1600:
            im = im.resize((1600, round(im.height * 1600 / im.width)), Image.LANCZOS)
        dst = tmpdir / (src.stem + ".jpg")
        im.save(dst, quality=85)
        return f'src="{dst.as_uri()}"'

    html = re.sub(r'src="([^"]+\.png)"', small, html)
    page = f'<!DOCTYPE html><html lang="he" dir="rtl"><head><meta charset="utf-8"><style>{CSS}</style></head><body>{html}</body></html>'
    out_html = DOCS / "final-report.html"
    out_html.write_text(page, encoding="utf-8")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={DOCS / 'final-report.pdf'}", out_html.as_uri()], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out_html.unlink()
    print("wrote", DOCS / "final-report.pdf")


if __name__ == "__main__":
    main()
