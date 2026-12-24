"""US-market research view of the existing scan; no new scores or private data."""
from __future__ import annotations
from datetime import datetime
from html import escape
from html.parser import HTMLParser
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo
from site_chrome import shell

MODEL = "us-opportunities-v1"
FIELDS = ("overall","rating","technical","momentum","fundamental","valuation","data_quality",
          "analyst_recommendation","analyst_target","analyst_upside","analyst_count")
SECTOR_CHECKS = {
    "Semiconductors": "Review memory or chip cycles, customer concentration, inventory, capacity, and gross margins.",
    "Semiconductor Equipment": "Review wafer-fab spending, bookings, customer concentration, and export restrictions.",
    "Technology": "Review recurring revenue, growth versus valuation, cash generation, and capital intensity.",
    "Financials": "Review capital, credit losses, funding costs, fee income, and return on equity.",
    "Financial Technology": "Review transaction volumes, pricing, regulatory risks, and cash conversion.",
    "Healthcare": "Review product concentration, patent expiries, pipeline execution, and reimbursement.",
    "Energy": "Review commodity sensitivity, production, capital spending, and balance-sheet resilience.",
    "Consumer": "Review demand, pricing power, margin trends, competition, and cash conversion.",
    "Consumer Staples": "Review volume growth, pricing power, input costs, and payout sustainability.",
    "Communication Services": "Review engagement or subscriber growth, advertising demand, capex, and competition.",
    "Industrials": "Review order books, cyclicality, margins, capex, and leverage.",
}

def num(x):
    return x if isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) else None

def esc(x):
    return escape(str(x if x is not None else "—"),quote=True)

def score(x):
    return "—" if x is None else f"{x:g}"

def money(x):
    return "—" if x is None else f"US${x:,.2f}"

def numeric(x):
    try:
        value = float(x.replace(",","").replace("$","").replace("%","").strip())
        return value if math.isfinite(value) else None
    except (AttributeError,ValueError):
        return None

