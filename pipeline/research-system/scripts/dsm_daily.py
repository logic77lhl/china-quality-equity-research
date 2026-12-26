# -*- coding: utf-8 -*-
"""从 daily-stock-metrics（DSM）每日产出刷新价格层与交付页（纯标准库，CI 零 pip 安装）。

数据源：公开仓库 logic77lhl/daily-stock-metrics 的 output/{交易日}/metrics_{交易日}.csv
（观企 178 家已全部以 curated:true 写入 DSM 观察池，DSM 每个交易日自动抓取并计算日/周/月 KDJ-J）。

用法：
  python scripts/dsm_daily.py                        # 在线拉 DSM 最新 metrics CSV 并重建页面
  python scripts/dsm_daily.py --metrics-csv <本地路径> # 用指定 CSV 离线重建（测试/本地回放）
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import market_review as MR  # noqa: E402
from src import periods  # noqa: E402

DSM_REPO = "logic77lhl/daily-stock-metrics"
UA = "guanqi-daily-delivery/1.0"


def _http(url: str, timeout: int = 20, attempts: int = 3, raw_accept: bool = False) -> bytes:
    headers = {"User-Agent": UA, "Accept": "application/vnd.github.raw+json" if raw_accept else "application/vnd.github+json",
               "Cache-Control": "no-cache"}
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if tok and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {tok}"
    last = None
    for i in range(attempts):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as exc:  # noqa: BLE001
            last = exc
            if i < attempts - 1:
                time.sleep(1.2 * (i + 1))
    raise RuntimeError(f"GET {url} failed: {last}")


def fetch_latest_dsm_csv(roster_codes: set[str] | None = None) -> tuple[str, list[dict], str]:
    """返回 (远端路径, CSV行列表, CSV sha256)。

    优先选最近且对观企名单覆盖达标（>=80%）的日期目录；raw 域名不可达时回退 GitHub Contents API。
    """
    import hashlib
    import re
    api = f"https://api.github.com/repos/{DSM_REPO}/contents/output?ref=main"
    items = json.loads(_http(api).decode("utf-8"))
    dirs = sorted(
        [x["name"] for x in items if isinstance(x, dict) and x.get("type") == "dir"
         and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(x.get("name", "")))],
        reverse=True,
    )
    min_cov = max(10, int(0.8 * len(roster_codes))) if roster_codes else 0
    errs = []
    fallback = None  # (coverage, date, path, rows, sha)
    for d in dirs[:6]:
        path = f"output/{d}/metrics_{d}.csv"
        raw_url = f"https://raw.githubusercontent.com/{DSM_REPO}/main/{path}"
        raw = None
        try:
            raw = _http(raw_url, timeout=15, attempts=2)
        except Exception as exc:  # noqa: BLE001
            errs.append(f"{path} raw: {type(exc).__name__}")
        if raw is None:
            try:
                api_url = f"https://api.github.com/repos/{DSM_REPO}/contents/{path}?ref=main"
                raw = _http(api_url, timeout=20, attempts=2, raw_accept=True)
            except Exception as exc:  # noqa: BLE001
                errs.append(f"{path} api: {type(exc).__name__}")
                continue
        try:
            rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
        except Exception as exc:  # noqa: BLE001
            errs.append(f"{path} parse: {type(exc).__name__}")
            continue
        if len(rows) < 100 or not rows or "日线J" not in rows[0]:
            errs.append(f"{path}: rows={len(rows)}")
            continue
        codes = {str(r.get("代码", "")).zfill(6) for r in rows}
        cov = len(codes & roster_codes) if roster_codes else len(codes)
        if not min_cov or cov >= min_cov:
            return path, rows, hashlib.sha256(raw).hexdigest()
        if fallback is None or cov > fallback[0]:
            fallback = (cov, d, path, rows, hashlib.sha256(raw).hexdigest())
        errs.append(f"{path}: roster_cov={cov}")
    if fallback is not None:
        return fallback[2], fallback[3], fallback[4]
    raise RuntimeError("未找到可用的 DSM metrics CSV：" + "; ".join(errs))


def load_metrics_csv(path: Path) -> tuple[str, list[dict], str]:
    import hashlib
    raw = path.read_bytes()
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    return str(path), rows, hashlib.sha256(raw).hexdigest()


def run_daily(metrics_csv: Path | None = None, period: str | None = None,
              date_tag: str | None = None, run_url: str = "") -> dict:
    P = periods.resolve(period, date_tag)
    rules = MR.load_rules()
    roster = MR.load_roster(P)
    q3 = MR.load_q3(P)
    base_meta = json.loads((MR.MRO / "dsm_base_bars.json").read_text(encoding="utf-8"))
    if not run_url and os.environ.get("GITHUB_RUN_ID"):
        run_url = (f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/"
                   f"{os.environ.get('GITHUB_REPOSITORY', '')}/actions/runs/{os.environ['GITHUB_RUN_ID']}")
    run_at = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S 北京时间")
    status_path = ROOT / "output/daily_status.json"

    fetch_failed = False
    note = ""
    try:
        if metrics_csv is not None:
            src_path, dsm_rows, sha = load_metrics_csv(metrics_csv)
        else:
            roster_codes = {r["代码"].zfill(6) for r in roster}
            src_path, dsm_rows, sha = fetch_latest_dsm_csv(roster_codes)
    except Exception as exc:  # noqa: BLE001
        if metrics_csv is not None or not list(MR.MRO.glob("价格层复核-*.json")):
            raise
        fetch_failed = True
        note = f"{type(exc).__name__}: {str(exc)[:200]}"
        prev = json.loads(status_path.read_text(encoding="utf-8")) if status_path.exists() else {}
        prev["fetch_failed"] = True
        prev["run_at"] = run_at
        prev["run_url"] = run_url
        prev["note"] = note
        status_path.write_text(json.dumps(prev, ensure_ascii=False, indent=2), encoding="utf-8")

    if not fetch_failed:
        by_code = {str(r.get("代码", "")).zfill(6): r for r in dsm_rows}
        roster_codes = {r["代码"].zfill(6) for r in roster}
        matched_codes = roster_codes & set(by_code)
        if len(matched_codes) < max(10, int(0.8 * len(roster))):
            raise RuntimeError(
                f"DSM CSV 中观企名单覆盖过低：{len(matched_codes)}/{len(roster)}（{src_path}），拒绝覆盖现有价格产物")
        dates = Counter(str(by_code[c].get("数据日期") or "")[:10] for c in matched_codes)
        as_of = (dates.most_common(1)[0][0] if dates and dates.most_common(1)[0][0] else
                 Path(src_path).name[len("metrics_"):-len(".csv")])
        prev_st = json.loads(status_path.read_text(encoding="utf-8")) if status_path.exists() else {}
        same_csv = prev_st.get("csv_sha256") == sha and not prev_st.get("fetch_failed")
        led_path = MR.MRO / "market_review_ledger.json"
        old_led = json.loads(led_path.read_text(encoding="utf-8")) if led_path.exists() else None
        rows = MR.build_rows_from_dsm(roster, dsm_rows, rules, q3, base_meta, as_of)
        cache_meta = {
            "as_of": as_of,
            "source_label": "daily-stock-metrics 每日行情（腾讯前复权日K，北交所新浪日K）",
            "fetched_at": datetime.now().isoformat(timespec="seconds"),
        }
        payload = MR.write_review_outputs(rows, rules, cache_meta, P)
        # 幂等：同一份 DSM CSV（sha256 相同）重跑时沿用上次 run_at / run_url 与 ledger.updated，
        # 避免多档兜底 schedule 产生纯时间戳空提交。
        if same_csv:
            run_at = prev_st.get("run_at") or run_at
            run_url = prev_st.get("run_url") or run_url
            if old_led is not None and led_path.exists():
                new_led = json.loads(led_path.read_text(encoding="utf-8"))
                if {k: v for k, v in new_led.items() if k != "updated"} == \
                        {k: v for k, v in old_led.items() if k != "updated"}:
                    led_path.write_text(json.dumps(old_led, ensure_ascii=False, indent=1), encoding="utf-8")
        status = {
            "source": "daily-stock-metrics", "dsm_file": src_path, "csv_sha256": sha,
            "as_of": as_of, "run_at": run_at, "run_url": run_url,
            "dsm_total_rows": len(dsm_rows), "matched": len(matched_codes), "expected": len(roster),
            "counts": payload["counts"], "fetch_failed": False,
            "missing_codes": sorted(roster_codes - set(by_code)),
        }
        status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")

    # 重建价格看板 + 季度变化 + 入口页（纯本地计算）
    import build_price_layer_page  # noqa: E402
    build_price_layer_page.build()
    for script in ("build_changes.py", "build_entry_page.py"):
        cmd = [sys.executable, "-u", str(ROOT / "scripts" / script),
               "--period", P.period, "--date-tag", P.date_tag]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise RuntimeError(f"{script} 失败：\n{r.stdout}\n{r.stderr}")
        print(r.stdout.strip(), flush=True)

    final_status = json.loads(status_path.read_text(encoding="utf-8"))
    print(json.dumps({"as_of": final_status.get("as_of"), "matched": final_status.get("matched"),
                      "expected": final_status.get("expected"), "fetch_failed": fetch_failed,
                      "counts": final_status.get("counts")}, ensure_ascii=False), flush=True)
    return final_status


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="从 daily-stock-metrics 刷新价格层与交付页")
    ap.add_argument("--metrics-csv", default="", help="本地 DSM metrics CSV 路径（离线/测试）")
    ap.add_argument("--period", default=None)
    ap.add_argument("--date-tag", default=None)
    ap.add_argument("--run-url", default="")
    args = ap.parse_args(argv)
    run_daily(Path(args.metrics_csv) if args.metrics_csv else None, args.period, args.date_tag, args.run_url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
