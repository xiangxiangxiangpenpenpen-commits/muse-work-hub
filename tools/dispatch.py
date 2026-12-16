#!/usr/bin/env python3
"""桌面调度 CLI：HTTP 投递/查询，或 --direct 复用服务端核心直接落盘。"""

from __future__ import annotations

import argparse
import contextlib
import http.client
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any

from dispatch_server import CST, ROOT, DispatchError, create_task, make_server, now_iso


def read_json_response(response) -> dict[str, Any]:
    raw = response.read()
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"服务端返回非 JSON 内容（HTTP {response.status}）") from exc
    if not isinstance(data, dict):
        raise RuntimeError("服务端 JSON 顶层不是对象")
    return data


def request(host: str, port: int, method: str, path: str, payload: dict | None = None,
            token: str | None = None, timeout: float = 10) -> tuple[int, dict[str, Any]]:
    headers = {"Accept": "application/json"}
    body = None
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    connection = http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        return response.status, read_json_response(response)
    finally:
        connection.close()


def print_submission(data: dict[str, Any]) -> None:
    if data.get("created"):
        print(f"已投递：{data.get('task')}")
    else:
        print(f"已存在（幂等，未重复创建）：{data.get('task')}")
    print(f"结果路径：{data.get('result')}")
    print(f"当前状态：{data.get('status')}")


def print_status(data: dict[str, Any]) -> None:
    open_tasks = data.get("open_tasks", [])
    claims = data.get("in_progress", [])
    results = data.get("recent_results", [])
    print(f"Open 任务（{len(open_tasks)}）：")
    for item in open_tasks:
        print(f"- {item.get('task')}  assignee={item.get('assignee')}  status={item.get('status')}")
    if not open_tasks:
        print("- （无）")
    print(f"活跃认领（{len(claims)}）：")
    for item in claims:
        print(f"- {item.get('task')}  worker={item.get('worker')}  expires={item.get('expires_at')}")
    if not claims:
        print("- （无）")
    print(f"最近结果（{len(results)}）：")
    for item in results:
        score = item.get("score")
        score_text = f"{score}/40" if isinstance(score, int) else "未评分"
        print(f"- {item.get('name')}  verdict={item.get('verdict') or '未评审'}  {score_text}")
    if not results:
        print("- （无）")
    print(f"生成时间：{data.get('generated_at')}")
    if data.get("warning"):
        print(f"警告：{data['warning']}")


def payload_from_args(args: argparse.Namespace) -> dict[str, Any]:
    try:
        body = args.body_file.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise DispatchError(400, f"body-file 不存在：{args.body_file}") from exc
    except UnicodeError as exc:
        raise DispatchError(400, f"body-file 必须是 UTF-8：{args.body_file}") from exc
    except OSError as exc:
        raise DispatchError(400, f"body-file 读取失败：{exc}") from exc
    return {
        "assignee": args.assignee, "title": args.title, "body": body,
        "acceptance": args.acceptance or [], "priority": args.priority,
        "result_name": args.result_name, "idempotency_key": args.idempotency_key,
    }


def submit(args: argparse.Namespace) -> int:
    try:
        payload = payload_from_args(args)
        if args.direct:
            data = create_task(args.repo, payload, use_git=not args.no_git)
        else:
            if args.no_git:
                raise DispatchError(400, "--no-git 只能与 --direct 一起使用")
            status, data = request(args.host, args.port, "POST", "/task", payload,
                                   os.environ.get("DISPATCH_TOKEN"), args.timeout)
            if status not in {200, 201} or not data.get("ok"):
                raise DispatchError(status, data.get("error", "服务端投递失败"))
        print_submission(data)
        return 0
    except DispatchError as exc:
        print(f"投递失败（{exc.status}）：{exc.message}", file=sys.stderr)
        return 1
    except (OSError, http.client.HTTPException, RuntimeError) as exc:
        print(f"无法连接或解析调度服务：{exc}；无服务时可用 submit --direct", file=sys.stderr)
        return 1


