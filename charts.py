"""Visual components for the Failure Prediction AI Streamlit frontend.

Everything here is plain HTML/SVG generated in Python, so the frontend needs no
extra packages. Two kinds of output:

* ``Visual`` (SVG charts)  -> render inside an iframe with ``show_visual`` in app.py.
* ``str`` (cards, badges)  -> render with ``show_html`` in app.py; the classes
  they use (``fp-*``) are defined in ``GLOBAL_CSS``.

Nothing in this file calls the backend. It only draws data the API already returns.
"""
from __future__ import annotations

import math
import re
from collections import namedtuple
from html import escape

Visual = namedtuple("Visual", "html height")

# --------------------------------------------------------------------------- #
# Colour tokens
# --------------------------------------------------------------------------- #
NAVY = "#0B1F3A"      # hero + dark surfaces
INK = "#14213D"       # primary text
MUTED = "#5C6B88"     # secondary text
LINE = "#E2E7F1"      # borders
SURFACE = "#F1F4FB"   # dashboard page background (Lavender Blue)
PAGE_SURFACE = "#F1F4FB"  # lavender blue main content background
BRAND = "#E5484D"     # signal red, taken from the project logo

# Risk scale: green -> amber -> red. Text variants are darker for contrast on white.
LOW, MED, HIGH = "#1AA37A", "#F2A93B", "#E5484D"
LOW_TXT, MED_TXT, HIGH_TXT = "#0F7B5B", "#8F5A05", "#C0343A"
LOW_BG, MED_BG, HIGH_BG = "#E6F6F0", "#FDF3E1", "#FDEBEC"

# Neutral data series
INDIGO, SKY, TEAL, VIOLET, SLATE = "#4F5BD5", "#2F8FE5", "#12A5A0", "#8B5CF6", "#7A8CA8"
SERIES = [INDIGO, TEAL, MED, VIOLET, SKY, HIGH, SLATE]

# SWOT quadrants
SWOT_COLORS = {"strengths": LOW, "weaknesses": HIGH, "opportunities": SKY, "threats": MED}
SWOT_BG = {"strengths": "#EAF7F2", "weaknesses": "#FDEEEF", "opportunities": "#EBF3FD", "threats": "#FEF5E6"}


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
def _t(value):
    """Escape any dynamic text. '$' is escaped so Markdown never treats it as maths."""
    return escape(str(value if value is not None else "")).replace("\n", " ").replace("$", "&#36;")


def _flat(markup):
    """Collapse indentation/newlines so Markdown never sees an indented code block."""
    return re.sub(r"\s*\n\s*", "", markup).strip()


def num(value, default=None):
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def clamp(value, low=0.0, high=100.0):
    return max(low, min(high, value))


def risk_band(score):
    """Same thresholds as the backend risk service: <40 Low, <70 Medium, else High."""
    score = num(score, 0)
    return "Low" if score < 40 else "Medium" if score < 70 else "High"


def band_color(score_or_label, success=False):
    """Colour for a risk score or risk/status label. success=True flips the scale."""
    label = score_or_label if isinstance(score_or_label, str) else risk_band(score_or_label)
    label = label.strip().title()
    if success:
        label = {
            "Low": "High",
            "Low Risk": "High",
            "Safe": "High",
            "High": "Low",
            "Critical": "Low",
        }.get(label, label)
    return {
        "Low": LOW,
        "Low Risk": LOW,
        "Safe": LOW,
        "Medium": MED,
        "Moderate": MED,
        "High": HIGH,
        "Critical": HIGH,
    }.get(label, SLATE)


def badge_class(label):
    label = str(label or "").strip().lower()
    if label in {"high", "critical"}:
        return "fp-b-high"
    if label in {"medium", "moderate"}:
        return "fp-b-med"
    if label in {"low", "low risk", "safe"}:
        return "fp-b-low"
    return "fp-b-neutral"


def priority_rank(label):
    return {
        "critical": 0,
        "high": 0,
        "medium": 1,
        "moderate": 1,
        "low": 2,
        "low risk": 2,
        "safe": 2,
    }.get(str(label or "").lower(), 3)


def _format_risk_label(level):
    text = str(level or "").strip()
    if not text:
        return "Not assessed"
    low = text.lower()
    if low == "safe" or low.endswith("risk"):
        return text
    return f"{text} risk"


def as_text(item):
    """Best-effort text for an item that may be a string or a dict."""
    if isinstance(item, dict):
        for key in ("text", "point", "description", "item", "name", "opportunity", "challenge", "trend", "recommendation_text"):
            if item.get(key):
                return str(item[key])
        return ", ".join(f"{k}: {v}" for k, v in item.items() if v not in (None, ""))
    return str(item)


def _list(value):
    if value is None or value == "":
        return []
    if isinstance(value, str):
        import json
        try:
            decoded = json.loads(value)
            return decoded if isinstance(decoded, list) else [decoded]
        except ValueError:
            return [value]
    return value if isinstance(value, list) else [value]


def money(value):
    value = num(value)
    if value is None:
        return "n/a"
    if abs(value) >= 1_000_000:
        return f"${value / 1_000_000:.1f}M"
    if abs(value) >= 10_000:
        return f"${value / 1_000:.0f}K"
    return f"${value:,.0f}"


# --------------------------------------------------------------------------- #
# CSS
# --------------------------------------------------------------------------- #
_FONT_URL = "https://fonts.googleapis.com/css2?family=Manrope:wght@500;600;700;800&display=swap"

GLOBAL_CSS = """
@import url('""" + _FONT_URL + """');
:root{
  --fp-ink:#14213D; --fp-muted:#5C6B88; --fp-line:#E2E7F1; --fp-surface:#F1F4FB; --fp-brand:#E5484D; --fp-navy:#0B1F3A;
  --fp-low:#1AA37A; --fp-med:#F2A93B; --fp-high:#E5484D; --fp-sky:#2F8FE5; --fp-indigo:#4F5BD5;
  --fp-font:'Manrope','Segoe UI',system-ui,-apple-system,sans-serif;
}
html,body,.stApp,[data-testid="stApp"],[data-testid="stAppViewContainer"],[data-testid="stMain"],section.main{background:linear-gradient(180deg,#F1F4FB 0%,#EAEEF9 100%) fixed!important;background-color:#F1F4FB!important;}
[data-testid="stAppViewBlockContainer"],[data-testid="stMainBlockContainer"],[data-testid="stBottom"]{background:transparent!important;}
[data-testid="stHeader"]{background:transparent!important;}
.block-container{max-width:1440px;padding-top:1.4rem;padding-bottom:3rem;}
h1,h2,h3,h4{font-family:var(--fp-font);color:var(--fp-ink);letter-spacing:-.02em;font-weight:800;}
h3{font-size:1.3rem;} h4{font-size:1.05rem;}

/* Tabs */
[data-baseweb="tab-list"]{gap:6px;border-bottom:1px solid var(--fp-line);}
[data-baseweb="tab"]{font-family:var(--fp-font);font-weight:700;color:var(--fp-muted);padding:10px 14px;border-radius:10px 10px 0 0;}
[data-baseweb="tab"][aria-selected="true"]{color:var(--fp-brand);}
[data-baseweb="tab-highlight"]{background:var(--fp-brand)!important;height:3px;}

/* Native widgets */
[data-testid="stMetric"]{background:#fff;border:1px solid var(--fp-line);padding:16px 18px;border-radius:14px;}
[data-testid="stMetricValue"]{font-family:var(--fp-font);font-weight:800;color:var(--fp-ink);}
[data-testid="stMetricLabel"]{color:var(--fp-muted);font-weight:600;}
div.stButton > button,div.stDownloadButton > button{border-radius:10px;font-weight:700;min-height:42px;font-family:var(--fp-font);}
[data-testid="stDataFrame"]{border:1px solid var(--fp-line);border-radius:12px;overflow:hidden;}
[data-testid="stForm"]{background:#fff;border:1px solid var(--fp-line);border-radius:14px;padding:22px;}
[data-testid="stExpander"]{background:#fff;border:1px solid var(--fp-line);border-radius:12px;}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:14px;}
button:focus-visible,input:focus-visible,textarea:focus-visible,[role="radio"]:focus-visible{outline:3px solid #2563eb!important;outline-offset:2px!important;}

.fp-hero,.fp-kpis,.fp-grid-2,.fp-grid-3,.fp-swot,.fp-board,.fp-steps,.fp-flow,.fp-card,.fp-chips,.fp-chip,.fp-empty,.fp-section,.fp-section-sub,.fp-q,.fp-col,.fp-item{font-family:var(--fp-font);}

/* Hero */
.fp-hero{background:var(--fp-navy);border-radius:18px;padding:26px 30px;display:flex;flex-wrap:wrap;gap:22px;
  align-items:center;justify-content:space-between;border-left:6px solid var(--fp-brand);margin-bottom:18px;}
.fp-brand{font-family:var(--fp-font);font-size:2.2rem;font-weight:800;color:#fff;letter-spacing:-.03em;line-height:1.1;}
.fp-brand b{color:var(--fp-brand);font-weight:800;}
.fp-hero-sub{color:#B8C5DE;font-size:1.02rem;margin-top:6px;font-weight:500;}
.fp-hero-tag{display:inline-flex;gap:10px;margin-top:14px;padding:6px 14px;border:1px solid #3A4E73;border-radius:999px;
  color:#F2A3A6;font-size:.82rem;font-weight:700;flex-wrap:wrap;}
.fp-hero-stats{display:flex;gap:26px;flex-wrap:wrap;}
.fp-hero-stat{min-width:90px;}
.fp-hero-stat .v{font-family:var(--fp-font);font-size:1.9rem;font-weight:800;color:#fff;line-height:1.1;}
.fp-hero-stat .l{color:#9FB0CE;font-size:.84rem;font-weight:600;margin-top:2px;}

/* KPI cards */
.fp-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin:6px 0 18px;}
.fp-kpi{background:#fff;border:1px solid var(--fp-line);border-radius:14px;padding:16px 18px;border-left:5px solid var(--kc,#4F5BD5);}
.fp-kpi .l{color:var(--fp-muted);font-size:.86rem;font-weight:600;}
.fp-kpi .v{font-family:var(--fp-font);font-size:1.9rem;font-weight:800;color:var(--fp-ink);line-height:1.2;margin-top:2px;}
.fp-kpi .s{color:var(--fp-muted);font-size:.8rem;margin-top:2px;}

/* Generic cards and grids */
.fp-grid-2{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px;margin:8px 0 16px;}
.fp-grid-3{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px;margin:8px 0 16px;}
.fp-card{background:#fff;border:1px solid var(--fp-line);border-radius:14px;padding:16px 18px;color:var(--fp-ink);}
.fp-card h5{margin:0 0 6px;font-family:var(--fp-font);font-size:1rem;font-weight:800;color:var(--fp-ink);}
.fp-card p{margin:6px 0 0;color:#33415C;font-size:.94rem;line-height:1.5;}
.fp-card .meta{color:var(--fp-muted);font-size:.8rem;font-weight:600;}
.fp-row{display:flex;gap:10px;align-items:center;justify-content:space-between;flex-wrap:wrap;}
.fp-empty{border:1.5px dashed #C5CEE0;border-radius:14px;padding:22px;text-align:center;color:var(--fp-muted);background:#fff;font-weight:600;}
.fp-section{font-family:var(--fp-font);font-weight:800;font-size:1.15rem;color:var(--fp-ink);margin:22px 0 2px;}
.fp-section-sub{color:var(--fp-muted);font-size:.92rem;margin:0 0 10px;}

/* Badges and chips */
.fp-badge{display:inline-block;padding:3px 10px;border-radius:999px;font-size:.76rem;font-weight:800;white-space:nowrap;}
.fp-b-high{background:#FDEBEC;color:#C0343A;} .fp-b-med{background:#FDF3E1;color:#8F5A05;}
.fp-b-low{background:#E6F6F0;color:#0F7B5B;} .fp-b-info{background:#E8F0FD;color:#2554B8;}
.fp-b-neutral{background:#EDF0F7;color:#47536D;}
.fp-chips{display:flex;flex-wrap:wrap;gap:8px;margin:6px 0 12px;}
.fp-chip{background:#fff;border:1px solid var(--fp-line);border-radius:999px;padding:6px 13px;font-size:.88rem;color:#2A3752;font-weight:600;}
.fp-chip.on{background:#E6F6F0;border-color:#BFE6D8;color:#0F7B5B;}
.fp-chip.off{background:#F4F6FA;color:#7B879E;}

/* Score bar used inside cards */
.fp-bar{height:8px;background:#EDF0F7;border-radius:999px;overflow:hidden;margin-top:10px;position:relative;}
.fp-bar i{display:block;height:100%;border-radius:999px;}

/* SWOT matrix */
.fp-swot{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin:8px 0 16px;}
@media (max-width:760px){.fp-swot{grid-template-columns:1fr;}}
.fp-q{border-radius:14px;padding:16px 18px;border:1px solid var(--qb);background:var(--qbg);border-top:5px solid var(--qc);}
.fp-q .h{display:flex;justify-content:space-between;align-items:center;font-family:var(--fp-font);font-weight:800;color:var(--fp-ink);font-size:1.02rem;}
.fp-q .n{background:var(--qc);color:#fff;border-radius:999px;font-size:.78rem;padding:2px 10px;font-weight:800;}
.fp-q ul{margin:10px 0 0;padding-left:18px;color:#26324C;font-size:.93rem;line-height:1.5;}
.fp-q li{margin:5px 0;}

/* Priority board (recommendations) */
.fp-board{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px;margin:8px 0 16px;align-items:start;}
.fp-col{background:#EEF1F8;border-radius:14px;padding:12px;}
.fp-col-h{display:flex;justify-content:space-between;align-items:center;padding:4px 6px 10px;font-family:var(--fp-font);font-weight:800;color:var(--fp-ink);}
.fp-col-h .dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:8px;}
.fp-item{background:#fff;border:1px solid var(--fp-line);border-radius:12px;padding:12px 14px;margin-bottom:10px;border-left:4px solid var(--ic);}
.fp-more summary{cursor:pointer;font-weight:800;color:#2554B8;font-size:.88rem;padding:4px 6px 10px;}
.fp-item b{display:block;color:var(--fp-ink);font-size:.95rem;line-height:1.4;}
.fp-item span{display:block;color:var(--fp-muted);font-size:.86rem;margin-top:6px;line-height:1.45;}

/* Competitor cards */
.fp-comp{display:flex;gap:14px;}
.fp-avatar{flex:0 0 42px;height:42px;border-radius:12px;background:var(--ac);color:#fff;display:flex;align-items:center;justify-content:center;
  font-family:var(--fp-font);font-weight:800;font-size:1.1rem;}
.fp-comp h5{margin:0;font-size:1rem;} .fp-comp .lbl{color:var(--fp-muted);font-size:.78rem;font-weight:700;margin-top:10px;}
.fp-comp a{color:#2554B8;font-weight:700;font-size:.84rem;text-decoration:none;}

/* Steps (pipeline) */
.fp-steps{display:flex;flex-wrap:wrap;gap:8px 0;margin:8px 0 14px;background:#fff;border:1px solid var(--fp-line);border-radius:14px;padding:14px 10px;}
.fp-step{flex:1 1 92px;text-align:center;position:relative;padding:0 4px;min-width:92px;}
.fp-step .c{width:30px;height:30px;border-radius:50%;margin:0 auto 6px;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:.85rem;
  background:#EDF0F7;color:#7B879E;border:2px solid #D8DFEC;position:relative;z-index:1;}
.fp-step.done .c{background:var(--fp-low);border-color:var(--fp-low);color:#fff;}
.fp-step .t{font-size:.8rem;font-weight:700;color:#7B879E;line-height:1.25;}
.fp-step.done .t{color:var(--fp-ink);}
.fp-step:not(:last-child)::after{content:"";position:absolute;top:15px;left:calc(50% + 17px);right:calc(-50% + 17px);height:2px;background:#D8DFEC;}
.fp-step.done:not(:last-child)::after{background:var(--fp-low);}

/* Agent flow */
.fp-flow{display:flex;flex-direction:column;gap:0;margin:6px 0 14px;}
.fp-node{display:flex;gap:14px;align-items:flex-start;background:#fff;border:1px solid var(--fp-line);border-radius:14px;padding:14px 16px;}
.fp-node .ic{flex:0 0 38px;height:38px;border-radius:10px;display:flex;align-items:center;justify-content:center;font-weight:800;color:#fff;background:var(--nc);}
.fp-node b{color:var(--fp-ink);font-family:var(--fp-font);}
.fp-node .d{color:var(--fp-muted);font-size:.88rem;margin-top:2px;}
.fp-link{width:2px;height:16px;background:#C5CEE0;margin-left:34px;}

/* Budget rows */
.fp-brow{display:grid;grid-template-columns:14px 1fr auto;gap:12px;align-items:start;padding:12px 0;border-bottom:1px solid var(--fp-line);}
.fp-brow:last-child{border-bottom:0;}
.fp-brow .sw{width:14px;height:14px;border-radius:4px;margin-top:3px;}
.fp-brow .n{font-weight:800;color:var(--fp-ink);font-size:.95rem;}
.fp-brow .r{color:var(--fp-muted);font-size:.86rem;margin-top:3px;line-height:1.45;}
.fp-brow .a{text-align:right;font-family:var(--fp-font);font-weight:800;color:var(--fp-ink);}
.fp-brow .a small{display:block;color:var(--fp-muted);font-weight:600;font-size:.78rem;}

@media (max-width:700px){
  .block-container{padding-left:1rem;padding-right:1rem;}
  [data-testid="stHorizontalBlock"]{flex-wrap:wrap;gap:.65rem;}
  [data-testid="column"]{min-width:min(100%,260px);}
  [data-testid="stMetric"]{padding:12px;}
  .fp-brand{font-size:1.7rem;} .fp-hero{padding:20px;}
  .fp-step:not(:last-child)::after{display:none;}
}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important;}}
"""

