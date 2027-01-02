# -*- coding: utf-8 -*-
"""GitHub Actions 每日交付入口：`python pipeline/run_daily.py`（纯标准库，零 pip 依赖）。

触发来源：姊妹仓库 daily-stock-metrics 在采集完成、DONE 写好之后直接 workflow_dispatch 推过来
（inputs: as_of / dsm_run_id / dsm_sha）；也支持手动触发。

步骤：
1. 确保 pipeline/本期交付 下有最新估值 CSV（供入口统计读数）；
2. 调用 pipeline/research-system/scripts/dsm_daily.py 拉 DSM 最新 metrics CSV 并重建价格层/变化页；
3. 调用 pipeline/card_system/build_cards.py 从 DSM 基本面/分红/行情缓存 + 观企总单生成 178 家公司卡片首页；
4. 同步产物到仓库根交付面（index.html、data/company_cards.json、本期交付/、data/price_history/）；
5. 刷新 AI_HANDOFF 手机可读交接页（本期交付/AI协作与交接记录.html，失败仅告警不阻塞主交付）。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PIPE = REPO / "pipeline"
RS = PIPE / "research-system"


def main() -> int:
    deliv_root = REPO / "本期交付"
    deliv_pipe = PIPE / "本期交付"
    deliv_pipe.mkdir(parents=True, exist_ok=True)
    vcsvs = sorted(deliv_root.glob("A股估值基本面预期综合提醒-含季报级别-*.csv"))
    if vcsvs:
        shutil.copy2(vcsvs[-1], deliv_pipe / vcsvs[-1].name)

    as_of_input = os.environ.get("DSM_AS_OF", "").strip()
    dsm_run_id = os.environ.get("DSM_RUN_ID", "").strip()
    dsm_run_url = (f"https://github.com/logic77lhl/daily-stock-metrics/actions/runs/{dsm_run_id}"
                   if dsm_run_id else "")
    try:
        r = subprocess.run([sys.executable, "-u", str(RS / "scripts" / "dsm_daily.py")],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        sys.stdout.write(r.stdout)
        sys.stderr.write(r.stderr)
        if r.returncode != 0:
            print(f"::error::dsm_daily 失败（rc={r.returncode}），保留线上上一版")
            return r.returncode
    finally:
        pass

    status = json.loads((RS / "output" / "daily_status.json").read_text(encoding="utf-8"))
    cfg = json.loads((RS / "config" / "periods.json").read_text(encoding="utf-8"))
    period = cfg["current"]
    as_of = status["as_of"]
    pq = PIPE / "本期交付"

    # 价格层/季度变化产物同步到仓库根
    for pat in ("价格层定期复核-*.html", "价格层复核-*.csv", "价格层复核-*.md"):
        for old in deliv_root.glob(pat):
            old.unlink()
    for name in (f"价格层定期复核-{as_of}.html", f"价格层复核-{as_of}.csv", f"价格层复核-{as_of}.md",
                 f"季度变化-{period}.html", f"季度变化-{period}.md"):
        src = pq / name
        if not src.exists():
            raise RuntimeError(f"缺少应生成产物：{src}")
        shutil.copy2(src, deliv_root / name)

    # 178 家公司目录与卡片（新首页，取代旧的多页拼盘入口）
    card_cmd = [sys.executable, "-u", str(PIPE / "card_system" / "build_cards.py"),
                "--as-of", as_of,
                "--out-html", str(REPO / "index.html"),
                "--out-json", str(REPO / "data" / "company_cards.json"),
                "--dsm-run-url", dsm_run_url]
    cr = subprocess.run(card_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    sys.stdout.write(cr.stdout)
    sys.stderr.write(cr.stderr)
    if cr.returncode != 0:
        print(f"::error::build_cards 失败（rc={cr.returncode}），保留线上上一版")
        return cr.returncode

    # 高股息 / 股东回报标的介入时机复核（A/B/C/D 研究介入等级 + 条件化观察阈值）
    dr_rules = json.loads((RS / "config" / "dividend_review_rules.json").read_text(encoding="utf-8"))
    dr = subprocess.run([sys.executable, "-u", str(RS / "scripts" / "dividend_review.py"), "--quiet"],
                        capture_output=True, text=True, encoding="utf-8", errors="replace")
    sys.stdout.write(dr.stdout)
    sys.stderr.write(dr.stderr)
    if dr.returncode != 0:
        print(f"::error::dividend_review 失败（rc={dr.returncode}），保留线上上一版")
        return dr.returncode
    dr_out = RS / dr_rules["outputs"]["dir"]
    for pat in ("高股息介入观察-*.html", "高股息介入复核-*.csv", "高股息介入复核-*.md", "高股息介入复核-*.json"):
        for old in deliv_root.glob(pat):
            old.unlink()
    for key in ("html", "csv", "md", "json"):
        name = dr_rules["outputs"][key].replace("{date}", dr_rules["snapshot"]["scan_as_of"])
        src = dr_out / name
        if not src.exists():
            raise RuntimeError(f"缺少应生成产物：{src}")
        shutil.copy2(src, deliv_root / name)

    hist = REPO / "data" / "price_history"
    hist.mkdir(parents=True, exist_ok=True)
    price_json = RS / "output" / "market_review" / f"价格层复核-{status['as_of']}.json"
    if price_json.exists():
        shutil.copy2(price_json, hist / price_json.name)

    # 全市场初筛（可复现模块：data/ 快照 → 重算 → 渲染；每年 5 月后年报落后时自动联网抓取）
    sc = subprocess.run([sys.executable, "-u", str(PIPE / "screening" / "scripts" / "run.py")],
                        capture_output=True, text=True, encoding="utf-8", errors="replace")
    sys.stdout.write(sc.stdout or "")
    sys.stderr.write(sc.stderr or "")
    if sc.returncode != 0:
        print("::warning::全市场初筛刷新失败，保留上一版页面")

    # AI_HANDOFF 手机可读交接页（自包含 HTML，Pages 随本期交付目录自动发布）
    hb = subprocess.run([sys.executable, str(REPO / "AI_HANDOFF" / "build_html.py")],
                        cwd=str(REPO), capture_output=True, text=True, encoding="utf-8", errors="replace")
    sys.stdout.write(hb.stdout)
    sys.stderr.write(hb.stderr)
    if hb.returncode != 0:
        print("::warning::AI_HANDOFF/build_html.py 返回非零，保留原有交接 HTML")

    shutil.rmtree(deliv_pipe, ignore_errors=True)
    (PIPE / "index.html").unlink(missing_ok=True)

    print(json.dumps({"synced": True, "as_of": as_of, "price_as_of": status["as_of"],
                      "period": period, "matched": status.get("matched"),
                      "dsm_run_url": dsm_run_url, "fetch_failed": status.get("fetch_failed")},
                     ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
