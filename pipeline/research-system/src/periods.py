# -*- coding: utf-8 -*-
"""报告期配置中心：所有脚本的当期文件名、日期、截止日一律从此读取。

配置文件：config/periods.json（当前期、各期报告日/去年同季/上季、路径模板）。
用法：
    from src.periods import resolve
    P = resolve()                       # 默认取 config 的 current，date_tag=今天
    P = resolve("2026Q4", "2026-12-26") # 演练或指定日期
    roster_path = P.path("roster")
    q3_path = P.path("quarterly_json")
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PERIODS_PATH = ROOT / "config" / "periods.json"


class PeriodContext:
    def __init__(self, cfg: dict, period: str, date_tag: str, root: Path = ROOT):
        self.cfg = cfg
        self.period = period
        self.meta = cfg["periods"][period]
        self.date_tag = date_tag
        self.annual_year = str(int(period[:4]) - 1)
        self.q = period[4:] if len(period) > 4 else ""
        self.root = root
        self.workspace = (root.parent / cfg["paths"]["workspace"]).resolve()

    def path(self, key: str, **extra) -> Path:
        """路径契约：output/... 相对 research-system；其余相对工作区根目录；{workspace} 为交付目录绝对路径。"""
        tpl = self.cfg["paths"][key]
        s = (tpl.replace("{period}", self.period)
                .replace("{date_tag}", self.date_tag)
                .replace("{annual_year}", self.annual_year)
                .replace("{workspace}", str(self.workspace)))
        for k, v in extra.items():
            s = s.replace("{" + k + "}", str(v))
        p = Path(s)
        if p.is_absolute():
            return p
        return (self.root / p) if s.startswith("output/") else (self.root.parent / p)

    @property
    def deadline(self) -> str:
        return self.meta.get("deadline", "")

    @property
    def trading_days(self) -> int:
        return int(self.cfg.get("trading_days_to_review", 15))

    @property
    def review_deadline(self) -> str:
        """红灯回原文核对截止：配置截止日未过则用配置日，否则从今天顺延 15 个交易日（仅跳周末）。"""
        d = date.fromisoformat(self.meta["deadline"]) if self.meta.get("deadline") else None
        today = date.today()
        if d and d >= today:
            return d.isoformat()
        cur, n = today, 0
        while n < self.trading_days:
            cur += timedelta(days=1)
            if cur.weekday() < 5:
                n += 1
        return cur.isoformat()

    def __repr__(self) -> str:
        return f"PeriodContext({self.period}, date_tag={self.date_tag})"


def latest_roster(P: PeriodContext, key: str = "roster") -> Path:
    """总单按年更新：当期 date_tag 尚未重建总单时，沿用最近一版已冻结总单。"""
    p = P.path(key)
    if p.exists():
        return p
    cands = sorted(p.parent.glob(p.name.replace(P.date_tag, "*")), key=lambda x: x.name)
    return cands[-1] if cands else p


def load(path: Path | None = None) -> dict:
    return json.loads((path or PERIODS_PATH).read_text(encoding="utf-8"))


def resolve(period: str | None = None, date_tag: str | None = None, path: Path | None = None) -> PeriodContext:
    """解析当期上下文；date_tag 默认取今天（配置文件 date_tag="today" 时）。"""
    cfg = load(path)
    p = period or cfg["current"]
    if p not in cfg["periods"]:
        raise SystemExit(f"未知报告期 {p}；config/periods.json 中可用：{', '.join(cfg['periods'])}")
    dt_cfg = cfg.get("date_tag", "today")
    d = date_tag or (datetime.now().strftime("%Y-%m-%d") if dt_cfg == "today" else str(dt_cfg))
    return PeriodContext(cfg, p, d)