IFRAME_CSS = """
*{box-sizing:border-box;}
html,body{margin:0;padding:0;background:transparent;font-family:'Manrope','Segoe UI',system-ui,-apple-system,sans-serif;color:#14213D;}
body{padding:1px;}
.panel{background:#fff;border:1px solid #E2E7F1;border-radius:14px;padding:16px 18px;}
.ttl{font-weight:800;font-size:15px;color:#14213D;letter-spacing:-.01em;}
.cap{font-size:12.5px;color:#5C6B88;margin-top:3px;line-height:1.4;}
svg{display:block;width:100%;height:auto;}
.flex{display:flex;flex-wrap:wrap;gap:12px 22px;align-items:center;justify-content:center;}
.legend{display:flex;flex-direction:column;gap:9px;min-width:170px;flex:1 1 170px;}
.lg{display:flex;align-items:center;gap:9px;font-size:13px;color:#26324C;font-weight:600;}
.lg i{width:11px;height:11px;border-radius:3px;flex:0 0 11px;}
.lg span{margin-left:auto;font-weight:800;color:#14213D;}
.lg em{font-style:normal;color:#5C6B88;font-weight:600;width:40px;text-align:right;}
.track{position:relative;height:12px;background:#EDF0F7;border-radius:999px;overflow:visible;}
.track .fill{position:absolute;left:0;top:0;bottom:0;border-radius:999px;transform-origin:left;animation:grow .8s ease-out both;}
.track .tick{position:absolute;top:-3px;bottom:-3px;width:2px;background:#9AA7C0;opacity:.7;}
.brow{margin-top:14px;}
.brow .top{display:flex;justify-content:space-between;align-items:baseline;gap:10px;font-size:13.5px;font-weight:700;color:#14213D;}
.brow .top b{font-weight:800;font-size:15px;}
.brow .sub{font-size:11.5px;color:#5C6B88;margin-top:5px;}
.badge{display:inline-block;padding:2px 9px;border-radius:999px;font-size:11.5px;font-weight:800;}
.split{display:flex;height:34px;border-radius:10px;overflow:hidden;margin-top:8px;}
.split div{display:flex;align-items:center;justify-content:center;color:#fff;font-weight:800;font-size:13px;min-width:34px;animation:grow .8s ease-out both;transform-origin:left;}
.splitlbl{display:flex;justify-content:space-between;font-size:12.5px;font-weight:700;color:#33415C;margin-top:6px;gap:10px;}
@keyframes grow{from{transform:scaleX(0);}to{transform:scaleX(1);}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;}}
"""


def _doc(body):
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<link href='{_FONT_URL}' rel='stylesheet'><style>{IFRAME_CSS}</style></head><body>{body}</body></html>"
    )


def _panel(title, body, caption=None):
    cap = f"<div class='cap'>{_t(caption)}</div>" if caption else ""
    head = f"<div class='ttl'>{_t(title)}</div>" if title else ""
    return f"<div class='panel'>{head}{cap}{body}</div>"


def _empty_visual(message, height=110):
    return Visual(_doc(f"<div class='panel' style='text-align:center;color:#5C6B88;font-weight:600;padding:30px 18px'>{_t(message)}</div>"), height)


# --------------------------------------------------------------------------- #
# SVG primitives
# --------------------------------------------------------------------------- #
def _polar(cx, cy, r, deg):
    rad = math.radians(deg)
    return cx + r * math.cos(rad), cy - r * math.sin(rad)


def _arc(cx, cy, r, a0, a1):
    """SVG arc path from angle a0 to a1 (degrees, 180 = left, 0 = right, drawn over the top)."""
    x0, y0 = _polar(cx, cy, r, a0)
    x1, y1 = _polar(cx, cy, r, a1)
    large = 1 if abs(a0 - a1) > 180 else 0
    return f"M{x0:.2f} {y0:.2f}A{r} {r} 0 {large} 1 {x1:.2f} {y1:.2f}"


def _gauge_svg(score, label_below=""):
    score = clamp(num(score, 0))
    cx, cy, r = 130, 126, 96
    segs = [(0, 40, LOW), (40, 70, MED), (70, 100, HIGH)]
    arcs = "".join(
        f"<path d='{_arc(cx, cy, r, 180 - lo * 1.8, 180 - hi * 1.8)}' stroke='{col}' stroke-width='18' fill='none'/>"
        for lo, hi, col in segs
    )
    theta = 180 - score * 1.8
    nx, ny = _polar(cx, cy, r - 26, theta)
    tx = [_polar(cx, cy, r + 15, 180 - v * 1.8) for v in (0, 40, 70, 100)]
    ticks = "".join(
        f"<text x='{x:.1f}' y='{y + 4:.1f}' font-size='11' font-weight='700' fill='{MUTED}' text-anchor='middle'>{v}</text>"
        for (x, y), v in zip(tx, (0, 40, 70, 100))
    )
    col = band_color(score)
    return (
        f"<svg viewBox='0 0 260 190' role='img' aria-label='Overall risk score {score:.0f} out of 100'>"
        f"{arcs}{ticks}"
        f"<line x1='{cx}' y1='{cy}' x2='{nx:.1f}' y2='{ny:.1f}' stroke='{INK}' stroke-width='4' stroke-linecap='round'/>"
        f"<circle cx='{cx}' cy='{cy}' r='9' fill='{INK}'/><circle cx='{cx}' cy='{cy}' r='3.5' fill='#fff'/>"
        f"<text x='{cx}' y='170' text-anchor='middle' font-size='38' font-weight='800' fill='{col}'>{score:.0f}"
        f"<tspan font-size='14' fill='{MUTED}' font-weight='700'>/100</tspan></text>"
        f"<text x='{cx}' y='188' text-anchor='middle' font-size='12' font-weight='700' fill='{MUTED}'>{_t(label_below)}</text>"
        "</svg>"
    )


