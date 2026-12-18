#!/usr/bin/env python3
"""生成 Muse 中转站状态看板与结果索引（只用 Python 标准库）。

用法（仓库根目录）：
    python3 tools/status_board.py

完成判定（2026-12-17-doubao-review-gate）：
- 结果正文非空、VERDICT 行存在、任务名匹配；
- fallback / none 与纯自评不算完成，低于 24 或高于 40 分强制 REVIEW；
- 只有 Muse / 第三方的独立评审达到 PASS 且 >=24 才计“已完成”；
- 显式标记 placeholder_invalid: true 的占位结果永远不算完成。

输出 status.html 与 results/INDEX.md；不联网，不修改任务或网关文件。
"""

from __future__ import annotations

import html
import re
import subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS_DIR = ROOT / "tasks"
RESULTS_DIR = ROOT / "results"
SELFTEST_SRC = ROOT / "agent-hub" / "agenthub" / "main.py"
INDEX_FILE = RESULTS_DIR / "INDEX.md"
OUT_FILE = ROOT / "status.html"
PASS_SCORE = 24
STALE_SECONDS = 24 * 60 * 60

ASSIGNEE_ZH = {
    "doubao": "豆包", "workbuddy": "WorkBuddy", "codex": "Codex",
    "antigravity": "反重力", "muse": "Muse", "deepseek": "DeepSeek",
    "unassigned": "未指派",
}
VERDICT_RE = re.compile(r"VERDICT[:：]\s*\**\s*(PASS|FAIL|REJECT|REVIEW)", re.I)
SCORE_RE = re.compile(r"(-?\d+)\s*/\s*40")
EXPLICIT_RESULT_RE = re.compile(r"results/[^\s`]+?\.result\.md")


def rel(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def read(path: Path | None) -> str:
    if path is None:
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def body_nonempty(text: str) -> bool:
    """正文至少有一个非空、非标题行，避免只有文件头就算交付。"""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and stripped != "---":
            return True
    return False


def is_placeholder_text(text: str) -> bool:
    return bool(re.search(r"(?m)^\s*placeholder_invalid\s*[:：]\s*true\s*$", text, re.I))


def source_task_refs(text: str) -> set[str]:
    """只读“来源任务 / 任务”字段；正文参考其它任务不等于交付来源不符。"""
    refs = set()
    for line in text.splitlines():
        if not re.match(r"^\s*(?:[-*]\s*)?(?:来源任务|任务|关联任务)\s*[：:]", line):
            continue
        refs.update(Path(value).stem for value in re.findall(r"tasks/([^\s`]+?)\.md", line))
    return refs


def front_matter(text: str) -> dict:
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    if end < 0:
        return {}
    data = {}
    for line in text[4:end].splitlines():
        m = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.*?)\s*$", line)
        if m:
            data[m.group(1)] = m.group(2).strip().strip('"\'')
    return data


def parse_task(path: Path) -> dict:
    text = read(path)
    meta = front_matter(text)
    m = re.search(r"^#\s*任务[：:]\s*(.+)$", text, re.M)
    title = m.group(1).strip() if m else path.stem
    assignee = meta.get("assignee", "")
    if not assignee:
        m = re.search(r"指派(?:给)?[：:]\s*([^\s（(]+)", text)
        assignee = m.group(1).strip() if m else "unassigned"
    explicit_all = []
    for value in EXPLICIT_RESULT_RE.findall(text):
        if value not in explicit_all:
            explicit_all.append(value)
    # 只接受本任务名下的显式路径。引用其它已有任务的结果通常是复核输入，
    # 不能把被复核成果误认领成当前任务成果；无同名任务的旧别名仍按全文唯一回退。
    own = [value for value in explicit_all if Path(value).name == f"{path.stem}.result.md"]
    if own:
        explicit = own
    else:
        unowned = []
        for value in explicit_all:
            owner = Path(value).name[:-len(".result.md")]
            if not (TASKS_DIR / f"{owner}.md").is_file():
                unowned.append(value)
        explicit = unowned if len(unowned) == 1 else []
    header_status = meta.get("status", "").lower()
    cancelled = header_status == "cancelled" or "取消通知" in text[:500] or "此任务取消" in text[:500]
    return {
        "stem": path.stem, "date": path.stem[:10], "title": title,
        "assignee": assignee, "file": rel(path), "header_status": header_status,
        "claimed_by": meta.get("claimed_by", ""), "cancelled": cancelled,
        "explicit_results": explicit,
    }


