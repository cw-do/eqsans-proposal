"""Write the Statement of Research of a proposal.json as HTML and, when a browser is found, as PDF.

The layout follows the IPTS template: title, then Scientific Importance, Preliminary Work, Choice of Instrument,
Experiment Plan, Data Analysis and Scientific Outcomes, Safety Considerations, References. Font 11 pt.
The template's page limit applies to the first five sections: 2 pages for one instrument, 3 for two or more.
Safety Considerations and References do not count and start on a new page here, so the limit can be checked
by counting the pages before them.

Text markup in the JSON: blank line = new paragraph, **bold**, *italic*, ^superscript^, ~subscript~.
A paragraph starting with "- " is a list item. Figures come from narrative.figures (file, caption, section).
If the proposal has a time_budget and the Experiment Plan contains the line {{time_table}}, the time table
is placed there.

PDF needs Microsoft Edge or Google Chrome (their headless print). Without one, open the HTML in any browser
and print to PDF with margins set to "none" or "default" and headers and footers off.

Usage:  python render_pdf.py proposal.json [-o statement_of_research] [--html-only]
Exit status 1 when the page limit is exceeded.
"""
import argparse
import base64
import html
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from _lib import load_json, utf8_stdout

BODY = [("scientific_importance", "Scientific Importance"), ("preliminary_work", "Preliminary Work"),
        ("choice_of_instrument", "Choice of Instrument"), ("experiment_plan", "Experiment Plan"),
        ("data_analysis_outcomes", "Data Analysis and Scientific Outcomes")]
TAIL = [("safety_considerations", "Safety Considerations")]

CSS = """
@page { size: 8.5in 11in; margin: 0.75in 0.85in; }
* { box-sizing: border-box; }
body { font-family: "Times New Roman", Times, serif; font-size: 11pt; line-height: 1.18; color: #000; margin: 0; }
h1 { font-size: 12.5pt; text-align: center; margin: 0 0 7pt; line-height: 1.2; }
h2 { font-size: 11pt; margin: 6pt 0 1pt; break-after: avoid; }
p { margin: 0 0 4pt; text-align: justify; hyphens: auto; }
ul { margin: 0 0 4pt 16pt; padding: 0; } li { margin: 0 0 1pt; text-align: justify; }
figure { float: right; margin: 2pt 0 4pt 10pt; break-inside: avoid; }
figure img { width: 100%; display: block; }
figcaption { font-size: 9.5pt; line-height: 1.12; margin-top: 2pt; text-align: left; }
table { border-collapse: collapse; font-size: 9.5pt; margin: 3pt auto 5pt; break-inside: avoid; }
tr { break-inside: avoid; }
th, td { border: 0.6pt solid #000; padding: 1pt 5pt; text-align: center; }
th { font-weight: bold; }
.tail { break-before: page; }
ol.refs { margin: 0 0 0 20pt; padding: 0; font-size: 10pt; } ol.refs li { text-align: left; margin-bottom: 1.5pt; }
.clear { clear: both; }
"""