def query(args: argparse.Namespace, endpoint: str) -> int:
    try:
        status, data = request(args.host, args.port, "GET", endpoint, timeout=args.timeout)
        if status != 200 or not data.get("ok"):
            raise RuntimeError(data.get("error", f"HTTP {status}"))
        if endpoint == "/health":
            print(f"服务在线：version={data.get('version')}  repo={data.get('repo')}  time={data.get('time')}")
        else:
            print_status(data)
        return 0
    except (OSError, http.client.HTTPException, RuntimeError) as exc:
        print(f"查询失败：{exc}", file=sys.stderr)
        return 1


def default_port() -> int:
    try:
        return int(os.environ.get("DISPATCH_PORT", "8765"))
    except ValueError:
        return 8765


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="桌面调度客户端：submit / status / health")
    parser.add_argument("--host", default=os.environ.get("DISPATCH_HOST", "127.0.0.1"), help="服务地址")
    parser.add_argument("--port", type=int, default=default_port(), help="服务端口（默认 8765）")
    parser.add_argument("--repo", type=Path, default=ROOT, help="--direct 使用的仓库路径")
    parser.add_argument("--timeout", type=float, default=10, help="HTTP 超时秒数")
    parser.add_argument("--selftest", action="store_true", help="在临时仓库运行 direct + 真实 HTTP 自测")
    sub = parser.add_subparsers(dest="command")
    p_submit = sub.add_parser("submit", help="投递一个任务（HTTP，或 --direct 直接落盘）")
    p_submit.add_argument("--assignee", required=True, choices=["doubao", "workbuddy"])
    p_submit.add_argument("--title", required=True)
    p_submit.add_argument("--body-file", required=True, type=Path)
    p_submit.add_argument("--acceptance", action="append", help="验收标准，可重复传入")
    p_submit.add_argument("--result-name")
    p_submit.add_argument("--idempotency-key")
    p_submit.add_argument("--priority", choices=["normal", "high"], default="normal")
    p_submit.add_argument("--direct", action="store_true", help="不经 HTTP，复用服务端核心直接写任务")
    p_submit.add_argument("--no-git", action="store_true", help="仅 --direct：隔离落盘但不 commit")
    sub.add_parser("status", help="人读格式显示 open 任务、活跃锁和最近结果")
    sub.add_parser("health", help="探测调度服务是否在线")
    return parser


