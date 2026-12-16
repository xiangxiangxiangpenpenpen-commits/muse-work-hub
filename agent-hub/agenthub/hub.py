"""调度核心。

流程：git pull → 扫描 tasks/*.md → 解析"指派给"字段 → 分发给对应适配器 →
结果写入 results/ → 模型评审 → 可选 git commit。

失败处理（对齐 design/02、03 的 P0 前置改动）：
- 失败不写 results/<task>.result.md（结果文件存在性始终等价于"已成功"）；
- 失败留档写到 results/failures/<task>.failed.md（追加式），不参与去重判定；
- 失败任务下一轮可重跑，成功任务的结果文件仍是唯一去重依据。

任务文件格式约定（见 muse-work-hub/tasks/）：
    # 任务：xxx
    - 指派给：deepseek / codex / workbuddy ...
    ## 任务内容
    ...正文...
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .adapters import AdapterRegistry
from .reviewer import parse_verdict_line, render_review_md, review


@dataclass
class Config:
    repo_path: Path
    auto_pull: bool
    auto_commit: bool
    auto_push: bool
    reviewer: str

    @classmethod
    def from_env(cls) -> "Config":
        repo = os.environ.get("HUB_REPO_PATH", "").strip()
        project_dir = Path(__file__).resolve().parent.parent  # agent-hub/
        if repo:
            # 显式指定：绝对路径直接用，相对路径按本项目目录解析
            repo_path = Path(repo)
            if not repo_path.is_absolute():
                repo_path = (project_dir / repo_path).resolve()
        else:
            # 自动探测：兼容两种布局
            #  A) 嵌套（当前）：agent-hub/ 位于 muse-work-hub/ 内 → 父目录即 hub
            #  B) 并列（旧版）：agent-hub/ 与 muse-work-hub/ 同级 → ../muse-work-hub
            candidates = [project_dir.parent, project_dir.parent / "muse-work-hub"]
            repo_path = next(
                (p for p in candidates if (p / "tasks").is_dir()),
                candidates[0],
            )
        # 在 GitHub Actions 里运行时：checkout 已是最新代码 → 默认不 pull；
        # push 凭据由 Actions 的 GITHUB_TOKEN 提供 → 通常显式设 AUTO_PUSH=true。
        in_actions = os.environ.get("GITHUB_ACTIONS", "").lower() == "true"
        pull_env = os.environ.get("AUTO_PULL")
        auto_pull = (
            pull_env.strip().lower() == "true"
            if pull_env is not None and pull_env.strip()
            else not in_actions
        )
        return cls(
            repo_path=repo_path,
            auto_pull=auto_pull,
            auto_commit=os.environ.get("AUTO_COMMIT", "true").lower() == "true",
            auto_push=os.environ.get("AUTO_PUSH", "false").lower() == "true",
            reviewer=os.environ.get("REVIEWER", "doubao").strip().lower(),
        )


@dataclass
class ParsedTask:
    path: Path
    name: str
    assignee: str
    content: str

    @property
    def result_filename(self) -> str:
        return f"{self.path.stem}.result.md"

    @property
    def review_filename(self) -> str:
        return f"{self.path.stem}.review.md"


def parse_task(path: Path) -> ParsedTask:
    text = path.read_text(encoding="utf-8")

    # 指派字段兼容两种写法：「指派给：xxx」与「指派：xxx」（Muse 实际两种都用过）
    m = re.search(r"指派(?:给)?[：:]\s*(\S+)", text)
    assignee = m.group(1).strip() if m else "unassigned"
    # 去掉括号注解与尾随标点，如 "workbuddy（本体执行）" → "workbuddy"
    assignee = re.split(r"[（(]", assignee)[0].strip().strip("，,。；;")

    # 正文优先取 "## 任务内容" 之后的内容，否则取整篇
    body_m = re.search(r"##\s*任务内容\s*\n(.*)", text, re.DOTALL)
    content = body_m.group(1).strip() if body_m else text.strip()
    title_m = re.search(r"^#\s*(.+)$", text, re.MULTILINE)
    name = title_m.group(1).strip() if title_m else path.stem
    return ParsedTask(path=path, name=name, assignee=assignee, content=content)


class Hub:
    def __init__(self, config: Config, registry: AdapterRegistry):
        self.config = config
        self.registry = registry
        self.tasks_dir = config.repo_path / "tasks"
        self.results_dir = config.repo_path / "results"

    def git_pull(self) -> str:
        if not self.config.auto_pull:
            return "skip(auto_pull=false)"
        return self._git("pull", "--ff-only")

    def git_commit(self, message: str) -> str:
        if not self.config.auto_commit:
            return "skip(auto_commit=false)"
        self._git("add", "-A")
        return self._git("commit", "-m", message)

    def git_push(self) -> str:
        if not self.config.auto_push:
            return "skip(auto_push=false)"
        return self._git("push")

    def _git(self, *args: str) -> str:
        try:
            proc = subprocess.run(
                ["git", *args],
                cwd=str(self.config.repo_path),
                capture_output=True,
                text=True,
                timeout=120,
            )
            out = (proc.stdout or proc.stderr or "").strip()
            return f"[git {' '.join(args)}] rc={proc.returncode} {out[:200]}"
        except Exception as exc:  # noqa: BLE001
            return f"[git {' '.join(args)}] 失败: {exc}"

    def scan_tasks(self) -> list[ParsedTask]:
        if not self.tasks_dir.exists():
            return []
        return [parse_task(p) for p in sorted(self.tasks_dir.glob("*.md"))]

    def run_once(self) -> list[dict]:
        """执行一次完整轮询。返回每个任务的处理结果摘要。"""
        pull_msg = self.git_pull()
        print(f"[hub] {pull_msg}")

        self.results_dir.mkdir(parents=True, exist_ok=True)
        summaries: list[dict] = []

        # 同一轮内按任务文件名去重：同一任务绝不处理两次（Actions 形态的幂等约束）
        processed: set[str] = set()
        for task in self.scan_tasks():
            if task.path.stem in processed:
                print(f"[hub] 跳过（本轮已处理）：{task.path.name}")
                continue
            processed.add(task.path.stem)
            summary = self._handle_task(task)
            summaries.append(summary)

        done = [s for s in summaries if s.get("changed")]
        if done:
            # 04 号方案 B 增强项 1：刷新 results/INDEX.md 索引
            self.write_index()
            # 增强项 2：commit message 可扫读（任务名 + VERDICT + 分数；失败任务标 FAILED）
            parts = []
            for s in done:
                if s.get("status") == "failed":
                    parts.append(f"{s['task']}(FAILED)")
                else:
                    parts.append(
                        f"{s['task']}({s.get('verdict', 'REVIEW')} {s.get('total', 0)}/40)"
                    )
            message = f"处理 {len(done)} 个任务：{', '.join(parts)}"
            if len(message) > 180:  # GitHub 提交流友好长度，超出截断
                message = message[:177] + "..."
            # [skip ci] 防止结果回写再次触发 Actions（双保险，workflow 另有 paths 过滤）
            message += " [skip ci]"
            print(f"[hub] {self.git_commit(message)}")
            print(f"[hub] {self.git_push()}")
        else:
            print("[hub] 无新产出，跳过 commit")

        return summaries

    def write_index(self) -> None:
        """生成 results/INDEX.md：全部任务的结果/评审一览（04 号方案 B 增强项 1）。"""
        rows = []
        for review_path in sorted(self.results_dir.glob("*.review.md")):
            task_id = review_path.name[: -len(".review.md")]
            verdict, total = "-", "-"
            head = review_path.read_text(encoding="utf-8").splitlines()
            if head:
                parsed = parse_verdict_line(head[0])
                if parsed:
                    verdict, total = parsed
            # 结果文件：新约定 <id>.result.md 优先；无则兼容旧命名（同前缀的普通 md）
            result_path = self.results_dir / f"{task_id}.result.md"
            if result_path.exists():
                result_ref = f"`{result_path.name}`"
            else:
                legacy = [
                    p.name
                    for p in sorted(self.results_dir.glob("*.md"))
                    if p.name.startswith(task_id)
                    and not p.name.endswith((".result.md", ".review.md"))
                ]
                result_ref = f"`{legacy[0]}`（旧命名）" if legacy else "（缺失）"
            rows.append(f"| {task_id} | {verdict} | {total}/40 | {result_ref} |")
        lines = [
            "# 任务结果索引（自动生成，请勿手改）",
            "",
            "由 agenthub 网关在每轮产出后刷新；结论与总分提取自各评审文件的 VERDICT 行。",
            "",
            "| 任务 | 评审结论 | 总分 | 结果文件 |",
            "|---|---|---|---|",
            *rows,
            "",
        ]
        (self.results_dir / "INDEX.md").write_text("\n".join(lines), encoding="utf-8")

    def _handle_task(self, task: ParsedTask) -> dict:
        result_path = self.results_dir / task.result_filename
        if result_path.exists():
            print(f"[hub] 跳过（结果已存在）：{task.path.name}")
            return {"task": task.name, "status": "skipped", "changed": False}

        # WorkBuddy 本体（会话中的 AI 助手）不走 API：留给 WorkBuddy 在会话里认领处理。
        # 不写结果文件，避免占坑导致该任务以后被跳过。
        if task.assignee.strip().lower() in {"workbuddy", "work-buddy"}:
            print(f"[hub] 留给 WorkBuddy 本体认领（不走 API）：{task.path.name}")
            return {
                "task": task.name,
                "status": "pending_workbuddy",
                "assignee": task.assignee,
                "changed": False,
            }

        adapter = self.registry.get(task.assignee)
        if adapter is None:
            print(f"[hub] 未知指派 '{task.assignee}'，跳过：{task.path.name}")
            return {
                "task": task.name,
                "status": "no_adapter",
                "assignee": task.assignee,
                "changed": False,
            }

        print(f"[hub] 处理 {task.path.name} → {adapter.name}（指派：{task.assignee}）")
        resp = adapter.run(task.content)

        # 失败处理（design/02、03 P0 前置改动）：
        # 不写 results/<task>.result.md（不参与去重 → 下一轮可重跑），
        # 失败留档写到 results/failures/<task>.failed.md（换名存放，追加式）。
        if not resp.ok:
            failure_path = self._record_failure(task, adapter.name, resp.error)
            print(f"[hub] 执行失败，已留档 {failure_path.name}（结果文件未写出，下一轮重跑）")
            return {
                "task": task.name,
                "status": "failed",
                "assignee": task.assignee,
                "model": adapter.name,
                "mode": resp.mode,
                "error": resp.error,
                "changed": True,  # 失败留档也应 commit，便于 Muse/人工看到失败原因
            }

        result_body = (
            f"# {task.name}\n\n"
            f"- 执行模型：{adapter.name}\n"
            f"- 运行模式：{resp.mode}\n"
            f"- 完成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}\n"
            f"- 来源任务：`tasks/{task.path.name}`\n\n"
            "## 产出\n\n"
            f"{resp.text or '（无产出）'}\n"
        )
        if resp.error:
            result_body += f"\n> 提示：{resp.error}\n"
        result_path.write_text(result_body, encoding="utf-8")

        # 评审
        rv = review(self.registry, self.config.reviewer, task.content, resp.text)
        review_path = self.results_dir / task.review_filename
        review_path.write_text(render_review_md(rv, task.name), encoding="utf-8")

        return {
            "task": task.name,
            "status": "done",
            "assignee": task.assignee,
            "model": adapter.name,
            "mode": resp.mode,
            "verdict": rv.get("verdict", "REVIEW"),
            "total": rv.get("total", 0),
            "changed": True,
        }

    def _record_failure(self, task: ParsedTask, model: str, error: str) -> Path:
        """失败留档：追加到 results/failures/<task>.failed.md。

        该文件刻意**不参与去重判定**（去重只看 results/<task>.result.md），
        因此失败任务下一轮仍会被重跑；留档仅用于 Muse/人工排查失败原因。
        """
        failures_dir = self.results_dir / "failures"
        failures_dir.mkdir(parents=True, exist_ok=True)
        failure_path = failures_dir / f"{task.path.stem}.failed.md"
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with failure_path.open("a", encoding="utf-8") as fh:
            fh.write(
                f"- {stamp} · 模型：{model} · 错误：{error or '（无错误信息）'}\n"
            )
        return failure_path
