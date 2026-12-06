"""
Download public data from FRED (Federal Reserve Bank of St. Louis) and build
the "Student debt in context" charts on data.html.

Usage (needs internet, no API key):
    pip install plotly
    python update_fred.py

If the download is blocked, grab each series' CSV by hand from
https://fred.stlouisfed.org/series/<ID>  (Download -> CSV), put them in one
folder named <ID>.csv, and run:
    python update_fred.py --from-dir path/to/folder

Series used:
    SLOAS           Student Loans Owned and Securitized (millions of $, quarterly)
    CUSR0000SEEB    CPI: Tuition, Other School Fees, and Childcare, U.S. city average
    CPIAUCSL        CPI: All Items, U.S. city average
"""

import csv
import io
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

import plotly.graph_objects as go

HERE = Path(__file__).resolve().parent
ACCENT = "#b5172f"
GOLD = "#c99a2e"
INK = "#8a827a"
URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"


# ---------- data ----------

def parse(text, sid):
    rows = list(csv.reader(io.StringIO(text)))
    out = []
    for r in rows[1:]:
        if len(r) < 2 or r[1] in ("", "."):
            continue
        out.append((date.fromisoformat(r[0]), float(r[1])))
    if not out:
        sys.exit(f"No data found for {sid}")
    return out


def get(sid, folder=None):
    if folder:
        return parse((Path(folder) / f"{sid}.csv").read_text(encoding="utf-8-sig"), sid)
    req = urllib.request.Request(URL.format(sid), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return parse(resp.read().decode("utf-8-sig"), sid)


def yearly_avg(series):
    by = {}
    for d, v in series:
        by.setdefault(d.year, []).append(v)
    return {y: sum(vs) / len(vs) for y, vs in by.items()}


# ---------- charts ----------

def layout(fig, yfmt, height=360):
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=10, b=30),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, system-ui, sans-serif", size=14, color=INK),
        xaxis=dict(showgrid=False),
        yaxis=dict(gridcolor="rgba(138,130,122,.25)", tickformat=yfmt, zeroline=False),
        legend=dict(orientation="h", y=1.08, x=0),
        hovermode="x unified",
    )
    return fig


def embed(fig, alt, include_js):
    inner = fig.to_html(full_html=False, include_plotlyjs="cdn" if include_js else False,
                        config={"displayModeBar": False, "responsive": True})
    return f'    <figure class="plot" role="img" aria-label="{alt}">\n{inner}\n    </figure>\n'


def build(folder, include_js):
    debt = get("SLOAS", folder)
    try:
        tuition = get("CUSR0000SEEB", folder)
        cpi = get("CPIAUCSL", folder)
    except (FileNotFoundError, OSError) as e:
        print(f"Skipping tuition chart ({e})")
        tuition = cpi = None
    out = []

    # Chart 1: total student debt (SLOAS is in millions; show trillions)
    x = [d for d, _ in debt]
    y = [v / 1e6 for _, v in debt]
    first_d, first_v = debt[0]
    last_d, last_v = debt[-1]
    fig = go.Figure(go.Scatter(x=x, y=y, mode="lines", line=dict(color=ACCENT, width=3),
                               fill="tozeroy", fillcolor="rgba(181,23,47,.10)",
                               hovertemplate="%{y:$.2f} trillion<extra></extra>", name="Student loans"))
    layout(fig, "$.1f")
    fig.update_yaxes(ticksuffix="T")
    out.append("    <h3>Total U.S. student loan debt</h3>\n")
    out.append(embed(fig, "Line chart of total U.S. student loan debt over time", include_js))
    out.append(f'    <p class="chart-note"><strong>Takeaway:</strong> U.S. student loan debt grew from about '
               f'${first_v / 1e6:.2f} trillion in {first_d.year} to about ${last_v / 1e6:.2f} trillion '
               f'in {last_d.year}, roughly {last_v / first_v:.1f}&times; as much. '
               f'Source: FRED series SLOAS.</p>\n')

    if tuition is None:
        out.append('    <div class="todo"><strong>TODO:</strong> Tuition vs. overall prices chart. Download CUSR0000SEEB.csv from FRED and rerun.</div>\n')
        return "".join(out)

    # Chart 2: tuition vs. overall prices, both indexed to 100 in the base year
    ty, cy = yearly_avg(tuition), yearly_avg(cpi)
    years = sorted(set(ty) & set(cy))
    base = 2000 if 2000 in years else years[0]
    last_full = date.today().year - 1
    years = [yr for yr in years if base <= yr <= last_full]
    t_idx = [100 * ty[yr] / ty[base] for yr in years]
    c_idx = [100 * cy[yr] / cy[base] for yr in years]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=years, y=t_idx, mode="lines", name="Tuition, school fees & childcare",
                             line=dict(color=ACCENT, width=3), hovertemplate="%{y:.0f}<extra>Tuition</extra>"))
    fig.add_trace(go.Scatter(x=years, y=c_idx, mode="lines", name="All prices (CPI)",
                             line=dict(color=GOLD, width=3), hovertemplate="%{y:.0f}<extra>All prices</extra>"))
    layout(fig, ".0f")
    t_up, c_up = t_idx[-1] - 100, c_idx[-1] - 100
    out.append(f"    <h3>Tuition vs. everything else (index, {base} = 100)</h3>\n")
    out.append(embed(fig, f"Line chart comparing tuition and school fee prices to overall prices since {base}", False))
    out.append(f'    <p class="chart-note"><strong>Takeaway:</strong> From {base} to {years[-1]}, the price of '
               f'tuition, school fees, and childcare rose about {t_up:.0f}%, compared with about {c_up:.0f}% for prices '
               f'overall. Sources: FRED series CUSR0000SEEB and CPIAUCSL (annual averages).</p>\n')
    return "".join(out)


def replace_between(path, tag, content):
    text = path.read_text(encoding="utf-8")
    pat = re.compile(rf"(<!-- {tag}:START[^>]*-->\n).*?(\s*<!-- {tag}:END -->)", re.S)
    if not pat.search(text):
        sys.exit(f"Marker {tag} not found in {path.name}")
    path.write_text(pat.sub(lambda m: m.group(1) + content + m.group(2), text), encoding="utf-8")


if __name__ == "__main__":
    folder = None
    if len(sys.argv) == 3 and sys.argv[1] == "--from-dir":
        folder = sys.argv[2]
    elif len(sys.argv) != 1:
        sys.exit(__doc__)
    page = HERE / "data.html"
    # Load plotly.js here only if the survey charts haven't already loaded it
    include_js = "cdn.plot.ly" not in page.read_text(encoding="utf-8")
    replace_between(page, "FRED", build(folder, include_js))
    print("Updated the FRED section of data.html.")
