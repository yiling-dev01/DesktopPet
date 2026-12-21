# -*- coding: utf-8 -*-
"""当 git push 的 443 链路不可用时，用 GitHub Git Data API 原子同步。

把工作区所有已跟踪文件作为一次提交写入远程 main：
  1) 读取远程 main 当前 commit / tree
  2) 为每个文件创建 blob（内容未变则复用远程 sha）
  3) 创建一个新 tree（完整树）
  4) 创建一个 commit 指向新 tree
  5) 把 main 分支 ref 更新到新 commit
只产生 1 个 commit，干净利落。API 走 api.github.com，与 git 的 443 链路不同。
"""

from __future__ import annotations

import base64
import json
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OWNER, REPO, BRANCH = "yiling-dev01", "DesktopPet", "main"
TOKEN = (ROOT / "tools" / ".gh_token").read_text().strip()
API = f"https://api.github.com/repos/{OWNER}/{REPO}"


def api(method: str, path: str, payload: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        f"{API}{path}", data=data, method=method,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "DesktopPet-Sync",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    last = None
    for attempt in range(8):
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            try:
                parsed = json.loads(body)
            except Exception:
                parsed = {"message": body[:200]}
            return e.code, parsed
        except Exception as e:
            last = e
            time.sleep(2)
    raise RuntimeError(f"API 重试失败: {last}")


def tracked_files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"],
                         cwd=ROOT, capture_output=True, text=True).stdout
    return [f for f in out.splitlines() if f and not f.endswith((".gh_token", ".device_code"))]


def main() -> None:
    files = tracked_files()
    print(f"工作区文件数: {len(files)}")

    # 1) 远程当前 commit / tree / 已有 blob sha
    code, ref = api("GET", f"/git/ref/heads/{BRANCH}")
    assert code == 200, f"读 ref 失败 {code} {ref}"
    base_commit_sha = ref["object"]["sha"]
    code, base_commit = api("GET", f"/git/commits/{base_commit_sha}")
    assert code == 200, "读 commit 失败"
    base_tree_sha = base_commit["tree"]["sha"]
    code, base_tree = api("GET", f"/git/trees/{base_tree_sha}")
    assert code == 200, "读 tree 失败"
    remote = {item["path"]: item["sha"] for item in base_tree["tree"] if item["type"] == "blob"}
    print(f"远程基线 commit: {base_commit_sha[:8]}, 文件 {len(remote)}")

    # 2) 为每个本地文件创建 blob（内容未变则复用远程 sha）
    tree_entries: list[dict] = []
    changed = 0
    for rel in files:
        local = ROOT / rel
        if not local.is_file():
            continue
        raw = local.read_bytes()
        content_b64 = base64.b64encode(raw).decode()
        # 用 blob 的 git sha1 判断内容是否变化，避免不必要的上传
        import hashlib
        git_sha = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        if remote.get(rel) == git_sha:
            tree_entries.append({"path": rel, "mode": "100644", "type": "blob", "sha": git_sha})
            continue
        code, blob = api("POST", "/git/blobs", {"content": content_b64, "encoding": "base64"})
        assert code == 201, f"创建 blob 失败 {rel}: {code} {blob}"
        tree_entries.append({"path": rel, "mode": "100644", "type": "blob", "sha": blob["sha"]})
        changed += 1
        print(f"  changed: {rel}")
    print(f"变更文件: {changed}")

    # 3) 新 tree（base_tree 为父，替换变化的文件）
    code, new_tree = api("POST", "/git/trees", {"base_tree": base_tree_sha, "tree": tree_entries})
    assert code == 201, f"创建 tree 失败 {code} {new_tree}"

    # 4) 新 commit
    msg = ("feat(v2): desktop roaming + interactive weather system\n\n"
           "- Pet strolls across desktop with bouncy walk and left/right sprite flip\n"
           "- Full-screen weather layer: snow/rain/cherry blossoms/leaves/clear\n"
           "- Weather is interactive; weather + roam saved in state\n"
           "- Updated bilingual README and smoke tests")
    code, new_commit = api("POST", "/git/commits", {
        "message": msg, "tree": new_tree["sha"], "parents": [base_commit_sha],
    })
    assert code == 201, f"创建 commit 失败 {code} {new_commit}"

    # 5) 更新 main ref
    code, updated = api("PATCH", f"/git/refs/heads/{BRANCH}", {"sha": new_commit["sha"], "force": False})
    assert code == 200, f"更新 ref 失败 {code} {updated}"

    print(f"\n同步完成: {new_commit['sha'][:8]}  变更 {changed} 个文件")


if __name__ == "__main__":
    main()
