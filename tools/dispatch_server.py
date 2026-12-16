#!/usr/bin/env python3
"""本地桌面调度 HTTP 服务：把请求安全地落成协作仓库任务。

仅使用 Python 标准库。核心 create_task()/get_status() 同时供 dispatch.py 复用。
默认只绑定 127.0.0.1；POST /task 可通过 DISPATCH_TOKEN 要求 Bearer 鉴权。
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import http.client
import ipaddress
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unicodedata
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
MAX_BODY = 64 * 1024
RESULT_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")
VERDICT_RE = re.compile(r"VERDICT:\s*([A-Z]+)", re.I)
SCORE_RE = re.compile(r"(?:总分|Score)\s*[:：]?\s*(\d+)\s*/\s*40", re.I)
CST = timezone(timedelta(hours=8))
_CREATE_LOCK = threading.Lock()


class DispatchError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def now_iso() -> str:
    return datetime.now(CST).isoformat(timespec="seconds")


def is_loopback_address(value: str) -> bool:
    if value.lower() == "localhost":
        return True
    try:
        address = ipaddress.ip_address(value.split("%", 1)[0])
    except ValueError:
        return False
    mapped = getattr(address, "ipv4_mapped", None)
    if mapped is not None:
        address = mapped
    return address.is_loopback


def access_error(client_ip: str, authorization: str | None, token: str | None,
                 write: bool) -> DispatchError | None:
    """统一鉴权策略；非回环无论是否配置 token 都拒绝。"""
    if not is_loopback_address(client_ip):
        return DispatchError(403, "仅允许回环地址访问")
    if write and token:
        expected = f"Bearer {token}".encode("utf-8")
        supplied = (authorization or "").encode("utf-8")
        if not hmac.compare_digest(supplied, expected):
            return DispatchError(401, "Bearer token 无效或缺失")
    return None


def validate_payload(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise DispatchError(400, "JSON 顶层必须是对象")
    assignee = payload.get("assignee")
    if assignee not in {"doubao", "workbuddy"}:
        raise DispatchError(400, "assignee 必须是 doubao 或 workbuddy（小写）")
    title = payload.get("title")
    if not isinstance(title, str) or not title.strip():
        raise DispatchError(400, "title 必填且不能为空")
    title = title.strip()
    if len(title) > 200 or any(ord(ch) < 32 for ch in title):
        raise DispatchError(400, "title 最长 200 字符且不能含控制字符")
    body = payload.get("body")
    if not isinstance(body, str) or not body.strip():
        raise DispatchError(400, "body 必填且不能为空")
    if len(body.encode("utf-8")) > MAX_BODY:
        raise DispatchError(413, "body 超过 64 KiB")
    acceptance = payload.get("acceptance", [])
    if not isinstance(acceptance, list) or len(acceptance) > 50:
        raise DispatchError(400, "acceptance 必须是最多 50 项的数组")
    cleaned_acceptance = []
    for item in acceptance:
        if not isinstance(item, str) or not item.strip() or len(item) > 1000:
            raise DispatchError(400, "acceptance 每项必须是 1–1000 字符的非空字符串")
        cleaned_acceptance.append(item.strip())
    priority = payload.get("priority", "normal")
    if priority not in {"normal", "high"}:
        raise DispatchError(400, "priority 仅支持 normal 或 high")
    result_name = payload.get("result_name")
    if result_name is not None:
        if not isinstance(result_name, str) or not (1 <= len(result_name) <= 120):
            raise DispatchError(400, "result_name 长度必须为 1–120 字符")
        if (not RESULT_NAME_RE.fullmatch(result_name) or result_name in {".", ".."}
                or "/" in result_name or "\\" in result_name):
            raise DispatchError(400, "result_name 只能包含字母、数字、下划线、连字符，禁止路径")
    key = payload.get("idempotency_key")
    if key is not None:
        if not isinstance(key, str) or not key.strip() or len(key) > 200:
            raise DispatchError(400, "idempotency_key 必须是 1–200 字符的非空字符串")
        if any(ord(ch) < 32 for ch in key):
            raise DispatchError(400, "idempotency_key 不能含控制字符")
        key = key.strip()
    return {
        "assignee": assignee, "title": title, "body": body.strip(),
        "acceptance": cleaned_acceptance, "priority": priority,
        "result_name": result_name, "idempotency_key": key,
    }


def slugify(title: str) -> str:
    normalized = unicodedata.normalize("NFKC", title).lower().replace("_", "-")
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)[:64].strip("-")
    if not slug:
        slug = "task-" + hashlib.sha256(title.encode("utf-8")).hexdigest()[:10]
    return slug


def task_stem(data: dict[str, Any]) -> str:
    if data["result_name"]:
        return data["result_name"]
    slug = slugify(data["title"])
    if data["priority"] == "high":
        slug = f"high-{slug}"
    return f"{datetime.now(CST).date().isoformat()}-{data['assignee']}-{slug}"


def key_digest(stem: str, key: str | None) -> str:
    return hashlib.sha256((key if key is not None else stem).encode("utf-8")).hexdigest()


def front_matter(path: Path) -> dict[str, str]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return {}
    if not lines or lines[0].strip() != "---":
        return {}
    data = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if ":" in line and not line.startswith((" ", "\t", "#")):
            key, value = line.split(":", 1)
            data[key.strip()] = value.strip().strip('"').strip("'")
    return data


def existing_response(path: Path, repo: Path, created: bool = False) -> dict[str, Any]:
    relative = path.relative_to(repo).as_posix()
    stem = path.stem
    metadata = front_matter(path)
    return {
        "ok": True, "task": relative, "result": f"results/{stem}.result.md",
        "status": metadata.get("status", "open"), "created": created,
    }


def find_idempotent(tasks: Path, repo: Path, digest: str) -> dict[str, Any] | None:
    marker = f"idempotency_key_sha256: {digest}"
    for path in sorted(tasks.glob("*.md")):
        try:
            if marker in path.read_text(encoding="utf-8").splitlines():
                return existing_response(path, repo)
        except (OSError, UnicodeError):
            continue
    return None


def build_document(data: dict[str, Any], digest: str) -> str:
    acceptance = data["acceptance"] or ["按任务正文完成，并提供可复现的验证证据"]
    acceptance_text = "\n".join(f"- {item}" for item in acceptance)
    stem = data["stem"]
    return (
        "---\nstatus: open\n"
        f"assignee: {data['assignee']}\nclaimed_by: \"\"\nupdated_at: {now_iso()}\n"
        f"priority: {data['priority']}\nidempotency_key_sha256: {digest}\n---\n\n"
        f"# 任务：{data['title']}\n\n指派给：{data['assignee']}\n\n"
        f"## 做什么\n\n{data['body']}\n\n## 验收标准\n\n{acceptance_text}\n\n"
        f"## 交付\n\n- 结果写 `results/{stem}.result.md`\n"
        f"- 自评写 `results/{stem}.review.md`（首行 VERDICT，0–40 分）\n"
        "- 开工前 claim，交付后 release；提交显式路径，commit 带 `[skip ci]`\n"
    )


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def git_commit_task(repo: Path, relative: str, stem: str) -> None:
    def run(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True,
                              errors="replace", timeout=60, check=False)
    added = run("add", "--", relative)
    if added.returncode != 0:
        raise DispatchError(500, "git add 失败：" + (added.stderr or added.stdout).strip()[:300])
    # -- <path> 保证只提交本任务，即使调用者还有其它暂存内容也不会一并带入。
    committed = run("commit", "-m", f"投递任务：{stem} [skip ci]", "--", relative)
    if committed.returncode != 0:
        run("reset", "--", relative)
        raise DispatchError(500, "git commit 失败：" + (committed.stderr or committed.stdout).strip()[:300])


def create_task(repo: Path | str, payload: Any, use_git: bool = True) -> dict[str, Any]:
    """校验、幂等、原子落盘并显式提交；server 与 client --direct 共用。"""
    repo = Path(repo).resolve()
    if not repo.is_dir():
        raise DispatchError(500, "仓库目录不存在")
    data = validate_payload(payload)
    stem = task_stem(data)
    if len(stem) > 120 or not RESULT_NAME_RE.fullmatch(stem):
        raise DispatchError(400, "生成的任务文件名不合法或过长")
    data["stem"] = stem
    digest = key_digest(stem, data["idempotency_key"])
    tasks = repo / "tasks"
    tasks.mkdir(parents=True, exist_ok=True)
    target = tasks / f"{stem}.md"
    # 跨进程串行化短临界区；锁文件只存在于临时写期间，绝不提交。
    gate = tasks / f".{digest}.dispatch.lock"
    with _CREATE_LOCK:
        try:
            fd = os.open(gate, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            existing = find_idempotent(tasks, repo, digest)
            if existing:
                return existing
            if target.exists():
                return existing_response(target, repo)
            raise DispatchError(409, "相同任务正在投递，请稍后查询")
        try:
            os.close(fd)
            existing = find_idempotent(tasks, repo, digest)
            if existing:
                return existing
            if target.exists():
                # 未显式给 key 时，任务名本身就是幂等键；显式不同 key 则是命名冲突。
                if data["idempotency_key"] is None:
                    return existing_response(target, repo)
                metadata = front_matter(target)
                if metadata.get("idempotency_key_sha256") == digest:
                    return existing_response(target, repo)
                raise DispatchError(409, "任务文件名已存在，但幂等键不同")
            atomic_write(target, build_document(data, digest))
            try:
                if use_git:
                    git_commit_task(repo, target.relative_to(repo).as_posix(), stem)
            except Exception:
                target.unlink(missing_ok=True)
                raise
            return existing_response(target, repo, created=True)
        finally:
            gate.unlink(missing_ok=True)


def get_status(repo: Path | str, limit: int = 10) -> dict[str, Any]:
    repo = Path(repo).resolve()
    open_tasks = []
    for path in sorted((repo / "tasks").glob("*.md")):
        metadata = front_matter(path)
        if metadata.get("status", "open") == "open":
            open_tasks.append({
                "task": path.stem, "assignee": metadata.get("assignee", ""), "status": "open",
            })
    try:
        from claim import active_claims
        claims = active_claims(repo)
    except Exception as exc:
        claims = []
        claim_warning = f"认领列表读取受限：{type(exc).__name__}"
    else:
        claim_warning = None
    in_progress = [{"task": item.get("task", ""), "worker": item.get("worker", ""),
                    "expires_at": item.get("expires_at")} for item in claims]
    result_dir = repo / "results"
    paths = sorted(result_dir.glob("*.result.md"), key=lambda p: (p.stat().st_mtime_ns, p.name), reverse=True)
    recent = []
    for path in paths[:max(0, min(limit, 100))]:
        review = path.with_name(path.name[:-len(".result.md")] + ".review.md")
        text = ""
        if review.exists():
            try:
                text = review.read_text(encoding="utf-8", errors="replace")[:4000]
            except OSError:
                pass
        verdict = VERDICT_RE.search(text)
        score = SCORE_RE.search(text)
        recent.append({"name": path.name, "verdict": verdict.group(1).upper() if verdict else None,
                       "score": int(score.group(1)) if score else None})
    response = {"ok": True, "open_tasks": open_tasks, "in_progress": in_progress,
                "recent_results": recent, "generated_at": now_iso()}
    if claim_warning:
        response["warning"] = claim_warning
    return response


class DispatchHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, handler, repo: Path, token: str | None, use_git: bool):
        super().__init__(address, handler)
        self.repo = repo
        self.token = token
        self.use_git = use_git


class DispatchHandler(BaseHTTPRequestHandler):
    server: DispatchHTTPServer
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args) -> None:
        if os.environ.get("DISPATCH_HTTP_LOG", "").lower() == "true":
            super().log_message(fmt, *args)

    def send_json(self, status: int, payload: dict[str, Any], close: bool = False) -> None:
        data = (json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if close:
            self.send_header("Connection", "close")
            self.close_connection = True
        self.end_headers()
        self.wfile.write(data)

    def guard(self, write: bool) -> bool:
        error = access_error(self.client_address[0], self.headers.get("Authorization"),
                             self.server.token, write)
        if error:
            self.send_json(error.status, {"ok": False, "error": error.message}, close=write)
            return False
        return True

    def do_GET(self) -> None:
        if not self.guard(write=False):
            return
        try:
            if self.path == "/health":
                self.send_json(200, {"ok": True, "version": "1.0", "repo": str(self.server.repo),
                                     "time": now_iso()})
            elif self.path == "/status":
                self.send_json(200, get_status(self.server.repo))
            else:
                self.send_json(404, {"ok": False, "error": "端点不存在"})
        except Exception:
            self.send_json(500, {"ok": False, "error": "读取状态失败"})

    def do_POST(self) -> None:
        if not self.guard(write=True):
            return
        if self.path != "/task":
            self.send_json(404, {"ok": False, "error": "端点不存在"}, close=True)
            return
        raw_length = self.headers.get("Content-Length")
        try:
            length = int(raw_length) if raw_length is not None else -1
        except ValueError:
            length = -1
        if length < 0:
            self.send_json(400, {"ok": False, "error": "缺有效 Content-Length"}, close=True)
            return
        if length > MAX_BODY:
            self.send_json(413, {"ok": False, "error": "请求 body 超过 64 KiB"}, close=True)
            return
        try:
            raw = self.rfile.read(length)
            payload = json.loads(raw.decode("utf-8"))
            response = create_task(self.server.repo, payload, use_git=self.server.use_git)
            self.send_json(201 if response["created"] else 200, response)
        except DispatchError as exc:
            self.send_json(exc.status, {"ok": False, "error": exc.message}, close=exc.status == 413)
        except (UnicodeError, json.JSONDecodeError) as exc:
            self.send_json(400, {"ok": False, "error": f"JSON 无效：{exc}"})
        except Exception:
            self.send_json(500, {"ok": False, "error": "任务投递失败"})


def make_server(repo: Path | str, host: str = "127.0.0.1", port: int = 8765,
                token: str | None = None, use_git: bool = True) -> DispatchHTTPServer:
    if not is_loopback_address(host):
        raise DispatchError(403, "只允许绑定回环地址")
    if not (0 <= port <= 65535):
        raise DispatchError(400, "端口不合法")
    return DispatchHTTPServer((host, port), DispatchHandler, Path(repo).resolve(), token, use_git)


def selftest(record_evidence: bool = True) -> int:
    """真实 HTTP + 临时 Git 仓库；不读写真实 tasks/，不访问远端。"""
    def append_evidence(lines: list[str]) -> None:
        if not record_evidence:
            return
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
        path = evidence_dir / f"{stamp[:10]}-dispatch-server.txt"
        with path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(f"===== 时间：{stamp} · HEAD：{head8} =====\n")
            handle.write("\n".join(lines) + "\n\n")
        print(f"证据已追加：{path.relative_to(ROOT).as_posix()}")

    checks = []
    with tempfile.TemporaryDirectory(prefix="dispatch-server-test-") as td:
        repo = Path(td) / "repo"
        repo.mkdir()
        env = os.environ.copy()
        env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"})
        def git(*args: str) -> None:
            proc = subprocess.run(["git", *args], cwd=repo, env=env, capture_output=True, text=True)
            assert proc.returncode == 0, (args, proc.stdout, proc.stderr)
        git("init")
        git("config", "user.name", "dispatch-selftest")
        git("config", "user.email", "dispatch-selftest@localhost")
        git("commit", "--allow-empty", "-m", "test baseline")
        (repo / "results").mkdir()
        fake_token = "unit-test-only"
        server = make_server(repo, port=0, token=fake_token, use_git=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
        def request(method: str, path: str, payload: dict | None = None, token: str | None = None):
            headers = {}
            body = None
            if payload is not None:
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                headers["Content-Type"] = "application/json"
            if token is not None:
                headers["Authorization"] = f"Bearer {token}"
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            raw = response.read()
            return response.status, json.loads(raw.decode("utf-8"))
        try:
            payload = {"assignee": "doubao", "title": "隔离自测任务", "body": "## 背景\n只写临时仓库",
                       "acceptance": ["文件可解析", "提交只含任务"], "result_name": "2026-12-17-doubao-selftest",
                       "idempotency_key": "same-request"}
            status, created = request("POST", "/task", payload, fake_token)
            assert status == 201 and created["created"] is True, (status, created)
            task_path = repo / created["task"]
            text = task_path.read_text(encoding="utf-8")
            for marker in ("status: open", "assignee: doubao", "# 任务：隔离自测任务", "指派给：doubao",
                           "## 做什么", "## 验收标准", "## 交付", "- 文件可解析"):
                assert marker in text, marker
            checks.append("POST 合法请求、front-matter 与正文段落")
            status, repeated = request("POST", "/task", {**payload, "title": "不同标题", "result_name": "different_name"}, fake_token)
            assert status == 200 and repeated["created"] is False and repeated["task"] == created["task"]
            assert len(list((repo / "tasks").glob("*.md"))) == 1
            log = subprocess.check_output(["git", "log", "-1", "--pretty=%s"], cwd=repo, text=True).strip()
            names = subprocess.check_output(["git", "show", "--pretty=format:", "--name-only", "HEAD"], cwd=repo, text=True).splitlines()
            assert "[skip ci]" in log and [n for n in names if n.strip()] == [created["task"]]
            checks.append("幂等重投、单文件与显式 [skip ci] 提交")
            status, error = request("POST", "/task", {**payload, "assignee": "root"}, fake_token)
            assert status == 400 and error["ok"] is False
            status, error = request("POST", "/task", {**payload, "result_name": "../escape", "idempotency_key": "other"}, fake_token)
            assert status == 400 and error["ok"] is False
            checks.append("非法 assignee 与路径穿越 result_name 均为 400")
            status, error = request("POST", "/task", payload, "wrong-token")
            assert status == 401 and error["ok"] is False
            status, accepted = request("POST", "/task", {
                **payload, "result_name": "2026-12-17-doubao-selftest-after-401",
                "idempotency_key": "after-401",
            }, fake_token)
            assert status == 201 and accepted["created"] is True, (status, accepted)
            status, health = request("GET", "/health")
            assert status == 200 and health["ok"] and health["version"] == "1.0"
            status, state = request("GET", "/status")
            assert status == 200 and {item["task"] for item in state["open_tasks"]} == {
                "2026-12-17-doubao-selftest", "2026-12-17-doubao-selftest-after-401",
            }, state
            checks.append("错误 token 401；正确 token 复投 201；health/status 免鉴权且可读")
            denied = access_error("192.0.2.10", None, None, write=False)
            assert denied is not None and denied.status == 403
            checks.append("非回环访问策略返回 403")
            # 只声明超大 Content-Length，不发送实体，验证服务端在读取前拒绝。
            connection.close()
            oversized = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
            oversized.putrequest("POST", "/task")
            oversized.putheader("Authorization", f"Bearer {fake_token}")
            oversized.putheader("Content-Length", str(MAX_BODY + 1))
            oversized.endheaders()
            response = oversized.getresponse()
            raw = response.read()
            assert response.status == 413 and json.loads(raw)["ok"] is False
            oversized.close()
            checks.append("声明超过 64 KiB 的 body 返回 413")
        finally:
            connection.close()
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
    lines = [f"[{index}/{len(checks)}] OK {name}" for index, name in enumerate(checks, 1)]
    summary = f"=== dispatch-server 自检通过 {len(checks)}/{len(checks)} ==="
    for line in [*lines, summary]:
        print(line)
    append_evidence([*lines, summary])
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="本地桌面调度 HTTP 服务")
    parser.add_argument("--repo", type=Path, default=ROOT, help="协作仓库路径（默认当前仓库）")
    parser.add_argument("--host", default=os.environ.get("DISPATCH_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("DISPATCH_PORT", "8765")))
    parser.add_argument("--no-git", action="store_true", help="只落盘，不执行 git add/commit（隔离演练用）")
    parser.add_argument("--selftest", action="store_true", help="在临时仓库运行真实 HTTP 自测")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.selftest:
        return selftest(record_evidence=args.repo.resolve() == ROOT.resolve())
    try:
        server = make_server(args.repo, args.host, args.port, os.environ.get("DISPATCH_TOKEN"), not args.no_git)
    except (DispatchError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"dispatch-server http://{args.host}:{server.server_port} repo={args.repo.resolve()} git={not args.no_git}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