def safe_result_path(value: str) -> Path | None:
    candidate = ROOT / value
    try:
        candidate.resolve().relative_to(RESULTS_DIR.resolve())
    except (OSError, ValueError):
        return None
    return candidate


def result_candidates(task: dict) -> list[Path]:
    candidates = []
    for value in task["explicit_results"]:
        path = safe_result_path(value)
        if path is not None:
            candidates.append(path)
    stem = task["stem"]
    candidates.append(RESULTS_DIR / f"{stem}.result.md")
    parts = stem.split("-")
    if len(parts) >= 4:
        legacy = "-".join(parts[:3] + parts[4:])
        candidates.extend([RESULTS_DIR / f"{legacy}.result.md", RESULTS_DIR / f"{legacy}.md"])
    unique = []
    for path in candidates:
        if path not in unique and path.is_file():
            unique.append(path)
    # 任务显式指定的真实结果优先；作废占位只在没有任何真实结果时兜底显示。
    for path in unique:
        if not is_placeholder_text(read(path)):
            return [path]
    return unique[:1]


def review_for_result(result: Path | None) -> Path | None:
    if result is None:
        return None
    if result.name.endswith(".result.md"):
        name = result.name[:-len(".result.md")] + ".review.md"
    else:
        name = result.stem + ".review.md"
    path = result.with_name(name)
    return path if path.is_file() else None


def reviewer_kind(block: str) -> str:
    m = re.search(r"评审人[：:]\s*(self|Muse|第三方)", block, re.I)
    if m:
        value = m.group(1)
        return "self" if value.lower() == "self" else ("Muse" if value.lower() == "muse" else "第三方")
    head = block[:1200]
    if re.search(r"none\s*\(?fallback|模式[：:]\s*fallback|评审模型[：:]\s*none", head, re.I):
        return "none"
    values = re.findall(r"评审[：:]\s*([^\s·]+)", head, re.I)
    for value in values:
        if re.search(r"self|自评", value, re.I):
            return "self"
    for value in values:
        if re.match(r"^muse(?![a-z0-9_])", value, re.I):
            return "Muse"
        if value.lower().startswith("none"):
            return "none"
    if values:
        return "第三方"
    if re.search(r"自评|self-review", head, re.I):
        return "self"
    return ""


def reviewer_declarations(text: str) -> list[str]:
    """按出现顺序列出显式评审署名；标题行不是评审人字段。"""
    found: list[tuple[int, str]] = []
    offset = 0
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith("#"):
            offset += len(line)
            continue
        for m in re.finditer(r"评审人[：:]\s*(self|Muse|第三方)", line, re.I):
            value = m.group(1)
            kind = "self" if value.lower() == "self" else ("Muse" if value.lower() == "muse" else "第三方")
            found.append((offset + m.start(), kind))
        for m in re.finditer(r"评审[：:]\s*([^\s·]+)", line, re.I):
            value = m.group(1)
            if re.search(r"self|自评", value, re.I):
                kind = "self"
            elif re.match(r"^muse(?![a-z0-9_])", value, re.I):
                kind = "Muse"
            elif value.lower().startswith("none"):
                kind = "none"
            else:
                kind = "第三方"
            found.append((offset + m.start(), kind))
        offset += len(line)
    return [kind for _, kind in sorted(found)]


def verdict_contexts(text: str) -> list[str]:
    """返回各 VERDICT 的邻近文本，不跨相邻 VERDICT 借用署名。"""
    lines = text.splitlines()
    verdict_lines = [i for i, line in enumerate(lines) if VERDICT_RE.search(line)]
    contexts = []
    for position, line_no in enumerate(verdict_lines):
        previous = verdict_lines[position - 1] if position else -1
        following = verdict_lines[position + 1] if position + 1 < len(verdict_lines) else len(lines)
        start = max(0, previous + 1, line_no - 3)
        end = min(len(lines), following, line_no + 4)
        contexts.append("\n".join(lines[start:end]))
    return contexts


