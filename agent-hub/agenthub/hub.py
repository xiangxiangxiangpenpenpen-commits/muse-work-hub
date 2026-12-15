"""调度核心。

流程：git pull → 扫描 tasks/*.md → 解析"指派给"字段 → 分发给对应适配器 →
结果写入 results/ → 模型评审 → 可选 git commit。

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
from .reviewer import render_review_md, review


@dataclass
class Config:
    repo_path: Path
    auto_pull: bool
    auto_commit: bool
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
        return cls(
            repo_path=repo_path,
            auto_pull=os.environ.get("AUTO_PULL", "true").lower() == "true",
            auto_commit=os.environ.get("AUTO_COMMIT", "true").lower() == "true",
            reviewer=os.environ.get("REVIEWER", "codex").strip().lower(),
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
    m = re.search(r"指派给[：:]\s*(\S+)", text)
    assignee = m.group(1).strip() if m else "unassigned"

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

        for task in self.scan_tasks():
            summary = self._handle_task(task)
            summaries.append(summary)

        done_count = sum(1 for s in summaries if s.get("changed"))
        if done_count:
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
            message = f"完成 {done_count} 个任务：{stamp}"
            print(f"[hub] {self.git_commit(message)}")
        else:
            print("[hub] 无新产出，跳过 commit")

        return summaries

    def _handle_task(self, task: ParsedTask) -> dict:
        result_path = self.results_dir / task.result_filename
        if result_path.exists():
            print(f"[hub] 跳过（结果已存在）：{task.path.name}")
            return {"task": task.name, "status": "skipped", "changed": False}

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

        result_body = (
            f"# {task.name}\n\n"
            f"- 执行模型：{adapter.name}\n"
            f"- 运行模式：{resp.mode}\n"
            f"- 完成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}\n"
            f"- 来源任务：`tasks/{task.path.name}`\n\n"
            "## 产出\n\n"
            f"{resp.text}\n"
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
            "changed": True,
        }