def inline(text):
    t = html.escape(text, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", t)
    t = re.sub(r"\^([^\s^]{1,20})\^", r"<sup>\1</sup>", t)
    t = re.sub(r"~([^\s~]{1,20})~", r"<sub>\1</sub>", t)
    return t


def time_table(budget):
    if not budget:
        return ""
    rows = "".join(
        f"<tr><td>{html.escape(b['block'])}</td><td>{b['samples']}</td><td>{b['temperatures'] or 'ambient'}</td>"
        f"<td>{html.escape(', '.join(c.replace('_', ' / ', 1).replace('m', ' m', 1).replace('A', ' Å') for c in b['configurations']))}</td>"
        f"<td>{b['runs']}</td><td>{b['counting_hours']:.1f}</td></tr>" for b in budget["blocks"])
    cal = budget.get("calibration") or {"runs": 0, "hours": 0}
    other = budget["overhead_hours"] + budget["extra_hours"] + budget["buffer_hours"]
    return ("<table><tr><th>Loading</th><th>Samples</th><th>Temperatures</th><th>Configurations</th><th>Runs</th><th>Counting (h)</th></tr>"
            f"{rows}<tr><td colspan='4'>Empty beam, standard and empty cell in each configuration</td><td>{cal['runs']}</td><td>{cal['hours']:.1f}</td></tr>"
            f"<tr><td colspan='5'>Configuration changes, temperature equilibration, loading, buffer</td><td>{other:.1f}</td></tr>"
            f"<tr><th colspan='5'>Total at {budget['power_mw']} MW</th><th>{budget['total_hours']:.1f} h = {budget['days_needed']:.1f} d</th></tr></table>")


def paragraphs(text, budget):
    out, items = [], []
    for par in re.split(r"\n\s*\n", (text or "").strip()):
        par = par.strip()
        if not par:
            continue
        lines = par.split("\n")
        if all(line.lstrip().startswith("- ") for line in lines):
            items += [f"<li>{inline(line.lstrip()[2:])}</li>" for line in lines]
            continue
        if items:
            out.append("<ul>" + "".join(items) + "</ul>")
            items = []
        if par == "{{time_table}}":
            out.append(time_table(budget))
        else:
            out.append(f"<p>{inline(' '.join(lines))}</p>")
    if items:
        out.append("<ul>" + "".join(items) + "</ul>")
    return "\n".join(out)


def figure_html(fig, base):
    path = (base / fig["file"]).resolve()
    if not path.exists():
        raise SystemExit(f"figure not found: {path}")
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    width = max(0.2, min(1.0, fig.get("width_fraction") or 0.45))
    style = f"width:{width * 100:.0f}%" + (";float:none;margin:3pt auto" if width > 0.9 else "")
    return (f'<figure style="{style}"><img src="data:{mime};base64,{data}" alt="">'
            f"<figcaption>{inline(fig['caption'])}</figcaption></figure>")


def build_html(proposal, base, with_tail=True):
    n = proposal["narrative"]
    budget = proposal.get("time_budget")
    figs = n.get("figures") or []
    parts = [f"<h1>{inline(proposal['proposal']['title'])}</h1>"]
    for key, heading in BODY:
        parts.append(f"<h2>{heading}</h2>")
        parts += [figure_html(f, base) for f in figs if f["section"] == key]
        parts.append(paragraphs(n.get(key), budget))
    parts.append('<div class="clear"></div>')
    if with_tail:
        parts.append('<div class="tail">')
        for key, heading in TAIL:
            parts.append(f"<h2>{heading}</h2>" + paragraphs(n.get(key), budget))
        refs = sorted(n.get("references") or [], key=lambda r: r["n"])
        if refs:
            parts.append("<h2>References</h2><ol class='refs'>" + "".join(
                f"<li value='{r['n']}'>{inline(r['citation'])}"
                + (f" doi:{html.escape(r['doi'])}" if r.get("doi") and r["doi"] not in r["citation"] else "") + "</li>"
                for r in refs) + "</ol>")
        parts.append("</div>")
    return ("<!DOCTYPE html>\n<html lang='en'><head><meta charset='utf-8'>"
            f"<title>{html.escape(proposal['proposal']['title'])}</title><style>{CSS}</style></head>\n<body>\n"
            + "\n".join(parts) + "\n</body></html>\n")


def find_browser():
    env = os.environ.get("EQSANS_PROPOSAL_BROWSER")
    if env and Path(env).exists():
        return env
    candidates = []
    for root in (os.environ.get("PROGRAMFILES(X86)"), os.environ.get("PROGRAMFILES"), os.environ.get("LOCALAPPDATA")):
        if root:
            candidates += [Path(root) / "Microsoft/Edge/Application/msedge.exe", Path(root) / "Google/Chrome/Application/chrome.exe"]
    candidates += [Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
                   Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")]
    for c in candidates:
        if c.exists():
            return str(c)
    for name in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge", "chrome", "msedge"):
        found = shutil.which(name)
        if found:
            return found
    return None


def to_pdf(browser, html_path, pdf_path):
    with tempfile.TemporaryDirectory() as profile:
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}",
               "--no-pdf-header-footer", f"--print-to-pdf={pdf_path}", Path(html_path).resolve().as_uri()]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    if not Path(pdf_path).exists():
        raise SystemExit("the browser did not write a PDF")


def page_count(pdf_path):
    return len(re.findall(rb"/Type\s*/Page(?![s\w])", Path(pdf_path).read_bytes()))


def main():
    utf8_stdout()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("proposal")
    ap.add_argument("-o", "--output", help="output path without extension (default: statement_of_research next to the proposal)")
    ap.add_argument("--html-only", action="store_true")
    args = ap.parse_args()
    src = Path(args.proposal).resolve()
    proposal = load_json(src)
    out = Path(args.output).resolve() if args.output else src.with_name("statement_of_research")
    limit = 2 if len(proposal["instruments"]) < 2 else 3

    out.parent.mkdir(parents=True, exist_ok=True)
    html_path = out.with_name(out.name + ".html")
    html_path.write_text(build_html(proposal, src.parent), encoding="utf-8", newline="\n")
    print("wrote", html_path)
    browser = None if args.html_only else find_browser()
    if not browser:
        print("No PDF written" + ("." if args.html_only else ": Edge or Chrome not found. Open the HTML and print it to PDF."))
        print(f"Page limit for the first five sections: {limit} pages. It was not checked.")
        return
    pdf_path = out.with_name(out.name + ".pdf")
    to_pdf(browser, html_path, pdf_path)
    with tempfile.TemporaryDirectory() as tmp:
        body_html, body_pdf = Path(tmp) / "body.html", Path(tmp) / "body.pdf"
        body_html.write_text(build_html(proposal, src.parent, with_tail=False), encoding="utf-8", newline="\n")
        to_pdf(browser, body_html, body_pdf)
        body_pages = page_count(body_pdf)
    print(f"wrote {pdf_path}: {page_count(pdf_path)} page(s) in all")
    print(f"First five sections: {body_pages} page(s); the limit is {limit}.")
    if body_pages > limit:
        print("OVER THE PAGE LIMIT: shorten the text or the figures.")
        sys.exit(1)


if __name__ == "__main__":
    main()
