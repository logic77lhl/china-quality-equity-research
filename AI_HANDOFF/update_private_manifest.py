# -*- coding: utf-8 -*-
"""生成公开仓可见的私有仓「目录清单」 private_repo_manifest.json 与精简摘要 private_repo_summary.json。

用途：很多设备/AI 只能看公开仓，或者没有私有仓 GitHub 权限，但仍需知道私有仓
`logic77lhl/guanqi-research` 当前同步到了哪个 commit、有哪些文件、大小和 blob sha。
两个文件都**不含任何私有文件正文**。

用法（在能访问本地私有仓 git 工作副本的机器上运行）：
    python AI_HANDOFF/update_private_manifest.py \
        --repo-dir /path/to/research-system --tag v2.1.1-research-2026-12-27

生成前强制校验（任一不满足即退出，不写文件）：
1. origin 规范化后必须精确等于 github.com/logic77lhl/guanqi-research；
2. 私有仓工作区必须干净、当前分支必须是 main（不能是 detached HEAD）；
3. `git ls-remote origin refs/heads/main` 必须等于本地 HEAD（本地提交已推上远端）；
4. `--tag` 必须是远端真实存在的标签，且（解引用后）指向同一个 HEAD；
5. 通过 `gh api repos/logic77lhl/guanqi-research --jq .visibility` 实时确认仓库仍是 private；
6. 文件清单里不允许出现 PDF / raw / audit/text / output / 截图 / venv / 密钥等禁止入库路径。

只读 git/gh 命令，不改私有仓工作区，也不输出文件内容。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "private_repo_manifest.json"
OUT_SUMMARY = HERE / "private_repo_summary.json"
SLUG = "logic77lhl/guanqi-research"
REMOTE_RE = re.compile(r"^(?:https://github\.com/|git@github\.com:)logic77lhl/guanqi-research(?:\.git)?/?$")
FORBIDDEN_SEGMENTS = ("/raw/", "/audit/text/", "/output/", "/docs/screenshots/", "/.venv/", "/__pycache__/")
FORBIDDEN_SUFFIXES = (".pdf", ".pyc", ".pyo", ".env", ".key", ".pem")
KEY_ENTRYPOINTS = (
    "README.md",
    "requirements.txt",
    "config.json",
    "config/periods.json",
    "scripts/pre_sync_check.py",
    "scripts/periodic_review.py",
    "scripts/dividend_review.py",
    "scripts/research_kit/pipeline_config.json",
    "data/evidence.jsonl",
    "tests/test_pipeline.py",
)
RAW_BASE = "https://raw.githubusercontent.com/logic77lhl/china-quality-equity-research/main/AI_HANDOFF/"


def run_cmd(cmd: list[str], cwd: Path | None = None, timeout: int = 60, env: dict | None = None) -> bytes:
    p = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, timeout=timeout,
                       env=env)
    if p.returncode != 0:
        raise SystemExit(f"命令失败：{' '.join(cmd)}\n{p.stderr.decode('utf-8', errors='replace').strip()}")
    return p.stdout


def git(repo: Path, *args: str, timeout: int = 60) -> bytes:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    return run_cmd(["git", "-C", str(repo), "-c", "core.quotepath=false", *args],
                   timeout=timeout, env=env)


def is_forbidden(path: str) -> bool:
    low = path.lower()
    wrapped = "/" + low.lstrip("/")
    if low.endswith(FORBIDDEN_SUFFIXES):
        return True
    if any(seg in wrapped for seg in FORBIDDEN_SEGMENTS):
        return True
    name = low.rsplit("/", 1)[-1]
    return name.startswith(".env") or name in (".ds_store", "thumbs.db")


def parse_ls_remote(text: str) -> list[tuple[str, str]]:
    out = []
    for line in text.splitlines():
        if "\t" in line:
            sha, ref = line.split("\t", 1)
            out.append((ref.strip(), sha.strip()))
    return out


def build(repo: Path, tag: str) -> Path:
    remote = git(repo, "remote", "get-url", "origin").decode("utf-8").strip()
    if not REMOTE_RE.match(remote):
        raise SystemExit(f"拒绝执行：origin={remote} 不是 {SLUG} 的标准 GitHub 远端（https/git@）")
    status = git(repo, "status", "--porcelain", "--untracked-files=all").decode("utf-8")
    if status.strip():
        raise SystemExit("拒绝执行：私有仓工作区不干净，请先提交/清理后再生成清单：\n" + status[:800])
    branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD").decode("utf-8").strip()
    if branch != "main":
        raise SystemExit(f"拒绝执行：当前分支为 {branch!r}，应为 main（不要用 detached HEAD 生成清单）")
    sha = git(repo, "rev-parse", "HEAD").decode("utf-8").strip()
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise SystemExit(f"拒绝执行：HEAD 不是 40 位 commit sha：{sha}")
    if not tag:
        raise SystemExit("拒绝执行：必须通过 --tag 指定已同步到远端的标签")
    tag_commit = git(repo, "rev-parse", f"{tag}^{{commit}}").decode("utf-8").strip()
    if tag_commit != sha:
        raise SystemExit(f"拒绝执行：本地标签 {tag} 指向 {tag_commit[:10]}，不等于 HEAD {sha[:10]}")
    # 远端同步状态：main 与 tag 都必须已经在远端点在同一 HEAD 上
    # 优先 git ls-remote；网络握手失败时回退 gh api（同样读 GitHub 远端真实状态）
    verify_method = "git ls-remote（远端真实 refs）"
    try:
        remote_lines = parse_ls_remote(git(
            repo, "ls-remote", "origin", "refs/heads/main", f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}",
            timeout=90).decode("utf-8"))
        refs = dict(remote_lines)
        remote_main = refs.get("refs/heads/main")
        if f"refs/tags/{tag}" not in refs:
            raise SystemExit(f"拒绝执行：远端不存在标签 {tag}（先 push 标签）")
        remote_tag = refs.get(f"refs/tags/{tag}^{{}}", refs[f"refs/tags/{tag}"])
    except SystemExit:
        verify_method = "gh api repos/{slug}/commits/{main|tag}（git ls-remote 不可达时回退，仍为 GitHub 远端真实状态）"
        remote_main = run_cmd(["gh", "api", f"repos/{SLUG}/commits/main", "--jq", ".sha"]).decode("utf-8").strip()
        try:
            remote_tag = run_cmd(["gh", "api", f"repos/{SLUG}/commits/{tag}", "--jq", ".sha"]).decode("utf-8").strip()
        except SystemExit:
            raise SystemExit(f"拒绝执行：GitHub 远端无法解析标签 {tag}（先 push 标签）")
    if remote_main != sha:
        raise SystemExit(f"拒绝执行：远端 main={remote_main} 不等于本地 HEAD={sha}（先 push main）")
    if remote_tag != sha:
        raise SystemExit(f"拒绝执行：远端标签 {tag} 指向 {remote_tag}，不等于 HEAD {sha}")
    # 远端可见性：不写死 private，实时向 GitHub 查询
    visibility = run_cmd(["gh", "api", f"repos/{SLUG}", "--jq", ".visibility"], timeout=60).decode("utf-8").strip().lower()
    if visibility != "private":
        raise SystemExit(f"拒绝执行：GitHub 实时可见性为 {visibility!r}，不是 private；不要为公开仓生成私有清单")

    raw = git(repo, "ls-tree", "-r", "-l", "-z", "HEAD", timeout=90).decode("utf-8")
    files = []
    for rec in raw.split("\x00"):
        if not rec:
            continue
        meta, path = rec.split("\t", 1)
        mode, typ, bsha, size = meta.split()
        files.append({"path": path, "size": int(size) if size != "-" else None, "blob_sha": bsha})
    files.sort(key=lambda x: x["path"])
    bad = [f["path"] for f in files if is_forbidden(f["path"])]
    if bad:
        raise SystemExit("拒绝执行：清单里出现禁止入库路径：\n" + "\n".join(bad[:20]))

    paths = {f["path"] for f in files}
    total_bytes = sum(f["size"] or 0 for f in files)
    top_dirs: Counter = Counter()
    top_files = []
    for f in files:
        p = f["path"]
        if "/" in p:
            top_dirs[p.split("/", 1)[0]] += 1
        else:
            top_files.append(p)
    exts: Counter = Counter()
    for f in files:
        suffix = Path(f["path"]).suffix.lower()
        exts[suffix or "(no-ext)"] += 1

    summary = {
        "for_external_ai": "仅目录摘要与计数，不含任何私有文件正文；无私有权限的 AI 先读本摘要（约 2–3KB），需要逐文件路径清单时再读 private_repo_manifest.json（较大，约 180KB）",
        "file_count": len(files),
        "total_bytes": total_bytes,
        "top_level_dirs": dict(sorted(top_dirs.items())),
        "top_level_files": sorted(top_files),
        "extensions": dict(sorted(exts.items())),
        "key_entrypoints_present": {p: (p in paths) for p in KEY_ENTRYPOINTS},
        "contains_private_body": False,
        "remote_verified": {
            "method": verify_method,
            "remote_main": remote_main,
            "tag": tag,
            "tag_resolves_to_head": remote_tag == sha,
            "visibility": visibility,
        },
    }
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    excluded = [
        "research/**/raw/（原始年报/季报 PDF、接口页缓存 *_pages.json）",
        "research/**/audit/text/（PDF 全文提取文本）",
        "output/（本地生成看板、缓存、规则旧版留档）",
        "docs/screenshots/、.venv/、_* 临时文件、.env*/密钥文件、__pycache__/",
    ]
    doc = {
        "schema_version": "1.1",
        "generated_at": now,
        "repo": SLUG,
        "visibility": visibility,
        "visibility_source": "gh api repos/logic77lhl/guanqi-research --jq .visibility（生成时实时查询）",
        "branch": branch,
        "commit": sha,
        "tag": tag,
        "file_count": len(files),
        "total_bytes": total_bytes,
        "note": "仅含私有仓已跟踪文件的路径、字节大小与 git blob sha，不含文件正文；无法读取正文的设备可据此了解结构、核对版本，但不能据此读取内容。",
        "summary": summary,
        "excluded_from_git": excluded,
        "files": files,
    }
    compact = {
        "schema_version": "1.2",
        "generated_at": now,
        "repo": SLUG,
        "visibility": visibility,
        "branch": branch,
        "commit": sha,
        "tag": tag,
        "file_count": len(files),
        "total_bytes": total_bytes,
        "contains_private_body": False,
        "note": "精简摘要（约 2–3KB，当前 <3KB），给无私有仓权限的外部 AI / 手机先读；完整路径清单见同目录 private_repo_manifest.json 或下方 raw_url。",
        "summary": summary,
        "excluded_from_git": excluded,
        "raw_urls": {
            "summary": RAW_BASE + "private_repo_summary.json",
            "full_manifest": RAW_BASE + "private_repo_manifest.json",
        },
    }
    OUT.write_bytes((json.dumps(doc, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    OUT_SUMMARY.write_bytes((json.dumps(compact, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    print(f"written {OUT.name} files={len(files)} commit={sha[:10]} tag={tag} bytes={OUT.stat().st_size}")
    print(f"written {OUT_SUMMARY.name} bytes={OUT_SUMMARY.stat().st_size} visibility={visibility}")
    return OUT


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-dir", required=True, help="本地 guanqi-research 克隆目录（如 research-system）")
    ap.add_argument("--tag", required=True, help="已推送到远端且指向 HEAD 的同步标签")
    args = ap.parse_args()
    build(Path(args.repo_dir).resolve(), args.tag.strip())