def _ring_svg(value, color, center_text=None, size=150, sub=""):
    value = clamp(num(value, 0))
    r = 52
    circ = 2 * math.pi * r
    dash = circ * value / 100
    center_text = center_text if center_text is not None else f"{value:.0f}%"
    return (
        f"<svg viewBox='0 0 150 150' style='max-width:{size}px;margin:0 auto' role='img' aria-label='{_t(center_text)}'>"
        f"<circle cx='75' cy='75' r='{r}' fill='none' stroke='#EDF0F7' stroke-width='14'/>"
        f"<circle cx='75' cy='75' r='{r}' fill='none' stroke='{color}' stroke-width='14' stroke-linecap='round' "
        f"stroke-dasharray='{dash:.2f} {circ:.2f}' transform='rotate(-90 75 75)'/>"
        f"<text x='75' y='{80 if not sub else 76}' text-anchor='middle' font-size='27' font-weight='800' fill='{INK}'>{_t(center_text)}</text>"
        + (f"<text x='75' y='96' text-anchor='middle' font-size='11' font-weight='700' fill='{MUTED}'>{_t(sub)}</text>" if sub else "")
        + "</svg>"
    )


# --------------------------------------------------------------------------- #
# SVG chart visuals (render in an iframe)
# --------------------------------------------------------------------------- #
def risk_summary_visual(risk):
    """Needle gauge for the overall risk score plus a ring for the success estimate."""
    score = num(risk.get("overall_risk_score"))
    if score is None:
        return _empty_visual("No overall risk score returned yet.")
    level = risk.get("risk_level") or risk_band(score)
    prob = num(risk.get("success_probability"))
    gauge = (
        f"<div style='flex:1 1 230px;max-width:300px'>{_gauge_svg(score, _format_risk_label(level))}</div>"
    )
    ring = ""
    if prob is not None:
        label = risk.get("success_label") or risk_band(prob)
        ring = (
            "<div style='flex:1 1 150px;max-width:190px;text-align:center'>"
            f"{_ring_svg(prob, band_color(label, success=True), sub='success')}"
            f"<span class='badge' style='background:{band_color(label, success=True)}22;color:{band_color(label, success=True)};margin-top:6px'>"
            f"{_t(label)} success estimate</span></div>"
        )
    body = f"<div class='flex' style='margin-top:6px'>{gauge}{ring}</div>"
    return Visual(_doc(_panel("Overall risk and success estimate", body,
                              "The success estimate is 100 minus the risk score. It is a screening estimate, not a trained forecast.")), 330)


def radar_visual(series, title="Risk profile", caption="Distance from the centre = risk score. A larger shape means more risk."):
    """Radar chart. series = [(name, [(category, score), ...], colour), ...]."""
    series = [s for s in series if s[1]]
    if not series:
        return _empty_visual("Generate a risk assessment to see the risk profile.")
    cats = [c for c, _ in series[0][1]]
    n = len(cats)
    if n < 3:
        return _empty_visual("At least three risk categories are needed for a radar chart.")
    cx, cy, R = 240, 160, 104
    angle = lambda i: -90 + i * 360 / n
    grid = ""
    for frac in (0.25, 0.5, 0.75, 1.0):
        pts = " ".join(f"{_polar_screen(cx, cy, R * frac, angle(i))[0]:.1f},{_polar_screen(cx, cy, R * frac, angle(i))[1]:.1f}" for i in range(n))
        grid += f"<polygon points='{pts}' fill='none' stroke='#DCE3F0' stroke-width='1'/>"
    for frac in (0.25, 0.5, 0.75, 1.0):
        gx, gy = _polar_screen(cx, cy, R * frac, angle(0) + 180 / n)
        grid += f"<text x='{gx:.1f}' y='{gy + 3:.1f}' font-size='9.5' fill='#8A97B0' font-weight='700' text-anchor='middle'>{int(frac * 100)}</text>"
    axes = "".join(
        f"<line x1='{cx}' y1='{cy}' x2='{_polar_screen(cx, cy, R, angle(i))[0]:.1f}' y2='{_polar_screen(cx, cy, R, angle(i))[1]:.1f}' stroke='#DCE3F0'/>"
        for i in range(n)
    )
    shapes, labels = "", ""
    for si, (name, pairs, color) in enumerate(series):
        lookup = dict(pairs)
        pts = [(_polar_screen(cx, cy, R * clamp(num(lookup.get(c), 0)) / 100, angle(i))) for i, c in enumerate(cats)]
        poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        shapes += f"<polygon points='{poly}' fill='{color}' fill-opacity='.18' stroke='{color}' stroke-width='2.5' stroke-linejoin='round'/>"
        if len(series) == 1:
            for (x, y), c in zip(pts, cats):
                shapes += f"<circle cx='{x:.1f}' cy='{y:.1f}' r='5' fill='{band_color(lookup.get(c))}' stroke='#fff' stroke-width='2'/>"
    for i, c in enumerate(cats):
        x, y = _polar_screen(cx, cy, R + 22, angle(i))
        cosv = math.cos(math.radians(angle(i)))
        anchor = "start" if cosv > 0.3 else "end" if cosv < -0.3 else "middle"
        extra = ""
        if len(series) == 1:
            sc = num(dict(series[0][1]).get(c), 0)
            extra = f"<tspan dx='6' font-size='13' font-weight='800' fill='{band_color(sc)}'>{sc:.0f}</tspan>"
        labels += (f"<text x='{x:.1f}' y='{y:.1f}' text-anchor='{anchor}' font-size='12.5' font-weight='700' fill='{INK}'>{_t(c)}{extra}</text>")
    legend = ""
    if len(series) > 1:
        legend = "<div class='flex' style='margin-top:6px'>" + "".join(
            f"<div class='lg'><i style='background:{col};border-radius:50%'></i>{_t(nm)}</div>" for nm, _, col in series
        ) + "</div>"
    svg = f"<svg viewBox='0 0 480 322' style='max-width:520px;margin:0 auto' role='img' aria-label='{_t(title)}'>{grid}{axes}{shapes}{labels}</svg>"
    return Visual(_doc(_panel(title, svg + legend, caption)), 460 if legend else 425)


def _polar_screen(cx, cy, r, deg):
    rad = math.radians(deg)
    return cx + r * math.cos(rad), cy + r * math.sin(rad)


def category_bars_visual(categories, title="Risk by category", caption="Ranked highest first. Vertical marks show the Medium (40) and High (70) thresholds."):
    rows = [c for c in categories if isinstance(c, dict) and num(c.get("score")) is not None]
    if not rows:
        return _empty_visual("No category scores available yet.")
    rows.sort(key=lambda c: -num(c["score"]))
    out = ""
    for i, c in enumerate(rows):
        score = clamp(num(c["score"]))
        col = band_color(score)
        level = c.get("priority_level") or risk_band(score)
        out += (
            f"<div class='brow'><div class='top'><span>{_t(c.get('category', 'Risk'))} "
            f"<span class='badge' style='background:{col}22;color:{band_color(score)}'>{_t(level)}</span></span><b>{score:.0f}</b></div>"
            f"<div class='track' style='margin-top:7px'><div class='fill' style='width:{score}%;background:{col};animation-delay:{i * 0.07:.2f}s'></div>"
            "<div class='tick' style='left:40%'></div><div class='tick' style='left:70%'></div></div></div>"
        )
    return Visual(_doc(_panel(title, out, caption)), 96 + 58 * len(rows))


def heat_tiles_html(categories):
    """Row of colour tiles, one per risk category (card markup)."""
    rows = [c for c in categories if isinstance(c, dict) and num(c.get("score")) is not None]
    if not rows:
        return ""
    tiles = "".join(
        f"<div class='fp-card' style='border-top:5px solid {band_color(c['score'])};padding:12px 14px'>"
        f"<div class='meta'>{_t(c.get('category'))}</div>"
        f"<div style='font-family:var(--fp-font);font-weight:800;font-size:1.7rem;color:{band_color(c['score'])}'>{num(c['score']):.0f}</div>"
        f"<span class='fp-badge {badge_class(c.get('priority_level') or risk_band(c['score']))}'>{_t(c.get('priority_level') or risk_band(c['score']))}</span></div>"
        for c in rows
    )
    return _flat(f"<div class='fp-grid-3' style='grid-template-columns:repeat(auto-fit,minmax(130px,1fr))'>{tiles}</div>")


def feasibility_visual(feasibility):
    score = num((feasibility or {}).get("feasibility_score"))
    if score is None:
        return _empty_visual("Generate feasibility to see the score.")
    label = feasibility.get("feasibility_level") or feasibility.get("feasibility_label") or ("High" if score >= 70 else "Moderate" if score >= 40 else "Low")
    color = band_color(label, success=False) if str(label).lower() in {"low", "moderate", "medium", "high"} else SLATE
    # Feasibility: high is good, so map levels to the success scale.
    color = {"high": LOW, "moderate": MED, "medium": MED, "low": HIGH}.get(str(label).lower(), SLATE)
    ring = f"<div style='flex:1 1 150px;max-width:180px;text-align:center'>{_ring_svg(score, color, sub=str(label))}</div>"
    metric_rows = ""
    metrics = feasibility.get("metrics") if isinstance(feasibility.get("metrics"), dict) else feasibility
    names = [("Team capability", "team_capability"), ("Competitive advantage", "competitive_advantage"),
             ("Resource availability", "resource_availability"), ("Financial sustainability", "financial_sustainability")]
    for i, (nm, key) in enumerate(names):
        v = num(metrics.get(key))
        if v is None:
            continue
        c = LOW if v >= 70 else MED if v >= 40 else HIGH
        metric_rows += (
            f"<div class='brow' style='margin-top:10px'><div class='top'><span>{nm}</span><b>{v:.0f}%</b></div>"
            f"<div class='track' style='margin-top:6px'><div class='fill' style='width:{clamp(v)}%;background:{c};animation-delay:{i * .07:.2f}s'></div></div></div>"
        )
    metrics_box = f"<div style='flex:2 1 220px;min-width:200px'>{metric_rows}</div>" if metric_rows else ""
    cap = "Rule-based screening from the saved risk score. Higher is better."
    return Visual(_doc(_panel("Project feasibility", f"<div class='flex' style='margin-top:6px'>{ring}{metrics_box}</div>", cap)), 300 if metric_rows else 270)


def donut_visual(title, segments, center_value=None, center_label="", caption=None, unit=""):
    """Donut chart. segments = [(label, value, colour), ...]."""
    segs = [(l, num(v, 0), c) for l, v, c in segments if num(v, 0) > 0]
    total = sum(v for _, v, _ in segs)
    if not segs or total <= 0:
        return _empty_visual(f"No data yet for {title.lower()}.")
    r = 54
    circ = 2 * math.pi * r
    offset = 0.0
    arcs = ""
    for label, v, col in segs:
        length = circ * v / total
        gap = 3 if len(segs) > 1 else 0
        arcs += (f"<circle cx='80' cy='80' r='{r}' fill='none' stroke='{col}' stroke-width='24' "
                 f"stroke-dasharray='{max(length - gap, 0.1):.2f} {circ:.2f}' stroke-dashoffset='{-offset:.2f}' transform='rotate(-90 80 80)'>"
                 f"<title>{_t(label)}: {v:g}{unit}</title></circle>")
        offset += length
    cv = center_value if center_value is not None else f"{total:g}"
    svg = (f"<svg viewBox='0 0 160 160' style='max-width:170px' role='img' aria-label='{_t(title)}'>"
           f"<circle cx='80' cy='80' r='{r}' fill='none' stroke='#EDF0F7' stroke-width='24'/>{arcs}"
           f"<text x='80' y='{80 if center_label else 87}' text-anchor='middle' font-size='26' font-weight='800' fill='{INK}'>{_t(cv)}</text>"
           + (f"<text x='80' y='98' text-anchor='middle' font-size='11' font-weight='700' fill='{MUTED}'>{_t(center_label)}</text>" if center_label else "")
           + "</svg>")
    legend = "".join(
        f"<div class='lg'><i style='background:{col}'></i>{_t(l)}<span>{v:g}{unit}</span>"
        + ("" if unit == "%" else f"<em>{v / total * 100:.0f}%</em>") + "</div>"
        for l, v, col in segs
    )
    body = f"<div class='flex' style='margin-top:8px'><div style='flex:0 1 170px'>{svg}</div><div class='legend'>{legend}</div></div>"
    return Visual(_doc(_panel(title, body, caption)), (270 if caption else 245) + 24 * max(0, len(segs) - 4))