def selftest(record_evidence: bool = True) -> int:
    def append_evidence(lines: list[str]) -> None:
        if not record_evidence:
            return
        # 无 origin 的本地临时克隆不留档；真实仓库的隔离夹具仍在 ROOT/evidence 留证。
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
        path = evidence_dir / f"{stamp[:10]}-dispatch-client.txt"
        with path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(f"===== 时间：{stamp} · HEAD：{head8} =====\n")
            handle.write("\n".join(lines) + "\n\n")
        print(f"证据已追加：{path.relative_to(ROOT).as_posix()}")

    checks = []
    with tempfile.TemporaryDirectory(prefix="dispatch-client-test-") as td:
        base = Path(td)
        body_file = base / "request.md"
        body_file.write_text("## 背景\n中文 UTF-8 正文", encoding="utf-8")
        direct_repo = base / "direct-repo"
        direct_repo.mkdir()
        env = os.environ.copy()
        env["GIT_CONFIG_NOSYSTEM"] = "1"
        def git(*args: str) -> subprocess.CompletedProcess:
            return subprocess.run(["git", *args], cwd=direct_repo, env=env, capture_output=True, text=True)
        assert git("init").returncode == 0
        assert git("config", "user.name", "dispatch-client-test").returncode == 0
        assert git("config", "user.email", "dispatch-client-test@localhost").returncode == 0
        assert git("commit", "--allow-empty", "-m", "baseline").returncode == 0
        common = ["--repo", str(direct_repo), "submit", "--direct", "--assignee", "doubao",
                  "--title", "客户端直投", "--body-file", str(body_file), "--acceptance", "甲",
                  "--acceptance", "乙", "--result-name", "2026-12-17-doubao-direct-test",
                  "--idempotency-key", "direct-key"]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            rc = main(common)
        assert rc == 0, output.getvalue()
        task = direct_repo / "tasks" / "2026-12-17-doubao-direct-test.md"
        text = task.read_text(encoding="utf-8")
        assert "中文 UTF-8 正文" in text and "- 甲\n- 乙" in text and "已投递" in output.getvalue()
        log = git("log", "-1", "--pretty=%s").stdout
        names = git("show", "--pretty=format:", "--name-only", "HEAD").stdout.splitlines()
        assert "[skip ci]" in log and [n for n in names if n.strip()] == ["tasks/2026-12-17-doubao-direct-test.md"]
        checks.append("--direct UTF-8、重复 acceptance、显式单文件提交")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            rc = main(common)
        assert rc == 0 and "幂等" in output.getvalue()
        assert len(list((direct_repo / "tasks").glob("*.md"))) == 1
        checks.append("--direct 幂等重投不新增文件")
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            rc = main(["--repo", str(direct_repo), "submit", "--direct", "--assignee", "doubao",
                       "--title", "", "--body-file", str(body_file), "--no-git"])
        assert rc == 1 and "title" in errors.getvalue()
        checks.append("非法参数转为可读错误与非零退出")
        http_repo = base / "http-repo"
        http_repo.mkdir()
        fake_token = "client-unit-test"
        server = make_server(http_repo, port=0, token=fake_token, use_git=False)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        old_token = os.environ.get("DISPATCH_TOKEN")
        os.environ["DISPATCH_TOKEN"] = fake_token
        try:
            prefix = ["--host", "127.0.0.1", "--port", str(server.server_port)]
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                rc = main(prefix + ["submit", "--assignee", "workbuddy", "--title", "HTTP 客户端",
                                    "--body-file", str(body_file), "--result-name", "2026-12-17-workbuddy-http-test"])
            assert rc == 0 and "tasks/2026-12-17-workbuddy-http-test.md" in output.getvalue(), output.getvalue()
            assert (http_repo / "tasks" / "2026-12-17-workbuddy-http-test.md").exists()
            checks.append("HTTP submit 复用真实服务端接口并落盘")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                rc = main(prefix + ["health"])
            assert rc == 0 and "服务在线" in output.getvalue()
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                rc = main(prefix + ["status"])
            assert rc == 0 and "2026-12-17-workbuddy-http-test" in output.getvalue()
            assert "Open 任务" in output.getvalue() and "最近结果" in output.getvalue()
            checks.append("health/status 真实 HTTP 与人读输出")
            retry_args = prefix + [
                "submit", "--assignee", "workbuddy", "--title", "HTTP 401 后复投",
                "--body-file", str(body_file), "--result-name", "2026-12-17-workbuddy-http-401-retry",
            ]
            retry_task = http_repo / "tasks" / "2026-12-17-workbuddy-http-401-retry.md"
            os.environ["DISPATCH_TOKEN"] = "wrong-client-token"
            errors = io.StringIO()
            with contextlib.redirect_stderr(errors):
                rc = main(retry_args)
            assert rc == 1 and "401" in errors.getvalue() and "token" in errors.getvalue(), errors.getvalue()
            assert not retry_task.exists(), "401 不得写入任务文件"
            os.environ["DISPATCH_TOKEN"] = fake_token
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                rc = main(retry_args)
            assert rc == 0 and "已投递" in output.getvalue(), output.getvalue()
            assert retry_task.exists(), "正确 token 复投应成功落盘"
            checks.append("错误 token 返回可读 401 且 rc=1；正确 token 复投成功")
        finally:
            if old_token is None:
                os.environ.pop("DISPATCH_TOKEN", None)
            else:
                os.environ["DISPATCH_TOKEN"] = old_token
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
    help_text = build_parser().format_help()
    assert all(word in help_text for word in ("submit", "status", "health"))
    checks.append("--help 展示三个子命令")
    lines = [f"[{index}/{len(checks)}] OK {name}" for index, name in enumerate(checks, 1)]
    summary = f"=== dispatch-client 自检通过 {len(checks)}/{len(checks)} ==="
    for line in [*lines, summary]:
        print(line)
    append_evidence([*lines, summary])
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest(record_evidence=args.repo.resolve() == ROOT.resolve())
    if args.command == "submit":
        return submit(args)
    if args.command == "status":
        return query(args, "/status")
    if args.command == "health":
        return query(args, "/health")
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