class ClassicUSSeed(HTMLParser):
    """Read only existing public table data, not user positions or computed new ratings."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stocks = {}
        self.row = None
        self.cell = None
        self.field = None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'tr' and 'filterable-row' in a.get('class','').split() and a.get('data-market') == 'US':
            self.row = {'market':'US','sector':a.get('data-sector','Unknown'),'cells':[]}
        elif self.row is not None:
            if tag == 'td':
                self.cell = []
            if tag == 'div' and a.get('class') in ('ticker','stock-name'):
                self.field = a['class']
                self.row[self.field] = ''
    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)
        if self.row is not None and self.field:
            self.row[self.field] += data
    def handle_endtag(self, tag):
        if tag == 'div' and self.field:
            self.field = None
        if tag == 'td' and self.row is not None and self.cell is not None:
            self.row['cells'].append(' '.join(''.join(self.cell).split()))
            self.cell = None
        if tag == 'tr' and self.row is not None:
            r = self.row
            c = r['cells']
            ticker = r.get('ticker','').strip()
            if ticker and len(c) == 11 and ticker not in self.stocks:
                stock = {"market":"US","name":r.get('stock-name',ticker).strip(),"sector":r["sector"],"price":numeric(c[2]),"rating":c[10]}
                for field, i in (("technical",4),("momentum",5),("fundamental",6),("valuation",7),("overall",8),("data_quality",9)):
                    stock[field] = numeric(c[i])
                self.stocks[ticker] = stock
            self.row = self.cell = self.field = None

def build(snapshot, source="Latest saved score-history.json snapshot"):
    if not isinstance(snapshot,dict) or not isinstance(snapshot.get("stocks"),dict):
        raise ValueError("Valid saved stock snapshot required")
    timestamp=datetime.fromisoformat(str(snapshot.get("timestamp","")).replace("Z","+00:00"))
    if timestamp.tzinfo is None:
        raise ValueError("Snapshot timestamp must include timezone")
    rows=[]
    for ticker,s in snapshot["stocks"].items():
        if not isinstance(s,dict) or s.get("market")!="US":
            continue
        sector=s.get("sector") or "Unknown"
        q={"price_usd":num(s.get("price")) if (num(s.get("price")) or 0)>0 else None}
        for k in FIELDS:
            v=s.get(k)
            q[k]=v if k in ("rating","analyst_recommendation") and isinstance(v,str) else num(v)
        rows.append({"ticker":ticker,"name":s.get("name") or ticker,"sector":sector,"quantitative":q,
            "research_check":SECTOR_CHECKS.get(sector,"Review recent issuer filings, cash flow, valuation, debt and company-specific risks.")})
    if not rows:
        raise ValueError("No US-market rows in latest scan; prior output retained")
    rows.sort(key=lambda x:(-(x["quantitative"]["overall"] if x["quantitative"]["overall"] is not None else -1),x["ticker"]))
    return {"schema_version":MODEL,"stock_snapshot_as_of":timestamp.isoformat(),"stock_source":source,"scoring_model_version":snapshot.get("scoring_model_version"),
            "scope":"Public research from the existing US-market scan only. No holdings, balances, trade instructions, personal allocations or new scores.",
            "candidates":rows}

def render(report):
    stamp=datetime.fromisoformat(report["stock_snapshot_as_of"]).astimezone(ZoneInfo("Asia/Singapore")).strftime("%d %b %Y · %H:%M SGT")
    rows=report["candidates"]
    sectors=sorted({r["sector"] for r in rows})
    ratings=sorted({r["quantitative"]["rating"] for r in rows if r["quantitative"]["rating"]})
    available=sum(r["quantitative"]["analyst_target"] is not None for r in rows)
    table=[]
    for r in rows:
        q=r["quantitative"]
        ticker=r["ticker"]
        quality=q["data_quality"]
        slug=''.join(c.lower() if c.isalnum() else '-' for c in ticker).strip('-')
        badge='vs-good' if q['rating'] in ('Buy','Strong Buy') else ''
        upside=f'{q["analyst_upside"]:+.1f}%' if q["analyst_upside"] is not None else '—'
        analyst=(f'{esc(q["analyst_recommendation"])}<span class="muted">{money(q["analyst_target"])} · {upside}<br>{score(q["analyst_count"])} opinions</span>' if q["analyst_target"] is not None or q["analyst_recommendation"] else '<span class="muted">Not available in this snapshot</span>')
        attr=lambda k,d:esc(q[k] if q[k] is not None else d)
        table.append(f'<tr data-ticker="{esc(ticker)}" data-rating="{esc(q["rating"] or "")}" data-search="{esc(ticker+" "+str(r["name"]))}" data-sector="{esc(r["sector"])}" data-score="{attr("overall",-1)}" data-upside="{attr("analyst_upside",-99999)}" data-quality="{attr("data_quality",-1)}" data-fundamental="{attr("fundamental",-1)}" data-valuation="{attr("valuation",-1)}"><td><a class="stock-name" href="../stocks/{esc(slug)}/">{esc(r["name"])}</a><span class="muted">{esc(ticker)} · {esc(r["sector"])}</span><details><summary>Research checks</summary><p>{esc(r["research_check"])}</p><p>Sector-level checklist, not a current issuer-specific assessment. <a href="../stocks/{esc(slug)}/">Full stock report →</a></p></details></td><td>{money(q["price_usd"])}</td><td><strong>{score(q["overall"])}</strong><br><span class="vs-badge {badge}">{esc(q["rating"])}</span><small>T {score(q["technical"])} · M {score(q["momentum"])} · F {score(q["fundamental"])} · V {score(q["valuation"])}</small></td><td>{analyst}</td><td class="{"limited" if quality is None or quality<70 else ""}">{score(quality)}{"%" if quality is not None else ""}<span class="muted">{"Limited coverage — verify inputs" if quality is None or quality<70 else "Verify issuer data"}</span></td></tr>')
    opts=lambda vals: ''.join(f'<option value="{esc(v)}">{esc(v)}</option>' for v in vals)
    body=f'''<div class="opportunities-page"><section class="hero"><div><p class="kicker">US-MARKET EQUITIES</p><h1>US Investment Opportunities</h1><p>Explore the US-market coverage of your existing quantitative stock scan. Compare scores, fundamentals, valuation and external analyst expectations.</p></div><aside><strong>Stock scan</strong><span>{esc(stamp)}</span><small>{esc(report["stock_source"])}</small><strong>Scoring model</strong><span>{esc(report["scoring_model_version"])}</span></aside></section>
<p class="warning" id="freshness" data-asof="{esc(report["stock_snapshot_as_of"])}">Saved scan, not live market quotes. Analyst targets are uncertain and are not expected returns. Check valuation, company filings and concentration before investing.</p>
<div class="vs-summary"><div><span class="vs-meta">US-market stocks tracked</span><strong class="vs-number">{len(rows)}</strong><span class="vs-meta">Existing scan, not all US listings</span></div><div><span class="vs-meta">Sectors</span><strong class="vs-number">{len(sectors)}</strong></div><div><span class="vs-meta">Analyst target coverage</span><strong class="vs-number">{available} / {len(rows)}</strong><span class="vs-meta">Unavailable values are not inferred. Full detail in stock reports.</span></div></div>
<section class="briefs"><article><h2>Quantitative</h2><p>The existing sector-specific ratings and sub-scores are preserved.</p></article><article><h2>Research checks</h2><p>Review sector risks, quarterly financial statements and cash generation.</p></article><article><h2>Portfolio fit</h2><p>Assess USD/SGD exposure, sector and single-stock concentration in your private portfolio.</p></article></section>
<section class="panel"><div class="panel-head"><div><h2>Research candidates</h2><p>Use the existing ratings as a starting point, not an instruction to trade.</p></div></div>
<div class="controls"><label>Search<input id="opportunity-search" type="search" placeholder="Ticker or company"></label><label>Sector<select id="sector"><option value="">All sectors</option>{opts(sectors)}</select></label><label>Rating<select id="opportunity-rating"><option value="">All ratings</option>{opts(ratings)}</select></label><label>Sort<select id="sort" data-default="score"><option value="score">Dashboard score</option><option value="fundamental">Fundamental score</option><option value="valuation">Valuation score</option><option value="upside">Analyst upside</option><option value="quality">Data coverage</option><option value="ticker">Ticker A–Z</option></select></label><label class="check-label"><input id="quality" type="checkbox"> Coverage ≥70%</label><button type="button" id="opportunity-reset">Clear filters</button></div>
<p class="muted" id="count" aria-live="polite">{len(rows)} candidates</p><p id="opportunity-empty" class="empty" hidden>No stocks match your filters.</p><div class="table-scroll"><table><thead><tr><th scope="col">Company / research</th><th scope="col">Saved price (USD)</th><th scope="col">Dashboard</th><th scope="col">External consensus</th><th scope="col">Coverage</th></tr></thead><tbody id="candidates">{''.join(table)}</tbody></table></div><p class="note">Data coverage measures available inputs, not accuracy. Ratings and sub-scores are copied from the saved scan. USD prices are not converted to SGD. Analyst data may be unavailable in the initial published table seed or future snapshots.</p></section>
<section class="lower"><article class="panel"><h2>Income scenario</h2><p>Illustrative annual income at an assumed yield, before fees, FX conversion and applicable taxes.</p><label>Capital (USD)<input type="number" data-currency="USD" id="capital" min="0" step="1000" value="10000"></label><label>Assumed annual yield (%)<input type="number" id="yield" min="0" max="100" step="0.1" value="3"></label><div class="results"><div><small>Annual equivalent</small><strong id="year">US$300.00</strong></div><div><small>Monthly equivalent</small><strong id="month">US$25.00</strong></div></div><p class="note">Not a forecast. Actual distributions fluctuate; payment schedules differ. Input stays in this tab.</p></article><article class="panel"><h2>Wealth Hub integration</h2><p>Review existing holdings, currency exposure and investment concentration inside the private Wealth Hub. No private data is hosted here.</p><p><a class="btn" href="https://wealth-hub-59u.pages.dev/old-dashboard?view=assets">Open Wealth Hub assets ↗</a></p><p><a href="../data/us-opportunities.json">Read-only US research JSON ↗</a></p><p><a href="../micron/">Micron deep-dive →</a></p><p class="note">Private holdings comparison is not connected automatically.</p></article></section></div>'''
    return shell("US Investment Opportunities","us",body,"../",extra_css=("assets/opportunities.css",),extra_js=("assets/opportunities.js",))

def publish(root=Path("."), snapshot=None, source="Latest saved score-history.json snapshot"):
    root=Path(root)
    if snapshot is None:
        history=json.loads((root/"docs/data/score-history.json").read_text(encoding="utf-8"))
        if not isinstance(history,list) or not history: raise ValueError("Latest stock history unavailable")
        snapshot=history[-1]
    report=build(snapshot,source)
    files={root/"docs/us-opportunities/index.html":render(report),root/"docs/data/us-opportunities.json":json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+"\n"}
    for p,content in files.items():
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(content,encoding="utf-8")
    return report

if __name__=="__main__":
    publish()
