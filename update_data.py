"""
Rebuild the survey charts and home-page stats from a fresh CSV export.

Usage:
    pip install plotly
    python update_data.py "Paying for College Survey (Responses).csv"

Get the CSV from the responses Google Sheet: File -> Download -> Comma-separated values.
The script rewrites only the sections between the STATS / SURVEY markers in
index.html and data.html. Everything else on those pages is left alone.
"""

import csv
import html
import re
import sys
from collections import Counter
from pathlib import Path

import plotly.graph_objects as go

HERE = Path(__file__).resolve().parent
ACCENT = "#b5172f"
GOLD = "#c99a2e"
INK = "#8a827a"   # mid-gray: readable in light and dark mode


# ---------- load ----------

def col(row, *keys):
    """Find a column by a fragment of its question text (headers have stray spaces)."""
    for k, v in row.items():
        if all(part.lower() in k.lower() for part in keys):
            return (v or "").strip()
    raise KeyError(keys)


def load(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [r for r in csv.DictReader(f) if any((v or "").strip() for v in r.values())]


def pct(part, whole):
    return round(100 * part / whole) if whole else 0


# ---------- charts ----------

def bar(labels, values, total, title, unit="respondents"):
    """Horizontal bar chart, values shown as counts with % of total."""
    text = [f"{v} ({pct(v, total)}%)" for v in values]
    fig = go.Figure(go.Bar(
        x=values, y=labels, orientation="h",
        marker_color=ACCENT, text=text, textposition="outside",
        cliponaxis=False,
        hovertemplate="%{y}: %{x} " + unit + "<extra></extra>",
    ))
    fig.update_layout(
        height=70 + 48 * len(labels),
        margin=dict(l=10, r=70, t=10, b=30),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, system-ui, sans-serif", size=14, color=INK),
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False,
                   range=[0, max(values + [1]) * 1.25]),
        yaxis=dict(autorange="reversed", ticksuffix="  "),
        showlegend=False,
    )
    return fig


_first_chart = True

def chart_html(fig, alt):
    """Embed a chart. The first chart on the page loads plotly.js from its CDN."""
    global _first_chart
    inner = fig.to_html(full_html=False,
                        include_plotlyjs="cdn" if _first_chart else False,
                        config={"displayModeBar": False, "responsive": True})
    _first_chart = False
    return f'    <figure class="plot" role="img" aria-label="{html.escape(alt)}">\n{inner}\n    </figure>'


def block(title, fig, alt, takeaway):
    return (f"    <h3>{title}</h3>\n{chart_html(fig, alt)}\n"
            f'    <p class="chart-note"><strong>Takeaway:</strong> {takeaway}</p>\n')


# ---------- build ----------