def _nice_step(raw):
    """Round a raw tick step to 1, 2, 2.5 or 5 times a power of ten."""
    if raw <= 0:
        return 1
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def scatter_visual(points, title="Risk vs budget", caption="Each dot is a project with a saved risk assessment. Lower and further right means less risk for more budget."):
    """points = [(name, budget, risk_score), ...]"""
    pts = [(n, num(b, 0), num(r)) for n, b, r in points if num(r) is not None]
    if not pts:
        return _empty_visual("Generate a risk assessment for a project to plot it here.")
    W, H, L, B, T, Rm = 560, 300, 54, 44, 14, 20
    pw, ph = W - L - Rm, H - B - T
    bmax = max(b for _, b, _ in pts)
    step = _nice_step((bmax * 1.15 if bmax > 0 else 1) / 4)
    xmax = step * max(1, math.ceil((bmax * 1.15 if bmax > 0 else 1) / step))
    xs = lambda b: L + (b / xmax) * pw
    ys = lambda s: T + ph - (s / 100) * ph
    zones = "".join(
        f"<rect x='{L}' y='{ys(hi):.1f}' width='{pw}' height='{ys(lo) - ys(hi):.1f}' fill='{col}' fill-opacity='.10'/>"
        for lo, hi, col in ((0, 40, LOW), (40, 70, MED), (70, 100, HIGH))
    )
    grid = "".join(
        f"<line x1='{L}' x2='{L + pw}' y1='{ys(v):.1f}' y2='{ys(v):.1f}' stroke='#DCE3F0'/>"
        f"<text x='{L - 8}' y='{ys(v) + 4:.1f}' text-anchor='end' font-size='11' fill='{MUTED}' font-weight='700'>{v}</text>"
        for v in (0, 25, 40, 70, 100)
    )
    xt = "".join(
        f"<text x='{xs(v):.1f}' y='{T + ph + 18}' text-anchor='middle' font-size='11' fill='{MUTED}' font-weight='700'>{money(v)}</text>"
        for v in [step * k for k in range(int(round(xmax / step)) + 1)]
    )
    dots, seen = "", []
    for i, (name, b, s) in enumerate(pts):
        x, y = xs(b), ys(s)
        flip = x > L + pw * 0.72
        ly = y - 11
        # Nudge labels that would overlap an earlier one.
        while any(abs(ly - py) < 13 and abs(x - px) < 90 for px, py in seen):
            ly += 14
        seen.append((x, ly))
        label = name if len(name) <= 18 else name[:17] + "..."
        dots += (f"<circle cx='{x:.1f}' cy='{y:.1f}' r='9' fill='{band_color(s)}' stroke='#fff' stroke-width='2.5'><title>{_t(name)}: risk {s:.0f}, budget {money(b)}</title></circle>"
                 f"<text x='{x + (-13 if flip else 13):.1f}' y='{ly + 4:.1f}' text-anchor='{'end' if flip else 'start'}' font-size='12' font-weight='700' fill='{INK}'>{_t(label)}</text>")
    axis_titles = (f"<text x='{L + pw / 2}' y='{H - 4}' text-anchor='middle' font-size='11.5' fill='{MUTED}' font-weight='700'>Budget (USD)</text>"
                   f"<text transform='translate(14 {T + ph / 2}) rotate(-90)' text-anchor='middle' font-size='11.5' fill='{MUTED}' font-weight='700'>Risk score</text>")
    svg = f"<svg viewBox='0 0 {W} {H}' style='max-width:760px;margin:0 auto' role='img' aria-label='{_t(title)}'>{zones}{grid}{xt}{axis_titles}{dots}</svg>"
    return Visual(_doc(_panel(title, svg, caption)), 500)


def balance_visual(title, left, right, caption=None):
    """Two-sided proportion bar. left/right = (label, count, colour)."""
    (ll, ln, lc), (rl, rn, rc) = left, right
    total = ln + rn
    if total == 0:
        return _empty_visual(f"No data yet for {title.lower()}.", 100)
    lw = max(ln / total * 100, 8) if ln else 0
    rw = 100 - lw if rn else 0
    lw = 100 - rw if not rn else lw
    body = (
        "<div class='split'>"
        + (f"<div style='width:{lw:.1f}%;background:{lc}'>{ln}</div>" if ln else "")
        + (f"<div style='width:{rw:.1f}%;background:{rc};transform-origin:right'>{rn}</div>" if rn else "")
        + f"</div><div class='splitlbl'><span style='color:{lc}'>{_t(ll)}</span><span style='color:{rc}'>{_t(rl)}</span></div>"
    )
    return Visual(_doc(_panel(title, body, caption)), 150 if caption else 125)


def swot_balance_visual(swot):
    counts = {k: len(_list((swot or {}).get(k))) for k in ("strengths", "weaknesses", "opportunities", "threats")}
    if not any(counts.values()):
        return _empty_visual("Generate SWOT to see the strategic balance.", 100)

    def split(left, right):
        total = (left[1] + right[1]) or 1
        lw = max(left[1] / total * 100, 10) if left[1] else 0
        rw = 100 - lw if right[1] else 0
        if not right[1]:
            lw = 100
        return (
            "<div class='split'>"
            + (f"<div style='width:{lw:.1f}%;background:{left[2]}'>{left[1]}</div>" if left[1] else "")
            + (f"<div style='width:{rw:.1f}%;background:{right[2]};transform-origin:right'>{right[1]}</div>" if right[1] else "")
            + f"</div><div class='splitlbl'><span style='color:{left[2]}'>{left[0]}</span><span style='color:{right[2]}'>{right[0]}</span></div>"
        )

    helpful, harmful = counts["strengths"] + counts["opportunities"], counts["weaknesses"] + counts["threats"]
    internal, external = counts["strengths"] + counts["weaknesses"], counts["opportunities"] + counts["threats"]
    body = (
        "<div class='brow'><div class='top'><span>Helpful vs harmful</span></div>"
        + split((f"Helpful: strengths + opportunities", helpful, LOW_TXT), (f"Harmful: weaknesses + threats", harmful, HIGH))
        + "</div><div class='brow' style='margin-top:20px'><div class='top'><span>Inside vs outside the project</span></div>"
        + split((f"Internal: strengths + weaknesses", internal, INDIGO), (f"External: opportunities + threats", external, SKY))
        + "</div>"
    )
    return Visual(_doc(_panel("Strategic balance", body, "Counts of SWOT items. A balance leaning right means more to defend against.")), 270)


_UNIT_WEEKS = {"day": 1 / 7, "week": 1, "month": 4.345, "quarter": 13.0, "year": 52.0}


def _parse_timeline(text):
    """'Months 1-2' -> (start_week, end_week, unit). Returns None if unreadable."""
    if not text:
        return None
    m = re.search(r"(day|week|month|quarter|year)s?\s*(\d+)\s*(?:-|–|—|to)\s*(\d+)", str(text), re.I)
    if m:
        unit, a, b = m.group(1).lower(), int(m.group(2)), int(m.group(3))
    else:
        m = re.search(r"(day|week|month|quarter|year)s?\s*(\d+)", str(text), re.I)
        if not m:
            return None
        unit, a = m.group(1).lower(), int(m.group(2))
        b = a
    if b < a:
        a, b = b, a
    f = _UNIT_WEEKS[unit]
    return (a - 1) * f, b * f, unit


def timeline_visual(phases, title="Roadmap timeline", caption="Bar length follows each phase's timeline. Colour shows priority."):
    phases = [p for p in (phases or []) if isinstance(p, dict)]
    if not phases:
        return _empty_visual("Generate the roadmap to see its timeline.")
    parsed, cursor, unit0 = [], 0.0, None
    for p in phases:
        res = _parse_timeline(p.get("timeline"))
        if res is None:
            res = (cursor, cursor + 4, "week")
        parsed.append(res)
        unit0 = unit0 or res[2]
        cursor = max(cursor, res[1])
    total = max(e for _, e, _ in parsed) or 1
    unit = unit0 or "week"
    step_w = _UNIT_WEEKS[unit]
    ticks_n = max(1, round(total / step_w))
    while ticks_n > 12:
        step_w *= 2
        ticks_n = max(1, round(total / step_w))
    label_w, W = 230, 700
    pw = W - label_w - 36
    xs = lambda wk: label_w + wk / total * pw
    row_h, top = 46, 30
    H = top + row_h * len(phases) + 8
    grid = ""
    for i in range(ticks_n + 1):
        wk = min(i * step_w, total)
        grid += f"<line x1='{xs(wk):.1f}' x2='{xs(wk):.1f}' y1='{top - 6}' y2='{H - 8}' stroke='#E2E7F1'/>"
        if i >= 1:
            mid = (min((i - 1) * step_w, total) + wk) / 2
            grid += (f"<text x='{xs(mid):.1f}' y='{top - 12}' font-size='11' font-weight='700' fill='{MUTED}' text-anchor='middle'>"
                     f"{unit.title()} {int(round(i * step_w / _UNIT_WEEKS[unit]))}</text>")
    bars = ""
    for i, (p, (s, e, _)) in enumerate(zip(phases, parsed)):
        y = top + i * row_h
        col = band_color(p.get("priority") or "", success=False) if str(p.get("priority") or "").title() in {"Low", "Medium", "High"} else SLATE
        title_txt = str(p.get("title") or f"Phase {i + 1}")
        short = title_txt if len(title_txt) <= 34 else title_txt[:33] + "..."
        bw = max(xs(e) - xs(s), 10)
        phase_no = p.get('phase_number', i + 1)
        bars += (
            f"<text x='{label_w - 12}' y='{y + 17}' text-anchor='end' font-size='12.5' font-weight='800' fill='{INK}'>Phase {_t(phase_no)}</text>"
            f"<text x='{label_w - 12}' y='{y + 32}' text-anchor='end' font-size='11' font-weight='600' fill='{MUTED}'>{_t(short)}</text>"
            f"<rect x='{xs(s):.1f}' y='{y + 6}' width='{bw:.1f}' height='28' rx='8' fill='{col}'><title>{_t(title_txt)}: {_t(p.get('timeline', ''))}</title></rect>"
            f"<text x='{xs(s) + 10:.1f}' y='{y + 24}' font-size='11.5' font-weight='800' fill='#fff'>{_t(p.get('timeline', ''))}</text>"
        )
    legend = "<div class='flex' style='margin-top:6px;justify-content:flex-start'>" + "".join(
        f"<div class='lg'><i style='background:{c}'></i>{n} priority</div>" for n, c in (("High", HIGH), ("Medium", MED), ("Low", LOW))
    ) + "</div>"
    svg = f"<svg viewBox='0 0 {W} {H}' style='max-width:760px;margin:0 auto' role='img' aria-label='{_t(title)}'>{grid}{bars}</svg>"
    return Visual(_doc(_panel(title, svg + legend, caption)), int(H * 760 / W) + 130)


# --------------------------------------------------------------------------- #
# Card markup (render with show_html)
# --------------------------------------------------------------------------- #
def hero_html(stats=None):
    stats_html = ""
    if stats:
        stats_html = "<div class='fp-hero-stats'>" + "".join(
            f"<div class='fp-hero-stat'><div class='v'>{_t(v)}</div><div class='l'>{_t(l)}</div></div>" for v, l in stats
        ) + "</div>"
    return _flat(
        "<div class='fp-hero'><div>"
        "<div class='fp-brand'>Failure <b>Prediction</b> AI</div>"
        "<div class='fp-hero-sub'>Startup &amp; Project Risk Analyzer</div>"
        "<div class='fp-hero-tag'><span>Predict risks</span><span>&middot;</span><span>Mitigate failures</span><span>&middot;</span><span>Ensure success</span></div>"
        f"</div>{stats_html}</div>"
    )


def kpi_html(items):
    """items = [(label, value, sub, colour), ...]"""
    cards = "".join(
        f"<div class='fp-kpi' style='--kc:{c}'><div class='l'>{_t(l)}</div><div class='v'>{_t(v)}</div>"
        + (f"<div class='s'>{_t(s)}</div>" if s else "") + "</div>"
        for l, v, s, c in items
    )
    return _flat(f"<div class='fp-kpis'>{cards}</div>")


