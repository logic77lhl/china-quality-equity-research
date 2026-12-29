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
        self.assertIn("盈利与分红", index)
        self.assertIn("首要验证点", index)
        self.assertIn("不输出买卖建议、目标价", index)
        # 首页为纯自包含 HTML，不链接任何 Markdown 文件
        self.assertFalse(re.search(r'href=["\'][^"\']+\.md', index), "首页不应包含 .md 直链")

        pages = [index_p] + sorted((REPO / "本期交付").glob("价格层定期复核-*.html")) + \
                sorted((REPO / "本期交付").glob("季度变化-*.html")) + \
                sorted((REPO / "本期交付").glob("高股息介入观察-*.html"))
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

    def test_06_dividend_review_contract(self):
        """高股息 / 股东回报介入复核（规则 v1.3.0）：A/B/C/D 五档、OCF 用实际值、红旗层落 B2、隐含要求回报率仅对照、J 不参与、产物与首页入口一致。"""
        rules = json.loads((RS / "config" / "dividend_review_rules.json").read_text(encoding="utf-8"))
        self.assertEqual(rules["version"], "1.3.0")
        self.assertIn("NETCASH_OPERATE", rules["ocf"]["source"])
        self.assertEqual(set(rules["ocf"]["basis_labels"]), {"actual", "mixed", "est"})
        d = rules["defaults"]
        self.assertEqual((d["normal_yield_pct"], d["stress_safe_yield_pct"], d["stress_floor_yield_pct"]),
                         (6.0, 4.0, 3.0))
        self.assertEqual((d["stress_dps_factor"], d["deep_dps_factor"], d["b_near_yield_pct"]), (0.8, 0.7, 5.0))
        self.assertEqual(set(rules["vetoes"]), {"V0_NO_DIVIDEND", "V1_CASH_COVER", "V3_DIV_INSTABILITY",
                                                "V4_DOWNTREND", "V6_ST"})
        self.assertEqual(rules["grades"]["order"], ["A", "B1", "B2", "C", "D"])
        self.assertEqual(rules["dividend"]["report_year"], 2025)
        self.assertIn("KDJ-J", rules["boundary"])
        self.assertIn("不输出买卖建议", rules["boundary"])
        # v1.2.0：红旗层只落 flags（B2 待解项），否决仍为五个；隐含要求回报率不是目标价
        self.assertEqual(set(rules["flags"]), {
            "ocf_cover_weak", "payout_over_100", "q3_yellow", "q3_red_no_veto", "consecutive_lt",
            "gap_in_5y", "payout_90_100", "profit_negative",
            "fcf_yield_below_div", "ocf_below_div_latest", "leverage_high", "goodwill_high",
            "working_capital_high"})
        self.assertTrue(rules["implied_return"]["enabled"])
        self.assertEqual((rules["implied_return"]["growth_cap_pct"], rules["implied_return"]["cyclic_growth_pct"]),
                         (3.0, 0.0))
        self.assertIn("不是目标价", rules["implied_return"]["desc"])
        self.assertEqual(rules["derived"]["dps_cagr_years"], 5)

        outs = {k: v.replace("{date}", rules["snapshot"]["scan_as_of"]) for k, v in rules["outputs"].items()}
        out = RS / "output" / "dividend_review"
        j = json.loads((out / outs["json"]).read_text(encoding="utf-8"))
        self.assertEqual(j["meta"]["rule_version"], "1.3.0")
        s = j["meta"]["summary"]
        rows = j["rows"]
        self.assertEqual(s["total"], 178)
        self.assertEqual(len(rows), 178)
        self.assertEqual([r["seq"] for r in rows], list(range(1, 179)))
        self.assertNotIn("cyclical_normalized", s["flag_by"])
        self.assertEqual(s["A"] + s["B1"] + s["B2"] + s["C"] + s["D"], 178)
        # 档位家数随每日股价（主锚股息率）变动，不写死某日快照；改为汇总与逐行自洽 + 逐行校验分档规则
        from collections import Counter
        sub_by = Counter(r["sub"] for r in rows)
        self.assertEqual({k: s[k] for k in ("A", "B1", "B2", "C", "D")},
                         {k: sub_by.get(k, 0) for k in ("A", "B1", "B2", "C", "D")})
        self.assertEqual(s["B1_near"], sum(1 for r in rows if r["sub"] == "B1" and r["tier"] == "near"))
        self.assertEqual(s["B1_far"], sum(1 for r in rows if r["sub"] == "B1" and r["tier"] == "far"))
        self.assertEqual(s["B2_near"], sum(1 for r in rows if r["sub"] == "B2" and r["tier"] == "near"))
        self.assertEqual(s["yield_ge_6"], sum(1 for r in rows if r["y_primary"] >= 6.0))
        self.assertEqual(s["veto_by"], dict(Counter(v["code"] for r in rows for v in r["vetoes"])))
        self.assertEqual(s["flag_by"], dict(Counter(f["code"] for r in rows for f in r["flags"])))
        self.assertEqual(s["ocf_basis"], dict(Counter(r["ocf_basis"] for r in rows if r.get("ocf_basis"))))
        self.assertEqual(s["implied_below_req"],
                         sum(1 for r in rows if r.get("implied_spread_pp") is not None and r["implied_spread_pp"] < 0))
        # 分档规则（vetoes→D / missing→C / flags→B2 / 主锚≥6%→A / 其余→B1；B 档再按 5% 分 near/far）
        for r in rows:
            code = r["code"]
            if r["vetoes"]:
                self.assertEqual((r["grade"], r["sub"]), ("D", "D"), code)
            elif r["missing"]:
                self.assertEqual((r["grade"], r["sub"]), ("C", "C"), code)
            elif r["flags"]:
                self.assertEqual((r["grade"], r["sub"]), ("B", "B2"), code)
            elif r["y_primary"] >= d["normal_yield_pct"]:
                self.assertEqual((r["grade"], r["sub"]), ("A", "A"), code)
            else:
                self.assertEqual((r["grade"], r["sub"]), ("B", "B1"), code)
            if r["grade"] == "B":
                self.assertEqual(r["tier"], "near" if r["y_primary"] >= d["b_near_yield_pct"] else "far", code)
            else:
                self.assertEqual(r["tier"], "", code)
        self.assertEqual(set(s["veto_by"]) - set(rules["vetoes"]), set())
        self.assertEqual(set(s["flag_by"]) - set(rules["flags"]), set())
        # OCF 口径以现金流量表实际值（NETCASH_OPERATE）为主
        ob = s["ocf_basis"]
        self.assertGreaterEqual(ob.get("actual", 0), int(0.9 * sum(ob.values())))
        self.assertNotIn("profit_negative", s["flag_by"])
        by = {r["code"]: r for r in rows}
        # v1.3.0：9 家零红旗强周期公司因不再被口径标签误锁而不再落 B2（A 或 B1 取决于当日股价）
        for mc in ("600546", "601919", "601001", "601225", "601298", "000933", "600989", "002648", "601899"):
            self.assertIn(by[mc]["sub"], ("A", "B1"), mc)
            self.assertEqual(by[mc]["flags"], [], mc)
        # 海澜之家 600398 分红率 90.9% 触发 payout_90_100 → B2
        self.assertEqual((by["600398"]["grade"], by["600398"]["sub"]), ("B", "B2"))
        self.assertIn("payout_90_100", [f["code"] for f in by["600398"]["flags"]])
        # 派生覆盖：隐含要求回报率与对照项应覆盖绝大多数公司；新红旗家族确有生效
        new_flags = {"payout_90_100", "profit_negative", "fcf_yield_below_div", "ocf_below_div_latest",
                     "leverage_high", "goodwill_high", "working_capital_high"}
        self.assertGreaterEqual(sum(1 for r in rows if r["implied_return_pct"] is not None), 170)
        self.assertGreaterEqual(sum(1 for r in rows if r["implied_spread_pp"] is not None), 100)
        self.assertGreaterEqual(sum(1 for r in rows if any(f["code"] in new_flags for f in r["flags"])), 50)
        for r in rows:
            if r["sub"] == "D":
                self.assertTrue(r["vetoes"], r["code"])
            else:
                self.assertEqual(r["vetoes"], [], r["code"])
            if r["sub"] == "C":
                self.assertTrue(r["missing"], r["code"])
            if r["sub"] == "B2":
                self.assertTrue(r["flags"], r["code"])
        # 301128 强瑞技术：实际 OCF 0.65 ≥ 0.6 解除 V1（v1.0 估算 0.58 为 D）→ B2
        r = by["301128"]
        self.assertEqual((r["sub"], r["ocf_cover_5y"], r["ocf_basis"]), ("B2", 0.65, "actual"))
        self.assertIn("ocf_cover_weak", [f["code"] for f in r["flags"]])
        # 金融 10 家（7 银行 + 3 保险）缺资本数据封顶 C（或更高否决）；强周期 24 家主锚用 10 年中位
        self.assertEqual(sum(1 for r in rows if r["is_fin"]), 10)
        self.assertEqual(sum(1 for r in rows if r["is_cyc"]), 24)
        self.assertTrue(all(r["primary_basis"] == "norm_10y_median" for r in rows if r["is_cyc"]))

        with open(out / outs["csv"], encoding="utf-8-sig", newline="") as fh:
            cr = list(csv.DictReader(fh))
        self.assertEqual(len(cr), 178)
        md = (out / outs["md"]).read_text(encoding="utf-8")
        self.assertIn("不是买卖建议、目标价或收益预测", md)
        html = (out / outs["html"]).read_text(encoding="utf-8")
        self.assertIn("高股息介入观察", html)
        self.assertIn('id="div-data"', html)
        self.assertIn("不是目标价", html)
        clean = html.replace("不输出买卖建议、目标价", "").replace("目标价或收益预测", "")
        for bad in ("目标价：", "目标价为", "买入目标", "建议买入"):
            self.assertNotIn(bad, clean)

        # 本期交付同步 + 首页入口可达
        for k in ("html", "csv", "md", "json"):
            self.assertTrue((REPO / "本期交付" / outs[k]).exists(), outs[k])
        index = (REPO / "index.html").read_text(encoding="utf-8")
        self.assertIn(f'本期交付/{outs["html"]}', index)
        self.assertIn("高股息介入观察", index)

        # 仓库布局下的路径解析（数据源指到 repo 内文件）
        if str(RS / "scripts") not in sys.path:
            sys.path.insert(0, str(RS / "scripts"))
        import dividend_review as DR  # noqa: E402
        self.assertEqual(DR.CARDS.resolve(), (REPO / "data" / "company_cards.json").resolve())
        self.assertEqual(DR.SCAN.resolve(), (RS / "data" / "scan_flags.csv").resolve())
        self.assertTrue(DR.VAL.exists())
        self.assertTrue(DR.Q3.exists())

    def test_07_fcf_balance_contract(self):
        """FCF 与资产负债（年报派生）：178 卡全接入、金融 10 家不适用、口径一致、不进偏好分。"""
        cards = json.loads((REPO / "data" / "company_cards.json").read_text(encoding="utf-8"))
        fm = cards["fcf_meta"]
        for k in ("name", "source", "formula_fcf", "formula_balance", "financial_note", "missing_note",
                  "boundary", "coverage"):
            self.assertIn(k, fm)
        cov = fm["coverage"]
        self.assertEqual((cov["cashflow_cards"], cov["fcf_applicable"], cov["balance_cards"],
                          cov["fin_cards"]), (178, 168, 178, 10))
        self.assertIn("不构成买卖建议", fm["boundary"])
        self.assertIn("未进入观企偏好分", fm["boundary"])

        cs = cards["cards"]
        self.assertEqual(len(cs), 178)
        self.assertEqual(sum(1 for c in cs if c.get("fcf", {}).get("available")), 178)
        self.assertEqual(sum(1 for c in cs if c.get("balance", {}).get("available")), 178)
        fin = [c for c in cs if c["fcf"]["is_fin"]]
        self.assertEqual(len(fin), 10)
        self.assertEqual({c["code"] for c in fin},
                         {"601838", "600036", "002142", "600926", "600919", "601009", "601128",
                          "601628", "601601", "601319"})
        for c in cs:
            f, b = c["fcf"], c["balance"]
            if f["is_fin"]:
                self.assertFalse(f["applicable"], c["code"])
                self.assertFalse(b["is_fin"] is False and False, c["code"])
                for k in ("fcf_fy", "fcf_margin", "fcf_to_np", "fcf_yield", "capex_intensity"):
                    self.assertIsNone(f[k], (c["code"], k))
                for k in ("net_cash", "net_cash_to_mcap", "int_debt_ratio", "current_ratio"):
                    self.assertIsNone(b[k], (c["code"], k))
                self.assertIsNotNone(f["ocf_fy"], c["code"])
                self.assertIsNotNone(b["total_assets"], c["code"])
                self.assertIsNotNone(b["parent_equity"], c["code"])
            else:
                self.assertTrue(f["applicable"], c["code"])
                self.assertEqual(f["template"], "G", c["code"])
                self.assertGreaterEqual(f["years_used"], 1, c["code"])
                self.assertFalse(f["short_history"], c["code"])
                self.assertAlmostEqual(f["fcf_fy"], f["ocf_fy"] - f["capex_fy"], delta=0.05,
                                       msg=c["code"])
                self.assertAlmostEqual(b["net_cash"], b["monetary"] - b["int_debt"], delta=0.06,
                                       msg=c["code"])
                if c["mcap"]:
                    self.assertAlmostEqual(f["fcf_yield"], f["fcf_fy"] / c["mcap"] * 100, delta=0.2,
                                           msg=c["code"])
                if f["fcf_to_np"] is not None and f["fcf_fy"] > 0:
                    self.assertGreater(f["fcf_to_np"], 0, c["code"])
                if f["fcf_fy"] < 0:
                    self.assertGreaterEqual(f["positive_years_5y"], 0, c["code"])

        # 模板 G 四项有息负债原表均为空 → 按 0 计并标注（5 家），net_cash = 货币资金
        z = [c for c in cs if c["balance"].get("debt_zero_assumed")]
        self.assertEqual(len(z), 5)
        self.assertEqual({c["code"] for c in z}, {"300033", "002690", "002884", "603173", "688336"})
        for c in z:
            self.assertEqual(c["balance"]["int_debt"], 0.0, c["code"])
            self.assertEqual(c["balance"]["net_cash"], c["balance"]["monetary"], c["code"])
        self.assertEqual(sum(1 for c in cs if c["fcf"]["applicable"] and c["fcf"]["fcf_fy"] > 0), 152)
        self.assertEqual(sum(1 for c in cs if (c["balance"]["net_cash"] or 0) > 0), 124)

        by = {c["code"]: c for c in cs}
        self.assertEqual(by["600519"]["fcf"]["fcf_fy"], 583.95)
        self.assertEqual(by["600519"]["fcf"]["fcf_to_np"], 0.71)
        self.assertEqual(by["600519"]["balance"]["net_cash"], 516.46)
        self.assertEqual(by["600519"]["balance"]["current_ratio"], 5.09)
        self.assertEqual(by["000333"]["fcf"]["fcf_fy"], 422.04)
        self.assertEqual(by["600398"]["fcf"]["fcf_fy"], 40.53)
        self.assertEqual(by["600398"]["balance"]["net_cash"], 58.04)
        # 偏好分权重未被 FCF 改动（J 仍不进分）
        pm = cards["pref_meta"]
        self.assertEqual((pm["weights"]["quality"], pm["weights"]["val"], pm["weights"]["ret"],
                          pm["weights"]["growth"], pm["weights"]["health"]), (0.40, 0.25, 0.15, 0.10, 0.10))
        self.assertNotIn("fcf", pm["weights"])

        index = (REPO / "index.html").read_text(encoding="utf-8")
        self.assertIn("fcfHtml", index)
        self.assertIn("FCF>0", index)
        self.assertIn("净现金>0", index)
        self.assertIn("FCF 与资产负债（年报派生）", index)
        clean = index.replace("不输出买卖建议、目标价", "").replace("不构成买卖建议、目标价", "")
        for bad in ("目标价：", "目标价为", "买入目标", "建议买入", "强烈推荐"):
            self.assertNotIn(bad, clean)
        # 列表统计：FCF>0 / 净现金>0 筛选族（金融不计入 FCF>0）
        self.assertTrue(any(c["fcf"]["applicable"] and c["fcf"]["fcf_fy"] > 0 for c in cs))
        self.assertTrue(any((c["balance"]["net_cash"] or 0) > 0 for c in cs))

    def test_08_income_sbc_risk_contract(self):
        """EBIT/利息保障、减值、股份支付、52 周回撤：178 卡全接入、金融 10 家不适用、SBC 四态、不进偏好分。"""
        cards = json.loads((REPO / "data" / "company_cards.json").read_text(encoding="utf-8"))
        rm = cards["risk_meta"]
        for k in ("name", "source", "formula_ebit", "formula_impairment", "formula_sbc", "formula_52w",
                  "financial_note", "boundary", "coverage"):
            self.assertIn(k, rm)
        cov = rm["coverage"]
        self.assertEqual((cov["income_cards"], cov["ebit_cards"], cov["impairment_cards"],
                          cov["sbc_found"], cov["sbc_none"], cov["sbc_unparsed"], cov["sbc_missing"]),
                         (178, 161, 178, 92, 84, 1, 1))
        self.assertEqual(cov["drawdown52_cards"],
                         sum(1 for c in cards["cards"] if c["drawdown52"]["available"]))
        self.assertIn("不构成买卖建议", rm["boundary"])
        self.assertIn("未进入观企偏好分", rm["boundary"])
        self.assertIn("不适用", rm["financial_note"])
        # 52 周为价格层尾 250 根派生；DSM metrics 未产出该列时页面注明按日 K 现算
        self.assertIn("按「价格与报价」页日 K 现算", (REPO / "index.html").read_text(encoding="utf-8"))

        cs = cards["cards"]
        self.assertEqual(len(cs), 178)
        self.assertEqual(sum(1 for c in cs if c["income"]["available"]), 178)
        self.assertEqual(sum(1 for c in cs if c["sbc"]["available"]), 178)
        for c in cs:
            inc, sbc, dd = c["income"], c["sbc"], c["drawdown52"]
            self.assertEqual(set(inc), {"available", "year", "template", "is_fin", "ebit_fy", "interest_fy",
                                        "interest_cover", "interest_basis", "asset_impairment_fy",
                                        "credit_impairment_fy", "impairment_fy", "impairment_to_np"},
                             c["code"])
            self.assertEqual(set(sbc), {"available", "year", "status", "amount_fy", "to_np",
                                        "source", "confidence"}, c["code"])
            self.assertEqual(set(dd), {"high", "low", "off_high_pct", "available"}, c["code"])
            self.assertEqual(dd["available"], any(dd[k] is not None for k in ("high", "low", "off_high_pct")),
                             c["code"])
            self.assertIsNotNone(inc["impairment_fy"], c["code"])
            self.assertIsNotNone(inc["impairment_to_np"], c["code"])
            self.assertIn(sbc["status"], {"found", "none", "unparsed", "missing"}, c["code"])
            if inc["is_fin"]:
                for k in ("ebit_fy", "interest_fy", "interest_cover", "interest_basis"):
                    self.assertIsNone(inc[k], (c["code"], k))
            elif inc["interest_cover"] is not None:
                self.assertGreater(inc["interest_cover"], 0, c["code"])
                # 利息费用按亿元保留 2 位，极小利息可舍入为 0.0（保障倍数仍由原始值计算）
                self.assertGreaterEqual(inc["interest_fy"], 0, c["code"])
                self.assertIsNotNone(inc["ebit_fy"], c["code"])
                self.assertIn(inc["interest_basis"], {"FE_INTEREST_EXPENSE", "INTEREST_EXPENSE"}, c["code"])
            if sbc["status"] == "found":
                self.assertEqual(sbc["year"], 2025, c["code"])
                self.assertIsInstance(sbc["amount_fy"], (int, float), c["code"])
                self.assertIn(sbc["confidence"], {"high", "medium"}, c["code"])
            elif sbc["status"] == "none":
                self.assertEqual((sbc["amount_fy"], sbc["to_np"]), (0.0, 0.0), c["code"])
            else:
                self.assertIsNone(sbc["amount_fy"], c["code"])
                self.assertIsNone(sbc["to_np"], c["code"])
            # 减值/归母、股份支付/归母与年报归母净利口径一致（负数为转回/冲回）
            np_imp = next((a.get("np") for a in c["annual10"] if a["y"] == inc["year"]), None)
            if inc["impairment_to_np"] is not None:
                self.assertTrue(np_imp and np_imp > 0, c["code"])
                self.assertAlmostEqual(inc["impairment_to_np"], inc["impairment_fy"] / np_imp * 100,
                                       delta=0.6, msg=c["code"])
            if sbc["status"] == "found" and sbc["to_np"] is not None:
                np_sbc = next((a.get("np") for a in c["annual10"] if a["y"] == sbc["year"]), None)
                self.assertTrue(np_sbc and np_sbc > 0, c["code"])
                self.assertAlmostEqual(sbc["to_np"], sbc["amount_fy"] / np_sbc * 100,
                                       delta=0.6, msg=c["code"])

        fin = [c for c in cs if c["income"]["is_fin"]]
        self.assertEqual(len(fin), 10)
        self.assertEqual({c["code"] for c in fin},
                         {"601838", "600036", "002142", "600926", "600919", "601009", "601128",
                          "601628", "601601", "601319"})
        self.assertEqual(sum(1 for c in cs if not c["income"]["is_fin"]
                             and c["income"]["interest_cover"] is None), 7)

        by = {c["code"]: c for c in cs}
        # found 金样例（覆盖句内单位/附注合计/多列表格/人员分行/现金结算/负数为冲回）
        self.assertEqual(by["000333"]["income"]["ebit_fy"], 552.97)
        self.assertEqual(by["000333"]["income"]["interest_fy"], 22.11)
        self.assertEqual(by["000333"]["income"]["interest_cover"], 25.0)
        self.assertEqual(by["000333"]["income"]["impairment_fy"], 15.12)
        self.assertEqual(by["000333"]["sbc"]["amount_fy"], 8.73)
        self.assertEqual(by["000333"]["sbc"]["source"], "sentence_unit")
        self.assertEqual(by["002594"]["sbc"]["amount_fy"], 9.12)
        self.assertEqual(by["300760"]["income"]["interest_cover"], 403.7)
        self.assertEqual(by["300760"]["sbc"]["amount_fy"], 0.05)
        self.assertEqual(by["920138"]["sbc"]["amount_fy"], 0.66)
        self.assertEqual(by["601728"]["sbc"]["amount_fy"], 9.48)
        self.assertEqual(by["601728"]["sbc"]["source"], "cash_settled")
        self.assertEqual(by["601899"]["sbc"]["source"], "note_row")
        self.assertEqual(by["002555"]["sbc"]["amount_fy"], -1.19)
        self.assertEqual(by["002555"]["sbc"]["source"], "expense_lines")
        self.assertEqual(by["002555"]["sbc"]["confidence"], "medium")
        self.assertEqual(by["300750"]["sbc"]["amount_fy"], -0.83)
        # 金融：EBIT 不适用，但减值照常（招行信用减值 = 拨备计提）
        self.assertTrue(by["600036"]["income"]["is_fin"])
        self.assertIsNone(by["600036"]["income"]["interest_cover"])
        self.assertEqual(by["600036"]["income"]["impairment_fy"], 395.86)
        self.assertEqual(by["600036"]["sbc"]["status"], "none")
        # 不适用 → none 记 0；unparsed / missing 留空不当 0
        self.assertEqual(by["600519"]["sbc"]["status"], "none")
        self.assertEqual(by["600519"]["sbc"]["source"], "impact_na")
        self.assertEqual(by["600519"]["sbc"]["amount_fy"], 0.0)
        self.assertEqual(by["920982"]["sbc"]["status"], "unparsed")
        self.assertIsNone(by["920982"]["sbc"]["amount_fy"])
        self.assertEqual(by["001232"]["sbc"]["status"], "missing")
        self.assertIsNone(by["001232"]["sbc"]["amount_fy"])

        # 不进偏好分：权重不变、无新键
        pm = cards["pref_meta"]
        self.assertEqual(pm["weights"], {"quality": 0.40, "val": 0.25, "ret": 0.15,
                                         "growth": 0.10, "health": 0.10})
        for c in cs:
            self.assertFalse(any(k in c["pref"] for k in ("sbc", "income", "drawdown52")), c["code"])

        index = (REPO / "index.html").read_text(encoding="utf-8")
        for needle in ("riskHtml", "利息保障 · 减值 · 股份支付 · 52周回撤", "股份支付", "距52周高%"):
            self.assertIn(needle, index)
        clean = index.replace("不输出买卖建议、目标价", "").replace("不构成买卖建议、目标价", "")
        for bad in ("目标价：", "目标价为", "买入目标", "建议买入", "强烈推荐"):
            self.assertNotIn(bad, clean)

    def test_09_ai_handoff_contract(self):
        """AI_HANDOFF 交接目录：文件齐全、索引与条目一一对应、状态含真实规则版本、页面与 registry 同步、无密钥。"""
        hd = REPO / "AI_HANDOFF"
        for name in ("README.md", "CURRENT_STATE.md", "PROTOCOL.md", "REPO_MAP.md", "TEMPLATE.md",
                     "HANDOFF_LOG.md", "AUDIT_2026-12-27.md", "registry.json", "build_html.py"):
            self.assertTrue((hd / name).is_file(), f"AI_HANDOFF 缺少 {name}")

        # 目录与文件名全部 ASCII，避免手机端 URL 中文转码问题
        for p in hd.rglob("*"):
            self.assertTrue(p.relative_to(REPO).as_posix().isascii(), f"非 ASCII 路径: {p}")

        reg = json.loads((hd / "registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg.get("schema_version"), "1.0")
        entries = reg["entries"]
        self.assertIsInstance(entries, list) and self.assertGreaterEqual(len(entries), 10)
        ids = [e["id"] for e in entries]
        self.assertEqual(len(ids), len(set(ids)), "registry 中存在重复 id")
        req_fields = ("id", "entry_file", "dates", "title", "ai_tool", "model", "device_label",
                      "evidence_basis", "repos", "summary", "status", "commits")
        for e in entries:
            for k in req_fields:
                self.assertIn(k, e, (e.get("id"), k))
            p = (hd / e["entry_file"]).resolve()
            self.assertTrue(p.is_file() and p.parent == (hd / "entries").resolve(), e["entry_file"])

        # 磁盘 entries 文件、HANDOFF_LOG 索引、registry 三者必须一一对应（防只写文件不登记）
        disk_files = {p.relative_to(hd).as_posix() for p in (hd / "entries").glob("*.md")}
        self.assertEqual({e["entry_file"] for e in entries}, disk_files, "entries/ 与 registry.json 不一致")
        log_md = (hd / "HANDOFF_LOG.md").read_text(encoding="utf-8")
        for e in entries:
            self.assertIn(e["entry_file"], log_md, f"HANDOFF_LOG 漏登记 {e['entry_file']}")

        # CURRENT_STATE 必须反映当前规则文件的真实版本号（升级规则后忘改状态文档会被拦下）
        cs = (hd / "CURRENT_STATE.md").read_text(encoding="utf-8")
        for rel in ("market_review_rules.json", "dividend_review_rules.json", "review_rules.json"):
            v = json.loads((RS / "config" / rel).read_text(encoding="utf-8"))["version"]
            self.assertIn(f"v{v}", cs, f"CURRENT_STATE 未写入 {rel} 版本 v{v}")
        self.assertIn("40", cs) and self.assertIn("J 不进分", cs)

        # 首页（流水线已生成）含交接页链接且目标存在；交接 HTML 内嵌条目与 registry 同步
        index = (REPO / "index.html").read_text(encoding="utf-8")
        self.assertIn("AI协作与交接记录.html", index)
        hpath = REPO / "本期交付" / "AI协作与交接记录.html"
        self.assertTrue(hpath.is_file(), "缺少手机可读交接页（先跑 python AI_HANDOFF/build_html.py）")
        hhtml = hpath.read_text(encoding="utf-8")
        self.assertIn(f"const ENTRY_COUNT = {len(entries)};", hhtml)
        for e in entries:
            self.assertIn(f'data-eid="{e["id"]}"', hhtml, f"交接 HTML 未同步条目 {e['id']}")

        # 防误贴密钥/token（不在此处测目标价等禁用词，因为 PROTOCOL 会举例说明禁用词原文）
        secret_pat = re.compile(r"(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|gho_[A-Za-z0-9]{20,}"
                                r"|sk-[A-Za-z0-9]{32,}|-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----)")
        for p in hd.rglob("*"):
            if p.is_file() and p.suffix in (".md", ".json", ".py"):
                self.assertIsNone(secret_pat.search(p.read_text(encoding="utf-8", errors="ignore")),
                                  f"疑似密钥内容: {p.name}")

        # 私有仓目录清单（给无私有权限的 AI 看）：存在、计数自洽、无私有正文路径（PDF/raw/text 等）
        mf_path = hd / "private_repo_manifest.json"
        self.assertTrue(mf_path.is_file(), "缺少 private_repo_manifest.json")
        mf = json.loads(mf_path.read_text(encoding="utf-8"))
        self.assertEqual(mf.get("schema_version"), "1.1")
        self.assertEqual(mf.get("visibility"), "private")
        self.assertEqual(mf.get("repo"), "logic77lhl/guanqi-research")
        self.assertEqual(mf.get("branch"), "main")
        self.assertRegex(mf.get("commit", ""), r"^[0-9a-f]{40}$")
        tag = mf.get("tag")
        self.assertIsInstance(tag, str)
        self.assertTrue(tag.startswith("v"), f"manifest tag 不合理: {tag}")
        self.assertIsInstance(mf.get("files"), list)
        files = mf["files"]
        self.assertEqual(mf.get("file_count"), len(files))
        self.assertGreater(len(files), 0)
        self.assertEqual(mf.get("total_bytes"), sum(f.get("size") or 0 for f in files))
        for f in files:
            self.assertRegex(f.get("blob_sha", ""), r"^[0-9a-f]{40}$", f.get("path"))
            low = f["path"].lower()
            wrapped = "/" + low.lstrip("/")
            self.assertFalse(
                low.endswith((".pdf", ".pyc", ".pyo", ".env", ".key", ".pem"))
                or any(seg in wrapped for seg in ("/raw/", "/audit/text/", "/output/", "/docs/screenshots/",
                                                  "/.venv/", "/__pycache__/"))
                or low.rsplit("/", 1)[-1].startswith(".env"),
                f"manifest 含禁止路径: {f['path']}",
            )
        summary = mf.get("summary") or {}
        self.assertFalse(summary.get("contains_private_body"))
        self.assertEqual(summary.get("file_count"), len(files))
        self.assertEqual(summary.get("total_bytes"), mf.get("total_bytes"))
        rv = summary.get("remote_verified") or {}
        self.assertEqual(rv.get("visibility"), "private")
        self.assertEqual(rv.get("remote_main"), mf["commit"])
        self.assertEqual(rv.get("tag"), tag)
        self.assertTrue(rv.get("tag_resolves_to_head"))
        self.assertTrue(summary.get("key_entrypoints_present"))
        self.assertTrue(all(summary["key_entrypoints_present"].values()),
                        f"manifest 缺少关键入口: {summary['key_entrypoints_present']}")
        # 精简摘要文件（约 2–3KB，外部 AI 先读）必须与完整清单同步
        sm_path = hd / "private_repo_summary.json"
        self.assertTrue(sm_path.is_file(), "缺少 private_repo_summary.json")
        sm = json.loads(sm_path.read_text(encoding="utf-8"))
        self.assertEqual(sm.get("commit"), mf["commit"])
        self.assertEqual(sm.get("tag"), tag)
        self.assertEqual(sm.get("file_count"), len(files))
        self.assertEqual(sm.get("visibility"), "private")
        self.assertEqual(sm.get("summary"), summary)
        self.assertLess(sm_path.stat().st_size, 6000, "精简摘要应保持小体积，避免外部 AI 读不动")
        # 同步状态在公开 README 与 CURRENT_STATE 都必须与 manifest 一致（防下次只改一边）
        cs_txt = (hd / "CURRENT_STATE.md").read_text(encoding="utf-8")
        readme_txt = (REPO / "README.md").read_text(encoding="utf-8")
        for doc_name, doc_txt in (("CURRENT_STATE.md", cs_txt), ("README.md", readme_txt)):
            self.assertIn(mf["commit"][:8], doc_txt, f"{doc_name} 私有仓 commit 与 manifest 不一致")
            self.assertIn(tag, doc_txt, f"{doc_name} 私有仓 tag 与 manifest 不一致")
        self.assertIn("private_repo_summary.json", readme_txt)
        self.assertIn("update_private_manifest.py", (hd / "PROTOCOL.md").read_text(encoding="utf-8"))


    def test_10_business_mix_contract(self):
        """主营构成（2025年报分产品/分行业/分地区）：178 卡全覆盖、口径与来源标注、不进偏好分。"""
        p = REPO / "data" / "business_mix.json"
        self.assertTrue(p.is_file(), "缺少 data/business_mix.json，请运行 pipeline/card_system/fetch_business_mix.py")
        mix = json.loads(p.read_text(encoding="utf-8"))
        self.assertEqual(mix.get("schema_version"), "1.0")
        self.assertEqual(mix.get("report_date"), "2025-12-31")
        self.assertIn("东方财富", mix.get("source", ""))
        self.assertIn("未进入观企偏好分", mix.get("boundary", ""))
        cards = json.loads((REPO / "data" / "company_cards.json").read_text(encoding="utf-8"))["cards"]
        by = mix["cards"]
        self.assertEqual(mix["coverage"]["total"], len(cards))
        self.assertEqual(len(by), len(cards))
        for c in cards:
            m = by[c["code"]]
            self.assertEqual(m["name"], c["name"], c["code"])
            self.assertEqual(m["report_date"], "2025-12-31", c["code"])
            self.assertTrue(m.get("products"), f"{c['code']} 缺分产品构成")
            self.assertLessEqual(len(m["products"]), 4, c["code"])
            for item in m["products"]:
                self.assertIn("name", item) and self.assertIn("revenue_yi", item)
                self.assertIsInstance(item["ratio"], (int, float))
                self.assertGreaterEqual(item["ratio"], 0, c["code"])
                self.assertTrue(item["gpm"] is None or isinstance(item["gpm"], (int, float)))
            self.assertGreater(m["products"][0]["ratio"], 0, c["code"])
        # 金样例：2025 年报分产品占比
        self.assertAlmostEqual(by["600519"]["products"][0]["ratio"], 86.77, delta=0.2)
        self.assertIn("茅台酒", by["600519"]["products"][0]["name"])
        self.assertAlmostEqual(by["300750"]["products"][0]["ratio"], 74.70, delta=0.2)
        self.assertIn("动力电池系统", by["300750"]["products"][0]["name"])
        self.assertAlmostEqual(by["605117"]["products"][0]["ratio"], 42.68, delta=0.2)
        self.assertIn("储能逆变器", by["605117"]["products"][0]["name"])
        index = (REPO / "index.html").read_text(encoding="utf-8")
        for needle in ("靠什么赚钱", 'id="mix-data"', "分产品口径", "东方财富 F10 主营构成", "未进入观企偏好分"):
            self.assertIn(needle, index)
        pm = json.loads((REPO / "data" / "company_cards.json").read_text(encoding="utf-8"))["pref_meta"]
        self.assertNotIn("mix", pm["weights"])


    def test_11_fundamentals_onepager_contract(self):
        """结论与反方首屏：规则生成正文（单季背离、分红断档、家底、16 倍参照）+ 最该怀疑，复核分收进折叠区。"""
        index = (REPO / "index.html").read_text(encoding="utf-8")
        for needle in ("overviewHtml", "verdictHtml", "sparkRoe", "结论与反方", "生意与结构",
                       "盈利与分红", "家底与现金", "价格与报价", "证据与待核实",
                       "最该怀疑", "复核分拆解与更多指标", "金融业口径", "信号 ≠ 买点",
                       "单季营收同比", "未分红", "格雷厄姆 16 倍"):
            self.assertIn(needle, index)
        self.assertIn("不输出买卖建议、目标价", index)
        self.assertNotIn("filter(a=>a.dps>0)", index)  # 未分红年份不再被整行过滤


    def test_12_technical_tab_contract(self):
        """技术面标签页：178 家长期前复权日 K 按股按需加载、MA/J 副图、红涨绿跌与季报色系分开、不进偏好分。"""
        p = REPO / "data" / "price_kline.json"
        self.assertTrue(p.is_file(), "缺少 data/price_kline.json，请运行 pipeline/card_system/fetch_price_kline.py")
        kd = json.loads(p.read_text(encoding="utf-8"))
        self.assertEqual(kd.get("schema_version"), "2.0")
        self.assertEqual(kd["coverage"]["total"], 178)
        self.assertEqual(kd["coverage"]["with_kline"], 178)
        self.assertIn("红涨绿跌", kd.get("boundary", ""))
        self.assertIn("未进入观企偏好分", kd.get("boundary", ""))
        cards = json.loads((REPO / "data" / "company_cards.json").read_text(encoding="utf-8"))["cards"]
        by = kd["cards"]
        self.assertEqual(len(by), len(cards))
        for c in cards:
            code = c["code"]
            m = by[code]
            self.assertEqual(m["name"], c["name"], code)
            self.assertEqual(m["source"], "sina_qfq", code)
            fp = REPO / "data" / "kline" / f"{code}.json"
            self.assertTrue(fp.is_file(), code)
            rec = json.loads(fp.read_text(encoding="utf-8"))
            self.assertEqual(rec["code"], code)
            bars, j = rec["bars"], rec["j"]
            self.assertEqual(len(bars), m["bars"], code)
            self.assertEqual(len(j), len(bars), code)
            self.assertGreaterEqual(len(bars), 20, code)
            for r in bars[-3:]:
                self.assertEqual(len(r), 6, code)
                self.assertGreater(r[2], 0, code)  # 乘法前复权价格恒正
                self.assertGreaterEqual(r[3], r[1], code)  # high >= open
                self.assertGreaterEqual(r[3], r[2], code)  # high >= close
                self.assertLessEqual(r[4], r[1], code)     # low <= open
                self.assertLessEqual(r[4], r[2], code)     # low <= close
        # 长期历史确实拉长：全库中位数 >= 2000 根（约 8 年以上），603444 起点早于 2017
        self.assertGreaterEqual(kd["coverage"]["median_bars"], 2000)
        rec600 = json.loads((REPO / "data" / "kline" / "600519.json").read_text(encoding="utf-8"))
        self.assertLess(rec600["bars"][0][0], "160101")
        self.assertGreater(len(rec600["bars"]), 2650)
        # 北交所长历史也接入（不再只有 92 根）
        self.assertGreater(by["920982"]["bars"], 250)
        index = (REPO / "index.html").read_text(encoding="utf-8")
        for needle in ("技术面", "klineSvg", "techHtml", "ensureKline", "data/kline/", "maSeries",
                       "红涨绿跌", "新浪前复权日K", "MA20", "MA60", "MA120",
                       "近 3 月", "近 1 年", "近 3 年", "近 5 年", "近 10 年"):
            self.assertIn(needle, index)
        # K 线不再内嵌首页，首页体积保持轻量（< 1.5MB）
        self.assertNotIn("__KLINE_JSON__", index)
        self.assertNotIn('id="kline-data"', index)
        self.assertLess(len(index.encode("utf-8")), 1_500_000)
        pm = json.loads((REPO / "data" / "company_cards.json").read_text(encoding="utf-8"))["pref_meta"]
        self.assertNotIn("kline", pm["weights"])



    def test_13_notices_brief_and_mcp_ci_contract(self):
        """公告核查线索、AI 核查指令、每日简报与 CI 自动刷新 K 线/公告接线契约。"""
        np = REPO / "data" / "notices.json"
        self.assertTrue(np.is_file(), "缺少 data/notices.json")
        nd = json.loads(np.read_text(encoding="utf-8"))
        self.assertEqual(nd.get("schema_version"), "1.0")
        self.assertEqual(nd["coverage"]["total"], 178)
        self.assertGreaterEqual(nd["coverage"]["with_notices"], 170)
        self.assertIn("未进入观企偏好分", nd.get("boundary", ""))
        cards = json.loads((REPO / "data" / "company_cards.json").read_text(encoding="utf-8"))["cards"]
        for c in cards:
            rows = nd["items"].get(c["code"]) or []
            self.assertGreaterEqual(len(rows), 1, c["code"])
            for x in rows[:3]:
                self.assertRegex(x["date"], r"^\d{4}-\d{2}-\d{2}$")
                self.assertTrue(x["title"], c["code"])
                self.assertTrue(x["url"].startswith("https://data.eastmoney.com/notices/detail/"), x["url"])
        index = (REPO / "index.html").read_text(encoding="utf-8")
        for needle in ("data-copy-ai", "aiPrompt", "noticeHtml", "data/notices.json",
                       "复制 AI 核查指令", "近期公告核查线索", "本期交付/每日复核简报.html"):
            self.assertIn(needle, index)
        self.assertNotIn(".md\"", index)  # 首页无 md 直链

        brief = REPO / "本期交付" / "每日复核简报.html"
        self.assertTrue(brief.is_file())
        b = brief.read_text(encoding="utf-8")
        for needle in ("每日复核简报", "分开看，不合成一个分数", "季报需核查", "不输出买卖建议"):
            self.assertIn(needle, b)
        self.assertNotIn(".md", b)

        yml = (REPO / ".github" / "workflows" / "daily-delivery.yml").read_text(encoding="utf-8")
        for needle in ("fetch_price_kline.py", "fetch_notices.py", "build_brief.py",
                       "data/kline", "data/notices.json"):
            self.assertIn(needle, yml)

        pm = json.loads((REPO / "data" / "company_cards.json").read_text(encoding="utf-8"))["pref_meta"]
        self.assertNotIn("notice", pm["weights"])



    def test_14_draft_summary_and_payout_cap_contract(self):
        """104 份草稿进度摘要挂接（仅计数不含正文）+ 分红率>100%回报分封顶与 compute_pref 一致性。"""
        dp = REPO / "data" / "draft_summary.json"
        self.assertTrue(dp.is_file(), "缺少 data/draft_summary.json")
        raw = dp.read_text(encoding="utf-8")
        self.assertNotIn("statement", raw)
        self.assertNotIn("locator", raw)
        ds = json.loads(raw)
        self.assertEqual(ds["companies_count"], 104)
        self.assertIn("verified=0", ds["boundary"])
        cards = json.loads((REPO / "data" / "company_cards.json").read_text(encoding="utf-8"))["cards"]
        self.assertEqual(len(cards), 178)
        hit = 0
        for c in cards:
            if c["code"] in ds["companies"]:
                hit += 1
                self.assertEqual(c.get("research_status"), "草稿台账待人工签认", c["code"])
                self.assertEqual(c["draft"]["records"], ds["companies"][c["code"]]["records"], c["code"])
                self.assertEqual(c["draft"]["verified"], 0, c["code"])
            if c.get("payout2025") is not None and c["payout2025"] > 100.0:
                self.assertLessEqual(c["pref"]["parts"]["ret"], 50.0, c["code"])
        self.assertEqual(hit, 104)
        # 五粮液分红率 223.6% 不再拿 96 分回报奖励
        wly = next(c for c in cards if c["code"] == "000858")
        self.assertEqual(wly["pref"]["parts"]["ret"], 50.0)
        self.assertLess(wly["pref"]["score"], 50.0)
        # build_cards.compute_pref 离线重算与卡片 pref 完全一致（防 DSM CI 重算漂移）
        sys.path.insert(0, str(REPO / "pipeline" / "card_system"))
        import build_cards as BC
        rep = BC.compute_pref(cards)
        for c in cards:
            self.assertEqual(rep[c["code"]]["score"], c["pref"]["score"], c["code"])



    def test_15_freshness_transparency_and_schedule_contract(self):
        """K线/公告鲜度状态显式落盘与简报披露，公开仓含 GitHub schedule 兜底档。"""
        rp = REPO / "data" / "refresh_status.json"
        self.assertTrue(rp.is_file(), "缺少 data/refresh_status.json")
        r = json.loads(rp.read_text(encoding="utf-8"))
        self.assertGreaterEqual(r["kline_coverage"], 170)
        self.assertGreaterEqual(r["notice_coverage"], 170)
        self.assertIn("boundary", r)
        self.assertIsInstance(r["kline_stale_vs_price"], bool)
        yml = (REPO / ".github" / "workflows" / "daily-delivery.yml").read_text(encoding="utf-8")
        for needle in ("schedule:", 'cron: "30 9 * * 1-5"', "write_refresh_status.py", "data/refresh_status.json",
                       "cp data/draft_summary.json _site/data/"):
            self.assertIn(needle, yml)
        brief = (REPO / "本期交付" / "每日复核简报.html").read_text(encoding="utf-8")
        self.assertIn("日 K 截至", brief) if not r["kline_stale_vs_price"] else self.assertIn("数据日期提示", brief)


if __name__ == "__main__":
    unittest.main(verbosity=2)