def build(rows):
    n = len(rows)
    out = []

    # Q3 hours worked
    hours_order = ["I don't work", "Under 10", "10-20", "20-30", "30+"]
    hours = Counter(col(r, "hours per week") for r in rows)
    hv = [hours.get(h, 0) for h in hours_order]
    over30 = hours.get("30+", 0)

    # Q4 payment sources (checkboxes)
    src_order = ["Family help", "Scholarships or grants", "Federal student loans",
                 "Private student loans", "My own job", "Other"]
    src = Counter()
    for r in rows:
        for s in col(r, "how are you paying").split(", "):
            if s:
                src[s] += 1
    sv = [src.get(s, 0) for s in src_order]

    # Q5 / Q7 / Q8 borrowers
    borrowers = [r for r in rows if col(r, "currently have student loans") == "Yes"]
    b = len(borrowers)
    rate = Counter(col(r, "interest rate") for r in borrowers)
    rate_order = ["Yes, exactly", "Roughly", "No"]
    rv = [rate.get(x, 0) for x in rate_order]
    not_exact = b - rate.get("Yes, exactly", 0)

    expl = Counter(col(r, "anyone explain") for r in borrowers)
    expl_order = ["Yes, in detail", "Briefly", "No"]
    ev = [expl.get(x, 0) for x in expl_order]

    # Q10 compound interest
    q10 = Counter(col(r, "$10,000 at 6%") for r in rows)
    correct = q10.get("More than $10,000", 0)
    q10_order = ["Less than $10,000", "Exactly $10,000", "More than $10,000", "Don't know"]
    qv = [q10.get(x, 0) for x in q10_order]

    # Q9 / Q11 scales
    conf = [int(col(r, "confident")) for r in rows if col(r, "confident").isdigit()]
    worry = [int(col(r, "worrying about money")) for r in rows if col(r, "worrying about money").isdigit()]
    avg = lambda xs: f"{sum(xs) / len(xs):.1f}" if xs else "n/a"

    # Q12 workshop
    ws = Counter(col(r, "workshop") for r in rows)
    ws_order = ["Yes", "Maybe", "No"]
    wv = [ws.get(x, 0) for x in ws_order]

    dates = sorted(col(r, "timestamp").split(" ")[0] for r in rows)
    span = f"{dates[0]} to {dates[-1]}" if dates else ""

    # ---- survey section ----
    out.append(f'    <p>Anonymous Google Forms survey of UMSL students, {span}. '
               f'<strong>n = {n}</strong> responses ({b} with student loans). '
               f'No names or emails were collected. Small sample: treat these as early signals, not proof.</p>\n')

    out.append(block("How students pay for college",
        bar(src_order, sv, n, ""), "Bar chart of how UMSL students pay for college",
        "Most common: " + ", ".join(f"{s.lower()} ({c} of {n})" for s, c in src.most_common(3)) +
        (". No respondents reported family help." if not src.get("Family help")
         else f". {src['Family help']} of {n} reported family help.")))

    out.append(block("Hours worked per week during the semester",
        bar(hours_order, hv, n, ""), "Bar chart of hours UMSL students work per week",
        f"{over30} of {n} respondents ({pct(over30, n)}%) work 30 or more hours a week while in school."))

    if b:
        out.append(block("Do borrowers know their interest rate?",
            bar(rate_order, rv, b, "", "borrowers"), "Bar chart of whether borrowers know their loan interest rate",
            f"{not_exact} of {b} borrowers ({pct(not_exact, b)}%) do not know their exact interest rate."))

        out.append(block("Before borrowing, did anyone explain repayment?",
            bar(expl_order, ev, b, "", "borrowers"), "Bar chart of whether borrowers had repayment explained to them",
            f"{expl.get('No', 0)} of {b} borrowers ({pct(expl.get('No', 0), b)}%) say no one explained how repayment works before they borrowed."))

    out.append(block("The compound interest question",
        bar(q10_order, qv, n, ""), "Bar chart of answers to the compound interest question",
        f"{correct} of {n} ({pct(correct, n)}%) correctly said you would owe more than $10,000. "
        f"Knowing that interest adds up is not the same as knowing your own loan's terms."))

    out.append(block("Would students attend a free workshop?",
        bar(ws_order, wv, n, ""), "Bar chart of interest in a free financial literacy workshop",
        f"{ws.get('Yes', 0) + ws.get('Maybe', 0)} of {n} said yes or maybe to a free 1-hour workshop."))

    out.append(f'    <p>Average confidence managing personal finances: <strong>{avg(conf)} / 5</strong>. '
               f'Average effect of money worries on schoolwork: <strong>{avg(worry)} / 5</strong>.</p>\n')

    quotes = [col(r, "wish someone had told you") for r in rows]
    quotes = [q for q in quotes if q]
    if quotes:
        out.append("    <h3>In their own words</h3>\n")
        for q in quotes:
            out.append(f"    <blockquote>{html.escape(q)}<cite>Anonymous UMSL student</cite></blockquote>\n")

    survey_html = "".join(out)

    # ---- home page stats ----
    stats = [
        (str(n), "UMSL students surveyed"),
        (f"{pct(over30, n)}%", "work 30+ hours a week while in school"),
    ]
    if b:
        stats.append((f"{pct(not_exact, b)}%", "of borrowers don't know their exact interest rate"))
    stats_html = '    <div class="stats">\n' + "".join(
        f'      <div class="stat"><div class="num">{v}</div><div class="label">{l}</div></div>\n'
        for v, l in stats) + "    </div>\n" + \
        f'    <p class="chart-note">Based on {n} anonymous responses. <a href="data.html">See all the data</a>.</p>\n'

    return survey_html, stats_html


def replace_between(path, tag, content):
    text = path.read_text(encoding="utf-8")
    pat = re.compile(rf"(<!-- {tag}:START[^>]*-->\n).*?(\s*<!-- {tag}:END -->)", re.S)
    if not pat.search(text):
        sys.exit(f"Marker {tag} not found in {path.name}")
    path.write_text(pat.sub(lambda m: m.group(1) + content + m.group(2), text), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    rows = load(sys.argv[1])
    survey_html, stats_html = build(rows)
    replace_between(HERE / "data.html", "SURVEY", survey_html)
    replace_between(HERE / "index.html", "STATS", stats_html)
    print(f"Updated data.html and index.html from {len(rows)} responses.")
