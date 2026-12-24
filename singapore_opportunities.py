"""Separate Singapore research lens; consumes the latest saved stock snapshot only.
No scoring, portfolio data, trading, network calls, or modifications to existing feeds.
"""
from __future__ import annotations
from datetime import datetime
from html import escape
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo

AS_OF = "2026-12-24"
MODEL = "singapore-opportunities-v1"
SOURCES = {
    "st": {"title": "The Straits Times · 2027 Singapore investment outlook", "date": "2026-12-23", "url": "https://www.straitstimes.com/business/where-to-invest-10000-in-2027-as-singapore-bank-shares-retreat"},
    "dbs": {"title": "DBS · Singapore Market Focus", "date": "2026-12-15", "url": "https://www.dbs.com/insightsdirect/api/s3/dbs-buffer/article_attachment/20261215/17-25-57_SG_Market_Focus_15Dec2026.pdf"},
    "reits": {"title": "DBS · S-REIT 2027 outlook", "date": "2026-12-08", "url": "https://www.dbs.com/insightsdirect/api/s3/dbs-buffer/article_attachment/20261208/07-36-48_SG_REITs_outlook_2027_8dec26.pdf"},
    "banks": {"title": "FSM · Singapore bank valuation review", "date": "2026-12-18", "url": "https://fsm.global/sg/article/rcms414062/singapore-banks-sell-off-resets-valuations-while-earnings-resilience-h"},
    "singtel": {"title": "Singtel · official dividend information", "date": AS_OF, "url": "https://www.singtel.com/about-us/investor-relations/dividends"},
    "singtel_ttm": {"title": "Singtel · historical dividend summary", "date": "2026-12-23", "url": "https://stockanalysis.com/quote/sgx/Z74/dividend/"},
    "dbs_div": {"title": "DBS · official dividend information", "date": AS_OF, "url": "https://www.dbs.com/investors/dividend/default.page"},
    "clar_div": {"title": "Ascendas REIT · historical distribution summary", "date": "2026-12-23", "url": "https://stockanalysis.com/quote/sgx/A17U/dividend/"},
    "clar": {"title": "Ascendas REIT · official investor relations", "date": AS_OF, "url": "https://investor.capitaland-ascendasreit.com/"},
}
# Original research summaries, not excerpts or price forecasts. Each is dated and manually reviewed.
RESEARCH = (
    ("Z74.SI","Singtel","Telecom","Regional mobile operations and digital infrastructure may grow earnings.","Network investment, competition and execution risk.","Underlying earnings, cash flow, ordinary dividend coverage.",("st","dbs","singtel"), {"annual_per_unit_sgd":0.19,"basis":"Approximate trailing 12-month dividend; may include value-realisation distributions.","source":"singtel_ttm"}, {"price_sgd":5.46,"source":"st","label":"DBS target reported in the article"}),
    ("D05.SI","DBS Group","Bank","The correction has reduced valuation multiples; capital strength supports distributions.","Deposit costs, credit losses and commercial property exposure.","CET1, NIM, non-performing loans and sustainable ordinary payouts.",("st","banks","dbs_div"), {"annual_per_unit_sgd":2.64,"basis":"Annualised ordinary dividend at 66 cents per quarter; not a forecast.","temporary_annualised_per_unit_sgd":0.60,"temporary_note":"Separate 15-cent quarterly capital return planned through 2027; subject to change.","source":"dbs_div"}, {"price_sgd":73.80,"source":"banks","label":"FSM target"}),
    ("A17U.SI","CapitaLand Ascendas REIT","REIT","Potential rental growth and contributions from acquisitions.","Higher funding costs, vacancy and industrial/data-centre overlap.","DPU, gearing, debt maturities, hedging, occupancy and reversions.",("st","reits","clar"), {"annual_per_unit_sgd":0.15,"basis":"Approximate trailing 12-month distribution, not a forecast.","source":"clar_div"},None),
    ("C38U.SI","CapitaLand Integrated Commercial Trust","REIT","Retail and office income may benefit from asset improvements.","Refinancing costs, vacancies and softer leasing demand.","DPU, gearing, interest coverage and retail/office reversions.",("st","reits"),None,None),
    ("AJBU.SI","Keppel DC REIT","REIT","Data-centre leasing can benefit from sustained infrastructure demand.","Concentration in technology customers, capex and financing risk.","DPU, contract renewals, utilisation and debt maturities.",("st","reits"),None,None),
    ("U96.SI","Sembcorp Industries","Industrial","Energy transition and infrastructure growth may support expansion.","Power prices, project execution and capital requirements.","Contracted capacity, cash generation and leverage.",("st","dbs"),None,None),
    ("U11.SI","UOB","Bank","Post-correction valuation and regional franchise warrant research.","Credit costs, deposit competition and economic slowdown.","CET1, net interest margins and loan-loss trends.",("st","banks"),None,{"price_sgd":38.20,"source":"banks","label":"FSM target"}),
    ("O39.SI","OCBC","Bank","Wealth management and banking earnings provide a diversified franchise.","Margin pressure, credit risk and market volatility.","Capital strength, recurring earnings and ordinary payout.",("st","banks"),None,{"price_sgd":29.00,"source":"banks","label":"FSM target"}),
    ("AIY.SI","iFAST","Financial services","Platform scale and asset growth could improve operating leverage.","Execution risk and exposure to financial-market volumes.","Net inflows, recurring revenue and segment profitability.",("st",),None,None),
    ("C52.SI","ComfortDelGro","Transport","Contract-backed operations may support recurring cash generation.","Tender renewal, labour costs and capital requirements.","Contract profitability, free cash flow and payout cover.",("st",),None,None),
    ("G13.SI","Genting Singapore","Leisure","A weaker share price may create a value-research opportunity.","Gaming competition and redevelopment costs.","Operating cash flow, visitation, capex and dividend cover.",("st",),None,None),
)
FIELDS = ("overall","rating","technical","momentum","fundamental","valuation","data_quality","analyst_recommendation","analyst_target","analyst_upside","analyst_count")

