"""Smoke tests for LongTail Radar (stdlib unittest, no network).

Run: python3 -m unittest test_radar -v
"""

import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import radar
import scoring
from coingecko import extract_pools


class DemoScanTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="radar-test-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_demo_scan_writes_reports(self):
        ranked, (md_path, json_path), warnings = radar.run_scan(
            demo=True, top_n=5, report_dir=self.tmp, quiet=True)
        self.assertEqual(warnings, [])
        self.assertTrue(os.path.exists(md_path))
        self.assertTrue(os.path.exists(json_path))
        self.assertGreater(len(ranked), 0)

    def test_report_structure_and_attribution(self):
        _ranked, (md_path, json_path), _w = radar.run_scan(
            demo=True, top_n=5, report_dir=self.tmp, quiet=True)
        with open(json_path, encoding="utf-8") as fh:
            report = json.load(fh)
        self.assertEqual(report["mode"], "demo")
        self.assertEqual(report["attribution"], "Data by CoinGecko")
        self.assertEqual(report["pools_scored"], 12)
        top = report["top"][0]
        for key in ("name", "address", "radar_score", "components", "risk_notes"):
            self.assertIn(key, top)
        self.assertGreaterEqual(top["radar_score"], 0)
        self.assertLessEqual(top["radar_score"], 100)
        with open(md_path, encoding="utf-8") as fh:
            md = fh.read()
        self.assertIn("Data by CoinGecko", md)
        self.assertIn("score", md)

    def test_ranking_is_descending(self):
        ranked, _paths, _w = radar.run_scan(
            demo=True, top_n=12, report_dir=self.tmp, quiet=True)
        scores = [e["radar_score"] for e in ranked]
        self.assertEqual(scores, sorted(scores, reverse=True))


class ScoringTest(unittest.TestCase):
    def _pool(self, **overrides):
        base = {
            "name": "TEST / SOL", "address": "addr", "price_usd": 1.0,
            "liquidity_usd": 500_000, "volume_h24_usd": 300_000,
            "price_change_h24_pct": 5.0, "tx_h24": 800,
            "buys_h24": 450, "sells_h24": 350,
            "pool_created_at": "2026-12-01T00:00:00Z",
            "fdv_usd": 0, "market_cap_usd": 0, "source": "test",
        }
        base.update(overrides)
        return base

    def test_healthy_pool_scores_well(self):
        score, components, notes = scoring.score_pool(self._pool())
        self.assertGreater(score, 60)
        self.assertEqual(set(components), set(scoring.WEIGHTS))
        self.assertTrue(any("No major red flags" in n for n in notes))

    def test_dead_pool_scores_low_with_warnings(self):
        score, _c, notes = scoring.score_pool(self._pool(
            liquidity_usd=500, volume_h24_usd=0, tx_h24=0,
            buys_h24=0, sells_h24=0, price_change_h24_pct=0))
        self.assertLess(score, 40)
        joined = " ".join(notes)
        self.assertIn("liquidity", joined.lower())
        self.assertIn("No trades", joined)

    def test_vertical_pump_flagged(self):
        _s, _c, notes = scoring.score_pool(self._pool(price_change_h24_pct=340.0))
        self.assertTrue(any("vertical" in n for n in notes))

    def test_missing_fields_do_not_crash(self):
        score, _c, notes = scoring.score_pool({})
        self.assertGreaterEqual(score, 0)
        self.assertTrue(notes)


class NormalizeTest(unittest.TestCase):
    def test_extract_pools_handles_garbage(self):
        self.assertEqual(extract_pools(None), [])
        self.assertEqual(extract_pools({"data": "nope"}), [])
        pools = extract_pools({"data": [{"attributes": {"name": "X / SOL"}}]})
        self.assertEqual(pools[0]["name"], "X / SOL")
        self.assertEqual(pools[0]["liquidity_usd"], 0.0)

    def test_sample_dataset_loads(self):
        pools = radar.load_demo_pools()
        self.assertEqual(len(pools), 12)
        names = {p["name"] for p in pools}
        self.assertIn("SOL / USDC", names)


if __name__ == "__main__":
    unittest.main()
