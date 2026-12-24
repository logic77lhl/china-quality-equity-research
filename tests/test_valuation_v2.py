# -*- coding: utf-8 -*-
"""估值提醒规则引擎 v2.1.1 回归测试（仅标准库 unittest，离线可跑）。

运行（仓库根目录）：
    python -m unittest discover -s tests -v
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import compute_valuation_v2 as eng  # noqa: E402


def rec(**kw):
    base = dict(code='000001', tier='A', name='测试', price=100.0, pe_ttm=20.0, pe_pct5y=40.0, pb_pct5y=40.0,
                is_bank=False, g1_sustainable=5.0, g2_hist_cagr=5.0, div_yield_ttm=2.0)
    base.update(kw)
    return base


def ff(eps1=1.0, eps2=1.2, eps3=1.5, eps4=1.8, orgs=10, buy=8, add=2):
    return {'RATING_ORG_NUM': orgs, 'RATING_BUY_NUM': buy, 'RATING_ADD_NUM': add,
            'RATING_NEUTRAL_NUM': 0, 'RATING_REDUCE_NUM': 0, 'RATING_SALE_NUM': 0,
            'EPS1': eps1, 'EPS2': eps2, 'EPS3': eps3, 'EPS4': eps4,
            'DEC_AIMPRICEMIN': 90, 'DEC_AIMPRICEMAX': 130}


def act(rev_y=10.0, np_y=10.0, kc_y=10.0, fy_np_y=10.0, np_raw=10e8, gm=30.0):
    return {'q3_2026': {'TOTALOPERATEREVETZ': rev_y, 'PARENTNETPROFITTZ': np_y, 'KCFJCXSYJLRTZ': kc_y,
                        'PARENTNETPROFIT': np_raw, 'XSMLL': gm},
            'fy_2025': {'PARENTNETPROFITTZ': fy_np_y}}


class TestForwardPE(unittest.TestCase):
    def test_fwd_pe_is_price_over_forecast_eps(self):
        # 复现评审反例
        self.assertEqual(eng.fwd_pe(21.58, 2.45), 8.81)      # 宝丰能源：不是 PE-TTM*EPS1/EPS2 = 5.97
        self.assertEqual(eng.fwd_pe(8.88, 0.31), 28.65)      # 爱尔眼科
        self.assertEqual(eng.fwd_pe(17.58, 0.77), 22.83)     # 久立特材
        self.assertIsNone(eng.fwd_pe(10.0, 0))
        self.assertIsNone(eng.fwd_pe(10.0, -1))
        self.assertIsNone(eng.fwd_pe(None, 1.0))

    def test_compute_all_uses_price_not_pe_times_eps1(self):
        out = eng.compute_all([rec(price=21.58, pe_ttm=9.47)], {'000001': ff(eps1=1.55, eps2=2.45, eps3=3.0)}, {'000001': act()})
        r = out[0]
        self.assertEqual(r['fwd_pe26'], 8.81)
        self.assertEqual(r['fwd_pe27'], round(21.58 / 3.0, 2))
        self.assertAlmostEqual(r['peg_fwd'], round(r['fwd_pe26'] / r['g_cons2'], 2), places=2)


class TestRequiredReturn(unittest.TestCase):
    def test_tier_required_returns_include_m(self):
        self.assertEqual(eng.REQ['A'], 6.5)
        self.assertEqual(eng.REQ['C'], 6.5)
        for t in ('B', 'D', 'M', 'O'):
            self.assertEqual(eng.REQ[t], 7.5)

    def test_m_tier_gets_75(self):
        out = eng.compute_all([rec(tier='M')], {'000001': ff()}, {'000001': act()})
        self.assertEqual(out[0]['r_req'], 7.5)
        self.assertEqual(out[0]['spread2'], round(out[0]['r2'] - 7.5, 2))
        self.assertEqual(eng.compute_all([rec(tier='D')], {'000001': ff()}, {'000001': act()})[0]['r_req'], 7.5)


class TestConsensusGate(unittest.TestCase):
    def test_has_cons_requires_positive_eps1_2_3_and_3_orgs(self):
        self.assertFalse(eng.consensus_metrics(5, None, 1.0, 2.0)['has_cons'])   # eps1 缺失
        self.assertFalse(eng.consensus_metrics(5, 0, 1.0, 2.0)['has_cons'])      # eps1=0
        self.assertFalse(eng.consensus_metrics(5, -1, 1.0, 2.0)['has_cons'])     # eps1<0
        self.assertFalse(eng.consensus_metrics(2, 1.0, 1.2, 1.5)['has_cons'])    # 覆盖不足
        self.assertFalse(eng.consensus_metrics(5, 1.0, 0, 1.5)['has_cons'])
        ok = eng.consensus_metrics(3, 1.0, 1.2, 1.44)
        self.assertTrue(ok['has_cons'])
        self.assertEqual(ok['g_f26'], 20.0)
        self.assertEqual(ok['g_cons2'], 20.0)

    def test_missing_eps1_falls_back_to_old_blend(self):
        out = eng.compute_all([rec()], {'000001': ff(eps1=None)}, {'000001': act()})
        r = out[0]
        self.assertFalse(r['has_cons'])
        self.assertEqual(r['expect_status'], '覆盖不足（不参与预期加权）')
        self.assertIsNone(r['fwd_pe26'])
        # fallback 0.5*g1 + 0.5*g2c
        self.assertEqual(r['g_blend2'], 5.0)


class TestFundamentals(unittest.TestCase):
    def test_fund_status_branches(self):
        self.assertEqual(eng.classify_fund(56.2, 31.6, 32.7, 42.3)[0], '加速')
        st, lowbase, div = eng.classify_fund(1.2, 9.3, -22.5, 14.0)
        self.assertEqual(st, '稳健（扣非背离）')
        self.assertTrue(div)
        self.assertFalse(lowbase)
        self.assertEqual(eng.classify_fund(7.2, 50.0, 46.2, -71.9)[0], '低基数修复')
        self.assertEqual(eng.classify_fund(-8.1, -19.5, -20.3, -9.9)[0], '承压/恶化')
        self.assertEqual(eng.classify_fund(4.3, 1.2, -1.5, 11.0)[0], '稳健')
        self.assertEqual(eng.classify_fund(0.1, -5.0, -5.8, 5.0)[0], '平稳/微降')
        self.assertEqual(eng.classify_fund(4.9, -5.1, -2.8, -30.3)[0], '降幅收窄/修复')

    def test_zero_profit_is_not_missing(self):
        out = eng.compute_all([rec()], {'000001': ff()}, {'000001': act(np_raw=0)})
        self.assertEqual(out[0]['np_ytd_q3_yi'], 0.0)  # 不能因为 0 走 `or` 变成 None


class TestExpectation(unittest.TestCase):
    def test_expectation_branches(self):
        self.assertEqual(eng.classify_expectation(True, -16.1, -4.9, 5.0, -19.5, '承压/恶化', False), '预期下修（盈利预测负增长）')
        self.assertEqual(eng.classify_expectation(True, 24.4, 21.9, 15.0, 31.6, '加速', False), '预期高于历史（偏乐观）')
        self.assertEqual(eng.classify_expectation(True, 16.3, 10.4, 1.0, 3.8, '稳健', False), '兑现压力（Q3落后全年预期）')
        self.assertEqual(eng.classify_expectation(True, 40.1, 25.0, -5.0, 50.0, '低基数修复', True), '低基数修复·预期弹性大（参考性弱）')
        self.assertEqual(eng.classify_expectation(False, None, None, 5.0, 10.0, '稳健', False), '覆盖不足（不参与预期加权）')


class TestValuationThresholds(unittest.TestCase):
    def test_boundaries(self):
        # 深度偏低：spread 正好 3.0
        self.assertEqual(eng.classify_valuation('A', 10, 20.0, 30.0, 3.0, False)[0], '深度偏低')
        # 2.99 掉出深度，但满足偏低（分位 20<=35, PB<=55, spread>=1.5）
        self.assertEqual(eng.classify_valuation('A', 10, 20.0, 30.0, 2.99, False)[0], '偏低')
        # 偏低下边界：1.5 通过、1.49 落回合理
        self.assertEqual(eng.classify_valuation('A', 10, 35.0, 55.0, 1.5, False)[0], '偏低')
        self.assertEqual(eng.classify_valuation('A', 10, 35.0, 55.0, 1.49, False)[0], '合理')
        # 偏高上边界：分位 75、spread 0.5
        self.assertEqual(eng.classify_valuation('A', 10, 75.0, 10.0, 0.5, False)[0], '偏高')
        self.assertEqual(eng.classify_valuation('A', 10, 75.0, 10.0, 0.51, False)[0], '合理')
        # 强制偏高：spread <= -2.5
        self.assertEqual(eng.classify_valuation('A', 10, 10.0, 10.0, -2.5, False)[0], '偏高')
        self.assertEqual(eng.classify_valuation('A', 10, 10.0, 10.0, -2.49, False)[0], '合理')
        # 银行可用 PB 分位走深度偏低规则
        self.assertEqual(eng.classify_valuation('D', 8, 50.0, 20.0, 3.0, True)[0], '深度偏低')
        # 观察池永不触发
        self.assertEqual(eng.classify_valuation('O', 10, 1.0, 1.0, 99.0, False)[0], '观察池（不触发）')
        # PE 为负/缺失 -> 不适用
        self.assertEqual(eng.classify_valuation('B', -5, 1.0, 1.0, 9.0, False)[0], '不适用')

    def test_conflict_flags(self):
        self.assertTrue(eng.classify_valuation('A', 10, 80.0, 50.0, 2.0, False)[1].startswith('分歧'))
        self.assertTrue(eng.classify_valuation('A', 10, 20.0, 50.0, -1.5, False)[1].startswith('分歧'))


class TestCombinedLabels(unittest.TestCase):
    def test_labels_are_neutral_and_mapped(self):
        for bad in ('双杀', '勿追高', '转弱预警', '先验证', '必买', '抄底', '卖出'):
            for lab in eng.ALL_LABELS:
                self.assertNotIn(bad, lab)
        self.assertEqual(eng.combine_alert('O', '合理', '稳健', '预期稳健', False), eng.L_OBS)
        self.assertEqual(eng.combine_alert('A', '深度偏低', '加速', '预期高于历史（偏乐观）', False), eng.L_BLEND_OK)
        self.assertEqual(eng.combine_alert('A', '偏低', '稳健（扣非背离）', '预期稳健', True), eng.L_FLAW)
        self.assertEqual(eng.combine_alert('A', '偏低', '降幅收窄/修复', '预期稳健', False), eng.L_FIXING)
        self.assertEqual(eng.combine_alert('A', '合理', '加速', '预期稳健', False), eng.L_ACC)
        self.assertEqual(eng.combine_alert('A', '合理', '稳健', '预期稳健', False), eng.L_TRACK)
        self.assertEqual(eng.combine_alert('A', '合理', '稳健（扣非背离）', '预期稳健', True), eng.L_DIV)
        self.assertEqual(eng.combine_alert('A', '合理', '稳健', '预期下修（盈利预测负增长）', False), eng.L_WEAK)
        self.assertEqual(eng.combine_alert('A', '偏高', '承压/恶化', '预期下修（盈利预测负增长）', False), eng.L_HIGH_WEAK)
        self.assertEqual(eng.combine_alert('A', '偏高', '平稳/微降', '预期稳健', False), eng.L_HIGH_FLAT)
        self.assertEqual(eng.combine_alert('A', '偏高', '加速', '预期稳健', False), eng.L_HIGH_STRONG)

    def test_v211_boundary_labels(self):
        # v2.1.1：无有效一致预期时，不声称“预期未转弱”
        no_cons = '覆盖不足（不参与预期加权）'
        self.assertEqual(eng.combine_alert('B', '偏低', '稳健', no_cons, False, has_cons=False), eng.L_LOW_NOCONS)
        self.assertEqual(eng.combine_alert('B', '偏低', '加速', no_cons, False, has_cons=False), eng.L_LOW_NOCONS)
        # 有有效预期时仍为正常“实际与预期未转弱”
        self.assertEqual(eng.combine_alert('B', '偏低', '稳健', '预期高于历史（偏乐观）', False, has_cons=True), eng.L_BLEND_OK)
        # v2.1.1：偏高 + 降幅收窄/修复（或低基数修复）→ 景气修复中，不归入景气仍强
        self.assertEqual(eng.combine_alert('B', '偏高', '降幅收窄/修复', '预期高于历史（偏乐观）', False, True), eng.L_HIGH_RECOVER)
        self.assertEqual(eng.combine_alert('C', '偏高', '低基数修复', '低基数修复·预期弹性大（参考性弱）', False, True), eng.L_HIGH_RECOVER)
        # 偏高 + 加速仍为景气仍强；偏高 + 平稳仍为增长平淡
        self.assertEqual(eng.combine_alert('A', '偏高', '加速', '预期稳健', False, True), eng.L_HIGH_STRONG)
        self.assertEqual(eng.combine_alert('A', '偏高', '平稳/微降', '预期稳健', False, True), eng.L_HIGH_FLAT)


class TestFrozenSnapshot(unittest.TestCase):
    """对冻结快照做不变量检查（如果仓库中无快照则跳过）。"""
    def setUp(self):
        self.snap = ROOT / 'data' / 'snapshots' / '2026-12-24' / 'processed' / 'valuation_v2_final.json'
        if not self.snap.exists():
            self.skipTest('snapshot not present')
        self.rows = json.loads(self.snap.read_text(encoding='utf-8'))

    def test_snapshot_invariants(self):
        self.assertEqual(len(self.rows), 105)
        for r in self.rows:
            self.assertEqual(r.get('model_version'), eng.MODEL_VERSION)
            self.assertIn(r['combined'], eng.ALL_LABELS)
            if r.get('has_cons'):
                self.assertEqual(r['fwd_pe26'], round(r['price'] / r['eps2'], 2))
                self.assertEqual(r['fwd_pe27'], round(r['price'] / r['eps3'], 2))
            if r.get('tier') == 'M':
                self.assertEqual(r['r_req'], 7.5)
        # 覆盖口径：原始非空 104/105，有效覆盖（>=3家且 EPS1/2/3>0）99/105
        self.assertEqual(sum(1 for r in self.rows if (r.get('orgs') or 0) > 0), 104)
        self.assertEqual(sum(1 for r in self.rows if r.get('has_cons')), 99)
        # v2.1.1 边界标签固定样本
        byname = {x['name']: x for x in self.rows}
        self.assertEqual(byname['三鑫医疗']['combined'], eng.L_LOW_NOCONS)
        for nm in ('弘亚数控', '伟星新材', '陕西煤业'):
            self.assertEqual(byname[nm]['combined'], eng.L_HIGH_RECOVER)


if __name__ == '__main__':
    unittest.main()