def section_html(title, subtitle=None):
    return _flat(f"<div class='fp-section'>{_t(title)}</div>" + (f"<div class='fp-section-sub'>{_t(subtitle)}</div>" if subtitle else ""))


def empty_html(message):
    return _flat(f"<div class='fp-empty'>{_t(message)}</div>")


def swot_matrix_html(swot):
    swot = swot or {}
    order = [("strengths", "Strengths"), ("weaknesses", "Weaknesses"), ("opportunities", "Opportunities"), ("threats", "Threats")]
    quads = ""
    for key, title in order:
        items = _list(swot.get(key))
        col = SWOT_COLORS[key]
        lis = "".join(f"<li>{_t(as_text(i))}</li>" for i in items) or "<li style='list-style:none;margin-left:-18px;color:#7B879E'>No items returned.</li>"
        quads += (
            f"<div class='fp-q' style='--qc:{col};--qbg:{SWOT_BG[key]};--qb:{col}55'>"
            f"<div class='h'><span>{title}</span><span class='n'>{len(items)}</span></div><ul>{lis}</ul></div>"
        )
    return _flat(f"<div class='fp-swot'>{quads}</div>")


def risk_factor_cards_html(factors):
    factors = [f for f in (factors or []) if isinstance(f, dict)]
    if not factors:
        return empty_html("No key risk factors returned.")
    cards = ""
    for f in factors:
        score = num(f.get("score"), 0)
        level = f.get("priority_level") or risk_band(score)
        col = band_color(score)
        cards += (
            f"<div class='fp-card' style='border-top:5px solid {col}'><div class='fp-row'><h5>{_t(f.get('category', 'Risk'))}</h5>"
            f"<span class='fp-badge {badge_class(level)}'>{_t(level)} &middot; {score:.0f}/100</span></div>"
            f"<div class='fp-bar'><i style='width:{clamp(score)}%;background:{col}'></i></div><p>{_t(f.get('description', ''))}</p></div>"
        )
    return _flat(f"<div class='fp-grid-3'>{cards}</div>")


def competitor_cards_html(competitors):
    comps = [c for c in (competitors or []) if c not in (None, "")]
    if not comps:
        return empty_html("No competitor information available.")
    cards = ""
    for i, c in enumerate(comps):
        if not isinstance(c, dict):
            c = {"name": str(c)}
        name = str(c.get("name") or "Competitor")
        col = SERIES[i % len(SERIES)]
        site = c.get("website")
        link = (f"<div style='margin-top:8px'><a href='{_t(site)}' target='_blank' rel='noopener noreferrer'>Visit website</a></div>"
                if site and str(site).lower().startswith(("https://", "http://")) else "")
        extra = "".join(
            f"<div class='lbl'>{_t(str(k).replace('_', ' ').title())}</div><p style='margin-top:2px'>{_t(', '.join(map(str, v)) if isinstance(v, list) else v)}</p>"
            for k, v in c.items() if k not in {"name", "website", "product", "comparison"} and v not in (None, "", [])
        )
        cards += (
            f"<div class='fp-card fp-comp'><div class='fp-avatar' style='--ac:{col}'>{_t(name[:1].upper())}</div><div style='min-width:0'>"
            f"<h5>{_t(name)}</h5><p style='margin-top:4px'>{_t(c.get('product', ''))}</p>"
            + (f"<div class='lbl'>How it compares</div><p style='margin-top:2px'>{_t(c['comparison'])}</p>" if c.get("comparison") else "")
            + extra + link + "</div></div>"
        )
    return _flat(f"<div class='fp-grid-2'>{cards}</div>")


def chips_html(items, empty="No items available.", color=INDIGO):
    items = [as_text(i) for i in _list(items)]
    if not items:
        return empty_html(empty)
    if any(len(i) > 48 for i in items):
        return point_cards_html(items, color)
    return _flat("<div class='fp-chips'>" + "".join(f"<span class='fp-chip'>{_t(i)}</span>" for i in items) + "</div>")


def point_cards_html(items, color, empty="No items available."):
    """Opportunities / challenges as a stack of coloured cards."""
    items = _list(items)
    if not items:
        return empty_html(empty)
    cards = "".join(
        f"<div class='fp-card' style='border-left:5px solid {color};padding:12px 16px;margin-bottom:10px'><p style='margin:0'>{_t(as_text(i))}</p></div>"
        for i in items
    )
    return _flat(cards)


def recommendation_board_html(recs):
    recs = [r for r in (recs or []) if isinstance(r, dict)]
    if not recs:
        return empty_html("Recommendations have not been generated yet.")
    cols = ""
    for pr, col in (("High", HIGH), ("Medium", MED), ("Low", LOW)):
        group = [r for r in recs if str(r.get("priority", "")).title() == pr]
        other = pr == "Low" and [r for r in recs if str(r.get("priority", "")).title() not in {"High", "Medium", "Low"}]
        group = group + (other or [])
        if not group:
            continue
        def one(r, col=col):
            return (f"<div class='fp-item' style='--ic:{col}'><b>{_t(r.get('recommendation_text', 'Recommendation'))}</b>"
                    + (f"<span>{_t(r['expected_benefit'])}</span>" if r.get("expected_benefit") else "") + "</div>")
        cards = "".join(one(r) for r in group[:5])
        if len(group) > 5:
            cards += (f"<details class='fp-more'><summary>Show {len(group) - 5} more</summary>"
                      + "".join(one(r) for r in group[5:]) + "</details>")
        cols += (f"<div class='fp-col'><div class='fp-col-h'><span><i class='dot' style='background:{col}'></i>{pr} priority</span>"
                 f"<span class='fp-badge fp-b-neutral'>{len(group)}</span></div>{cards}</div>")
    return _flat(f"<div class='fp-board'>{cols}</div>")


def mitigation_cards_html(mitigations):
    items = [m for m in (mitigations or []) if isinstance(m, dict)]
    if not items:
        return empty_html("No risk mitigation strategies have been generated yet.")
    items.sort(key=lambda m: -(num(m.get("risk_score"), 0)))
    cards = ""
    for m in items:
        score = num(m.get("risk_score"), 0)
        col = band_color(score)
        level = m.get("priority_level") or risk_band(score)
        cards += (
            f"<div class='fp-card' style='border-top:5px solid {col}'><div class='fp-row'><h5>{_t(m.get('risk_category', 'Risk'))}</h5>"
            f"<span class='fp-badge {badge_class(level)}'>{_t(level)} &middot; {score:.0f}/100</span></div>"
            f"<div class='fp-bar'><i style='width:{clamp(score)}%;background:{col}'></i></div>"
            f"<div class='meta' style='margin-top:12px'>The risk</div><p style='margin-top:2px'>{_t(m.get('risk_description', ''))}</p>"
            f"<div class='meta' style='margin-top:12px'>What to do</div><p style='margin-top:2px'><b>{_t(m.get('mitigation_strategy', ''))}</b></p>"
            f"<div class='meta' style='margin-top:12px'>How you will know it worked</div><p style='margin-top:2px'>{_t(m.get('expected_impact', ''))}</p></div>"
        )
    return _flat(f"<div class='fp-grid-2'>{cards}</div>")


def budget_rows_html(allocation, colors=None):
    rows = [r for r in (allocation or []) if isinstance(r, dict)]
    if not rows:
        return ""
    out = ""
    for i, r in enumerate(rows):
        col = SERIES[i % len(SERIES)]
        pct = num(r.get("percentage"), 0)
        amt = num(r.get("estimated_amount"))
        out += (
            f"<div class='fp-brow'><i class='sw' style='background:{col}'></i><div><div class='n'>{_t(r.get('category', 'Category'))}</div>"
            f"<div class='r'>{_t(r.get('rationale', ''))}</div></div>"
            f"<div class='a'>{pct:g}%" + (f"<small>{money(amt)}</small>" if amt is not None else "") + "</div></div>"
        )
    return _flat(f"<div class='fp-card' style='padding:6px 18px'>{out}</div>")


def budget_donut_visual(allocation, budget=None):
    rows = [r for r in (allocation or []) if isinstance(r, dict) and num(r.get("percentage"), 0) > 0]
    segs = [(r.get("category", "Category"), num(r.get("percentage")), SERIES[i % len(SERIES)]) for i, r in enumerate(rows)]
    return donut_visual("Budget allocation", segs, center_value=money(budget) if budget else "100%", center_label="total budget" if budget else "allocated",
                        caption="Share of the budget the financial plan assigns to each area.", unit="%")


def pipeline_html(steps, title=None):
    """steps = [(label, done_bool), ...]"""
    out = "".join(
        f"<div class='fp-step {'done' if done else ''}'><div class='c'>{'&#10003;' if done else i + 1}</div><div class='t'>{_t(label)}</div></div>"
        for i, (label, done) in enumerate(steps)
    )
    return _flat(f"<div class='fp-steps' role='list' aria-label='{_t(title or 'Analysis progress')}'>{out}</div>")


def agent_flow_html(agent_result):
    agent_result = agent_result or {}
    math_res = agent_result.get("math") or {}
    nodes = [
        ("R", "Research agent", "Collects public information about the market and competitors.", bool(agent_result.get("research")), INDIGO),
        ("M", "Math agent", "Checks the supplied calculations and explains what they mean for the project.", bool(math_res.get("analysis") or math_res.get("calculations")), TEAL),
        ("C", "Code review agent", "Statically reviews the code sample. Code is never executed.", bool(agent_result.get("code_analysis")), VIOLET),
    ]
    out = ""
    for i, (ic, name, desc, done, col) in enumerate(nodes):
        status = "<span class='fp-badge fp-b-low'>Completed</span>" if done else "<span class='fp-badge fp-b-neutral'>Not run yet</span>"
        out += (f"<div class='fp-node' style='--nc:{col}'><div class='ic'>{ic}</div><div style='flex:1'><div class='fp-row'><b>{name}</b>{status}</div>"
                f"<div class='d'>{desc}</div></div></div>")
        if i < len(nodes) - 1:
            out += "<div class='fp-link'></div>"
    ctx = agent_result.get("coordination_context") or {}
    flags = [("Market analysis used", ctx.get("market_analysis_used")), ("Risk assessment used", ctx.get("risk_assessment_used")),
             ("Research shared with math and code", ctx.get("research_shared_with_math_and_code")), ("Math shared with code", ctx.get("math_shared_with_code"))]
    chips = "".join(f"<span class='fp-chip {'on' if v else 'off'}'>{'&#10003; ' if v else ''}{_t(k)}</span>" for k, v in flags if v is not None)
    orch = f"<div class='meta' style='margin:10px 0 2px;color:var(--fp-muted);font-weight:700'>Orchestrated by {_t(ctx.get('orchestrator', 'LangGraph'))}</div>"
    return _flat(f"<div class='fp-flow'>{out}</div>{orch}<div class='fp-chips'>{chips}</div>")


# --------------------------------------------------------------------------- #
# More builders used by the planning pages
# --------------------------------------------------------------------------- #
def hbar_visual(title, items, caption=None, fmt=None, empty="No data yet."):
    """Horizontal bars. items = [(label, value, colour), ...] drawn largest first."""
    rows = [(l, num(v, 0), c) for l, v, c in items if num(v, 0) > 0]
    if not rows:
        return _empty_visual(empty)
    rows.sort(key=lambda r: -r[1])
    top = rows[0][1]
    fmt = fmt or (lambda v: f"{v:g}")
    out = ""
    for i, (label, v, col) in enumerate(rows):
        out += (f"<div class='brow'><div class='top'><span>{_t(label)}</span><b>{_t(fmt(v))}</b></div>"
                f"<div class='track' style='margin-top:7px'><div class='fill' style='width:{v / top * 100:.1f}%;background:{col};animation-delay:{i * .07:.2f}s'></div></div></div>")
    return Visual(_doc(_panel(title, out, caption)), (92 if caption else 70) + 52 * len(rows))


