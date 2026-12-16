#!/usr/bin/env python3
"""muse-work-hub 仓库一致性体检器（只读、离线、标准库）。

默认检查当前仓库，不修改任何文件：
    python3 tools/repo_doctor.py
    python3 tools/repo_doctor.py --selftest

退出码：0 = 无确定问题；1 = 有确定问题或自测失败；2 = 工具执行异常。
“需 Muse 判断”包含待回写、待独立评审、旧命名等，不使 CI 失败。
密钥检查只报告规则名、文件和行号，绝不输出匹配内容。
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote

# 复用看板模块时也不写 __pycache__，保证真实仓库体检不产生任何仓库内文件。
sys.dont_write_bytecode = True

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
SUPPORTED_ASSIGNEES = {
    "doubao", "豆包", "ark", "workbuddy", "work-buddy", "codex", "openai",
    "antigravity", "muse", "deepseek", "deepseek-harness", "unassigned",
}
SECRET_RULES = {
    "GITHUB_FINE_GRAINED_PAT": re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    "GITHUB_CLASSIC_OR_OAUTH_TOKEN": re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}"),
    "OPENAI_STYLE_KEY": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    "AWS_ACCESS_KEY_ID": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "PRIVATE_KEY_BLOCK": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
}
MARKDOWN_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
INLINE_PATH_RE = re.compile(r"`((?:tasks|results|docs|tools|agent-hub|scripts|design|\.github)/[^`\n]+)`")
KNOWN_SUFFIXES = (".md", ".py", ".html", ".yml", ".yaml", ".json", ".cmd", ".txt", ".example")


@dataclass(frozen=True)
class Issue:
    severity: str  # ERROR=确定问题；MUSE=需 Muse 判断；LIMIT=工具限制
    code: str
    path: str
    message: str
    line: int = 0

    def render(self) -> str:
        where = f"{self.path}:{self.line}" if self.line else self.path
        return f"[{self.code}] {where} — {self.message}"


def load_board(root: Path):
    spec = importlib.util.spec_from_file_location(f"status_board_for_doctor_{id(root)}", Path(__file__).with_name("status_board.py"))
    if spec is None or spec.loader is None:
        raise RuntimeError("无法加载 tools/status_board.py")
    board = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(board)
    board.ROOT = root
    board.TASKS_DIR = root / "tasks"
    board.RESULTS_DIR = root / "results"
    board.INDEX_FILE = root / "results" / "INDEX.md"
    board.OUT_FILE = root / "status.html"
    board.SELFTEST_SRC = root / "agent-hub" / "agenthub" / "main.py"
    return board


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def first_line_verdict(line: str):
    verdict = re.search(r"VERDICT[:：]\s*\**\s*(PASS|FAIL|REJECT|REVIEW)", line, re.I)
    score = re.search(r"(\d+)\s*/\s*40", line)
    return (verdict.group(1).upper() if verdict else "", int(score.group(1)) if score else None)


def index_review_cell(cell: str) -> tuple[str, int | None]:
    if cell.strip() in ("—", "-", ""):
        return "", None
    verdict = re.search(r"\b(PASS|FAIL|REJECT|REVIEW)\b", cell, re.I)
    score = re.search(r"(\d+)\s*/\s*40", cell)
    return (verdict.group(1).upper() if verdict else "", int(score.group(1)) if score else None)


class Doctor:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.board = load_board(self.root)
        self.issues: list[Issue] = []
        self.tasks: list[dict] = []
        self.task_map: dict[str, dict] = {}

    def add(self, severity: str, code: str, path: str | Path, message: str, line: int = 0) -> None:
        path_text = str(path)
        try:
            path_text = Path(path).resolve().relative_to(self.root).as_posix()
        except (ValueError, OSError):
            pass
        self.issues.append(Issue(severity, code, path_text, message, line))

    def audit(self) -> list[Issue]:
        self.issues = []
        self.tasks = self.board.collect_tasks()
        self.task_map = {task["stem"]: task for task in self.tasks}
        self._check_tasks()
        self._check_result_naming()
        self._check_reviews()
        self._check_index()
        self._check_links()
        self._check_secrets()
        order = {"ERROR": 0, "MUSE": 1, "LIMIT": 2}
        return sorted(self.issues, key=lambda i: (order.get(i.severity, 9), i.path, i.code, i.line))

    def _check_tasks(self) -> None:
        for path in sorted((self.root / "tasks").glob("*.md")):
            text = read(path)
            task = self.task_map.get(path.stem)
            if task is None:
                self.add("ERROR", "TASK_PARSE", path, "任务未能纳入看板解析")
                continue
            if not re.search(r"^#\s*任务[：:]\s*\S+", text, re.M):
                self.add("ERROR", "TASK_TITLE", path, "缺少“# 任务：…”标题")
            if task["assignee"].strip().lower() not in SUPPORTED_ASSIGNEES:
                self.add("ERROR", "TASK_ASSIGNEE", path, f"不受支持的指派人：{task['assignee']!r}")
            if task["cancelled"]:
                continue
            if not task["result"]:
                severity = "ERROR" if task["header_status"] == "done" else "MUSE"
                self.add(severity, "TASK_PENDING" if severity == "MUSE" else "TASK_RESULT_MISSING",
                         path, "任务尚无结果文件" if severity == "MUSE" else "状态头为 done，但结果文件缺失")
            elif not task["review_file"]:
                severity = "ERROR" if task["header_status"] == "done" else "MUSE"
                self.add(severity, "TASK_REVIEW_MISSING", path,
                         "结果已存在但缺评审；状态头为 done，需补齐" if severity == "ERROR" else "结果已存在，等待评审回写")
            if task["status_key"] == "structure" and "任务名" in task["reason"]:
                self.add("ERROR", "TASK_NAME_MISMATCH", task["result"], task["reason"])
            if task["result"]:
                canonical = f"{task['stem']}.result.md"
                if Path(task["result"]).name != canonical and task["result"] not in task["explicit_results"]:
                    self.add("MUSE", "LEGACY_RESULT", task["result"], f"使用旧命名回退，对应任务 {task['stem']}")

    def _check_result_naming(self) -> None:
        selected_results = {task["result"] for task in self.tasks if task["result"]}
        selected_reviews = {task["review_file"] for task in self.tasks if task["review_file"]}
        for path in sorted((self.root / "results").glob("*.result.md")):
            relative = path.relative_to(self.root).as_posix()
            if relative in selected_results:
                continue
            stem = path.name[:-len(".result.md")]
            if self.board.is_placeholder_text(read(path)) and (self.root / "tasks" / f"{stem}.md").is_file():
                self.add("MUSE", "PLACEHOLDER_TOMBSTONE", path, "作废占位被真实别名结果遮蔽，保留用于旧网关防重消费")
            else:
                self.add("ERROR", "ORPHAN_RESULT", path, "结果未被任何任务或显式交付路径认领")
        for path in sorted((self.root / "results").glob("*.review.md")):
            relative = path.relative_to(self.root).as_posix()
            if relative in selected_reviews:
                continue
            stem = path.name[:-len(".review.md")]
            if self.board.is_placeholder_text(read(path)) and (self.root / "tasks" / f"{stem}.md").is_file():
                self.add("MUSE", "PLACEHOLDER_TOMBSTONE", path, "作废占位评审，保留用于说明与防重消费")
            else:
                self.add("ERROR", "ORPHAN_REVIEW", path, "评审未与本任务选中的结果文件配对")

    def _check_reviews(self) -> None:
        for path in sorted((self.root / "results").glob("*.review.md")):
            text = read(path)
            lines = text.splitlines()
            first = lines[0] if lines else ""
            verdict, score = first_line_verdict(first)
            if not verdict:
                later = self.board.parse_review(path)
                code = "REVIEW_FIRST_LINE" if later["self"]["verdict"] or later["independent"]["verdict"] else "REVIEW_MISSING_VERDICT"
                self.add("ERROR", code, path, "首行缺 VERDICT" if code == "REVIEW_FIRST_LINE" else "评审缺 VERDICT", 1)
            if score is None:
                self.add("ERROR", "REVIEW_SCORE_MISSING", path, "首行缺 0–40 总分", 1)
            elif not 0 <= score <= 40:
                self.add("ERROR", "REVIEW_SCORE_RANGE", path, "总分超出 0–40", 1)
            if verdict == "PASS" and score is not None and score < 24:
                self.add("ERROR", "REVIEW_SCORE_CONFLICT", path, f"PASS 与 {score}/40（<24）冲突", 1)
            if verdict in ("FAIL", "REJECT") and score is not None and score >= 24:
                self.add("MUSE", "REVIEW_QUALITATIVE_FAIL", path, f"{verdict} 但总分 {score}/40 ≥24，需确认是否有非分数否决项", 1)
            reviewer = self.board.reviewer_kind(first)
            if not reviewer:
                self.add("ERROR", "REVIEWER_MISSING", path, "首行未标注 self / Muse / 第三方或可识别的旧评审署名", 1)
            parsed = self.board.parse_review(path)
            placeholder = self.board.is_placeholder_text(text)
            if parsed["fallback"] and not placeholder:
                self.add("MUSE", "REVIEW_FALLBACK", path, "none/fallback 不计完成，等待独立评审")
            elif not placeholder and not parsed["independent"]["verdict"]:
                self.add("MUSE", "REVIEW_PENDING_INDEPENDENT", path, "目前只有自评或评审未署名，不能计完成")
            independent = parsed["independent"]
            if independent["verdict"] and independent["reviewer"] not in ("Muse", "第三方"):
                self.add("ERROR", "INDEPENDENT_REVIEWER", path, "独立评审必须署名 Muse / 第三方")

    def _expected_index_rows(self) -> list[dict]:
        return self.tasks + self.board.orphan_rows(self.tasks)

    def _check_index(self) -> None:
        path = self.root / "results" / "INDEX.md"
        text = read(path)
        if not text:
            self.add("ERROR", "INDEX_MISSING_FILE", path, "结果索引缺失或不可读")
            return
        main = text.split("## 作废占位", 1)[0]
        lines = main.splitlines()
        header = "| 任务 | 完成判定 | 自评 | 独立评审 | 结果文件 |"
        if header not in lines:
            self.add("ERROR", "INDEX_FORMAT", path, "不是评审闸门要求的五列双评审格式")
            return
        actual: dict[str, list[str]] = {}
        for line in lines:
            if not line.startswith("|") or "---" in line:
                continue
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) != 5 or cells[0] in ("任务", ""):
                continue
            if cells[0] in actual:
                self.add("ERROR", "INDEX_DUPLICATE", path, f"任务重复：{cells[0]}")
            actual[cells[0]] = cells
        expected = self._expected_index_rows()
        expected_names = set()
        for task in expected:
            stem = task["stem"]
            expected_names.add(stem)
            cells = actual.get(stem)
            if cells is None:
                self.add("ERROR", "INDEX_MISSING", path, f"索引漏任务：{stem}")
                continue
            if cells[1] != task["status"]:
                self.add("ERROR", "INDEX_STATUS", path, f"{stem}：INDEX 为 {cells[1]!r}，评审文件判定为 {task['status']!r}")
            for column, key in ((2, "self_review"), (3, "independent_review")):
                verdict, score = index_review_cell(cells[column])
                review = task[key]
                if verdict != review["verdict"] or score != review["score"]:
                    self.add("ERROR", "INDEX_REVIEW", path,
                             f"{stem} 第 {column + 1} 列与评审文件不一致：INDEX {cells[column]!r}，应为 {self.board.review_text(review)!r}")
            expected_result = Path(task["result"]).name if task["result"] else "（缺失）"
            actual_result = cells[4].strip("`")
            if actual_result != expected_result:
                self.add("ERROR", "INDEX_RESULT", path, f"{stem}：结果文件应为 {expected_result}，INDEX 为 {actual_result}")
        for extra in sorted(set(actual) - expected_names):
            self.add("ERROR", "INDEX_EXTRA", path, f"索引多出无对应任务 / 结果的行：{extra}")
        for record in self.board.placeholder_records():
            row = f"| {record['stem']} | 占位作废、未完成 | — | — | `{Path(record['result']).name}` |"
            if row not in text:
                self.add("ERROR", "INDEX_PLACEHOLDER", path, f"作废占位附表缺项：{record['stem']}")

    def _link_files(self) -> list[Path]:
        candidates = [self.root / "README.md", self.root / "docs" / "PLATFORM_GUIDE.md"]
        candidates.extend(sorted((self.root / "results").glob("*.md")))
        return [path for path in candidates if path.is_file()]

    def _check_link_target(self, source: Path, target: str, line: int, inline: bool = False) -> None:
        severity = "MUSE" if inline else "ERROR"
        missing_code = "INLINE_REFERENCE_MISSING" if inline else "LINK_MISSING"
        escape_code = "INLINE_REFERENCE_ESCAPE" if inline else "LINK_ESCAPE"
        target = target.strip().strip("<>")
        if not target or target.startswith(("#", "/", "mailto:", "data:")) or re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", target):
            return
        target = unquote(target.split("#", 1)[0].split("?", 1)[0])
        target = re.sub(r":\d+(?:-\d+)?$", "", target)
        if not target or any(token in target for token in ("<", ">", "*", "{", "}", "$")) or " " in target:
            return
        if not target.endswith(KNOWN_SUFFIXES):
            return
        root_candidate = (self.root / target).resolve()
        local_candidate = (source.parent / target).resolve()
        try:
            root_candidate.relative_to(self.root)
            local_candidate.relative_to(self.root)
        except ValueError:
            self.add(severity, escape_code, source, f"相对引用越出仓库：{target}", line)
            return
        if not root_candidate.exists() and not local_candidate.exists():
            self.add(severity, missing_code, source,
                     f"反引号路径不存在（可能是示例或运行时文件）：{target}" if inline else f"相对链接不存在：{target}", line)

    def _check_links(self) -> None:
        for source in self._link_files():
            for number, line in enumerate(read(source).splitlines(), 1):
                for match in MARKDOWN_LINK_RE.finditer(line):
                    self._check_link_target(source, match.group(1), number)
                for match in INLINE_PATH_RE.finditer(line):
                    self._check_link_target(source, match.group(1), number, inline=True)

    def _check_secrets(self) -> None:
        try:
            proc = subprocess.run(["git", "ls-files", "-z"], cwd=self.root, capture_output=True, timeout=30)
        except (OSError, subprocess.SubprocessError) as exc:
            self.add("LIMIT", "SECRET_SCAN_UNAVAILABLE", self.root, f"无法执行 git ls-files：{type(exc).__name__}")
            return
        if proc.returncode != 0:
            self.add("LIMIT", "SECRET_SCAN_UNAVAILABLE", self.root, "当前目录不是可用 Git 工作区，未做跟踪文件密钥扫描")
            return
        for raw in proc.stdout.split(b"\0"):
            if not raw:
                continue
            relative = raw.decode("utf-8", errors="replace")
            path = self.root / relative
            try:
                if path.stat().st_size > 2 * 1024 * 1024:
                    self.add("LIMIT", "SECRET_SCAN_SIZE", path, "文件超过 2 MiB，未逐行扫描")
                    continue
                data = path.read_bytes()
            except OSError:
                self.add("LIMIT", "SECRET_SCAN_READ", path, "跟踪文件无法读取")
                continue
            if b"\0" in data[:1024]:
                continue
            text = data.decode("utf-8", errors="replace")
            for number, line in enumerate(text.splitlines(), 1):
                for rule, pattern in SECRET_RULES.items():
                    if pattern.search(line):
                        # 不保存、不打印 line 或匹配字符串。
                        self.add("ERROR", f"SECRET_{rule}", path, f"命中高置信度密钥规则 {rule}；请吊销并改走环境变量", number)

    def exit_code(self) -> int:
        return 1 if any(issue.severity == "ERROR" for issue in self.issues) else 0

    def report(self) -> str:
        counts = {severity: sum(i.severity == severity for i in self.issues) for severity in ("ERROR", "MUSE", "LIMIT")}
        lines = [
            f"REPO_DOCTOR root={self.root}",
            f"任务 {len(self.tasks)} · 确定问题 {counts['ERROR']} · 需 Muse 判断 {counts['MUSE']} · 工具限制 {counts['LIMIT']}",
        ]
        for severity, title in (("ERROR", "确定问题"), ("MUSE", "需 Muse 判断"), ("LIMIT", "工具限制")):
            lines.extend(["", f"## {title} ({counts[severity]})"])
            group = [issue for issue in self.issues if issue.severity == severity]
            lines.extend(issue.render() for issue in group) if group else lines.append("无")
        lines.extend(["", f"EXIT_CODE={self.exit_code()}"])
        return "\n".join(lines)


def create_fixture(root: Path, broken: bool) -> None:
    (root / "tasks").mkdir(parents=True)
    (root / "results").mkdir()
    (root / "docs").mkdir()
    (root / "docs" / "PLATFORM_GUIDE.md").write_text("# 手册\n", encoding="utf-8")
    (root / "README.md").write_text("[手册](docs/PLATFORM_GUIDE.md)\n", encoding="utf-8")
    (root / "tasks" / "good.md").write_text("---\nstatus: done\nassignee: doubao\n---\n# 任务：正常\n\n指派给：豆包\n结果写 `results/good.result.md`。\n", encoding="utf-8")
    (root / "results" / "good.result.md").write_text("来源任务：`tasks/good.md`\n\n正常交付正文。\n", encoding="utf-8")
    (root / "results" / "good.review.md").write_text(
        "**VERDICT: PASS** · 总分 35 / 40 · 评审人：self\n\n自评。\n\n## 独立评审\n\n**VERDICT: PASS** · 总分 37 / 40 · 评审人：Muse\n\n独立通过。\n", encoding="utf-8")
    if broken:
        (root / "tasks" / "missing.md").write_text("---\nstatus: open\nassignee: doubao\n---\n# 任务：缺结果\n\n指派给：豆包\n", encoding="utf-8")
        for stem in ("badverdict", "score"):
            (root / "tasks" / f"{stem}.md").write_text(f"---\nstatus: done\nassignee: doubao\n---\n# 任务：{stem}\n\n指派给：豆包\n", encoding="utf-8")
            (root / "results" / f"{stem}.result.md").write_text(f"来源任务：`tasks/{stem}.md`\n\n正文。\n", encoding="utf-8")
        (root / "results" / "badverdict.review.md").write_text("# 评审\n**VERDICT: PASS** · 总分 35 / 40 · 评审人：self\n", encoding="utf-8")
        (root / "results" / "score.review.md").write_text("**VERDICT: PASS** · 总分 20 / 40 · 评审人：self\n", encoding="utf-8")
        (root / "results" / "orphan.result.md").write_text("孤儿结果正文。\n", encoding="utf-8")
        (root / "tasks" / "weird.md").write_text("# 任务：未知指派\n\n指派给：nobody\n", encoding="utf-8")
        (root / "README.md").write_text("[坏链接](docs/not-found.md)\n", encoding="utf-8")
        secret = "github_pat_" + "A" * 40  # 仅临时测试；真实扫描绝不输出此字符串。
        (root / "secret.txt").write_text(secret + "\n", encoding="utf-8")
    board = load_board(root)
    tasks = board.collect_tasks() if not broken else [task for task in board.collect_tasks() if task["stem"] == "good"]
    (root / "results" / "INDEX.md").write_text(board.render_index(tasks, datetime.now().astimezone()), encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "add", "."], cwd=root, check=True, capture_output=True)


def snapshot_tree(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes()
            for path in root.rglob("*") if path.is_file() and ".git" not in path.relative_to(root).parts}


def run_selftest() -> int:
    try:
        with tempfile.TemporaryDirectory(prefix="repo-doctor-selftest-") as td:
            base = Path(td)
            normal_root, broken_root = base / "normal", base / "broken"
            create_fixture(normal_root, broken=False)
            normal = Doctor(normal_root)
            normal_issues = normal.audit()
            assert not [i for i in normal_issues if i.severity == "ERROR"], normal.report()
            assert normal.exit_code() == 0
            print("[ok] 正常夹具：双评审、INDEX、链接与跟踪文件扫描")
            create_fixture(broken_root, broken=True)
            broken = Doctor(broken_root)
            before = snapshot_tree(broken_root)
            issues = broken.audit()
            after = snapshot_tree(broken_root)
            assert before == after, "audit 修改了夹具文件"
            codes = {issue.code for issue in issues}
            expected = {
                "TASK_PENDING", "REVIEW_FIRST_LINE", "REVIEW_SCORE_CONFLICT", "INDEX_MISSING",
                "LINK_MISSING", "SECRET_GITHUB_FINE_GRAINED_PAT", "ORPHAN_RESULT", "TASK_ASSIGNEE",
            }
            missing = expected - codes
            assert not missing, f"缺自测覆盖：{missing}\n{broken.report()}"
            assert broken.exit_code() == 1
            report = broken.report()
            simulated_secret = "github_pat_" + "A" * 40
            assert simulated_secret not in report, "报告泄露了模拟密钥内容"
            for code in sorted(expected):
                print(f"[ok] 反例覆盖：{code}")
            print("[ok] 默认只读：audit 前后文件逐字节一致")
            print("[ok] 密钥报告只含规则名 / 文件 / 行号，不含匹配内容")
        print("REPO_DOCTOR_SELFTEST=PASS")
        return 0
    except Exception as exc:
        print(f"REPO_DOCTOR_SELFTEST=FAIL：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="只读仓库一致性体检器")
    parser.add_argument("--selftest", action="store_true", help="在临时目录运行正反例自测")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.selftest:
        return run_selftest()
    try:
        doctor = Doctor(args.root)
        doctor.audit()
        print(doctor.report())
        return doctor.exit_code()
    except Exception as exc:
        print(f"REPO_DOCTOR_TOOL_ERROR：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