def parse_verdict(block: str, prefer_last: bool = False) -> dict:
    matches = []
    lines = block.splitlines()
    for i, line in enumerate(lines):
        m = VERDICT_RE.search(line)
        if not m:
            continue
        nearby = "\n".join(lines[max(0, i - 3):i + 2])
        score = SCORE_RE.search(line) or SCORE_RE.search(nearby)
        value = int(score.group(1)) if score else None
        verdict = m.group(1).upper()
        if value is not None and not 0 <= value <= 40:
            verdict = "REVIEW"  # 分数超出 0–40，即使文本写 PASS 也不能放行。
        elif value is not None and value < PASS_SCORE and verdict == "PASS":
            verdict = "REVIEW"  # 低于 24 分，即使文本写 PASS 也不能放行。
        matches.append({
            "verdict": verdict, "score": value,
            "score_text": f"{value}/40" if value is not None else "—",
        })
    if not matches:
        return {"verdict": "", "score": None, "score_text": "—"}
    return matches[-1] if prefer_last else matches[0]


def parse_review(path: Path | None) -> dict:
    text = read(path)
    empty = {"verdict": "", "score": None, "score_text": "—", "reviewer": "", "file": rel(path) if path else ""}
    result = {
        "self": dict(empty), "independent": dict(empty), "fallback": False,
        "mixed_unsectioned": False,
        "file": rel(path) if path else "", "task_refs": re.findall(r"tasks/([^\s`]+?)\.md", text),
        "text": text,
    }
    if not text:
        return result
    if is_placeholder_text(text):
        result["fallback"] = True
        return result
    result["fallback"] = bool(re.search(
        r"none\s*\(?fallback|模式[：:]\s*fallback|评审模型[：:]\s*none", text[:1600], re.I))
    # 兼容精确标题及中/英文括号后缀；每个独立标题都分段，最新一段的分数与署名必须同源。
    sections = re.split(r"(?im)^##\s*独立评审(?:[（(][^）)]*[）)])?\s*$", text)
    if len(sections) > 1:
        self_block, independent_block = sections[0], sections[-1]
        self_review = parse_verdict(self_block)
        self_review.update(reviewer=reviewer_kind(self_block) or "self", file=result["file"])
        independent = parse_verdict(independent_block, prefer_last=True)
        independent.update(reviewer=reviewer_kind(independent_block), file=result["file"])
        result["self"], result["independent"] = self_review, independent
        return result
    review = parse_verdict(text)
    contexts = verdict_contexts(text)
    kind = reviewer_kind(contexts[0]) if contexts else reviewer_kind(text)
    declarations = reviewer_declarations(text)
    if not kind and declarations and len(set(declarations)) == 1:
        kind = declarations[0]
    if not kind and len(contexts) <= 1:
        kind = reviewer_kind(text)
    mixed = "self" in declarations and any(value in ("Muse", "第三方") for value in declarations)
    result["mixed_unsectioned"] = mixed
    review.update(reviewer=kind, file=result["file"])
    if kind in ("Muse", "第三方"):
        result["independent"] = review
    else:
        result["self"] = review
    return result


def task_name_matches(task: dict, result: Path, review: dict) -> bool:
    stem = task["stem"]
    refs = source_task_refs(read(result)) | source_task_refs(review["text"])
    if refs and stem not in refs:
        return False
    if result.name == f"{stem}.result.md":
        return True
    if rel(result) in task["explicit_results"]:
        return True
    return f"tasks/{stem}.md" in review["text"]