def text_card_html(title, text, color=INDIGO):
    if not text:
        return ""
    return _flat(f"<div class='fp-card' style='border-left:5px solid {color}'><h5>{_t(title)}</h5><p>{_t(text)}</p></div>")


def numbered_steps_html(steps, title=None):
    """An ordered plan. Numbering is meaningful here: the steps are a sequence."""
    steps = [as_text(s) for s in _list(steps)]
    if not steps:
        return ""
    out = "".join(
        f"<div class='fp-node' style='--nc:{INDIGO};margin-bottom:8px'><div class='ic'>{i}</div>"
        f"<div style='flex:1;color:#26324C;font-size:.94rem;line-height:1.5'>{_t(s)}</div></div>"
        for i, s in enumerate(steps, 1)
    )
    return _flat(out)


def idea_cards_html(sections):
    """sections = [(title, items, colour), ...] -> cards with bullet lists. Empty sections are skipped."""
    cards = ""
    for title, items, color in sections:
        items = [as_text(i) for i in _list(items)]
        if not items:
            continue
        lis = "".join(f"<li>{_t(i)}</li>" for i in items)
        cards += (f"<div class='fp-card' style='border-top:5px solid {color}'><div class='fp-row'><h5>{_t(title)}</h5>"
                  f"<span class='fp-badge fp-b-neutral'>{len(items)}</span></div>"
                  f"<ul style='margin:8px 0 0;padding-left:18px;color:#26324C;font-size:.93rem;line-height:1.5'>{lis}</ul></div>")
    return _flat(f"<div class='fp-grid-2'>{cards}</div>") if cards else ""


def coverage_html(categories, mitigations):
    """Which risk categories already have a mitigation plan."""
    cats = [c.get("category") for c in (categories or []) if isinstance(c, dict) and c.get("category")]
    if not cats:
        return ""
    done = {m.get("risk_category") for m in (mitigations or []) if isinstance(m, dict)}
    chips = "".join(
        f"<span class='fp-chip {'on' if c in done else 'off'}'>{'&#10003; ' if c in done else ''}{_t(c)}"
        f"{'' if c in done else ' (no plan)'}</span>" for c in cats
    )
    return _flat(f"<div class='fp-chips' aria-label='Mitigation coverage'>{chips}</div>")


def roadmap_status_visual(phases):
    counts = {"Complete": 0, "In progress": 0, "Not started": 0}
    for p in phases or []:
        status = str((p or {}).get("status") or "Not started")
        counts[status if status in counts else "Not started"] += 1
    total = sum(counts.values())
    if not total:
        return _empty_visual("No roadmap phases yet.")
    pct = counts["Complete"] / total * 100
    return donut_visual("Roadmap progress", [("Complete", counts["Complete"], LOW), ("In progress", counts["In progress"], SKY), ("Not started", counts["Not started"], "#C5CEE0")],
                        center_value=f"{pct:.0f}%", center_label="complete", caption="Phase status saved with the roadmap.")


def status_badge_html(status):
    status = str(status or "Not started")
    cls = {"Complete": "fp-b-low", "In progress": "fp-b-info"}.get(status, "fp-b-neutral")
    return f"<span class='fp-badge {cls}'>{_t(status)}</span>"


# =========================================================================== #
# v2: navigation chrome, cockpit hero and advanced visuals
# =========================================================================== #
SECTIONS = [  # (short label, report key) in the order the workflow builds them
    ("Market", "market_analysis"), ("Risk", "risk_assessment"), ("SWOT", "swot"), ("Feasibility", "feasibility"),
    ("Recs", "recommendations"), ("Financial", "financial_plan"), ("Mitigation", "mitigations"),
    ("Roadmap", "roadmap"), ("Agents", "agent_analysis"),
]
RISK_AREAS = ("Financial", "Market", "Technical", "Operational", "Execution")

NAV_CSS = """
#MainMenu,footer,[data-testid="stDecoration"],[data-testid="stToolbar"]{visibility:hidden;height:0;}
/* Sidebar menu */
[data-testid="stSidebar"]{background:#0B1F3A;border-right:0;text-align:left;}
[data-testid="stSidebar"] [data-testid="stSidebarContent"]{padding-top:.6rem;text-align:left;}
[data-testid="stSidebar"] [data-testid="stHtml"]{width:100%;text-align:left;}
[data-testid="stSidebar"] label p,[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p{color:#B8C5DE;}
[data-testid="stSidebar"] .stButton{width:100%;}
[data-testid="stSidebar"] .stButton>button{width:100%;justify-content:flex-start!important;text-align:left;background:transparent;border:0;
  color:#C9D5EC;padding:10px 14px;border-radius:12px;font-weight:700;box-shadow:none;}
[data-testid="stSidebar"] .stButton>button>div{width:100%;justify-content:flex-start!important;text-align:left;}
[data-testid="stSidebar"] .stButton>button>div>span{justify-content:flex-start!important;text-align:left;}
[data-testid="stSidebar"] .stButton>button [data-testid="stMarkdownContainer"],[data-testid="stSidebar"] .stButton>button p{color:inherit;text-align:left;margin:0;}
[data-testid="stSidebar"] .stButton>button [data-testid="stIconMaterial"],[data-testid="stSidebar"] .stButton>button span{color:inherit;}
[data-testid="stSidebar"] .stButton>button:hover{background:#15305A;color:#fff;}
[data-testid="stSidebar"] .stButton>button[kind="primary"],[data-testid="stSidebar"] .stButton>button[data-testid="stBaseButton-primary"]{
  background:rgba(229,72,77,.20);color:#fff;border-left:4px solid #E5484D;padding-left:10px;border-radius:4px 12px 12px 4px;}
[data-testid="stSidebar"] [data-baseweb="select"]>div{background:#12294D;border:1px solid #2A4375;}
[data-testid="stSidebar"] [data-baseweb="select"] *{color:#fff;fill:#fff;}
[data-testid="stSidebar"] hr{border-color:#1E3560;}
.fp-sb-brand{display:flex;align-items:center;gap:12px;padding:6px 8px 14px;}
.fp-sb-mark{width:42px;height:42px;border-radius:12px;background:#12294D;border:1px solid #2A4375;display:flex;align-items:center;justify-content:center;flex:0 0 42px;}
.fp-sb-name{font-family:var(--fp-font);font-weight:800;color:#fff;font-size:1.05rem;line-height:1.15;letter-spacing:-.02em;}
.fp-sb-sub{color:#8EA2C6;font-size:.78rem;font-weight:600;margin-top:2px;}
.fp-sb-label{color:#8EA2C6;font-size:.8rem;font-weight:700;margin:14px 8px 6px;text-align:left;}
.fp-sb-card{background:#12294D;border:1px solid #223C6B;border-radius:14px;padding:12px 14px;margin:8px 0;}
.fp-sb-card .n{color:#fff;font-weight:800;font-size:.95rem;font-family:var(--fp-font);}
.fp-sb-card .m{color:#8EA2C6;font-size:.78rem;margin-top:2px;}
.fp-sb-card .s{display:flex;justify-content:space-between;align-items:baseline;margin-top:10px;color:#B8C5DE;font-size:.8rem;font-weight:600;}
.fp-sb-card .s b{font-family:var(--fp-font);font-size:1.5rem;font-weight:800;}
.fp-sb-bar{height:6px;background:#1E3560;border-radius:999px;margin-top:8px;overflow:hidden;}
.fp-sb-bar i{display:block;height:100%;background:#2F8FE5;border-radius:999px;}
.fp-status{display:inline-flex;align-items:center;gap:8px;font-size:.8rem;font-weight:700;padding:5px 12px;border-radius:999px;}
.fp-status i{width:8px;height:8px;border-radius:50%;display:inline-block;}
.fp-status.on{background:rgba(26,163,122,.16);color:#7EE0BF;} .fp-status.on i{background:#1AA37A;box-shadow:0 0 0 3px rgba(26,163,122,.25);}
.fp-status.off{background:rgba(229,72,77,.16);color:#FFA3A6;} .fp-status.off i{background:#E5484D;}
/* Top bar */
.fp-topbar{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;background:#fff;border:1px solid var(--fp-line);
  border-radius:16px;padding:14px 20px;margin-bottom:16px;}
.fp-tb-title{font-family:var(--fp-font);font-weight:800;font-size:1.45rem;color:var(--fp-ink);letter-spacing:-.025em;line-height:1.15;}
.fp-tb-sub{color:var(--fp-muted);font-size:.9rem;margin-top:2px;}
.fp-tb-right{display:flex;gap:8px;flex-wrap:wrap;align-items:center;}
.fp-tb-chip{background:#EEF1F8;color:#2A3752;border-radius:999px;padding:6px 14px;font-size:.84rem;font-weight:700;}
.fp-tb-chip.live{background:#E6F6F0;color:#0F7B5B;}
.fp-tb-chip.down{background:#FDEBEC;color:#C0343A;}
/* Project tiles */
.fp-tile{background:#fff;border:1px solid var(--fp-line);border-radius:16px;padding:16px 18px 14px;margin-bottom:8px;}
.fp-tile-top{display:flex;justify-content:space-between;gap:10px;align-items:flex-start;}
.fp-tile .nm{font-family:var(--fp-font);font-weight:800;font-size:1.05rem;color:var(--fp-ink);line-height:1.25;}
.fp-tile .mt{color:var(--fp-muted);font-size:.82rem;margin-top:3px;}
.fp-tile-body{display:flex;gap:18px;align-items:center;margin-top:14px;}
.fp-ringcss{width:78px;height:78px;border-radius:50%;flex:0 0 78px;display:flex;align-items:center;justify-content:center;position:relative;
  background:conic-gradient(var(--c) calc(var(--p) * 1%),#EDF0F7 0);}
.fp-ringcss::before{content:"";position:absolute;inset:9px;background:#fff;border-radius:50%;}
.fp-ringcss span{position:relative;font-family:var(--fp-font);font-weight:800;font-size:1.3rem;color:var(--fp-ink);}
.fp-tile-stats{display:flex;gap:22px;flex-wrap:wrap;}
.fp-tile-stats b{display:block;font-family:var(--fp-font);font-weight:800;font-size:1.05rem;color:var(--fp-ink);}
.fp-tile-stats small{color:var(--fp-muted);font-weight:600;font-size:.78rem;}
.fp-verdict{display:flex;gap:14px;align-items:flex-start;background:#fff;border:1px solid var(--fp-line);border-left:6px solid var(--vc);border-radius:14px;padding:14px 18px;margin:8px 0 14px;}
.fp-verdict b{font-family:var(--fp-font);font-size:1.1rem;color:var(--fp-ink);}
.fp-verdict p{margin:4px 0 0;color:#33415C;font-size:.93rem;line-height:1.5;}
.fp-next{background:#fff;border:1px solid var(--fp-line);border-radius:14px;padding:16px 18px;margin:8px 0 14px;border-top:5px solid var(--fp-indigo);}
.fp-next .k{color:var(--fp-muted);font-weight:700;font-size:.82rem;}
.fp-next .t{font-family:var(--fp-font);font-weight:800;font-size:1.25rem;color:var(--fp-ink);margin-top:2px;}
.fp-next p{margin:6px 0 0;color:#33415C;font-size:.93rem;line-height:1.5;}
"""
GLOBAL_CSS += NAV_CSS

PAGE_SURFACE_CSS = _flat(f"""
:root{{--fp-page-surface:{PAGE_SURFACE};}}
html,body,.stApp,[data-testid="stApp"],[data-testid="stAppViewContainer"],[data-testid="stMain"],section.main{{background:linear-gradient(180deg,#F1F4FB 0%,#EAEEF9 100%) fixed!important;background-color:var(--fp-page-surface)!important;}}
[data-testid="stAppViewBlockContainer"],[data-testid="stMainBlockContainer"],[data-testid="stBottom"]{{background:transparent!important;}}
[data-testid="stHeader"]{{background:transparent!important;}}
""")

_LOGO_SVG = ("<svg width='24' height='24' viewBox='0 0 24 24' fill='none' stroke='#fff' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>"
             "<path d='M12 3 21 8v8l-9 5-9-5V8z'/><path d='M12 8l5 3v4l-5 3-5-3v-4z' opacity='.6'/><circle cx='12' cy='13' r='1.4' fill='#fff'/></svg>")


