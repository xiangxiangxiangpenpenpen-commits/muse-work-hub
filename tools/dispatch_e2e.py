#!/usr/bin/env python3
"""dispatch server + client + claim 的隔离端到端演练。

直接运行或加 --selftest 均可。全程使用临时目录、真实 HTTP、真实 CLI 子进程；
不初始化远端、不 push、不写真实 tasks/results。全过退出 0，任一失败退出 1。
"""

from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

sys.dont_write_bytecode = True
from dispatch_server import CST, make_server, now_iso  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STEM = "2026-12-17-doubao-dispatch-e2e-fixture"


def snapshot() -> dict[str, str]:
    result = {}
    for path in sorted(ROOT.rglob("*")):
        if path.is_file() and ".git" not in path.relative_to(ROOT).parts:
            result[path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def head() -> str:
    proc = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    return proc.stdout.strip() if proc.returncode == 0 else ""


def http_request(port: int, method: str, path: str, payload: dict | None, token: str):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    headers = {}
    body = None
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        return response.status, json.loads(response.read().decode("utf-8"))
    finally:
        connection.close()


def execute() -> int:
    def append_evidence(lines: list[str]) -> None:
        remote = subprocess.run(["git", "remote", "get-url", "origin"], cwd=ROOT,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        if remote.returncode != 0:
            return
        proc = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True, check=False)
        head8 = proc.stdout.strip()[:8] if proc.returncode == 0 else ""
        if len(head8) != 8:
            raise RuntimeError("证据留档无法读取 git HEAD")
        stamp = now_iso()
        evidence_dir = ROOT / "results" / "evidence"
        evidence_dir.mkdir(parents=True, exist_ok=True)
        path = evidence_dir / f"{stamp[:10]}-dispatch-e2e.txt"
        with path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(f"===== 时间：{stamp} · HEAD：{head8} =====\n")
            handle.write("\n".join(lines) + "\n\n")
        print(f"证据已追加：{path.relative_to(ROOT).as_posix()}")

    before = snapshot()
    before_head = head()
    steps: list[str] = []
    step_lines: list[str] = []
    failure = None

    def ok(name: str, evidence: str) -> None:
        steps.append(name)
        line = f"[OK] {len(steps)}. {name} — {evidence}"
        step_lines.append(line)
        print(line)

    try:
        with tempfile.TemporaryDirectory(prefix="dispatch-e2e-") as td:
            base = Path(td)
            repo = base / "repo"
            (repo / "tasks").mkdir(parents=True)
            (repo / "results").mkdir()
            body_file = base / "body.md"
            body_file.write_text("## 背景\n隔离端到端测试\n\n## 做什么\n生成并消费一个桩任务", encoding="utf-8")
            fake_token = "e2e-test-only"
            server = make_server(repo, port=0, token=fake_token, use_git=False)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            env = os.environ.copy()
            env.update({"DISPATCH_TOKEN": fake_token, "PYTHONDONTWRITEBYTECODE": "1",
                        "GIT_ALLOW_PROTOCOL": "file", "GIT_TERMINAL_PROMPT": "0"})
            prefix = [sys.executable, str(ROOT / "tools" / "dispatch.py"),
                      "--host", "127.0.0.1", "--port", str(server.server_port)]
            def cli(*args: str) -> subprocess.CompletedProcess:
                return subprocess.run([*prefix, *args], cwd=base, env=env, capture_output=True,
                                      text=True, errors="replace", timeout=30, check=False)
            def claim(*args: str) -> subprocess.CompletedProcess:
                command = [sys.executable, str(ROOT / "tools" / "claim.py"), "--root", str(repo), *args]
                return subprocess.run(command, cwd=base, env=env, capture_output=True, text=True,
                                      errors="replace", timeout=30, check=False)
            try:
                proc = cli("health")
                assert proc.returncode == 0 and "服务在线" in proc.stdout, proc.stdout + proc.stderr
                ok("真实 CLI health", proc.stdout.strip())
                submit_args = ("submit", "--assignee", "doubao", "--title", "隔离全链路",
                               "--body-file", str(body_file), "--acceptance", "front-matter 可解析",
                               "--acceptance", "状态可查", "--result-name", STEM,
                               "--idempotency-key", "dispatch-e2e-key")
                proc = cli(*submit_args)
                assert proc.returncode == 0 and "已投递" in proc.stdout, proc.stdout + proc.stderr
                task_path = repo / "tasks" / f"{STEM}.md"
                text = task_path.read_text(encoding="utf-8")
                for marker in ("status: open", "assignee: doubao", "# 任务：隔离全链路",
                               "## 做什么", "## 验收标准", "## 交付"):
                    assert marker in text, marker
                ok("真实 CLI submit → HTTP → 原子落盘", f"{task_path.name}；front-matter 与三段落完整")
                status, state = http_request(server.server_port, "GET", "/status", None, None)
                assert status == 200 and [x["task"] for x in state["open_tasks"]] == [STEM]
                assert state["in_progress"] == []
                ok("open 状态可查", f"open_tasks=[{STEM}]；in_progress=[]")
                proc = cli(*submit_args)
                assert proc.returncode == 0 and "幂等" in proc.stdout, proc.stdout + proc.stderr
                assert len(list((repo / "tasks").glob("*.md"))) == 1
                ok("重复投递幂等", "created:false 的人读提示；任务文件仍为 1 个")
                status, error = http_request(server.server_port, "POST", "/task", {
                    "assignee": "root", "title": "bad", "body": "bad"}, fake_token)
                assert status == 400 and error["ok"] is False
                ok("坏参数被真实 HTTP 拒绝", "assignee=root → HTTP 400")
                unauthorized_stem = f"{STEM}-unauthorized"
                env["DISPATCH_TOKEN"] = "wrong-e2e-token"
                try:
                    proc = cli("submit", "--assignee", "doubao", "--title", "错误 token 隔离投递",
                               "--body-file", str(body_file), "--result-name", unauthorized_stem)
                finally:
                    env["DISPATCH_TOKEN"] = fake_token
                assert proc.returncode == 1 and "401" in proc.stderr and "token" in proc.stderr, \
                    proc.stdout + proc.stderr
                assert not (repo / "tasks" / f"{unauthorized_stem}.md").exists(), "401 不得落盘"
                proc = cli("status")
                assert proc.returncode == 0 and STEM in proc.stdout and "活跃认领（0）" in proc.stdout, \
                    proc.stdout + proc.stderr
                ok("真实 CLI 错误 token 401 后状态正常", "rc=1 且错误可读；未落盘；status 仍返回原 open 任务")
                proc = claim("claim", STEM, "doubao")
                assert proc.returncode == 0, proc.stdout + proc.stderr
                # 与真实工人约定一致：claim 后同步任务 front-matter，再查询状态。
                text = task_path.read_text(encoding="utf-8").replace("status: open", "status: claimed", 1)
                text = text.replace('claimed_by: ""', 'claimed_by: "doubao"', 1)
                task_path.write_text(text, encoding="utf-8")
                status, state = http_request(server.server_port, "GET", "/status", None, None)
                assert status == 200 and state["open_tasks"] == []
                assert len(state["in_progress"]) == 1 and state["in_progress"][0]["worker"] == "doubao"
                ok("claim → in_progress", "open_tasks=[]；活跃锁 worker=doubao")
                proc = claim("claim", STEM, "workbuddy")
                assert proc.returncode != 0 and "已被 doubao 认领" in (proc.stdout + proc.stderr)
                lock = json.loads((repo / "tasks" / f"{STEM}.claim.json").read_text(encoding="utf-8"))
                assert lock["worker"] == "doubao"
                ok("claim 撞锁被拒绝", "第二工人非零退出；原锁 worker 未被覆盖")
                (repo / "results" / f"{STEM}.result.md").write_text("# 隔离桩结果\n\n全链路已走通。\n", encoding="utf-8")
                (repo / "results" / f"{STEM}.review.md").write_text(
                    "**VERDICT: PASS** · 总分 40 / 40 · 评审：doubao(self)\n", encoding="utf-8")
                task_path.write_text(task_path.read_text(encoding="utf-8").replace(
                    "status: claimed", "status: done", 1), encoding="utf-8")
                proc = claim("release", STEM)
                assert proc.returncode == 0 and not (repo / "tasks" / f"{STEM}.claim.json").exists()
                status, state = http_request(server.server_port, "GET", "/status", None, None)
                assert status == 200 and state["open_tasks"] == [] and state["in_progress"] == []
                recent = [x for x in state["recent_results"] if x["name"] == f"{STEM}.result.md"]
                assert recent == [{"name": f"{STEM}.result.md", "verdict": "PASS", "score": 40}], recent
                ok("结果回写 → release → recent_results", "活跃锁清空；结果 PASS 40/40 可查")
                proc = cli("status")
                assert proc.returncode == 0 and f"{STEM}.result.md" in proc.stdout
                assert "活跃认领（0）" in proc.stdout and "PASS" in proc.stdout
                ok("真实 CLI status 最终人读视图", "最近结果含桩结果；活跃认领为 0")
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)
        ok("临时目录清理", "TemporaryDirectory 已退出，测试任务/锁/结果均随目录删除")
    except Exception as exc:
        failure = f"{type(exc).__name__}: {exc}"
        print(f"[FAIL] {failure}", file=sys.stderr)
    finally:
        unchanged = before == snapshot() and before_head == head()
        if unchanged:
            ok("真实仓库未被触碰", f"逐文件 SHA-256 与 HEAD 前后一致（{len(before)} 个文件项）")
        else:
            failure = (failure or "") + "；真实仓库前后不一致"
            print("[FAIL] 真实仓库前后不一致", file=sys.stderr)
    if failure:
        print(f"=== dispatch-e2e FAILED（已通过 {len(steps)} 步）===")
        return 1
    summary = f"=== dispatch-e2e OK（{len(steps)}/{len(steps)} 步，全程无 push）==="
    print(summary)
    try:
        # 先完成“真实仓库未被触碰”断言，再只追加约定的证据文件。
        append_evidence([*step_lines, summary])
    except (OSError, RuntimeError) as exc:
        print(f"[FAIL] 证据留档失败：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true", help="与直接运行相同，保留显式自测入口")
    parser.parse_args()
    return execute()


if __name__ == "__main__":
    raise SystemExit(main())
