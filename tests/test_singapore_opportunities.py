import copy, json, tempfile, unittest
from pathlib import Path
from singapore_opportunities import build, publish, RESEARCH, render

def sample():
    return {"timestamp":"2026-12-24T10:51:00+08:00","scoring_model_version":"v2-sector-specific",
            "stocks":{r[0]:{"market":"Singapore","price":4.26,"overall":64,"rating":"Hold","data_quality":100,"analyst_target":5.13,"technical":58,"momentum":44,"fundamental":75,"valuation":72,"analyst_count":16} for r in RESEARCH}}

class ResearchTests(unittest.TestCase):
    def test_analyst_upside_displays_ratio_once_and_preserves_sort_key(self):
        # The scanner supplies (target / price) - 1. The UI alone converts to percent.
        for ratio, label in ((0.151575859, "+15.2%"), (-0.0724, "-7.2%"),
                             (0, "+0.0%"), (1.234, "+123.4%"), (None, "—")):
            with self.subTest(ratio=ratio):
                snapshot = sample()
                row = snapshot["stocks"][RESEARCH[0][0]]
                row.update(price=100, analyst_upside=ratio,
                           analyst_target=100 * (1 + ratio) if ratio is not None else None,
                           analyst_recommendation="HOLD", analyst_count=11)
                report = build(snapshot)
                html = render(report)
                self.assertIn(f" · {label}<br>11 opinions", html)
                self.assertEqual(report["candidates"][0]["quantitative"]["analyst_upside"], ratio)
                if ratio is not None:
                    self.assertIn(f'data-upside="{ratio}"', html)

    def test_original_scores_and_input_are_unchanged(self):
        s=sample(); original=copy.deepcopy(s)
        r=build(s); self.assertEqual(original,s)
        self.assertEqual(r["candidates"][0]["quantitative"]["overall"],64)
        self.assertEqual(r["candidates"][0]["quantitative"]["rating"],"Hold")
        self.assertEqual(r["candidates"][0]["quantitative"]["analyst_target"],5.13)
        self.assertEqual(r["status"],"ready")
    def test_missing_stock_never_uses_old_snapshot(self):
        s=sample(); del s["stocks"]["Z74.SI"]
        r=build(s); self.assertIsNone(r["candidates"][0]["quantitative"]["price_sgd"])
        self.assertEqual(r["status"],"partial")
    def test_coverage_and_unverified_income(self):
        s=sample(); s["stocks"]["D05.SI"]["data_quality"]=35
        r=build(s)
        self.assertIn("Limited coverage",r["candidates"][1]["research_status"])
        self.assertEqual(r["candidates"][1]["income_evidence"]["annual_per_unit_sgd"],2.64)
        self.assertEqual(r["candidates"][1]["income_evidence"]["temporary_annualised_per_unit_sgd"],0.60)
        self.assertIsNone(r["candidates"][3]["income_evidence"])
    def test_public_projection_only_and_html_escapes(self):
        s=sample(); s["stocks"]["Z74.SI"].update({"holdings":1234,"account":"PRIVATE","rating":"<script>bad</script>"})
        r=build(s); j=json.dumps(r)
        self.assertNotIn("PRIVATE",j); self.assertNotIn('"holdings":',j)
        self.assertIn("&lt;script&gt;bad&lt;/script&gt;",render(r))
    def test_publish_is_additive_idempotent_and_reads_latest(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/"docs/data").mkdir(parents=True)
            original=sample(); latest=sample(); del latest["stocks"]["Z74.SI"]
            hist=root/"docs/data/score-history.json"; hist.write_text(json.dumps([original,latest]))
            existing=root/"docs/index.html"; existing.write_text("original dashboard")
            signal=root/"docs/data/mu-signal.json"; signal.write_text("existing signal")
            before=hist.read_bytes()
            r=publish(root); self.assertIsNone(r["candidates"][0]["quantitative"]["price_sgd"])
            paths=[root/"docs/singapore-opportunities/index.html",root/"docs/data/singapore-opportunities.json"]
            results=[p.read_bytes() for p in paths]; publish(root)
            self.assertEqual(results,[p.read_bytes() for p in paths]); self.assertEqual(hist.read_bytes(),before)
            self.assertEqual(existing.read_text(),"original dashboard"); self.assertEqual(signal.read_text(),"existing signal")
    def test_invalid_snapshot_rejected(self):
        with self.assertRaises(ValueError): build({"stocks":{}})
if __name__=="__main__": unittest.main()