def sidebar_brand_html():
    return _flat(f"<div class='fp-sb-brand'><div class='fp-sb-mark'>{_LOGO_SVG}</div><div><div class='fp-sb-name'>Failure Prediction AI</div>"
                 "<div class='fp-sb-sub'>Startup &amp; Project Risk Analyzer</div></div></div>")


def sidebar_label_html(text):
    return f"<div class='fp-sb-label'>{_t(text)}</div>"


def sidebar_project_html(project, score=None, completed=0, total=len(SECTIONS)):
    if not project:
        return ""
    col = band_color(score) if score is not None else "#8EA2C6"
    scr = f"{num(score):.0f}" if score is not None else "-"
    pct = completed / total * 100 if total else 0
    return _flat(f"<div class='fp-sb-card'><div class='n'>{_t(project.get('project_name', 'Project'))}</div>"
                 f"<div class='m'>{_t(project.get('industry') or project.get('project_type') or '')}</div>"
                 f"<div class='s'><span>Risk score</span><b style='color:{col}'>{scr}</b></div>"
                 f"<div class='s' style='margin-top:6px'><span>Analyses done</span><span>{completed} of {total}</span></div>"
                 f"<div class='fp-sb-bar'><i style='width:{pct:.0f}%'></i></div></div>")


def status_html(online, api_url=""):
    if online:
        return f"<span class='fp-status on'><i></i>Backend online</span>"
    return "<span class='fp-status off'><i></i>Backend offline</span>"


def topbar_html(title, subtitle="", project_name=None, online=True):
    chips = ""
    if project_name:
        chips += f"<span class='fp-tb-chip'>Project: {_t(project_name)}</span>"
    chips += f"<span class='fp-tb-chip {'live' if online else 'down'}'>{'Backend online' if online else 'Backend offline'}</span>"
    return _flat(f"<div class='fp-topbar'><div><div class='fp-tb-title'>{_t(title)}</div>"
                 f"<div class='fp-tb-sub'>{_t(subtitle)}</div></div><div class='fp-tb-right'>{chips}</div></div>")


def project_tile_html(project, score, completed, total=len(SECTIONS)):
    score_v = num(score)
    raw_level = project.get("risk_level")
    if raw_level and raw_level != "Not generated":
        level = raw_level
    elif score_v is not None:
        level = risk_band(score_v)
    else:
        level = "Not assessed"
    col = band_color(level) if level != "Not assessed" else "#C5CEE0"
    ring_p = clamp(score_v) if score_v is not None else 0
    badge = badge_class(level) if level != "Not assessed" else "fp-b-neutral"
    pct = completed / total * 100 if total else 0
    meta = " · ".join(x for x in (project.get("industry"), project.get("project_type")) if x)
    return _flat(
        f"<div class='fp-tile'><div class='fp-tile-top'><div><div class='nm'>{_t(project.get('project_name', 'Project'))}</div>"
        f"<div class='mt'>{_t(meta)}</div></div><span class='fp-badge {badge}'>{_t(level)}</span></div>"
        f"<div class='fp-tile-body'><div class='fp-ringcss' style='--p:{ring_p:.0f};--c:{col}'><span>{f'{score_v:.0f}' if score_v is not None else '-'}</span></div>"
        f"<div class='fp-tile-stats'><div><b>{money(project.get('budget'))}</b><small>budget</small></div>"
        f"<div><b>{completed} of {total}</b><small>analyses done</small></div></div></div>"
        f"<div class='fp-bar'><i style='width:{pct:.0f}%;background:{INDIGO}'></i></div></div>")


def verdict(risk, feasibility=None):
    """Rule-based screening verdict from the saved risk score. Not a forecast."""
    score = num((risk or {}).get("overall_risk_score"))
    if score is None:
        return "Not assessed yet", "Generate a risk assessment to get a screening verdict.", SLATE
    feas = num((feasibility or {}).get("feasibility_score"))
    tail = f" Feasibility is {feas:.0f}%." if feas is not None else ""
    level_str = str((risk or {}).get("risk_level") or "").strip().lower()
    if level_str == "critical":
        return "Critical failure risk", "Risk is critical. Immediate remediation and re-scoping are required before committing resources." + tail, HIGH
    if level_str == "safe" or (not level_str and score < 40) or level_str in {"low", "low risk"}:
        return "Strong candidate", "Risk is low. Keep the plan, watch the top risk factors and move toward execution." + tail, LOW
    if level_str in {"medium", "moderate"} or (not level_str and score < 70):
        return "Proceed with caution", "Risk is moderate. Fix the highest-scoring risks before spending the full budget." + tail, MED
    if level_str == "high" or score >= 70:
        return "High failure risk", "Risk is high. Rework the plan and mitigate the top risks before investing more." + tail, HIGH
    if score < 40:
        return "Strong candidate", "Risk is low. Keep the plan, watch the top risk factors and move toward execution." + tail, LOW
    if score < 70:
        return "Proceed with caution", "Risk is moderate. Fix the highest-scoring risks before spending the full budget." + tail, MED
    return "High failure risk", "Risk is high. Rework the plan and mitigate the top risks before investing more." + tail, HIGH


def verdict_html(risk, feasibility=None):
    head, text, col = verdict(risk, feasibility)
    return _flat(f"<div class='fp-verdict' style='--vc:{col}'><div><b>{_t(head)}</b><p>{_t(text)}"
                 " This is a rule-based screening result from the risk score, not a trained forecast.</p></div></div>")


_STEPS = [
    ("market_analysis", "Market analysis", "Shows customers, competitors and trends. The SWOT builds on it."),
    ("risk_assessment", "Risk assessment", "Scores the five risk areas and gives the success estimate."),
    ("swot", "SWOT analysis", "Needed before strategic recommendations can be generated."),
    ("feasibility", "Feasibility", "Calculated from the saved risk assessment."),
    ("recommendations", "Strategic recommendations", "Turns the SWOT into prioritised actions."),
    ("financial_plan", "Financial plan", "Splits the budget and suggests funding and revenue ideas."),
    ("mitigations", "Risk mitigation", "Creates actions for high-priority risks. It needs at least one high-risk area."),
    ("roadmap", "Improvement roadmap", "Needs risk, SWOT, feasibility and mitigation to be saved first."),
]


def next_step_html(report):
    report = report or {}
    done = [bool(report.get(k)) for k, _, _ in _STEPS]
    pending = next(((n, why) for (k, n, why), d in zip(_STEPS, done) if not d), None)
    count = sum(done)
    if pending is None:
        title, why, bar = "Everything is generated", "Review the report, compare projects, or refresh any analysis from Analyze.", LOW
    else:
        title, why, bar = pending[0], pending[1], INDIGO
    return _flat(f"<div class='fp-next' style='border-top-color:{bar}'><div class='k'>Next best step</div><div class='t'>{_t(title)}</div><p>{_t(why)}</p>"
                 f"<div class='fp-bar'><i style='width:{count / len(_STEPS) * 100:.0f}%;background:{bar}'></i></div>"
                 f"<div class='meta' style='margin-top:6px'>{count} of {len(_STEPS)} core analyses saved</div></div>")


_HERO_JS = """<script>(function(){if(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches)return;
document.querySelectorAll('[data-count]').forEach(function(el){var t=parseFloat(el.getAttribute('data-count')),s=el.getAttribute('data-suffix')||'',t0=null;
function step(ts){if(!t0)t0=ts;var p=Math.min((ts-t0)/1500,1),e=1-Math.pow(1-p,3);el.textContent=Math.round(t*e)+s;if(p<1)requestAnimationFrame(step);}
el.textContent='0'+s;requestAnimationFrame(step);});})();</script>"""

_HERO_CSS = """
.hero{background:#0B1F3A;border-radius:20px;padding:26px 30px;display:flex;flex-wrap:wrap;gap:20px 34px;align-items:center;justify-content:space-between;
  border-left:6px solid #E5484D;color:#fff;}
.hero .left{flex:1 1 240px;min-width:220px;}
.pname{font-weight:800;font-size:28px;letter-spacing:-.03em;line-height:1.1;}
.hchips{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px;}
.hchips span{background:#16305A;color:#C9D5EC;border-radius:999px;padding:5px 12px;font-size:12.5px;font-weight:700;}
.hv{display:flex;align-items:center;gap:10px;margin-top:20px;font-size:19px;font-weight:800;}
.hv i{width:12px;height:12px;border-radius:50%;display:inline-block;box-shadow:0 0 0 5px rgba(255,255,255,.08);}
.hp{color:#A9B9D6;font-size:13.5px;line-height:1.55;margin:6px 0 0;max-width:420px;}
.hn{color:#6F84AB;font-size:11.5px;margin-top:8px;}
.mid{flex:0 1 250px;min-width:210px;}
.rings{display:flex;gap:10px;flex-wrap:wrap;justify-content:center;flex:0 1 270px;}
.rg{text-align:center;width:82px;}
.rg .l{color:#9FB0CE;font-size:12px;font-weight:700;margin-top:2px;}
.needle{transform-origin:130px 126px;animation:sweep 1.6s cubic-bezier(.22,1,.36,1) both;}
@keyframes sweep{from{transform:rotate(-90deg);}to{transform:rotate(var(--a));}}
.rgarc{animation:draw 1.5s cubic-bezier(.22,1,.36,1) both;}
@keyframes draw{from{stroke-dasharray:0 400;}}
"""


def _hero_ring(value, color, label, suffix="%"):
    v = clamp(num(value, 0))
    r = 34
    circ = 2 * math.pi * r
    shown = f"{v:.0f}{suffix}" if value is not None else "-"
    count = f" data-count='{v:.0f}' data-suffix='{suffix}'" if value is not None else ""
    return (f"<div class='rg'><svg viewBox='0 0 92 92' style='width:80px'><circle cx='46' cy='46' r='{r}' fill='none' stroke='#1E3560' stroke-width='9'/>"
            f"<circle class='rgarc' cx='46' cy='46' r='{r}' fill='none' stroke='{color}' stroke-width='9' stroke-linecap='round' "
            f"stroke-dasharray='{circ * v / 100:.1f} {circ:.1f}' transform='rotate(-90 46 46)'/>"
            f"<text x='46' y='52' text-anchor='middle' font-size='19' font-weight='800' fill='#fff'{count}>{shown}</text></svg>"
            f"<div class='l'>{_t(label)}</div></div>")