def num(value):
    return value if isinstance(value,(float,int)) and not isinstance(value,bool) and math.isfinite(value) else None

def build(snapshot, source="Latest saved score-history.json snapshot"):
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get("stocks"), dict):
        raise ValueError("Valid latest stock snapshot required; no publication performed")
    dt = datetime.fromisoformat(str(snapshot.get("timestamp","")).replace("Z","+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Timestamp must include timezone")
    rows=[]
    for ticker,name,sector,thesis,risk,check,source_ids,income,target in RESEARCH:
        stock=snapshot["stocks"].get(ticker)
        valid = isinstance(stock,dict) and stock.get("market")=="Singapore" and (num(stock.get("price")) or 0)>0
        data={"price_sgd":num(stock["price"])} if valid else {"price_sgd":None}
        for k in FIELDS:
            v=stock.get(k) if valid else None
            data[k]=v if k in ("rating","analyst_recommendation") and isinstance(v,str) else num(v)
        quality=data["data_quality"]
        status="Stock data unavailable" if not valid else ("Limited coverage — verify fundamentals" if quality is None or quality<70 else "Research evidence available — verify issuer data")
        rows.append({"ticker":ticker,"name":name,"sector":sector,"research_as_of":AS_OF,"research_status":status,
                     "thesis":thesis,"risks":risk,"verify_next":check,"source_ids":list(source_ids),
                     "income_evidence":income,"external_target":target,"quantitative":data})
    return {"schema_version":MODEL,"stock_snapshot_as_of":dt.isoformat(),"stock_source":source,"scoring_model_version":snapshot.get("scoring_model_version"),
            "research_as_of":AS_OF,"status":"ready" if all(x["quantitative"]["price_sgd"] is not None for x in rows) else "partial",
            "scope":"Public research only; no holdings, balances, orders, private identifiers or personalised recommendations.",
            "sources":SOURCES,"candidates":rows}

def esc(x):
    return escape(str(x if x is not None else "—"),quote=True)
def money(x): return "—" if x is None else f"S${x:,.2f}"
def score(x): return "—" if x is None else f"{x:g}"
def pct(x): return "—" if x is None else f"{x:+.1f}%"
def source_link(source_id):
    s=SOURCES[source_id]
    return f'<a href="{esc(s["url"])}">{esc(s["title"])}</a> <span class="muted">({esc(s["date"])})</span>'
def render(report):
    timestamp=datetime.fromisoformat(report["stock_snapshot_as_of"]).astimezone(ZoneInfo("Asia/Singapore")).strftime("%d %b %Y, %H:%M SGT")
    rows=[]
    for r in report["candidates"]:
        q=r["quantitative"]; income=r["income_evidence"]; target=r["external_target"]
        price=q["price_sgd"]; slug=r["ticker"].lower().replace(".","-")
        yield_val=100*income["annual_per_unit_sgd"]/price if income and price else None
        details=f'<p><strong>Thesis:</strong> {esc(r["thesis"])}</p><p><strong>Risk:</strong> {esc(r["risks"])}</p><p><strong>Verify:</strong> {esc(r["verify_next"])}</p>'
        details+='<p class="muted">Research sources: '+ ' · '.join(source_link(s) for s in r["source_ids"])+'</p>'
        if target: details+=f'<p><strong>External research target:</strong> {money(target["price_sgd"])} · {esc(target["label"])} · {source_link(target["source"])}</p>'
        if income:
            details+=f'<p><strong>Income evidence:</strong> {money(income["annual_per_unit_sgd"])} per unit/year · {esc(income["basis"])} · {source_link(income["source"])}</p>'
            if "temporary_annualised_per_unit_sgd" in income: details+=f'<p>{money(income["temporary_annualised_per_unit_sgd"])} additional annualised temporary capital return. {esc(income["temporary_note"])}</p>'
        quality=q["data_quality"]
        qclass="limited" if quality is None or quality<70 else ""
        rows.append(f'<tr data-sector="{esc(r["sector"])}" data-score="{esc(q["overall"] if q["overall"] is not None else -1)}" data-upside="{esc(q["analyst_upside"] if q["analyst_upside"] is not None else -9999)}" data-quality="{esc(quality if quality is not None else -1)}"><td><a class="stock-name" href="../stocks/{slug}/">{esc(r["name"])}</a><span class="muted">{esc(r["ticker"])} · {esc(r["sector"])}</span><details><summary>Thesis &amp; evidence</summary>{details}</details></td><td>{money(price)}</td><td><strong>{score(q["overall"])}</strong><span class="muted">{esc(q["rating"])}</span><small>T {score(q["technical"])} · M {score(q["momentum"])} · F {score(q["fundamental"])} · V {score(q["valuation"])}</small></td><td>{esc(q["analyst_recommendation"])}<span class="muted">{money(q["analyst_target"])} · {pct(q["analyst_upside"])}<br>{score(q["analyst_count"])} opinions</span></td><td>{f"{yield_val:.1f}%" if yield_val is not None else "—"}<span class="muted">{"Ordinary run-rate" if r["ticker"]=="D05.SI" else ("Trailing" if income else "Not verified")}</span></td><td class="{qclass}">{score(quality)}%<span class="muted">{esc(r["research_status"])}</span></td></tr>')
    sectors=''.join(f'<option>{esc(s)}</option>' for s in sorted({r["sector"] for r in report["candidates"]}))
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Singapore Investment Opportunities | V Stock Intelligence</title><link rel="stylesheet" href="opportunities.css"><script src="opportunities.js" defer></script></head>
<body><header class="header"><div class="wrap brand"><a href="../">V Stock Intelligence</a><nav aria-label="Main navigation"><a href="../">Overview</a><a aria-current="page" href="./">Singapore Opportunities</a><a href="../prediction-markets/">Prediction Markets</a><a href="../classic/">Old Dashboard</a></nav></div></header>
<main class="wrap"><section class="hero"><div><p class="kicker">SINGAPORE EQUITIES · 2027 RESEARCH</p><h1>Singapore Investment Opportunities</h1><p>Compare the existing quantitative ratings with analyst expectations, income evidence and forward-looking business catalysts.</p></div><aside><strong>Stock scan</strong><span>{esc(timestamp)}</span><small>{esc(report["stock_source"])}</small><strong>Research reviewed</strong><span>{AS_OF} · Manual evidence</span><small>Targets and thesis do not refresh with market prices.</small></aside></section>
<p class="warning" id="freshness" data-asof="{esc(report["stock_snapshot_as_of"])}">Saved scan, not live market quotes. Confirm freshness and prices before use. Research only; targets and distributions are uncertain.</p>
<section class="briefs"><article><h2>Quantitative</h2><p>Original v2-sector-specific scores; not changed by this page.</p></article><article><h2>Long-term lens</h2><p>Qualitative catalysts, risks and verification steps. No new unvalidated numerical rating.</p></article><article><h2>Portfolio fit</h2><p>Compare candidates inside your secured wealth review. No personal data is hosted here.</p></article></section>
<section class="panel"><div class="panel-head"><div><h2>Research candidates</h2><p>Expand each row for sources, risk and income details.</p></div><div class="controls"><label>Sector <select id="sector"><option value="">All sectors</option>{sectors}</select></label><label>Sort <select id="sort"><option value="">Research order</option><option value="score">Dashboard score</option><option value="upside">Analyst upside</option><option value="quality">Data coverage</option></select></label><label><input id="quality" type="checkbox"> Coverage ≥70%</label></div></div><p class="muted" id="count" aria-live="polite">{len(rows)} candidates</p><div class="table-scroll"><table><thead><tr><th>Company / evidence</th><th>Saved price</th><th>Dashboard</th><th>External consensus</th><th>Income yield*</th><th>Coverage</th></tr></thead><tbody id="candidates">{''.join(rows)}</tbody></table></div><p class="note">* Income estimates use separately dated historical distributions or an annualised run-rate. DBS excludes the temporary capital return in the main column. Blank means not verified, not zero. Coverage measures available model inputs, not correctness. Analyst targets are not expected returns.</p></section>
<section class="lower"><article class="panel"><h2>Income scenario</h2><p>Illustrative annual income at an assumed yield, before fees. No order or allocation is generated.</p><label>Capital (SGD)<input type="number" id="capital" min="0" step="1000" value="10000"></label><label>Assumed annual yield (%)<input type="number" id="yield" min="0" max="100" step="0.1" value="5"></label><div class="results"><div><small>Annual equivalent</small><strong id="year">S$500.00</strong></div><div><small>Monthly equivalent</small><strong id="month">S$41.67</strong></div></div><p class="note">Actual income can fluctuate and need not be paid monthly. Inputs remain in this tab and are not transmitted or saved.</p></article><article class="panel"><h2>Wealth Hub integration</h2><p>Open the secured holdings review separately to compare ownership, sector weights, cash requirements and dividend income. The read-only JSON feed contains public research only and can be consumed by a private portfolio application.</p><p><a class="btn" href="https://wealth-hub-59u.pages.dev/old-dashboard?view=assets">Open Wealth Hub assets ↗</a></p><p><a href="../data/singapore-opportunities.json">Read-only research JSON ↗</a></p><p class="note">No access token, balances, personal holdings, trade instructions, or portfolio allocations are published. No private data is fetched by this page. Private holdings reconciliation is not yet wired up.</p></article></section>
<section class="panel"><h2>Broader research context</h2><p>Review rates, cash and government bills separately from equity exposure. The article also discusses other counters; they are not assigned ratings where research has not been prepared.</p><ul>{''.join(f'<li>{source_link(s)}</li>' for s in ("st","dbs","reits","banks"))}</ul><p class="note">Original research comments are for review, not buy or sell instructions. Research dates remain fixed until evidence is manually refreshed.</p></section>
</main><footer class="wrap">V Stock Intelligence · Separate research lens · Existing model preserved</footer></body></html>'''

def publish(root=Path("."), snapshot=None, source="Latest saved score-history.json snapshot"):
    root=Path(root)
    if snapshot is None:
        history=json.loads((root/"docs/data/score-history.json").read_text(encoding="utf-8"))
        if not isinstance(history,list) or not history: raise ValueError("Latest stock history unavailable")
        snapshot=history[-1] # Never substitute older per-company records.
    report=build(snapshot,source)
    contents={root/"docs/singapore-opportunities/index.html":render(report),root/"docs/data/singapore-opportunities.json":json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+"\n"}
    for path, content in contents.items():
        path.parent.mkdir(parents=True,exist_ok=True); path.write_text(content,encoding="utf-8")
    return report

if __name__=="__main__":
    publish()