def evaluate_task(task: dict, result: Path | None, review_path: Path | None) -> dict:
    review = parse_review(review_path)
    result_text = read(result)
    placeholder = bool(result and (is_placeholder_text(result_text) or is_placeholder_text(review["text"])))
    task.update({
        "result": rel(result) if result else "", "review_file": review["file"],
        "self_review": review["self"], "independent_review": review["independent"],
        "fallback": review["fallback"], "placeholder": placeholder,
    })
    if placeholder:
        task.update(status="占位作废、未完成", status_key="void", reason="保留防重消费标记")
        return task
    if task["cancelled"]:
        task.update(status="已取消", status_key="dropped", reason="")
        return task
    if result is None:
        claimed = task["header_status"] == "claimed" or (TASKS_DIR / f"{task['stem']}.claim.json").is_file()
        task.update(status="已认领" if claimed else "已派发", status_key="doing" if claimed else "dispatched",
                    reason="待结果回写")
        return task
    if not body_nonempty(result_text):
        task.update(status="待补结果正文", status_key="structure", reason="结果正文为空")
        return task
    if not task_name_matches(task, result, review):
        task.update(status="待核对任务名", status_key="structure", reason="结果 / 评审与任务名不匹配")
        return task
    self_review, independent = task["self_review"], task["independent_review"]
    if not self_review["verdict"] and not independent["verdict"]:
        task.update(status="待补 VERDICT", status_key="structure", reason="评审文件缺 VERDICT 行")
        return task
    if task["fallback"]:
        task.update(status="待独立评审", status_key="pending_review", reason="fallback / none 不计完成")
        return task
    if review["mixed_unsectioned"] and independent["verdict"]:
        task.update(status="待独立评审", status_key="pending_review", reason="无分节混合评审须先整理，不得直接判完成")
        return task
    if independent["verdict"]:
        if independent["reviewer"] not in ("Muse", "第三方"):
            task.update(status="待独立评审", status_key="pending_review", reason="独立评审须署名 Muse / 第三方")
        elif independent["score"] is None:
            task.update(status="待补独立评分", status_key="structure", reason="独立评审缺总分")
        elif independent["verdict"] == "PASS" and independent["score"] >= PASS_SCORE:
            task.update(status="已完成", status_key="done", reason="")
        else:
            task.update(status="REVIEW 回炉", status_key="review", reason="独立评审未通过或分数不在 24–40")
        return task
    if self_review["verdict"] in ("FAIL", "REJECT", "REVIEW") or (
            self_review["score"] is not None and self_review["score"] < PASS_SCORE):
        task.update(status="REVIEW 回炉", status_key="review", reason="自评未通过或分数不在 24–40")
    else:
        task.update(status="待独立评审", status_key="pending_review", reason="纯自评不计完成")
    return task


def collect_tasks() -> list[dict]:
    rows = []
    for path in sorted(TASKS_DIR.glob("*.md")):
        task = parse_task(path)
        candidates = result_candidates(task)
        result = candidates[0] if candidates else None
        rows.append(evaluate_task(task, result, review_for_result(result)))
    return rows


def placeholder_records() -> list[dict]:
    records = []
    for path in sorted(RESULTS_DIR.glob("*.result.md")):
        if is_placeholder_text(read(path)):
            records.append({"stem": path.name[:-len(".result.md")], "result": rel(path)})
    return records


def orphan_rows(tasks: list[dict]) -> list[dict]:
    used = {task["result"] for task in tasks if task["result"]}
    placeholders = {record["result"] for record in placeholder_records()}
    rows = []
    for result in sorted(RESULTS_DIR.glob("*.result.md")):
        if rel(result) in used or rel(result) in placeholders:
            continue
        stem = result.name[:-len(".result.md")]
        task = {
            "stem": stem, "title": stem, "assignee": "unassigned", "file": "",
            "header_status": "", "claimed_by": "", "cancelled": False, "explicit_results": [],
        }
        evaluate_task(task, result, review_for_result(result))
        if task["status_key"] != "void":
            task.update(status="待核对任务", status_key="structure", reason="没有对应任务文件")
        rows.append(task)
    return rows


def review_text(review: dict) -> str:
    if not review["verdict"]:
        return "—"
    reviewer = f"{review['reviewer']} · " if review.get("reviewer") else ""
    return f"{reviewer}{review['verdict']} · {review['score_text']}"


def render_index(tasks: list[dict], generated_at: datetime) -> str:
    lines = [
        "# 任务结果索引（评审闸门口径）", "",
        f"生成于 {generated_at.strftime('%Y-%m-%d %H:%M:%S %z')}；由 `python3 tools/status_board.py` 刷新。", "",
        "完成需结果正文非空、VERDICT 存在、任务名匹配，并由 Muse / 第三方独立评审 PASS 且总分为 24–40；纯自评与 fallback 不计完成。", "",
        "| 任务 | 完成判定 | 自评 | 独立评审 | 结果文件 |", "|---|---|---|---|---|",
    ]
    for task in sorted(tasks + orphan_rows(tasks), key=lambda item: item["stem"]):
        result = f"`{Path(task['result']).name}`" if task["result"] else "（缺失）"
        lines.append(f"| {task['stem']} | {task['status']} | {review_text(task['self_review'])} | "
                     f"{review_text(task['independent_review'])} | {result} |")
    placeholders = placeholder_records()
    if placeholders:
        lines.extend(["", "## 作废占位（不计任务完成）", "",
                      "| 占位任务名 | 状态 | 自评 | 独立评审 | 占位文件 |", "|---|---|---|---|---|"])
        for record in placeholders:
            lines.append(f"| {record['stem']} | 占位作废、未完成 | — | — | `{Path(record['result']).name}` |")
    lines.append("")
    return "\n".join(lines)


