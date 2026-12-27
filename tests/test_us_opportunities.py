"""Ensure the US page is a public projection, using only latest saved inputs."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from us_opportunities import build, render, publish, ClassicUSSeed

def sample():
    row={"market":"US","name":"Example","price":100,"sector":"Technology","overall":67,"rating":"Buy","technical":55,"momentum":60,"fundamental":80,"valuation":65,"data_quality":95,"analyst_target":120,"analyst_upside":0.20,"analyst_recommendation":"BUY","analyst_count":5}
    return {"timestamp":"2026-12-24T10:51:00+08:00","scoring_model_version":"v2-sector-specific","stocks":{"ABC":row,"SG.SI":{**row,"market":"Singapore"},"DEF":{**row,"overall":None,"price":None,"analyst_target":None,"data_quality":None}}}

class USResearchTests(unittest.TestCase):
    def test_analyst_upside_displays_ratio_once_and_preserves_sort_key(self):
        # The scanner supplies (target / price) - 1. The UI alone converts to percent.
        for ratio, label in ((0.151575859, "+15.2%"), (-0.0724, "-7.2%"),
                             (0, "+0.0%"), (1.234, "+123.4%"), (None, "—")):
            with self.subTest(ratio=ratio):
                snapshot = sample()
                row = snapshot["stocks"]["ABC"]
                row.update(price=100, analyst_upside=ratio,
                           analyst_target=100 * (1 + ratio) if ratio is not None else None,
                           analyst_recommendation="HOLD", analyst_count=11)
                report = build(snapshot)
                html = render(report)
                self.assertIn(f" · {label}<br>11 opinions", html)
                self.assertEqual(report["candidates"][0]["quantitative"]["analyst_upside"], ratio)
                if ratio is not None:
                    self.assertIn(f'data-upside="{ratio}"', html)

    def test_filter_and_preserve_score(self):
        s=sample()
        before=copy.deepcopy(s)
        r=build(s)
        self.assertEqual(s,before)
        self.assertEqual([x['ticker'] for x in r['candidates']],['ABC','DEF'])
        self.assertEqual(r['candidates'][0]['quantitative']['overall'],67)
        self.assertEqual(r['candidates'][0]['quantitative']['analyst_target'],120)
        self.assertIsNone(r['candidates'][1]['quantitative']['price_usd'])
    def test_render_and_escape(self):
        s=sample()
        s['stocks']['ABC']['name']='<img src=x onerror=alert(1)>'
        s['stocks']['ABC']['account']='PRIVATE'
        r=build(s)
        self.assertNotIn('PRIVATE',json.dumps(r))
        h=render(r)
        self.assertIn('&lt;img',h)
        self.assertIn('US$100.00',h)
        self.assertIn('US Opportunities',h)
        self.assertIn('id="opportunity-search"',h)
        self.assertNotIn('<img src=x',h)
    def test_latest_snapshot_preserved_and_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'docs/data').mkdir(parents=True)
            old=sample()
            latest=sample()
            del latest['stocks']['ABC']
            history=root/'docs/data/score-history.json'
            history.write_text(json.dumps([old,latest]))
            before=history.read_bytes()
            sg=root/'docs/data/singapore-opportunities.json';sg.write_text('unchanged')
            r=publish(root)
            self.assertEqual([x['ticker'] for x in r['candidates']],['DEF'])
            paths=[root/'docs/us-opportunities/index.html',root/'docs/data/us-opportunities.json']
            result=[p.read_bytes() for p in paths]
            publish(root)
            self.assertEqual(result,[p.read_bytes() for p in paths])
            self.assertEqual(before,history.read_bytes())
            self.assertEqual(sg.read_text(),'unchanged')
    def test_no_us_or_invalid_time(self):
        with self.assertRaises(ValueError): build({'stocks':{},'timestamp':'2026-12-24T00:00:00Z'})
        with self.assertRaises(ValueError): build({**sample(),'timestamp':'2026-12-24'})
    def test_classic_seed_preserves_metrics(self):
        p=ClassicUSSeed()
        p.feed('<table><tr class="filterable-row" data-market="US" data-sector="Technology"><td>1</td><td><div class="stock-name">Test</div><div class="ticker">XYZ</div></td><td>$100.00</td><td>+1%</td><td>55</td><td>60</td><td>80</td><td>65</td><td>67</td><td>95%</td><td>Buy</td></tr></table>')
        self.assertEqual(p.stocks['XYZ']['name'],'Test')
        self.assertEqual(p.stocks['XYZ']['overall'],67)
        self.assertEqual(p.stocks['XYZ']['data_quality'],95)

if __name__=='__main__':
    unittest.main()
