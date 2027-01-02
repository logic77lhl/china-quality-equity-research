# -*- coding: utf-8 -*-
"""全市场初筛模块的离线自检：快照 → 重算 → 渲染 的确定性与口径不变量。"""
import io
import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "pipeline" / "screening" / "scripts"
sys.path.insert(0, str(SCRIPTS))


class TestScreening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import screen
        cls.screen = screen
        cls.rules = screen.jload(screen.CONF / "rules.json")
        cls.meta = screen.jload(screen.DATA / "meta.json")
        cls.out = screen.compute()

    def test_counts_consistent(self):
        o = self.out
        for k in ("A", "HK", "US"):
            m = o["markets"][k]
            self.assertEqual(m["n"], len(m["rows"]), k)
            self.assertEqual(m["n"], m["nonfin"] + m["fin"], k)
        self.assertEqual(o["totals"]["codes"],
                         sum(o["markets"][k]["n"] for k in ("A", "HK", "US")))
        self.assertEqual(o["totals"]["uniq"], o["totals"]["codes"] - o["totals"]["dup"])

    def test_scores_bounded(self):
        for k in ("A", "HK", "US"):
            sc = sorted((r["sc"] for r in self.out["markets"][k]["rows"]), reverse=True)
            self.assertEqual(sc, sorted(sc, reverse=True))
            for r in self.out["markets"][k]["rows"]:
                self.assertTrue(0 <= r["sc"] <= 100, (k, r["name"], r["sc"]))
                for v in r["dims"].values():
                    self.assertTrue(0 <= v <= 100, (k, r["name"]))

    def test_roll_windows_complete(self):
        h = self.out["history"]
        ys = [y["t"] for y in h["years"]]
        self.assertEqual(ys, list(range(self.rules["history"]["first_window_end"],
                                        self.meta["latest_annual_year"] + 1)))
        self.assertEqual(h["stats"]["n_windows"], len(ys))
        self.assertEqual(h["stats"]["n_ever"], len(h["ever"]))

    def test_history_rows_pass_gates(self):
        roll = self.screen.jload(self.screen.DATA / "history_roll.json")
        th = self.rules["thresholds"]
        for t, v in roll.items():
            for r in v["nonfin"]:
                self.assertLessEqual(r["pe"], th["nonfin"]["pe_max"], (t, r["name"]))
                self.assertGreaterEqual(r["divy"], th["nonfin"]["div_yield_min"], (t, r["name"]))
                self.assertGreaterEqual(r["roe_avg"], th["nonfin"]["roe_avg_5y"], (t, r["name"]))
            for r in v["fin"]:
                self.assertLessEqual(r["pe"], th["fin"]["pe_max"], (t, r["name"]))
                self.assertGreaterEqual(r["divy"], th["fin"]["div_yield_min"], (t, r["name"]))

    def test_attribution_events(self):
        att = self.out["attribution"]
        roll = self.screen.jload(self.screen.DATA / "history_roll.json")
        years = sorted(int(k) for k in roll)
        expect = sum(len({x["code"] for x in roll[str(t)]["nonfin"] + roll[str(t)]["fin"]}
                         - {x["code"] for x in roll[str(t + 1)]["nonfin"] + roll[str(t + 1)]["fin"]})
                     for t in years[:-1])
        self.assertEqual(att["events"], expect)
        self.assertEqual(sum(att["by_main"].values()), att["events"])

    def test_live_a_has_no_st_or_bj_dup(self):
        codes = [r["code"] for r in self.out["markets"]["A"]["rows"]]
        self.assertEqual(len(codes), len(set(codes)))
        for r in self.out["markets"]["A"]["rows"]:
            self.assertNotIn("ST", r["name"])

    def test_page_rendered(self):
        p = REPO / "本期交付" / "全市场初筛-三市场与历史窗口.html"
        self.assertTrue(p.exists())
        h = io.open(str(p), encoding="utf-8").read()
        for key in ("⓪ 结论", "① 名单", "② 漏斗", "③ 滚动窗口", "④ 口径与边界",
                    "pipeline/screening/scripts/run.py"):
            self.assertIn(key, h)
        self.assertNotIn("None", h)


    def test_moat_coverage_and_levels(self):
        moat = self.screen.jload(self.screen.CONF / "moat.json")
        a_codes = {r["code"] for r in self.out["markets"]["A"]["rows"]}
        m_codes = {c["code"] for c in moat["companies"]}
        self.assertEqual(a_codes, m_codes, "moat.json 必须恰好覆盖 77 家 A 股名单")
        for c in moat["companies"]:
            self.assertIn(c["level"], ("强", "中", "弱"), c["code"])
            for t in c["types"]:
                self.assertIn(t, moat["types_vocab"], (c["code"], t))
            self.assertTrue(c.get("note"), c["code"])
            self.assertTrue(c.get("risk"), c["code"])
        # 渲染页与全表行数
        p = REPO / "本期交付" / "77家护城河核查.html"
        self.assertTrue(p.exists())
        h = io.open(str(p), encoding="utf-8").read()
        self.assertIn("读完年报后的分层", h)
        self.assertNotIn("None", h)


if __name__ == "__main__":
    unittest.main()
