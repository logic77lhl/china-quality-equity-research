# -*- coding: utf-8 -*-
"""GitHub Actions 每日交付入口：`python pipeline/run_daily.py`（纯标准库，零 pip 依赖）。

步骤：
1. 确保 pipeline/本期交付 下有最新估值 CSV（供入口页统计卡片读数）；
2. 调用 pipeline/research-system/scripts/dsm_daily.py 拉取 DSM 最新 metrics CSV 并重建价格层/变化页/入口页；
3. 把通过自检的产物同步到仓库根交付面（index.html 与 本期交付/），清理旧日期价格页与临时文件；
4. 归档当日价格 JSON 到 data/price_history/，便于回看历史 J 值。
"""
from __future__ import annotations

import json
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
    # 估值 CSV 以仓库根「本期交付」为准（季度刷新时自动跟随最新日期版本）
    vcsvs = sorted(deliv_root.glob("A股估值基本面预期综合提醒-含季报级别-*.csv"))
    if vcsvs:
        shutil.copy2(vcsvs[-1], deliv_pipe / vcsvs[-1].name)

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

    # 同步前清理根交付面旧日期价格文件（只保留最新 as_of 的一份）
    for pat in ("价格层定期复核-*.html", "价格层复核-*.csv", "价格层复核-*.md"):
        for old in deliv_root.glob(pat):
            old.unlink()
    for name in (f"价格层定期复核-{as_of}.html", f"价格层复核-{as_of}.csv", f"价格层复核-{as_of}.md",
                 f"季度变化-{period}.html", f"季度变化-{period}.md"):
        src = pq / name
        if not src.exists():
            raise RuntimeError(f"缺少应生成产物：{src}")
        shutil.copy2(src, deliv_root / name)
    shutil.copy2(PIPE / "index.html", REPO / "index.html")

    hist = REPO / "data" / "price_history"
    hist.mkdir(parents=True, exist_ok=True)
    price_json = RS / "output" / "market_review" / f"价格层复核-{as_of}.json"
    if price_json.exists():
        shutil.copy2(price_json, hist / price_json.name)

    # 清理 pipeline 内的临时交付副本（不入库）
    shutil.rmtree(deliv_pipe, ignore_errors=True)
    (PIPE / "index.html").unlink(missing_ok=True)

    print(json.dumps({"synced": True, "as_of": as_of, "period": period,
                      "matched": status.get("matched"), "fetch_failed": status.get("fetch_failed")},
                     ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
