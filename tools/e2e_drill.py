#!/usr/bin/env python3
"""无密钥、隔离式 agenthub CLI 端到端演练。

真实 clone 到系统临时目录 → 删除临时远端并清空 key → 投放测试任务 →
真实 `python -m agenthub.main --once` 两轮 → 验证离线结果、评审、提交、去重、
坏任务隔离与失败留档 → 清理临时目录 → 对真实仓库逐文件哈希比对。

不联网、不调用真实模型、不 push、不写真实仓库。报告只写 stdout。
退出码：0 = 所有验收断言通过（允许明确记录 GAP）；1 = 断言或工具执行失败。
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True


@dataclass
class Check:
    status: str
    name: str
    command: str
    evidence: str


class Drill:
    def __init__(self):
        self.checks: list[Check] = []
        self.failed = False

    def require(self, condition: bool, name: str, command: str, evidence: str) -> None:
        self.checks.append(Check("PASS" if condition else "FAIL", name, command, evidence))
        if not condition:
            raise AssertionError(f"{name}: {evidence}")

    def gap(self, name: str, command: str, evidence: str) -> None:
        self.checks.append(Check("GAP", name, command, evidence))

    def info(self, name: str, command: str, evidence: str) -> None:
        self.checks.append(Check("INFO", name, command, evidence))

    def report(self) -> str:
        counts = {status: sum(c.status == status for c in self.checks) for status in ("PASS", "FAIL", "GAP", "INFO")}
        lines = [
            "E2E_DRILL：无密钥、隔离式 CLI 黑盒演练",
            f"PASS {counts['PASS']} · FAIL {counts['FAIL']} · GAP {counts['GAP']} · INFO {counts['INFO']}",
            "职责：真实 CLI 链路；agenthub --selftest 负责模块与内部断言，两者不互相替代。",
        ]
        for index, check in enumerate(self.checks, 1):
            lines.extend([
                "", f"[{check.status}] {index}. {check.name}",
                f"  实际命令 / 操作：{check.command}",
                f"  输出摘要 / 证据：{check.evidence}",
            ])
        lines.extend(["", f"EXIT_CODE={1 if self.failed or counts['FAIL'] else 0}"])
        return "\n".join(lines)


def run(command: list[str], cwd: Path, env: dict[str, str], timeout: int = 180) -> subprocess.CompletedProcess:
    return subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True,
                          errors="replace", timeout=timeout, check=False)


def output_summary(proc: subprocess.CompletedProcess, needles: tuple[str, ...] = ()) -> str:
    lines = (proc.stdout + proc.stderr).splitlines()
    if needles:
        selected = [line.strip() for line in lines if any(needle in line for needle in needles)]
    else:
        selected = [line.strip() for line in lines]
    if not selected:
        selected = ["（无输出）"]
    return " | ".join(selected[-12:])[:3500]


def snapshot_worktree(root: Path) -> dict[str, str]:
    snapshot = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file() or ".git" in path.relative_to(root).parts:
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        snapshot[path.relative_to(root).as_posix()] = digest
    return snapshot


def head(root: Path, env: dict[str, str]) -> str:
    proc = run(["git", "rev-parse", "HEAD"], root, env)
    return proc.stdout.strip() if proc.returncode == 0 else ""


def relevant_env(temp: Path) -> dict[str, str]:
    env = os.environ.copy()
    for key in list(env):
        upper = key.upper()
        if any(token in upper for token in ("API_KEY", "API_TOKEN", "ACCESS_TOKEN", "SECRET_KEY")):
            env.pop(key, None)
    for key in ("GITHUB_TOKEN", "GH_TOKEN", "ARK_API_KEY", "DEEPSEEK_API_KEY", "OPENAI_API_KEY",
                "ANTHROPIC_API_KEY", "MOONSHOT_API_KEY", "KIMI_API_KEY"):
        env.pop(key, None)
    home = temp / "home"
    home.mkdir(parents=True, exist_ok=True)
    global_config = temp / "gitconfig-global"
    global_config.write_text("", encoding="utf-8")
    env.update({
        "HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(global_config),
        "GIT_ALLOW_PROTOCOL": "file", "GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "/bin/false",
        "SSH_ASKPASS": "/bin/false", "AUTO_PULL": "false", "AUTO_COMMIT": "true", "AUTO_PUSH": "false",
        "QUEUE_ENABLED": "false", "REVIEWER": "doubao", "REVIEW_MIN_SCORE": "24",
        "COST_LIMIT_ACTION": "warn", "PYTHONDONTWRITEBYTECODE": "1",
    })
    return env


def prepare_temp_repo(temp: Path, env: dict[str, str]) -> Path:
    repo = temp / "repo"
    proc = run(["git", "clone", "--no-hardlinks", str(ROOT), str(repo)], temp, env)
    if proc.returncode != 0:
        raise RuntimeError("本地 clone 失败：" + output_summary(proc))
    run(["git", "remote", "remove", "origin"], repo, env)
    run(["git", "config", "user.name", "e2e-drill"], repo, env)
    run(["git", "config", "user.email", "e2e-drill@localhost"], repo, env)
    # 只清临时克隆，避免仓库里真实待办进入黑盒演练。
    for name in ("tasks", "results"):
        shutil.rmtree(repo / name, ignore_errors=True)
        (repo / name).mkdir()
    (repo / "tasks" / "aa-e2e-bad.md").write_bytes(b"\xff\xfe\x00bad task")
    for suffix in ("a", "b"):
        stem = f"zz-e2e-offline-{suffix}"
        (repo / "tasks" / f"{stem}.md").write_text(
            f"# 任务：离线黑盒演练 {suffix}\n\n指派：deepseek\n\n## 交付\n\n"
            f"- 结果写 results/{stem}.result.md\n- 自评写 results/{stem}.review.md\n", encoding="utf-8")
    env_file = repo / "agent-hub" / ".env"
    if env_file.exists():
        env_file.unlink()
    proc = run(["git", "add", "--", "tasks", "results"], repo, env)
    if proc.returncode != 0:
        raise RuntimeError("临时夹具暂存失败：" + output_summary(proc))
    proc = run(["git", "commit", "-m", "test: isolated e2e fixture"], repo, env)
    if proc.returncode != 0:
        raise RuntimeError("临时夹具提交失败：" + output_summary(proc))
    return repo


def result_hashes(repo: Path) -> dict[str, str]:
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted((repo / "results").glob("zz-e2e-offline-*")) if path.is_file()}


def count_audit_event(path: Path, event: str) -> tuple[int, list[str]]:
    """逐行解析 JSONL 并计数；坏行只告警跳过，不依赖字段顺序或空格。"""
    if not path.exists():
        return 0, []
    count = 0
    warnings: list[str] = []
    for line_number, line in enumerate(
            path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            warning = f"{path.name}:{line_number} JSONL 解析失败，已跳过（{exc.msg}）"
            warnings.append(warning)
            print(f"[e2e_drill] WARNING {warning}", file=sys.stderr)
            continue
        if isinstance(record, dict) and record.get("event") == event:
            count += 1
    return count, warnings


def execute() -> list[Check]:
    drill = Drill()
    before = snapshot_worktree(ROOT)
    head_before = head(ROOT, os.environ.copy())
    temp_path: Path | None = None
    try:
        with tempfile.TemporaryDirectory(prefix="agenthub-e2e-") as td:
            temp_path = Path(td)
            env = relevant_env(temp_path)
            repo = prepare_temp_repo(temp_path, env)
            env["HUB_REPO_PATH"] = str(repo)
            remotes = run(["git", "remote"], repo, env).stdout.strip()
            drill.require(not remotes and not (repo / "agent-hub" / ".env").exists(),
                          "临时环境无远端、无 .env，push 与真实密钥入口隔离",
                          "git clone --no-hardlinks（仅 file 协议）→ git remote remove origin → 清空 key 环境",
                          f"remote={remotes!r}；AUTO_PUSH=false；AUTO_PULL=false；GIT_ALLOW_PROTOCOL=file")
            command = [sys.executable, "-m", "agenthub.main", "--once"]
            command_text = "python -m agenthub.main --once（cwd=临时 repo/agent-hub）"
            baseline_head = head(repo, env)
            first = run(command, repo / "agent-hub", env)
            first_summary = output_summary(first, ("ERROR", "处理 zz-", "VERDICT", "skip(auto", "摘要", "zz-e2e"))
            drill.require(first.returncode == 0, "第一轮真实 CLI 退出成功", command_text,
                          f"rc={first.returncode}；{first_summary}")
            for suffix in ("a", "b"):
                stem = f"zz-e2e-offline-{suffix}"
                result = repo / "results" / f"{stem}.result.md"
                review = repo / "results" / f"{stem}.review.md"
                result_text = result.read_text(encoding="utf-8") if result.exists() else ""
                review_text = review.read_text(encoding="utf-8") if review.exists() else ""
                drill.require("离线模拟输出" in result_text and "VERDICT: REVIEW" in review_text
                              and "none(fallback)" in review_text,
                              f"离线占位与 fallback 评审真实生成（{suffix}）", command_text,
                              f"result={result.exists()}、含离线标记={'离线模拟输出' in result_text}；"
                              f"review={review.exists()}、首行={review_text.splitlines()[:1]}")
            first_head = head(repo, env)
            log = run(["git", "log", "-1", "--pretty=format:%s", "--name-only"], repo, env)
            changed = log.stdout
            drill.require(first_head != baseline_head and "[skip ci]" in changed
                          and "zz-e2e-offline-a.result.md" in changed and "zz-e2e-offline-a.review.md" in changed
                          and "zz-e2e-offline-b.result.md" in changed and "zz-e2e-offline-b.review.md" in changed,
                          "离线结果与评审由真实 CLI 自动提交，提交带 [skip ci]",
                          "git log -1 --pretty=format:%s --name-only", changed[:1600])
            drill.require("skip(auto_push=false)" in (first.stdout + first.stderr),
                          "自动 push 明确未执行", command_text, first_summary)
            bad_output = first.stdout + first.stderr
            bad_audit = repo / "agent-hub" / "data" / "audit.log.jsonl"
            audit_text = bad_audit.read_text(encoding="utf-8", errors="replace") if bad_audit.exists() else ""
            drill.require("aa-e2e-bad.md" in bad_output and "解析失败" in bad_output
                          and (repo / "results" / "zz-e2e-offline-b.result.md").exists()
                          and "aa-e2e-bad" in audit_text,
                          "损坏任务被隔离，后续正常任务仍完成且有审计证据", command_text,
                          f"坏任务 ERROR 命中；后续 B 结果存在；audit task_skipped 命中={'aa-e2e-bad' in audit_text}")
            bad_bytes = (repo / "tasks" / "aa-e2e-bad.md").read_bytes()
            bad_sha8 = hashlib.sha256(bad_bytes).hexdigest()[:8]
            failed_file = repo / "results" / "failures" / f"aa-e2e-bad.{bad_sha8}.failed.md"
            failed_text = failed_file.read_text(encoding="utf-8") if failed_file.exists() else ""
            failed_files_before = sorted(p.name for p in (repo / "results" / "failures").glob("*.failed.md"))
            failed_hash_before = hashlib.sha256(failed_file.read_bytes()).hexdigest() if failed_file.exists() else ""
            archive_audit_before, audit_warnings_before = count_audit_event(
                bad_audit, "parse_failure_archive")
            drill.require(failed_file.exists() and failed_files_before == [failed_file.name]
                          and "tasks/aa-e2e-bad.md" in failed_text and "UnicodeDecodeError" in failed_text
                          and "\\xff\\xfe" in failed_text and archive_audit_before == 1,
                          "损坏任务按内容 SHA-256 留档并登记审计",
                          "检查临时 results/failures/aa-e2e-bad.<sha8>.failed.md 与审计事件",
                          f"file={failed_file.name}；exists={failed_file.exists()}；files={failed_files_before}；"
                          f"原文/路径/错误命中={'tasks/aa-e2e-bad.md' in failed_text and 'UnicodeDecodeError' in failed_text}；"
                          f"parse_failure_archive={archive_audit_before}；JSONL warning={len(audit_warnings_before)}")
            hashes_before = result_hashes(repo)
            second = run(command, repo / "agent-hub", env)
            second_output = second.stdout + second.stderr
            second_summary = output_summary(second, ("跳过", "处理 zz-", "无新产出", "ERROR"))
            drill.require(second.returncode == 0, "第二轮真实 CLI 退出成功", command_text,
                          f"rc={second.returncode}；{second_summary}")
            failed_files_after = sorted(p.name for p in (repo / "results" / "failures").glob("*.failed.md"))
            failed_hash_after = hashlib.sha256(failed_file.read_bytes()).hexdigest() if failed_file.exists() else ""
            archive_audit_after, audit_warnings_after = count_audit_event(
                bad_audit, "parse_failure_archive")
            drill.require(failed_files_after == failed_files_before and failed_hash_after == failed_hash_before
                          and archive_audit_after == archive_audit_before == 1,
                          "同一坏任务重扫不改留档、不重复审计",
                          "两轮 failures 文件名、文件 SHA-256 与 parse_failure_archive 计数对比",
                          f"文件名相同={failed_files_after == failed_files_before}；"
                          f"内容哈希相同={failed_hash_after == failed_hash_before}；"
                          f"审计次数 {archive_audit_before}→{archive_audit_after}；"
                          f"JSONL warning={len(audit_warnings_before)}→{len(audit_warnings_after)}")
            for suffix in ("a", "b"):
                stem = f"zz-e2e-offline-{suffix}"
                drill.require(f"跳过（结果已存在）：{stem}.md" in second_output,
                              f"第二轮按结果文件去重（{suffix}）", command_text, second_summary)
            second_head = head(repo, env)
            hashes_after = result_hashes(repo)
            drill.require(second_head == first_head and hashes_after == hashes_before and "无新产出，跳过 commit" in second_output,
                          "第二轮不重复执行、不改结果、不产生新提交",
                          "git rev-parse HEAD（两轮对比）+ 结果文件 SHA-256 对比 + 第二轮输出",
                          f"HEAD 相同={second_head == first_head}；结果哈希相同={hashes_after == hashes_before}；"
                          f"无新产出={'无新产出，跳过 commit' in second_output}")
            status = run(["git", "status", "--porcelain"], repo, env)
            drill.require(status.stdout.strip() == "", "第二轮后临时受跟踪文件干净",
                          "git status --porcelain（临时 repo）", status.stdout or "（无输出）")
        drill.require(temp_path is not None and not temp_path.exists(), "临时目录已清理",
                      "TemporaryDirectory 上下文退出后检查路径", f"{temp_path} 已不存在")
    except Exception as exc:
        drill.failed = True
        if not any(check.status == "FAIL" for check in drill.checks):
            drill.checks.append(Check("FAIL", "演练执行异常", "tools/e2e_drill.py", f"{type(exc).__name__}: {exc}"))
    finally:
        after = snapshot_worktree(ROOT)
        head_after = head(ROOT, os.environ.copy())
        unchanged = before == after and head_before == head_after
        drill.checks.append(Check("PASS" if unchanged else "FAIL", "真实仓库逐文件哈希与 HEAD 前后一致",
                                  "python3 SHA-256 全工作树快照（排除 .git）+ git rev-parse HEAD",
                                  f"文件项 before={len(before)} / after={len(after)}；HEAD 相同={head_before == head_after}；"
                                  f"逐文件一致={before == after}"))
        if not unchanged:
            drill.failed = True
    return drill.checks


def main() -> int:
    checks = execute()
    report = Drill()
    report.checks = checks
    report.failed = any(check.status == "FAIL" for check in checks)
    print(report.report())
    return 1 if report.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