def selftest_count() -> int | None:
    nums = [int(n) for n in re.findall(r"\[\d+/(\d+)\]", read(SELFTEST_SRC))]
    return max(nums) if nums else None


def git(*args: str) -> str:
    try:
        out = subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True, timeout=15)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def recent_commits(limit: int = 8) -> list[dict]:
    raw = git("log", f"-{limit}", "--pretty=format:%h\x1f%ad\x1f%s", "--date=format:%m-%d %H:%M")
    commits = []
    for line in raw.splitlines():
        parts = line.split("\x1f")
        if len(parts) == 3:
            commits.append({"hash": parts[0], "date": parts[1], "subject": parts[2]})
    return commits


def pending_queue(tasks: list[dict]) -> list[dict]:
    items = []
    for task in tasks:
        if task["status_key"] in ("done", "dropped", "void"):
            continue
        tag = "REVIEW" if task["status_key"] == "review" else task["status"]
        tag_key = "fail" if task["status_key"] == "review" else "doing"
        items.append({"label": task["title"],
                      "meta": f"{ASSIGNEE_ZH.get(task['assignee'], task['assignee'])} · {task['reason'] or task['status']}",
                      "tag": tag, "tag_key": tag_key})
    items.append({"label": "N5 豆包真实 API 联调", "meta": "已取消：豆包本体直连仓库，不走 API 网关",
                  "tag": "已取消", "tag_key": "dropped"})
    return items


def snapshot_age(generated_at: datetime, reference: datetime | None = None) -> tuple[str, bool]:
    reference = reference or datetime.now().astimezone()
    seconds = max(0, int((reference - generated_at).total_seconds()))
    if seconds < 3600:
        text = f"距今 {seconds // 60} 分钟"
    elif seconds < 86400:
        text = f"距今 {seconds // 3600} 小时 {(seconds % 3600) // 60} 分钟"
    else:
        text = f"距今 {seconds // 86400} 天 {(seconds % 86400) // 3600} 小时"
    return text, seconds >= STALE_SECONDS


