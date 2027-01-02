#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""观企全市场初筛 · 一键入口：到期自动抓取（联网）→ 重算 → 渲染。

用法：
  python run.py              # 自动：每年 5 月后若最新年报年份落后则抓新年报；否则只重算
  python run.py --offline    # 不联网，只用 data/ 快照重算 + 渲染（CI 每日路径）
  python run.py --refresh    # 强制抓取最新一年（A 股 + 港股）

设计约束：抓取失败只告警、沿用旧快照继续渲染，退出码保持 0，绝不阻塞主交付。
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
DATA = SCRIPTS.parent / "data"
CONF = SCRIPTS.parent / "config"


def _today():
    # GitHub Actions 已设 TZ=Asia/Shanghai；本地按系统时区
    return dt.date.today()


def due(meta, rules, today):
    """年度到期判断：5 月起、最新年报年份 < 上一年 → 该抓新一年了。"""
    return (today.month >= int(rules["refresh"]["annual_auto_from_month"])
            and int(meta["latest_annual_year"]) < today.year - 1)


def refresh(meta, rules, today, log=print):
    """抓取 meta.latest_annual_year 之后到 today.year-1 的每一个年报年份（A + 港股）。"""
    import fetch
    for y in range(int(meta["latest_annual_year"]) + 1, today.year):
        meta["latest_annual_year"] = y
        try:
            fetch.refresh_a(meta, rules, log=log)
        except Exception as e:  # noqa: BLE001
            log(f"[warn] A 股 {y} 年报抓取失败：{e}")
            meta["latest_annual_year"] = y - 1
            return False
        try:
            fetch.refresh_hk(meta, rules, log=log)
        except Exception as e:  # noqa: BLE001
            log(f"[warn] 港股 {y} 年报抓取失败：{e}")
    q = f"{today.year}Q1"
    meta["latest_quarter"] = q
    meta["history_last_window_end"] = meta["latest_annual_year"]
    meta["snapshot_date"] = today.isoformat()
    rules["history"]["last_window_end"] = meta["latest_annual_year"]
    with io.open(str(DATA / "meta.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    with io.open(str(CONF / "rules.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(rules, f, ensure_ascii=False, indent=2)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="不联网，仅重算 + 渲染")
    ap.add_argument("--refresh", action="store_true", help="强制联网抓取最新一年")
    args = ap.parse_args()

    meta = json.load(io.open(str(DATA / "meta.json"), encoding="utf-8"))
    rules = json.load(io.open(str(CONF / "rules.json"), encoding="utf-8"))
    today = _today()

    if not args.offline and (args.refresh or due(meta, rules, today)):
        print(f"[screening] 触发年度刷新：latest_annual_year={meta['latest_annual_year']} today={today}", flush=True)
        refresh(meta, rules, today)

    import screen
    out = screen.compute()
    import build_page  # noqa: F401  （import 即渲染）
    print("[screening] done:", json.dumps(dict(
        A=out["markets"]["A"]["n"], HK=out["markets"]["HK"]["n"], US=out["markets"]["US"]["n"],
        uniq=out["totals"]["uniq"], windows=out["history"]["stats"]["n_windows"],
        ever=out["history"]["stats"]["n_ever"], snapshot=out["meta"]["snapshot_date"]), ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
