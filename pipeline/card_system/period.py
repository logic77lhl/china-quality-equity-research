# -*- coding: utf-8 -*-
"""季报口径适配层：唯一来源 pipeline/research-system/config/periods.json（已有的期次配置中心）。

不新增第二份季度配置：periods.json 的 current 决定期号、季报复核文件名（paths.quarterly_json）
与过期日（periods.<期号>.stale_after）。换季只改 periods.json，不改代码；
today > stale_after 直接失败，避免页面继续显示上一期季报却没有任何提示。
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

CFG_PATH = Path(__file__).resolve().parent.parent / "research-system" / "config" / "periods.json"
DEFAULT_Q_TPL = "output/periodic_review/季报复核-{period}.json"


def _stale_after(cfg: dict, period: str) -> str:
    periods = cfg.get("periods") or {}
    info = periods.get(period) or {}
    sa = str(info.get("stale_after") or "").strip()
    if sa:
        return sa
    # 回退：取截止日比当前期更晚的最近一期 deadline（下一期财报截止日 = 本期已过期）
    cur_dl = str(info.get("deadline") or "")
    later = sorted(str(v.get("deadline")) for k, v in periods.items()
                   if k != period and v.get("deadline") and str(v.get("deadline")) > cur_dl)
    return later[0] if later else ""


def load(path: Path | None = None) -> dict:
    fp = Path(path) if path else CFG_PATH
    try:
        cfg = json.loads(fp.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"[period] 读取 {fp} 失败：{exc}")
    period = str(cfg.get("current") or "").strip()
    if not period:
        raise SystemExit(f"[period] {fp} 缺少 current 期号")
    if period not in (cfg.get("periods") or {}):
        raise SystemExit(f"[period] {fp} 的 periods 里没有 {period}，请先补齐该期配置")
    tpl = str((cfg.get("paths") or {}).get("quarterly_json") or DEFAULT_Q_TPL)
    review_json = Path(tpl.replace("{period}", period)).name
    return {
        "period": period,
        "review_json": review_json,
        "review_col": f"{period}季报复核",
        "stale_after": _stale_after(cfg, period),
        "source": str(fp),
    }


def check_stale(cfg: dict, today: date | None = None) -> None:
    """配置期超过 stale_after 直接失败：宁可让 CI 变红，也不要静默展示过期季报。"""
    sa = (cfg or {}).get("stale_after") or ""
    if not sa:
        return
    now = (today or date.today()).isoformat()
    if now > sa:
        raise SystemExit(
            f"[period] 配置期 {cfg['period']} 已过期：stale_after={sa}，今天={now}。"
            f" 请更新 {cfg['source']} 的 current 到最新季报后再构建。"
        )


if __name__ == "__main__":
    c = load()
    check_stale(c)
    print(json.dumps({"period": c["period"], "review_json": c["review_json"],
                      "review_col": c["review_col"], "stale_after": c["stale_after"], "ok": True},
                     ensure_ascii=False))
