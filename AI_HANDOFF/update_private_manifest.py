# -*- coding: utf-8 -*-
"""生成公开仓可见的私有仓「目录清单」 private_repo_manifest.json（不含任何私有文件正文）。

用途：很多设备/AI 只能看公开仓，或者没有私有仓 GitHub 权限，但仍需知道私有仓
`logic77lhl/guanqi-research` 当前同步到了哪个 commit、有哪些文件、大小和 blob sha。

用法（在能访问本地私有仓 git 工作副本的机器上运行）：
    python AI_HANDOFF/update_private_manifest.py --repo-dir /path/to/research-system --tag v2.1.0-research-2026-12-27

只读 git 命令，不改私有仓工作区，也不输出文件内容。
"""
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "private_repo_manifest.json"
EXPECTED_REMOTE_KEYWORD = "guanqi-research"


def git(repo: Path, *args: str) -> bytes:
    p = subprocess.run(["git", "-C", str(repo), "-c", "core.quotepath=false", *args],
                       capture_output=True)
    if p.returncode != 0:
        raise SystemExit(f"git 失败：{args}\n{p.stderr.decode('utf-8', errors='replace')}")
    return p.stdout


def build(repo: Path, tag: str) -> Path:
    remote = git(repo, "remote", "get-url", "origin").decode("utf-8").strip()
    if EXPECTED_REMOTE_KEYWORD not in remote:
        raise SystemExit(f"拒绝执行：--repo-dir 的 origin={remote} 看起来不是私有仓 guanqi-research")
    sha = git(repo, "rev-parse", "HEAD").decode("utf-8").strip()
    branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD").decode("utf-8").strip()
    raw = git(repo, "ls-tree", "-r", "-l", "-z", "HEAD").decode("utf-8")
    files = []
    for rec in raw.split("\x00"):
        if not rec:
            continue
        meta, path = rec.split("\t", 1)
        mode, typ, bsha, size = meta.split()
        files.append({"path": path, "size": int(size) if size != "-" else None, "blob_sha": bsha})
    files.sort(key=lambda x: x["path"])
    # 硬检查：清单里绝不能出现原始 PDF / 全文提取路径
    for f in files:
        low = f["path"].lower()
        assert not low.endswith(".pdf") and "/raw/" not in f"/{low}" and "/audit/text/" not in f"/{low}", f["path"]

    doc = {
        "schema_version": "1.0",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "repo": "logic77lhl/guanqi-research",
        "visibility": "private",
        "branch": branch,
        "commit": sha,
        "tag": tag or None,
        "file_count": len(files),
        "note": "仅含私有仓已跟踪文件的路径、字节大小与 git blob sha，不含文件正文；无权限设备可据此了解结构与版本，不能据此读取内容。",
        "excluded_from_git": [
            "research/**/raw/（原始年报/季报 PDF、接口页缓存 *_pages.json）",
            "research/**/audit/text/（PDF 全文提取文本）",
            "output/（本地生成看板、缓存、规则旧版留档）",
            "docs/screenshots/、.venv/、_* 临时文件、.env*/密钥文件",
        ],
        "files": files,
    }
    OUT.write_bytes((json.dumps(doc, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    print(f"written {OUT} files={len(files)} commit={sha} bytes={OUT.stat().st_size}")
    return OUT


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-dir", required=True, help="本地 guanqi-research 克隆目录（如 research-system）")
    ap.add_argument("--tag", default="", help="当前同步标签（可选）")
    args = ap.parse_args()
    build(Path(args.repo_dir).resolve(), args.tag)