CSS = """
:root{--bg:#080e1a;--panel:rgba(18,28,46,.72);--line:rgba(110,168,255,.18);--txt:#e7eefc;
--dim:#93a4c1;--accent:#6ea8ff;--ice:#8fe3ff;--ok:#4ade80;--warn:#fbbf24;--bad:#f87171}
*{box-sizing:border-box}[hidden]{display:none!important}
body{margin:0;padding:24px 16px 40px;color:var(--txt);background:var(--bg);line-height:1.6;
font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;
background-image:radial-gradient(900px 480px at 12% -8%,rgba(70,130,255,.22),transparent 60%),
radial-gradient(760px 420px at 92% 6%,rgba(90,220,255,.14),transparent 62%);background-attachment:fixed}
.wrap{max-width:1180px;margin:0 auto}h1{font-size:22px;margin:0 0 6px;letter-spacing:.5px}
h1 span{color:var(--ice);font-weight:600}.sub{color:var(--dim);font-size:13px;margin:0 0 12px}
code{color:var(--ice);background:rgba(110,168,255,.1);padding:1px 5px;border-radius:4px;font-size:12px}
.stale{margin:12px 0 18px;padding:10px 14px;border:1px solid rgba(248,113,113,.55);border-radius:10px;
color:var(--bad);background:rgba(248,113,113,.1);font-size:13px}
.grid{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin:18px 0 22px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px 16px;backdrop-filter:blur(8px)}
.card .k{color:var(--dim);font-size:12px}.card .v{font-size:24px;font-weight:650;margin-top:4px}
.card .v small{font-size:12px;color:var(--dim);font-weight:400;margin-left:4px}section{margin:0 0 26px}
h2{font-size:14px;color:var(--ice);letter-spacing:1.2px;margin:0 0 10px}h2::before{content:"// ";opacity:.5}
table{width:100%;border-collapse:collapse;font-size:13px}thead th{text-align:left;color:var(--dim);
font-weight:500;font-size:12px;padding:8px;border-bottom:1px solid var(--line);white-space:nowrap}
tbody td{padding:10px 8px;border-bottom:1px solid rgba(110,168,255,.09);vertical-align:top}
a{color:var(--accent);text-decoration:none;word-break:break-all}.tag{display:inline-block;padding:1px 8px;
border-radius:999px;font-size:11.5px;border:1px solid;white-space:nowrap}.done{color:var(--ok);border-color:#4ade8066;background:#4ade801a}
.dispatched,.structure{color:var(--warn);border-color:#fbbf2466;background:#fbbf241a}.doing,.pending_review{color:var(--accent);border-color:#6ea8ff66;background:#6ea8ff1a}
.dropped,.void{color:var(--dim);border-color:#93a4c159;background:#93a4c11a}.review,.fail{color:var(--bad);border-color:#f8717166;background:#f871711a}
.pass{color:var(--ok);font-weight:600}.bad{color:var(--bad);font-weight:600}.muted{color:var(--dim)}
.reason{display:block;color:var(--dim);font-size:11px;margin-top:3px;white-space:normal}.queue{margin:0;padding-left:18px;font-size:13.5px}
.queue li{margin:9px 0}.queue .meta{display:block;color:var(--dim);font-size:12px}.list{list-style:none;padding:0;margin:0}
.list li{display:flex;gap:12px;padding:9px 0;border-bottom:1px solid rgba(110,168,255,.09);font-size:13px}
.list .h{color:var(--ice);font-family:monospace;min-width:58px}.list .d{color:var(--dim);font-size:12px;min-width:76px}.list .m{flex:1}
footer{color:var(--dim);font-size:12px;border-top:1px solid var(--line);padding-top:14px;margin-top:8px}
@media(max-width:760px){body{padding:18px 12px 32px}.grid{grid-template-columns:repeat(2,1fr)}.card .v{font-size:20px}
thead{display:none}tbody td{display:block;border:none;padding:2px 0}tbody tr{display:block;border-bottom:1px solid var(--line);padding:10px 0}
tbody td::before{content:attr(data-label);display:block;color:var(--dim);font-size:11px}.list li{flex-wrap:wrap;gap:6px}.list .m{flex:1 1 100%}}
"""


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def review_html(review: dict, empty: str = "—") -> str:
    if not review["verdict"]:
        return f'<span class="muted">{esc(empty)}</span>'
    cls = "pass" if review["verdict"] == "PASS" and (review["score"] is None or review["score"] >= PASS_SCORE) else "bad"
    reviewer = f' <span class="muted">{esc(review["reviewer"])}</span>' if review.get("reviewer") else ""
    return f'<span class="{cls}">{esc(review["verdict"])}</span> <span class="muted">{esc(review["score_text"])}</span>{reviewer}'