def cockpit_hero_visual(project, risk, feasibility, completed, total=len(SECTIONS)):
    """The memorable element: dark panel with an animated needle, count-up numbers and rings."""
    project = project or {}
    score = num((risk or {}).get("overall_risk_score"))
    head, text, vcol = verdict(risk, feasibility)
    cx, cy, r = 130, 126, 96
    arcs = "".join(f"<path d='{_arc(cx, cy, r, 180 - lo * 1.8, 180 - hi * 1.8)}' stroke='{c}' stroke-width='18' fill='none'/>"
                   for lo, hi, c in ((0, 40, LOW), (40, 70, MED), (70, 100, HIGH)))
    ticks = "".join(f"<text x='{_polar(cx, cy, r + 15, 180 - v * 1.8)[0]:.1f}' y='{_polar(cx, cy, r + 15, 180 - v * 1.8)[1] + 4:.1f}' "
                    f"font-size='11' font-weight='700' fill='#7F93B8' text-anchor='middle'>{v}</text>" for v in (0, 40, 70, 100))
    angle = (clamp(score) - 50) * 1.8 if score is not None else -90
    needle = ((f"<g class='needle' style='--a:{angle:.1f}deg'><line x1='{cx}' y1='{cy}' x2='{cx}' y2='{cy - (r - 24)}' stroke='#fff' stroke-width='4' stroke-linecap='round'/></g>")
              if score is not None else "") + (f"<circle cx='{cx}' cy='{cy}' r='9' fill='#fff'/><circle cx='{cx}' cy='{cy}' r='3.5' fill='#0B1F3A'/>")
    level = (risk or {}).get("risk_level") or (risk_band(score) if score is not None else "Not assessed")
    big = (f"<text x='{cx}' y='172' text-anchor='middle' font-size='40' font-weight='800' fill='#fff' data-count='{score:.0f}'>{score:.0f}"
           f"<tspan font-size='14' fill='#7F93B8'>/100</tspan></text>" if score is not None else
           f"<text x='{cx}' y='172' text-anchor='middle' font-size='34' font-weight='800' fill='#7F93B8'>-</text>")
    gauge = (f"<svg viewBox='0 0 260 196' role='img' aria-label='Overall risk score'>{arcs}{ticks}{needle}{big}"
             f"<text x='{cx}' y='191' text-anchor='middle' font-size='12' font-weight='700' fill='#9FB0CE'>{_t(_format_risk_label(level) if score is not None else 'Not assessed')}</text></svg>")
    prob = num((risk or {}).get("success_probability"))
    feas = num((feasibility or {}).get("feasibility_score"))
    rings = (_hero_ring(prob, band_color(risk_band(prob), success=True) if prob is not None else SLATE, "Success estimate")
             + _hero_ring(feas, (LOW if feas >= 70 else MED if feas >= 40 else HIGH) if feas is not None else SLATE, "Feasibility")
             + _hero_ring(completed / total * 100 if total else 0, SKY, f"{completed} of {total} analyses"))
    chips = "".join(f"<span>{_t(x)}</span>" for x in (project.get("project_type"), project.get("industry"), project.get("business_model"),
                                                       money(project.get("budget")) + " budget" if project.get("budget") else None) if x)
    body = (f"<style>{_HERO_CSS}</style><div class='hero'><div class='left'><div class='pname'>{_t(project.get('project_name', 'Project'))}</div>"
            f"<div class='hchips'>{chips}</div><div class='hv'><i style='background:{vcol}'></i>{_t(head)}</div><p class='hp'>{_t(text)}</p><div class='hn'>Rule-based screening from the risk score, not a trained forecast.</div></div>"
            f"<div class='mid'>{gauge}</div><div class='rings'>{rings}</div></div>{_HERO_JS}")
    return Visual(_doc(body), 305)


# ---- heat tables ---------------------------------------------------------- #
_HEAT_STOPS = [(0, (160, .70, .36)), (55, (38, .90, .56)), (100, (-2, .78, .58))]


def heat_color(score):
    """Green -> amber -> red ramp blended in HSL so the middle stays vivid."""
    import colorsys
    sc = clamp(num(score, 0))
    for (a0, c0), (a1, c1) in zip(_HEAT_STOPS, _HEAT_STOPS[1:]):
        if sc <= a1:
            t = (sc - a0) / (a1 - a0)
            h, sat, lig = (c0[i] + (c1[i] - c0[i]) * t for i in range(3))
            break
    r, g, b = colorsys.hls_to_rgb(h / 360, lig, sat)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def _text_on(hex_color):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return INK if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else "#fff"


_TABLE_CSS = """
table{border-collapse:separate;border-spacing:5px;width:100%;}
th{font-size:12px;font-weight:800;color:#5C6B88;text-align:center;padding:2px 0;}
th.r{text-align:left;}
td.n{font-size:13px;font-weight:800;color:#14213D;white-space:nowrap;max-width:190px;overflow:hidden;text-overflow:ellipsis;padding-right:10px;}
td.c{height:38px;border-radius:9px;text-align:center;font-weight:800;font-size:13px;color:#fff;}
td.e{height:38px;border-radius:9px;background:#EEF1F8;text-align:center;color:#9AA7C0;font-weight:800;}
td.p{width:90px;}
.pb{height:8px;background:#EDF0F7;border-radius:999px;overflow:hidden;}.pb i{display:block;height:100%;background:#4F5BD5;border-radius:999px;}
.legend2{display:flex;align-items:center;gap:8px;margin-top:10px;font-size:11.5px;color:#5C6B88;font-weight:700;}
.ramp{height:8px;width:160px;border-radius:999px;background:linear-gradient(90deg,#1f9b73,#f2b04a 55%,#e5484d);}
"""


def risk_heatmap_visual(rows, title="Risk heatmap", caption="Each cell is a risk score. Green is safer, red is riskier."):
    """rows = [(project name, {category: score}), ...]"""
    rows = [(n, d) for n, d in rows if d]
    if not rows:
        return _empty_visual("Generate risk assessments to fill the heatmap.")
    head = "".join(f"<th>{_t(c)}</th>" for c in RISK_AREAS)
    body = ""
    for name, d in rows:
        cells = ""
        for c in RISK_AREAS:
            v = num(d.get(c))
            cells += (f"<td class='c' style='background:{heat_color(v)};color:{_text_on(heat_color(v))}' title='{_t(c)}: {v:.0f}'>{v:.0f}</td>" if v is not None else "<td class='e'>-</td>")
        body += f"<tr><td class='n' title='{_t(name)}'>{_t(name)}</td>{cells}</tr>"
    legend = "<div class='legend2'>0<span class='ramp'></span>100</div>"
    tbl = f"<style>{_TABLE_CSS}</style><table><tr><th class='r'></th>{head}</tr>{body}</table>{legend}"
    return Visual(_doc(_panel(title, tbl, caption)), 150 + 44 * len(rows))


def coverage_matrix_visual(rows, title="Analysis coverage", caption="Which analyses are saved for each project."):
    """rows = [(project name, {report_key: bool}), ...]"""
    if not rows:
        return _empty_visual("No projects yet.")
    head = "".join(f"<th>{_t(lbl)}</th>" for lbl, _ in SECTIONS)
    body = ""
    for name, flags in rows:
        done = sum(1 for _, k in SECTIONS if flags.get(k))
        cells = "".join(
            ("<td class='c' style='background:#1AA37A'>&#10003;</td>" if flags.get(k) else "<td class='e'>&middot;</td>") for _, k in SECTIONS)
        body += (f"<tr><td class='n' title='{_t(name)}'>{_t(name)}</td>{cells}"
                 f"<td class='p'><div class='pb'><i style='width:{done / len(SECTIONS) * 100:.0f}%'></i></div></td></tr>")
    tbl = f"<style>{_TABLE_CSS}</style><div style='overflow-x:auto'><table style='min-width:640px'><tr><th class='r'></th>{head}<th></th></tr>{body}</table></div>"
    return Visual(_doc(_panel(title, tbl, caption)), 120 + 44 * len(rows))


# ---- treemap -------------------------------------------------------------- #
def _worst(row, side):
    s = sum(row)
    return max(max(side * side * r / (s * s), (s * s) / (side * side * r)) for r in row)


def _squarify(areas, x, y, w, h):
    rects, areas = [], list(areas)
    while areas:
        side = min(w, h)
        row = [areas.pop(0)]
        while areas and _worst(row + [areas[0]], side) <= _worst(row, side):
            row.append(areas.pop(0))
        s = sum(row)
        if w >= h:
            cw, cy = s / h, y
            for a in row:
                ch = a / cw
                rects.append((x, cy, cw, ch))
                cy += ch
            x += cw
            w -= cw
        else:
            rh, cx = s / w, x
            for a in row:
                cw2 = a / rh
                rects.append((cx, y, cw2, rh))
                cx += cw2
            y += rh
            h -= rh
    return rects


def treemap_visual(title, items, caption=None, fmt=None):
    """items = [(label, value), ...]; area is proportional to value."""
    rows = sorted([(l, num(v, 0)) for l, v in items if num(v, 0) > 0], key=lambda r: -r[1])
    if not rows:
        return _empty_visual(f"No data yet for {title.lower()}.")
    fmt = fmt or (lambda v: f"{v:g}")
    W, H = 640, 300
    total = sum(v for _, v in rows)
    rects = _squarify([v / total * W * H for _, v in rows], 0, 0, W, H)
    cells = ""
    for i, ((label, v), (x, y, w, h)) in enumerate(zip(rows, rects)):
        col = SERIES[i % len(SERIES)]
        tc = INK if col in (MED,) else "#fff"
        chars = max(int((w - 24) / 8.4), 4)
        text = ""
        if w > 70 and h > 38:
            text = (f"<text x='{x + 12:.1f}' y='{y + 22:.1f}' font-size='13' font-weight='800' fill='{tc}'>{_t(label if len(label) <= chars else label[:chars - 1] + '...')}</text>"
                    f"<text x='{x + 12:.1f}' y='{y + 40:.1f}' font-size='12.5' font-weight='700' fill='{tc}' fill-opacity='.9'>{_t(fmt(v))}"
                    + ("" if str(fmt(v)).endswith("%") else f" &#183; {v / total * 100:.0f}%") + "</text>")
        cells += (f"<rect x='{x + 1.5:.1f}' y='{y + 1.5:.1f}' width='{max(w - 3, 1):.1f}' height='{max(h - 3, 1):.1f}' rx='10' fill='{col}'>"
                  f"<title>{_t(label)}: {_t(fmt(v))}</title></rect>{text}")
    svg = f"<svg viewBox='0 0 {W} {H}' style='max-width:760px;margin:8px auto 0' role='img' aria-label='{_t(title)}'>{cells}</svg>"
    return Visual(_doc(_panel(title, svg, caption)), 455 if caption else 435)


# ---- sankey --------------------------------------------------------------- #
def sankey_visual(title, total_label, items, caption=None, fmt=None):
    """One source flowing into several targets. items = [(label, value), ...]"""
    rows = sorted([(l, num(v, 0)) for l, v in items if num(v, 0) > 0], key=lambda r: -r[1])
    if not rows:
        return _empty_visual(f"No data yet for {title.lower()}.")
    fmt = fmt or (lambda v: f"{v:g}")
    total = sum(v for _, v in rows)
    W, Hc, gap, minh = 700, 250, 12, 26
    heights = [max(v / total * Hc, minh) for _, v in rows]
    right_total = sum(heights) + gap * (len(rows) - 1)
    H = max(Hc, right_total) + 24
    ly0 = (H - Hc) / 2
    ry = (H - right_total) / 2
    xl, xr, nw = 30, W - 250, 16
    xm = (xl + nw + xr) / 2
    out, lcur = "", ly0
    for i, ((label, v), hr) in enumerate(zip(rows, heights)):
        col = SERIES[i % len(SERIES)]
        hl = v / total * Hc
        out += (f"<path d='M{xl + nw} {lcur:.1f}C{xm:.1f} {lcur:.1f} {xm:.1f} {ry:.1f} {xr} {ry:.1f}L{xr} {ry + hr:.1f}"
                f"C{xm:.1f} {ry + hr:.1f} {xm:.1f} {lcur + hl:.1f} {xl + nw} {lcur + hl:.1f}Z' fill='{col}' fill-opacity='.35'>"
                f"<title>{_t(label)}: {_t(fmt(v))}</title></path>"
                f"<rect x='{xr}' y='{ry:.1f}' width='{nw}' height='{hr:.1f}' rx='4' fill='{col}'/>"
                f"<text x='{xr + nw + 10}' y='{ry + hr / 2 - 2:.1f}' font-size='12.5' font-weight='800' fill='{INK}'>{_t(label if len(label) <= 30 else label[:29] + '...')}</text>"
                f"<text x='{xr + nw + 10}' y='{ry + hr / 2 + 13:.1f}' font-size='12' font-weight='700' fill='{MUTED}'>{_t(fmt(v))}"
                + ("" if str(fmt(v)).endswith("%") else f" &#183; {v / total * 100:.0f}%") + "</text>")
        lcur += hl
        ry += hr + gap
    src = (f"<rect x='{xl}' y='{ly0:.1f}' width='{nw}' height='{Hc}' rx='4' fill='{NAVY}'/>"
           f"<text transform='translate({xl - 8} {ly0 + Hc / 2:.1f}) rotate(-90)' text-anchor='middle' font-size='12.5' font-weight='800' fill='{INK}'>{_t(total_label)}</text>")
    svg = f"<svg viewBox='0 0 {W} {H:.0f}' style='max-width:780px;margin:6px auto 0' role='img' aria-label='{_t(title)}'>{out}{src}</svg>"
    return Visual(_doc(_panel(title, svg, caption)), int(H * 780 / W) + (95 if caption else 70))
