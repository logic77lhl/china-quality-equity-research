# -*- coding: utf-8 -*-
"""仓库内自包含每日流水线的离线单测与红线检查（unittest 标准库，CI 直接跑）。"""
from __future__ import annotations

import csv
import json
import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RS = REPO / "pipeline" / "research-system"
sys.path.insert(0, str(RS))
sys.path.insert(0, str(RS / "scripts"))

import market_review as MR  # noqa: E402


class DsmPipelineTest(unittest.TestCase):
    def test_01_rules_contract(self):
        r = MR.load_rules()
        self.assertEqual(r["version"], "2.0.0")
        self.assertEqual(r["windows"]["min_bars"], 120)
        self.assertEqual((r["kdj"]["n"], r["kdj"]["m1"], r["kdj"]["m2"]), (9, 3, 3))
        self.assertEqual((r["kdj"]["oversold_lt"], r["kdj"]["newlow_lt"], r["kdj"]["overbought_gt"]),
                         (20.0, 0.0, 80.0))
        self.assertNotIn("monthly", r)
        self.assertNotIn("weekly", r)
        self.assertIn("不输出买卖建议", r["principle"])

    def test_02_mapping_and_120d_gate(self):
        rules = MR.load_rules()
        roster = [
            {"代码": "600519", "名称": "贵州茅台", "分组": "核心", "层级": "原", "轨道": "原", "行业": "白酒", "总市值(亿)": "1"},
            {"代码": "920138", "名称": "杰理科技", "分组": "增补", "层级": "P1", "轨道": "新", "行业": "电子", "总市值(亿)": "2"},
            {"代码": "000001", "名称": "缺失股", "分组": "核心", "层级": "原", "轨道": "原", "行业": "银行", "总市值(亿)": "3"},
        ]
        dsm = [
            {"代码": "600519", "数据日期": "2026-12-25", "日线J": "12.0", "周线J": "15.0", "月线J": "25.0",
             "昨日日线J": "22.0", "昨日周线J": "20.0", "昨日月线J": "28.0", "最新价": "1400.5"},
            {"代码": "920138", "数据日期": "2026-12-25", "日线J": "-6.36", "周线J": "8.5", "月线J": "4.1",
             "昨日日线J": "5.26", "昨日周线J": "10.0", "昨日月线J": "6.0", "最新价": "24.65"},
        ]
        base = {"base_as_of": "2026-12-25", "base_bars": {"600519": 900, "920138": 92, "000001": 900}}
        rows = MR.build_rows_from_dsm(roster, dsm, rules, {"600519": "绿"}, base, "2026-12-25")
        self.assertEqual(len(rows), 3)
        by = {x["代码"]: x for x in rows}
        self.assertEqual(by["600519"]["J信号"], "日线超卖")
        self.assertEqual(by["600519"]["change_kind"], "new_os")
        self.assertEqual(by["920138"]["J信号"], "数据不足")
        self.assertIsNone(by["920138"]["日J"])
        self.assertEqual(by["000001"]["J信号"], "数据不足")

    def test_03_redlines_untouched(self):
        ev_p = RS / "data" / "evidence.jsonl"
        ev = [json.loads(x) for x in ev_p.read_text(encoding="utf-8").splitlines() if x.strip()]
        self.assertEqual(len(ev), 10)
        self.assertTrue(all(x.get("verified", 0) == 0 for x in ev))
        self.assertFalse((RS / "data" / "evidence_signoff.jsonl").exists())
        st = json.loads((RS / "output" / "research_queue.json").read_text(encoding="utf-8"))
        self.assertEqual(st["total"], 146)
        self.assertEqual(st["combined_total"], 205)
        cards = json.loads((REPO / "data" / "company_cards.json").read_text(encoding="utf-8"))
        self.assertEqual(cards["total"], 178)
        by = {c["code"]: c for c in cards["cards"]}
        self.assertEqual(by["600519"]["name"], "贵州茅台")
        self.assertTrue(by["600519"]["annual10"])
        self.assertEqual(by["605117"]["name"], "德业股份")
        self.assertTrue(by["605117"]["dossier"]["three_lines"])

    def test_04_generated_pages_links_and_boundary(self):
        index_p = REPO / "index.html"
        self.assertTrue(index_p.exists(), "index.html 不存在，请先运行 python pipeline/run_daily.py")
        index = index_p.read_text(encoding="utf-8")
        self.assertIn("公司卡片目录", index)
        self.assertIn("过去 5 / 10 年财报与分红", index)
        self.assertIn("护城河 / 首要验证点", index)
        self.assertIn("不输出买卖建议、目标价", index)
        # 首页为纯自包含 HTML，不链接任何 Markdown 文件
        self.assertFalse(re.search(r'href=["\'][^"\']+\.md', index), "首页不应包含 .md 直链")

        pages = [index_p] + sorted((REPO / "本期交付").glob("价格层定期复核-*.html")) + \
                sorted((REPO / "本期交付").glob("季度变化-*.html"))
        for p in pages:
            h = p.read_text(encoding="utf-8")
            h_clean = h.replace("不输出买卖建议、目标价", "").replace("不输出目标价", "")
            for bad in ("周线级别", "月线级别", "目标价：", "目标价为", "买入目标"):
                self.assertNotIn(bad, h_clean, f"{p.name} 含禁用词 {bad}")
            for href in re.findall(r'href=["\']([^"\']+)["\']', h):
                if href.startswith(("http://", "https://", "#", "mailto:")) or not href:
                    continue
                target = href.split("#")[0]
                self.assertTrue((p.parent / target).resolve().exists(),
                                f"{p.relative_to(REPO)} 断链 -> {href}")

        pjsons = sorted((REPO / "data" / "price_history").glob("价格层复核-*.json"))
        self.assertTrue(pjsons, "缺少 data/price_history 价格 JSON")
        D = json.loads(pjsons[-1].read_text(encoding="utf-8"))
        self.assertEqual(D["total"], 178)
        self.assertEqual(D["period"], json.loads((RS / "config" / "periods.json").read_text(encoding="utf-8"))["current"])
        with open(REPO / "本期交付" / f"价格层复核-{D['as_of']}.csv", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 178)

    def test_05_pref_score_contract(self):
        """观企偏好分：五维权重（质量40/估值25/回报15/成长10/季报健康10）、J 不进分、缺失中性。"""
        cards = json.loads((REPO / "data" / "company_cards.json").read_text(encoding="utf-8"))
        pm = cards["pref_meta"]
        self.assertEqual(pm["name"], "观企偏好分")
        self.assertEqual(pm["neutral"], 50.0)
        self.assertEqual(set(pm["weights"]), {"quality", "val", "ret", "growth", "health"})
        self.assertEqual((pm["weights"]["quality"], pm["weights"]["val"], pm["weights"]["ret"],
                          pm["weights"]["growth"], pm["weights"]["health"]), (0.40, 0.25, 0.15, 0.10, 0.10))
        self.assertAlmostEqual(sum(pm["weights"].values()), 1.0, places=6)
        self.assertNotIn("j", pm["weights"])
        cs = cards["cards"]
        self.assertEqual(len(cs), 178)
        for c in cs:
            p = c["pref"]
            self.assertTrue(0 <= p["score"] <= 100, c["code"])
            self.assertEqual(set(p["parts"]), {"quality", "val", "ret", "growth", "health"})
            self.assertGreaterEqual(p["rank"], 1)
            self.assertLessEqual(p["rank"], 178)
            s = sum(p["parts"][k] * pm["weights"][k] for k in pm["weights"])
            self.assertAlmostEqual(s, p["score"], delta=0.3, msg=c["code"])
        # 排名单调：score 高的 rank 不大于 score 低的
        order = sorted(cs, key=lambda c: c["pref"]["rank"])
        scores = [c["pref"]["score"] for c in order]
        self.assertEqual(scores, sorted(scores, reverse=True))
        # 总单两种 ROE 写法都解析到（`5年ROE最低…/均值…`、`5年ROE均值…（区间…）`、`5年均ROE`）
        by = {c["code"]: c for c in cs}
        for code in ("300274", "600436", "920599", "600096"):
            self.assertIsNotNone(by[code]["core"].get("roe_avg5"), code)
        self.assertEqual(len([c for c in cs if c["core"].get("roe_avg5") is None]), 4)

        index = (REPO / "index.html").read_text(encoding="utf-8")
        self.assertIn("观企偏好分", index)
        self.assertIn("研究复核顺序，非买卖信号", index)
        self.assertIn("const q3Tag", index)
        self.assertIn("const jTag", index)
        self.assertIn("t-purple", index)  # 共振新低独立色，不再复用季报红
        self.assertNotIn("不叠加为单一分数", index)


if __name__ == "__main__":
    unittest.main(verbosity=2)
