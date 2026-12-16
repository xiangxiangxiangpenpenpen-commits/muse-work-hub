"""调度核心。

流程：git pull → 扫描 tasks/*.md → 解析"指派给"/"depends_on" → 建 DAG（Kahn 拓扑分批，
缺失依赖单独报错、环依赖全链 skipped）→ 同批并行执行（≤3）→ 结果写入 results/ →
模型评审 → 可选 git commit。

依赖编排（design/02）：下游 prompt 拼接上游产出（8000 字符截断）；上游未完成则下游
本轮跳过、下一轮自然重试；成功节点的结果文件是唯一去重依据。

失败处理（对齐 design/02、03 的 P0 前置改动）：
- 失败不写 results/<task>.result.md（结果文件存在性始终等价于"已成功"）；
- 执行失败留档写到 results/failures/<task>.failed.md（追加式），不参与结果去重；
- 解析失败留档写到 results/failures/<task>.<sha8>.failed.md（内容哈希定名，幂等）；
- 失败任务下一轮可重跑，成功任务的结果文件仍是唯一去重依据。

幂等存储（design/03）：常驻模式下用 SQLite（agent-hub/data/idempotency.db，WAL）
做投递级领取互斥 + 超时回收 + TTL 清理；Actions 模式无持久盘，幂等仍靠 results
存在性 + concurrency group（刻意取舍）。DB 已被 .gitignore 排除，绝不入库。

任务文件格式约定（见 muse-work-hub/tasks/）：
    # 任务：xxx
    - 指派给：deepseek / codex / workbuddy ...
    - depends_on：id-a, id-b        # 可选
    ## 任务内容
    ...正文...
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from .adapters import AdapterRegistry
from .audit import AuditLogger, default_audit_path
from .reviewer import parse_verdict_line, render_review_md, review
from .security import scan_secrets

# 上游产出注入下游 prompt 的总字符上限（design/02 §8 假设：8000 截断 + 注明）
UPSTREAM_CONTEXT_LIMIT = 8000


@lru_cache(maxsize=1)
def _claim_api():
    """复用仓库 tools/claim.py 的锁语义，避免 hub 另写一套过期规则。"""
    path = Path(__file__).resolve().parents[2] / "tools" / "claim.py"
    if not path.is_file():
        raise RuntimeError(f"认领锁实现不存在：{path}")
    spec = importlib.util.spec_from_file_location("_muse_work_hub_claim", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("无法加载认领锁实现")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@dataclass
class Config:
    repo_path: Path
    auto_pull: bool
    auto_commit: bool
    auto_push: bool
    reviewer: str
    idempotency: bool = True  # design/03：SQLite 幂等表（仅常驻模式有效，Actions 无持久盘）
    queue_enabled: bool = False  # design/01：文件队列（仅常驻模式启用；Actions 不走队列）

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
            idempotency=os.environ.get("IDEMPOTENCY_ENABLED", "true").strip().lower() == "true",
            queue_enabled=os.environ.get("QUEUE_ENABLED", "false").strip().lower() == "true",
        )


@dataclass
class ParsedTask:
    path: Path
    name: str
    assignee: str
    content: str
    depends_on: list[str] = field(default_factory=list)  # design/02 §1：可选依赖字段
    task_status: str = "open"
    claimed: bool = False
    claimed_by: str = ""
    claim_status: str = "none"  # none / own / expired（他人活跃锁不会返回）
    claim_expires_at: str = ""

    @property
    def result_filename(self) -> str:
        return f"{self.path.stem}.result.md"

    @property
    def review_filename(self) -> str:
        return f"{self.path.stem}.review.md"


def _front_matter_status(text: str) -> str:
    """只读首个 YAML front-matter 的 status；旧任务/未知值保持可扫描。"""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return "open"
    value = "open"
    for line in lines[1:]:
        if line.strip() == "---":
            return value
        match = re.match(r"^status\s*:\s*(.*?)\s*$", line, re.IGNORECASE)
        if not match:
            continue
        raw = match.group(1).strip()
        # 先去掉行尾注释，再剥离成对引号，兼容 "done" # comment。
        raw = raw.split("#", 1)[0].strip()
        if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in {'"', "'"}:
            raw = raw[1:-1].strip()
        value = raw.lower() or "open"
    # 头部没有闭合时不能误读正文里的 status，按旧任务处理。
    return "open"


def _without_duplicate_front_matter(text: str) -> tuple[str, bool]:
    """元数据搜索忽略首块之后的 front-matter 样块，并报告是否存在。

    正文内容仍由 parse_task 从原文提取；这里只防止后续样块里的指派、依赖等
    字段被误认为调度元数据。普通 --- 分隔线没有已知字段，不会触发。
    """
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return text, False
    first_close = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if first_close is None:
        return text, False

    field_re = re.compile(
        r"^(?:status|assignee|claimed_by|updated_at|estimate|depends_on)\s*:",
        re.IGNORECASE,
    )
    cleaned = list(lines[:first_close + 1])
    duplicate = False
    i = first_close + 1
    while i < len(lines):
        if lines[i].strip() != "---":
            cleaned.append(lines[i])
            i += 1
            continue
        close = next((j for j in range(i + 1, len(lines)) if lines[j].strip() == "---"), None)
        if close is not None and any(field_re.match(line) for line in lines[i + 1:close]):
            duplicate = True
            i = close + 1  # 仅元数据搜索跳过；正文提取仍使用原始 text。
            continue
        cleaned.append(lines[i])
        i += 1
    return "".join(cleaned), duplicate


def parse_task(path: Path) -> ParsedTask:
    text = path.read_text(encoding="utf-8")
    metadata_text, duplicate_front_matter = _without_duplicate_front_matter(text)
    if duplicate_front_matter:
        print(f"[hub] WARNING {path.name}：检测到额外 front-matter 样块，"
              "其字段已忽略，状态只取首块", file=sys.stderr)

    # 指派字段兼容两种写法：「指派给：xxx」与「指派：xxx」（Muse 实际两种都用过）
    m = re.search(r"指派(?:给)?[：:]\s*(\S+)", metadata_text)
    assignee = m.group(1).strip() if m else "unassigned"
    # 去掉括号注解与尾随标点，如 "workbuddy（本体执行）" → "workbuddy"
    assignee = re.split(r"[（(]", assignee)[0].strip().strip("，,。；;")

    # depends_on 可选字段（design/02 §1）：值为任务 stem，逗号分隔；不写 = 无依赖
    dm = re.search(r"depends_on[：:]\s*(.+)", metadata_text, re.IGNORECASE)
    depends_on: list[str] = []
    if dm:
        depends_on = [d.strip() for d in re.split(r"[,，]", dm.group(1)) if d.strip()]

    # 正文优先取 "## 任务内容" 之后的内容，否则取整篇；额外样块仍只是正文。
    body_m = re.search(r"##\s*任务内容\s*\n(.*)", text, re.DOTALL)
    content = body_m.group(1).strip() if body_m else text.strip()
    title_m = re.search(r"^#\s*(.+)$", metadata_text, re.MULTILINE)
    name = title_m.group(1).strip() if title_m else path.stem
    return ParsedTask(path=path, name=name, assignee=assignee, content=content,
                      depends_on=depends_on, task_status=_front_matter_status(text))


class Hub:
    def __init__(self, config: Config, registry: AdapterRegistry):
        self.config = config
        self.registry = registry
        self.tasks_dir = config.repo_path / "tasks"
        self.results_dir = config.repo_path / "results"
        self._store = None  # 幂等表懒加载（design/03：数据库文件在 agent-hub/data/）
        self._audit = None  # 审计日志懒加载（design/06 §4：data/audit.log.jsonl）
        self._queue = None  # 文件队列懒加载（design/01：仅常驻模式启用）

    @property
    def audit(self) -> AuditLogger:
        """结构化审计日志（design/06 §4）：JSONL，白名单字段，不进 git。"""
        if self._audit is None:
            self._audit = AuditLogger(default_audit_path())
        return self._audit

    @property
    def queue(self):
        """文件队列（design/01）：仅 queue_enabled 时创建；Actions 模式恒为 None。

        run_once 不走队列（design/01 §0：Actions 容器内排队无意义）；
        队列由常驻消费循环（main._drain_queue）读取，作为"有活要干"的触发缓冲。
        """
        if self._queue is None and self.config.queue_enabled:
            from .queue import FileQueue, default_queue_dir

            self._queue = FileQueue(default_queue_dir())
        return self._queue

    @property
    def store(self):
        """幂等存储（design/03 §2）：agent-hub/data/idempotency.db，懒加载。

        IDEMPOTENCY_ENABLED=false 时返回 None（跳过幂等表，仅靠 results 存在性）。
        """
        if self._store is None and self.config.idempotency:
            from .idempotency import IdempotencyStore

            db_path = Path(__file__).resolve().parent.parent / "data" / "idempotency.db"
            self._store = IdempotencyStore(db_path)
        return self._store

    def git_pull(self) -> str:
        if not self.config.auto_pull:
            return "skip(auto_pull=false)"
        return self._git("pull", "--ff-only")

    def git_commit(self, message: str) -> str:
        if not self.config.auto_commit:
            return "skip(auto_commit=false)"
        self._git("add", "-A")
        # 密钥特征扫描（design/06 §5 R4）：提交前扫描暂存区，命中即拒绝提交
        rc, staged = self._git_run("diff", "--cached")
        hits = scan_secrets(staged)
        if rc == 0 and hits:
            self._git("reset")  # 撤销暂存，防止密钥入库
            msg = f"[security] 暂存区检出疑似密钥特征串（{', '.join(hits)}），已拒绝提交"
            print(f"[hub] {msg}")
            return msg
        return self._git("commit", "-m", message)

    def git_push(self) -> str:
        if not self.config.auto_push:
            return "skip(auto_push=false)"
        return self._git("push")

    def _git_run(self, *args: str) -> tuple[int, str]:
        """执行 git 命令，返回 (返回码, 完整输出)（供密钥扫描等需要全文的场景）。"""
        try:
            proc = subprocess.run(
                ["git", *args],
                cwd=str(self.config.repo_path),
                capture_output=True,
                text=True,
                timeout=120,
            )
            return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
        except Exception:  # noqa: BLE001
            return -1, ""

    def _git(self, *args: str) -> str:
        rc, out = self._git_run(*args)
        out = out.strip()
        return f"[git {' '.join(args)}] rc={rc} {out[:200]}"

    def scan_tasks(self, worker: str | None = None) -> list[ParsedTask]:
        """扫描可派发任务；他人活跃锁跳过，自己的锁/过期锁/无锁正常。

        worker 缺省时读 HUB_WORKER。身份未配置时所有活跃锁都按他人处理，
        宁可少派也不重复执行。锁文件只读，绝不在扫描阶段创建、续期或删除。
        """
        if not self.tasks_dir.exists():
            return []
        current_worker = (os.environ.get("HUB_WORKER", "") if worker is None else worker).strip().lower()
        # v0.2 遗留修复第 3 项：坏任务文件（编码错误/读取失败/解析异常）只跳过自己，
        # 不再因为一个文件让整轮 poll 退出；留审计 task_skipped + 内容哈希失败留档。
        tasks: list[ParsedTask] = []
        for path in sorted(self.tasks_dir.glob("*.md")):
            try:
                task = parse_task(path)
            except Exception as exc:  # noqa: BLE001 - 单文件坏掉不能拖垮整轮
                detail = f"任务文件解析失败（已跳过）：{exc}"
                print(f"[hub] ERROR {path.name}：{detail}")
                try:
                    archive_path = self._archive_parse_failure(path, exc)
                except Exception as archive_exc:  # 留档失败同样不能拖垮整轮
                    print(f"[hub] WARNING {path.name}：解析失败留档未写入：{archive_exc}")
                else:
                    if archive_path is not None:
                        print(f"[hub] 解析失败已留档：{archive_path.name}")
                        try:
                            self.audit.log(
                                "parse_failure_archive", task_id=path.stem,
                                detail=f"留档文件：{archive_path.name}",
                            )
                        except Exception:  # noqa: BLE001 - 审计失败不影响主流程
                            pass
                try:
                    self.audit.log("task_skipped", task_id=path.stem, detail=detail)
                except Exception:  # noqa: BLE001 - 审计失败也不能影响主流程
                    pass
                continue

            if task.task_status in {"done", "cancelled"}:
                detail = f"任务 front-matter 状态为 {task.task_status}（已跳过）"
                print(f"[hub] 跳过（{detail}）：{path.name}")
                try:
                    self._audit_log("task_skipped", task, detail=detail)
                except Exception:
                    pass
                continue

            lock_path = self.tasks_dir / f"{path.stem}.claim.json"
            if not lock_path.exists():
                tasks.append(task)
                continue
            try:
                api = _claim_api()
                claim = api.read_claim(lock_path)
                if claim is None:  # exists() 后被 release 的正常竞态，按无锁处理。
                    tasks.append(task)
                    continue
                active = bool(api.is_active(claim))
            except Exception as exc:  # 锁状态无法确认时 fail closed，避免重复派发。
                task.claim_status = "invalid"
                detail = f"认领锁无法确认（已安全跳过）：{exc}"
                print(f"[hub] ERROR {path.name}：{detail}")
                try:
                    self._audit_log("task_skipped", task, detail=detail)
                except Exception:
                    pass
                continue

            task.claimed = active
            task.claimed_by = str(claim.get("worker", "")).strip()
            task.claim_expires_at = str(claim.get("expires_at", ""))
            if active:
                holder = task.claimed_by.lower()
                if not current_worker or holder != current_worker:
                    task.claim_status = "claimed"
                    detail = f"他人活跃认领：worker={task.claimed_by or '未知'}，expires={task.claim_expires_at}"
                    print(f"[hub] 跳过（{detail}）：{path.name}")
                    try:
                        self._audit_log("task_skipped", task, detail=detail)
                    except Exception:
                        pass
                    continue
                task.claim_status = "own"
            else:
                task.claim_status = "expired"
            tasks.append(task)
        return tasks

    def run_once(self, max_concurrent: int = 3) -> list[dict]:
        """执行一次完整轮询。返回每个任务的处理结果摘要。

        编排（design/02）：先建 DAG（缺失依赖单独报错）→ Kahn 拓扑分批 →
        同批并行执行（≤max_concurrent）→ 环依赖报错全链 skipped。
        """
        pull_msg = self.git_pull()
        print(f"[hub] {pull_msg}")

        self.results_dir.mkdir(parents=True, exist_ok=True)

        # 幂等表维护（design/03 §3、§5）：每轮开始顺手回收超时 claimed + TTL/上限清理
        delivery_id = f"poll-{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
        if self.store is not None:
            reclaimed = self.store.reclaim_stale()
            if reclaimed:
                print(f"[hub] 幂等表：回收 {reclaimed} 条超时 claimed（→failed，可重试）")
            removed = self.store.cleanup()
            if removed:
                print(f"[hub] 幂等表：清理 {removed} 条过期记录")

        tasks = self.scan_tasks()
        dag, batches, cycles, missing = self.build_dag(tasks)

        summaries: list[dict] = []

        # 依赖缺失（design/02 §2）：单独报错，不进环检测，本轮 skipped，不写结果文件
        for bad_task, bad_deps in sorted(missing.items()):
            print(f"[hub] ERROR 依赖缺失，无法调度：{bad_task}")
            print(f"[hub]       引用了不存在的 task id：{', '.join(bad_deps)}")
            print("[hub]       处理方式：本轮 skipped；请修正 depends_on 或补投缺失任务后 push 重新触发。")
            summaries.append({
                "task": bad_task, "status": "skipped_missing",
                "detail": f"依赖缺失: {', '.join(bad_deps)}", "changed": False,
            })

        # 循环依赖（design/02 §4）：报错列出环路径，全链 skipped，不写结果文件
        for cycle in cycles:
            print(f"[hub] ERROR 循环依赖，涉及 {len(cycle) - 1} 个任务，无法调度：")
            print("[hub]       环路径：" + " → ".join(cycle))
            print("[hub]       处理方式：本轮全部标记 skipped；请修改任务文件中的 depends_on 后 push 重新触发。")
            for node in cycle[:-1]:
                summaries.append({"task": node, "status": "skipped_cycle", "changed": False})

        # Kahn 分批执行（design/02 §3）：同批无依赖可并行，失败只重跑失败节点
        summaries.extend(
            self.execute_dag(tasks, batches, max_concurrent=max_concurrent,
                             delivery_id=delivery_id)
        )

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
            push_msg = self.git_push()
            print(f"[hub] {push_msg}")
            # 审计（design/06 §4）：push_result 事件（detail 只含 git 摘要，无密钥）
            self.audit.log("push_result", delivery_id=delivery_id, detail=push_msg)
        else:
            print("[hub] 无新产出，跳过 commit")

        return summaries

    def build_dag(
        self, tasks: list[ParsedTask]
    ) -> tuple[dict[str, set[str]], list[list[str]], list[list[str]], dict[str, list[str]]]:
        """构建 DAG 并做 Kahn 拓扑排序（design/02 §2–§4）。

        返回 (dag, batches, cycles, missing)：
        - dag: 通过存在性校验的 task_id -> 依赖集合；
        - batches: Kahn 分批结果，每批内无依赖可并行（保持稳定顺序便于测试）；
        - cycles: 环路径列表（每条形如 [a, b, c, a]，首尾相同）；
        - missing: {task_id: [不存在的依赖 id, ...]} —— 单独报"依赖缺失"，不误判成环。
        """
        ids = {t.path.stem for t in tasks}
        dag: dict[str, set[str]] = {}
        missing: dict[str, list[str]] = {}
        for t in tasks:
            deps = {d for d in t.depends_on if d}
            bad = sorted(d for d in deps if d not in ids)
            if bad:
                missing[t.path.stem] = bad  # 摘出，不参与拓扑排序
            else:
                dag[t.path.stem] = deps

        # Kahn：indegree = 依赖数；每轮弹出全部零入度节点为一批（同批可并行）
        indegree = {node: len(deps) for node, deps in dag.items()}
        dependents: dict[str, list[str]] = {}
        for node, deps in dag.items():
            for d in deps:
                dependents.setdefault(d, []).append(node)
        ready = sorted(n for n, deg in indegree.items() if deg == 0)
        order: list[str] = []
        batches: list[list[str]] = []
        while ready:
            batch = list(ready)
            batches.append(batch)
            order.extend(batch)
            nxt: list[str] = []
            for x in batch:
                for y in dependents.get(x, []):
                    indegree[y] -= 1
                    if indegree[y] == 0:
                        nxt.append(y)
            ready = sorted(nxt)

        # 剩余节点 = 环上节点；沿依赖边 DFS 还原闭环路径（design/02 §4）
        cycles: list[list[str]] = []
        remaining = sorted(n for n in dag if n not in set(order))
        visited: set[str] = set()
        for start in remaining:
            if start in visited:
                continue
            path: list[str] = []
            seen: set[str] = set()
            node: str | None = start
            while node is not None and node in dag and node not in seen:
                seen.add(node)
                path.append(node)
                node = sorted(dag[node])[0] if dag[node] else None
            if node is not None and node in seen:
                idx = path.index(node)
                cycles.append(path[idx:] + [node])
            visited |= seen

        return dag, batches, cycles, missing

    def execute_dag(
        self, tasks: list[ParsedTask], batches: list[list[str]],
        max_concurrent: int = 3, delivery_id: str = "",
    ) -> list[dict]:
        """按拓扑批次执行任务（design/02 §3、§5）。

        - 同批内并发执行（线程池，上限 max_concurrent，默认 3：IO 密集 + 保护 API 限速）；
        - 上游未完成（失败/留给本体/无适配器）→ 下游本轮 skipped_by_dependency，不写结果文件，
          下一轮自然重试（轮询容错）；
        - 成功节点结果文件存在 → 下一轮被 _handle_task 复用跳过，失败节点无结果文件 → 只重跑失败节点；
        - delivery_id 透传给幂等表（design/03，空串表示不启用投递级幂等）。
        """
        task_map = {t.path.stem: t for t in tasks}
        summaries: list[dict] = []
        completed: set[str] = set()  # 本轮已成功（done 或复用跳过）
        failed: set[str] = set()

        for batch in batches:
            runnable: list[ParsedTask] = []
            for node in batch:
                task = task_map[node]
                not_done = [d for d in task.depends_on if d not in completed]
                if not_done:
                    failed_deps = [d for d in not_done if d in failed]
                    reason = (
                        f"上游失败: {', '.join(failed_deps)}"
                        if failed_deps
                        else f"上游未完成: {', '.join(not_done)}"
                    )
                    print(f"[hub] 跳过（依赖未就绪）：{task.path.name}（{reason}）")
                    summaries.append({
                        "task": task.name, "status": "skipped_by_dependency",
                        "detail": reason, "changed": False,
                    })
                    failed.add(node)  # 视为本轮未完成，其下游同样不跑
                    continue
                runnable.append(task)

            if not runnable:
                continue
            workers = max(1, min(max_concurrent, len(runnable)))
            if workers > 1:
                print(f"[hub] 并行执行 {len(runnable)} 个任务（并发上限 {workers}）")
            with ThreadPoolExecutor(max_workers=workers) as pool:
                results = list(pool.map(lambda t: self._handle_task(t, delivery_id), runnable))
            for task, s in zip(runnable, results):
                if s.get("status") in {"done", "skipped"}:
                    completed.add(task.path.stem)
                elif s.get("status") == "failed":
                    failed.add(task.path.stem)
                summaries.append(s)

        return summaries

    def _upstream_context(self, deps: list[str]) -> str:
        """拼接上游产出供下游 prompt 引用（design/02 §8 假设，总量 8000 字符截断）。"""
        parts: list[str] = []
        total = 0
        for dep in deps:
            path = self.results_dir / f"{dep}.result.md"
            if not path.exists():
                continue
            text = path.read_text(encoding="utf-8")
            head = f"===== 上游任务 {dep} 的产出 =====\n"
            allow = UPSTREAM_CONTEXT_LIMIT - total
            if allow <= 0:
                parts.append(f"{head}（已超出注入上限，截断省略）")
                break
            chunk = text if len(text) <= allow else text[:allow] + "…（截断）"
            parts.append(head + chunk)
            total += len(chunk)
        return "\n\n".join(parts)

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

    def _handle_task(self, task: ParsedTask, delivery_id: str = "") -> dict:
        started = datetime.now()
        result_path = self.results_dir / task.result_filename
        if result_path.exists():
            print(f"[hub] 跳过（结果已存在）：{task.path.name}")
            self._audit_log("task_skipped", task, detail="结果文件已存在（去重）",
                            delivery_id=delivery_id)
            return {"task": task.name, "status": "skipped", "changed": False}

        # WorkBuddy 本体（会话中的 AI 助手）不走 API：留给 WorkBuddy 在会话里认领处理。
        # 不写结果文件，避免占坑导致该任务以后被跳过。
        if task.assignee.strip().lower() in {"workbuddy", "work-buddy"}:
            print(f"[hub] 留给 WorkBuddy 本体认领（不走 API）：{task.path.name}")
            self._audit_log("task_claimed", task, adapter="workbuddy", mode="local",
                            detail="留给 WorkBuddy 本体认领", delivery_id=delivery_id)
            return {
                "task": task.name,
                "status": "pending_workbuddy",
                "assignee": task.assignee,
                "changed": False,
            }

        adapter = self.registry.get(task.assignee)
        if adapter is None:
            print(f"[hub] 未知指派 '{task.assignee}'，跳过：{task.path.name}")
            self._audit_log("task_skipped", task, detail=f"未知指派 '{task.assignee}'",
                            delivery_id=delivery_id)
            return {
                "task": task.name,
                "status": "no_adapter",
                "assignee": task.assignee,
                "changed": False,
            }

        # 投递级幂等（design/03 §6 判定顺序）：results 检查（上）→ 幂等表领取（此）
        # → 执行 → done/failed。领取失败 = 同一投递内另一执行体正在跑。
        store = self.store if delivery_id else None
        if store is not None and not store.try_claim(delivery_id, task.path.stem):
            print(f"[hub] 跳过（已被同投递领取）：{task.path.name}")
            self._audit_log("task_skipped", task, detail="幂等表显示该任务已被领取",
                            delivery_id=delivery_id)
            return {
                "task": task.name, "status": "skipped_claimed",
                "detail": "幂等表显示该任务已被领取", "changed": False,
            }

        print(f"[hub] 处理 {task.path.name} → {adapter.name}（指派：{task.assignee}）")
        self._audit_log("task_claimed", task, adapter=adapter.name,
                        delivery_id=delivery_id,
                        attempt=store.get_attempt(delivery_id, task.path.stem) if store else None)
        # 下游任务可引用上游产出（design/02 §8：正文 + 上游 result，8000 字符截断）
        prompt_content = task.content
        if task.depends_on:
            ctx = self._upstream_context(task.depends_on)
            if ctx:
                prompt_content = f"{task.content}\n\n{ctx}"

        # 心跳（design/03 §3）：长任务期间定期刷新 claimed 的 updated_at，防超时误回收
        stop_beat = None
        if store is not None:
            import threading

            stop_beat = threading.Event()

            def _beat() -> None:
                while not stop_beat.wait(60):  # 60s 一次，远小于 600s 回收线
                    store.heartbeat(delivery_id, task.path.stem)

            threading.Thread(target=_beat, daemon=True).start()

        try:
            resp = adapter.run(prompt_content)
        finally:
            if stop_beat is not None:
                stop_beat.set()

        # 失败处理（design/02、03 P0 前置改动）：
        # 不写 results/<task>.result.md（不参与去重 → 下一轮可重跑），
        # 失败留档写到 results/failures/<task>.failed.md（换名存放，追加式）。
        if not resp.ok:
            if store is not None:
                store.mark_failed(delivery_id, task.path.stem)
            failure_path = self._record_failure(task, adapter.name, resp.error)
            print(f"[hub] 执行失败，已留档 {failure_path.name}（结果文件未写出，下一轮重跑）")
            self._audit_log("task_failed", task, adapter=adapter.name, mode=resp.mode,
                            detail=f"执行失败：{resp.error}", delivery_id=delivery_id,
                            attempt=store.get_attempt(delivery_id, task.path.stem) if store else None,
                            duration_ms=self._elapsed_ms(started))
            return {
                "task": task.name,
                "status": "failed",
                "assignee": task.assignee,
                "model": adapter.name,
                "mode": resp.mode,
                "error": resp.error,
                "changed": True,  # 失败留档也应 commit，便于 Muse/人工看到失败原因
            }

        if store is not None:
            store.mark_done(delivery_id, task.path.stem)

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

        # 审计（design/06 §4）：task_done + review_done（schema 字段，无任何正文/密钥）
        self._audit_log("task_done", task, adapter=adapter.name, mode=resp.mode,
                        verdict=rv.get("verdict"), total=rv.get("total"),
                        delivery_id=delivery_id,
                        attempt=store.get_attempt(delivery_id, task.path.stem) if store else None,
                        duration_ms=self._elapsed_ms(started))
        self._audit_log("review_done", task, adapter=rv.get("reviewer"), mode=rv.get("mode"),
                        verdict=rv.get("verdict"), total=rv.get("total"),
                        delivery_id=delivery_id)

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

    def _audit_log(self, event: str, task: ParsedTask, **fields) -> None:
        """审计日志便捷封装：统一带上 task_id / assignee（design/06 §4 schema）。"""
        self.audit.log(event, task_id=task.path.stem,
                       assignee=task.assignee.strip().lower(), **fields)

    @staticmethod
    def _elapsed_ms(started: datetime) -> int:
        return int((datetime.now() - started).total_seconds() * 1000)

    def _archive_parse_failure(self, path: Path, error: Exception) -> Path | None:
        """按原文字节哈希留档解析失败；已存在时返回 None，不写文件、不审计。"""
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        failures_dir = self.results_dir / "failures"
        archive_path = failures_dir / f"{path.stem}.{digest[:8]}.failed.md"
        if archive_path.exists():
            return None

        try:
            relative_path = path.relative_to(self.config.repo_path).as_posix()
        except ValueError:
            relative_path = path.name
        original = raw.decode("utf-8", errors="backslashreplace")
        local_stamp = datetime.now().astimezone()
        stamp = local_stamp.isoformat(timespec="seconds")
        utc_stamp = local_stamp.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        archive_text = (
            "# 任务解析失败留档\n\n"
            f"- 任务路径：`{relative_path}`\n"
            f"- 留档时间：{stamp}\n"
            f"- 留档时间(UTC)：{utc_stamp}\n"
            f"- 原文件 SHA-256：`{digest}`\n"
            f"- 解析错误：{type(error).__name__}: {error}\n\n"
            "## 原始文件内容\n\n"
            "以下按 UTF-8 展示；无法解码的字节使用 `\\xNN` 转义，哈希按原始字节计算。\n\n"
            f"{original}{'' if original.endswith(chr(10)) else chr(10)}"
        )
        failures_dir.mkdir(parents=True, exist_ok=True)
        try:
            # 独占创建避免并发扫描互相覆盖；竞态下已有人建好即视为幂等成功。
            with archive_path.open("x", encoding="utf-8", newline="") as fh:
                fh.write(archive_text)
        except FileExistsError:
            return None
        return archive_path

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