def render(tasks: list[dict], commits: list[dict], checks: int | None,
           generated_at: datetime | None = None) -> str:
    generated_at = generated_at or datetime.now().astimezone()
    now = generated_at.strftime("%Y-%m-%d %H:%M:%S %z")
    age_text, stale = snapshot_age(generated_at)
    head = commits[0] if commits else {"hash": "-", "subject": "（无 git 记录）", "date": ""}
    branch = git("rev-parse", "--abbrev-ref", "HEAD") or "-"
    total = len(tasks)
    done = sum(t["status_key"] == "done" for t in tasks)
    pending_review = sum(t["status_key"] == "pending_review" for t in tasks)
    actionable = sum(t["status_key"] not in ("done", "dropped", "void", "pending_review") for t in tasks)
    independent_scores = [t["independent_review"]["score"] for t in tasks
                          if t["status_key"] == "done" and t["independent_review"]["score"] is not None]
    avg = f"{sum(independent_scores) / len(independent_scores):.1f}" if independent_scores else "—"
    rows = []
    for task in tasks:
        result_link = f'<a href="{esc(task["result"])}">结果</a>' if task["result"] else '<span class="muted">—</span>'
        review_link = f'<a href="{esc(task["review_file"])}">评审</a>' if task["review_file"] else '<span class="muted">—</span>'
        reason = f'<span class="reason">{esc(task["reason"])}</span>' if task["reason"] else ""
        rows.append(f"""<tr>
<td data-label="任务"><div>{esc(task['title'])}</div><a href="{esc(task['file'])}" class="muted">{esc(task['file'])}</a></td>
<td data-label="指派">{esc(ASSIGNEE_ZH.get(task['assignee'],task['assignee']))}</td>
<td data-label="状态"><span class="tag {task['status_key']}">{esc(task['status'])}</span>{reason}</td>
<td data-label="自评">{review_html(task['self_review'])}</td>
<td data-label="独立评审">{review_html(task['independent_review'],'待独立评审')}</td>
<td data-label="文件">{result_link} · {review_link}</td></tr>""")
    queue_html = "".join(f'<li><span class="tag {q["tag_key"]}">{esc(q["tag"])}</span> {esc(q["label"])}'
                         f'<span class="meta">{esc(q["meta"])}</span></li>' for q in pending_queue(tasks))
    commit_html = "".join(f'<li><span class="h">{esc(c["hash"])}</span><span class="d">{esc(c["date"])}</span>'
                          f'<span class="m">{esc(c["subject"])}</span></li>' for c in commits)
    checks_html = f"{checks}/{checks}" if checks else "未知"
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Muse 中转站 · 状态看板</title><style>{CSS}</style></head>
<body><div class="wrap"><h1>Muse 中转站 · <span>状态看板</span></h1>
<p class="sub">生成于 <time id="generated-at" datetime="{esc(generated_at.isoformat(timespec='seconds'))}">{now}</time> · <span id="snapshot-age">{esc(age_text)}</span> · 分支 <code>{esc(branch)}</code> · HEAD <code>{esc(head['hash'])}</code> {esc(head['subject'])}</p>
<div id="stale-warning" class="stale"{' hidden' if not stale else ''}>快照已过期，请运行 <code>python tools/status_board.py</code></div>
<div class="grid"><div class="card"><div class="k">任务总数</div><div class="v">{total}</div></div>
<div class="card"><div class="k">独立评审完成</div><div class="v">{done}<small>独立均分 {avg}</small></div></div>
<div class="card"><div class="k">待独立评审</div><div class="v">{pending_review}</div></div>
<div class="card"><div class="k">待回写 / 回炉</div><div class="v">{actionable}</div></div>
<div class="card"><div class="k">网关自检</div><div class="v">{checks_html}<small>静态标记</small></div></div></div>
<section><h2>任务状态</h2><table><thead><tr><th>任务</th><th>指派</th><th>状态</th><th>自评</th><th>独立评审</th><th>文件</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></section><section><h2>待办队列</h2><ul class="queue">{queue_html}</ul></section>
<section><h2>最近提交</h2><ul class="list">{commit_html}</ul></section>
<footer>完成需正文非空 + VERDICT + 任务名匹配 + Muse / 第三方独立评审 PASS 且总分为 24–40；纯自评与 fallback 不计完成，低于 24 或高于 40 强制 REVIEW。重新生成：<code>python3 tools/status_board.py</code>（同时刷新 INDEX）。</footer>
</div><script>
(function(){{const timeEl=document.getElementById('generated-at'),ageEl=document.getElementById('snapshot-age'),warning=document.getElementById('stale-warning');
function refreshAge(){{const generated=new Date(timeEl.dateTime).getTime();if(!Number.isFinite(generated))return;
const seconds=Math.max(0,Math.floor((Date.now()-generated)/1000));let text;
if(seconds<3600)text=`距今 ${{Math.floor(seconds/60)}} 分钟`;else if(seconds<86400)text=`距今 ${{Math.floor(seconds/3600)}} 小时 ${{Math.floor(seconds%3600/60)}} 分钟`;
else text=`距今 ${{Math.floor(seconds/86400)}} 天 ${{Math.floor(seconds%86400/3600)}} 小时`;ageEl.textContent=text;warning.hidden=seconds<86400;}}
refreshAge();setInterval(refreshAge,60000);}})();
</script></body></html>"""


def main() -> None:
    generated_at = datetime.now().astimezone()
    tasks = collect_tasks()
    OUT_FILE.write_text(render(tasks, recent_commits(), selftest_count(), generated_at), encoding="utf-8")
    INDEX_FILE.write_text(render_index(tasks, generated_at), encoding="utf-8")
    done = sum(t["status_key"] == "done" for t in tasks)
    pending = sum(t["status_key"] == "pending_review" for t in tasks)
    print(f"[status] 任务 {len(tasks)}（独立评审完成 {done}，待独立评审 {pending}）→ {rel(OUT_FILE)}、{rel(INDEX_FILE)}")


if __name__ == "__main__":
    main()
