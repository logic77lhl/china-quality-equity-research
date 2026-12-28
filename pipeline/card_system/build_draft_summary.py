# -*- coding: utf-8 -*-
"""从本地私有研究仓 104 份草稿台账汇总非敏感统计计数，生成公开仓 data/draft_summary.json。

只输出条数统计与日期，绝不导出 statement / source / locator / 正文，保证公开仓边界。
仅在可访问私有草稿台账的本机手工运行；公开仓 CI 直接读取已提交的 data/draft_summary.json。
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent


def find_ledgers() -> list[Path]:
    cands = [
        REPO.parent / "research-system" / "research",
        REPO / "private_research" / "research",
    ]
    for c in cands:
        if c.is_dir():
            return sorted(c.glob("*/evidence_ledger_draft.jsonl"))
    return []


def main() -> None:
    out = {}
    for p in find_ledgers():
        code = p.parent.name[:6]
        recs = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
        types = Counter(r.get("assertion_type") for r in recs)
        lv = Counter(r.get("source_level") for r in recs)
        out[code] = {
            "records": len(recs),
            "s1": lv.get("S1", 0),
            "s3": lv.get("S3", 0),
            "fact": types.get("fact", 0),
            "claim": types.get("claim", 0),
            "inference": types.get("inference", 0),
            "prediction": types.get("prediction", 0),
            "needs_s1_crosscheck": sum(1 for r in recs if r.get("review_status") == "needs_s1_crosscheck"),
            "correction_applied_pending": sum(1 for r in recs if r.get("review_status") == "correction_applied_pending_signoff"),
            "verified": sum(1 for r in recs if r.get("status") == "verified"),
        }
    payload = {
        "schema_version": "1.0",
        "snapshot_date": "2026-12-28",
        "companies_count": len(out),
        "boundary": "仅含私有仓草稿台账的计数统计，不含草稿正文；全部未经人工签认（verified=0），不构成已核实研究结论，未进入观企偏好分。",
        "companies": out,
    }
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    dst = REPO / "data" / "draft_summary.json"
    if not (dst.exists() and dst.read_text(encoding="utf-8") == text):
        dst.write_text(text, encoding="utf-8", newline="\n")
    print(json.dumps({"out": str(dst), "companies": len(out), "bytes": dst.stat().st_size}, ensure_ascii=False))


if __name__ == "__main__":
    main()
