#!/usr/bin/env python3
"""状态看板生成器：只读仓库文件，生成仓库根目录的单文件 status.html。

用法（仓库根目录执行）：
    python3 tools/status_board.py

设计约束（任务 2026-12-16-doubao-status-board）：
- 只用标准库，不引新依赖，不联网；
- 只读 tasks/、results/、agent-hub/agenthub/main.py 与 git 历史，不写仓库其它文件；
- 输出单个自包含 status.html（内联 CSS，不依赖外网字体/CDN），手机、电脑都能直接打开。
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

ASSIGNEE_ZH = {
    "doubao": "豆包",
    "workbuddy": "WorkBuddy",
    "codex": "Codex",
    "antigravity": "反重力",
    "muse": "Muse",
    "deepseek": "DeepSeek",
    "unassigned": "未指派",
}

VERDICT_RE = re.compile(r"VERDICT[:：]\s*\**\s*(PASS|FAIL|REJECT)", re.I)
SCORE_RE = re.compile(r"(\d+)\s*/\s*40")


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def parse_task(path: Path) -> dict:
    text = read(path)
    title = ""
    m = re.search(r"^#\s*任务[：:]\s*(.+)$", text, re.M)
    if m:
        title = m.group(1).strip()
    if not title:
        title = path.stem

    assignee = "unassigned"
    m = re.search(r"指派(?:给)?[：:]\s*([^\s（(]+)", text)
    if m:
        assignee = m.group(1).strip()

    return {
        "stem": path.stem,
        "date": path.stem[:10],
        "title": title,
        "assignee": assignee,
        "file": rel(path),
    }


def find_result(task_stem: str, suffix: str) -> Path | None:
    """按约定找结果/评审文件，并兼容旧命名（2026-12-15-gushi.md 那批）。"""
    candidates = [RESULTS_DIR / f"{task_stem}{suffix}"]
    # 旧命名：去掉中间的角色词，如 2026-12-15-workbuddy-gushi → 2026-12-15-gushi
    parts = task_stem.split("-")
    if len(parts) >= 4:
        legacy = "-".join([parts[0], parts[1], parts[2]] + parts[3:][1:])
        candidates.append(RESULTS_DIR / f"{legacy}{suffix}")
        candidates.append(RESULTS_DIR / f"{legacy}{suffix.replace('.result.md', '.md')}")
    for c in candidates:
        if c.is_file():
            return c
    return None


def parse_review(path: Path) -> dict:
    text = read(path)
    head = "\n".join(text.splitlines()[:3])
    verdict, score = "", ""
    m = VERDICT_RE.search(head) or VERDICT_RE.search(text[:1200])
    if m:
        verdict = m.group(1).upper()
    m = SCORE_RE.search(head) or SCORE_RE.search(text[:1200])
    if m:
        score = f"{m.group(1)}/40"
    return {"verdict": verdict, "score": score, "file": rel(path)}


def parse_index() -> dict:
    """读 results/INDEX.md（网关自动生成的索引），作为评审信息的兜底来源。"""
    info = {}
    for line in read(INDEX_FILE).splitlines():
        if not line.startswith("|") or "---" in line:
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4 or cells[0] in ("任务", ""):
            continue
        task, verdict, score, _file = cells[0], cells[1], cells[2], cells[3]
        m = SCORE_RE.search(score)
        info[task] = {
            "verdict": verdict if verdict in ("PASS", "FAIL") else "",
            "score": f"{m.group(1)}/40" if m else "",
            "file": "results/INDEX.md",
        }
    return info


def collect_tasks() -> list[dict]:
    index = parse_index()
    rows = []
    for path in sorted(TASKS_DIR.glob("*.md")):
        task = parse_task(path)
        result = find_result(task["stem"], ".result.md")
        review_path = find_result(task["stem"], ".review.md")
        review = parse_review(review_path) if review_path else index.get(task["stem"])
        if result:
            task["status"] = "已完成"
            task["status_key"] = "done"
        else:
            task["status"] = "已派发"
            task["status_key"] = "dispatched"
        task["result"] = rel(result) if result else ""
        task["review"] = review
        rows.append(task)
    return rows


def selftest_count() -> int | None:
    """静态统计网关自检项数：读取 main.py 里的 [n/N] 标记，取最大分母。"""
    text = read(SELFTEST_SRC)
    nums = [int(n) for n in re.findall(r"\[\d+/(\d+)\]", text)]
    return max(nums) if nums else None


def git(*args: str) -> str:
    try:
        out = subprocess.run(
            ["git", *args],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=15,
        )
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
    for t in tasks:
        if t["status_key"] != "done":
            items.append({
                "label": t["title"],
                "meta": f"{ASSIGNEE_ZH.get(t['assignee'], t['assignee'])} · 已派发待回写",
                "tag": "进行中",
                "tag_key": "doing",
            })
    items.append({
        "label": "N5 豆包真实 API 联调",
        "meta": "已取消：豆包现为桌面端工人直连仓库，不走 API 网关",
        "tag": "已取消",
        "tag_key": "dropped",
    })
    return items


CSS = """
:root{
  --bg:#080e1a; --panel:rgba(18,28,46,.72); --line:rgba(110,168,255,.18);
  --txt:#e7eefc; --dim:#93a4c1; --accent:#6ea8ff; --ice:#8fe3ff;
  --ok:#4ade80; --warn:#fbbf24; --bad:#f87171;
}
*{box-sizing:border-box}
body{
  margin:0; padding:24px 16px 40px; color:var(--txt); background:var(--bg);
  font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;
  background-image:
    radial-gradient(900px 480px at 12% -8%, rgba(70,130,255,.22), transparent 60%),
    radial-gradient(760px 420px at 92% 6%, rgba(90,220,255,.14), transparent 62%);
  background-attachment:fixed; line-height:1.6; -webkit-font-smoothing:antialiased;
}
.wrap{max-width:1080px;margin:0 auto}
h1{font-size:22px;margin:0 0 6px;letter-spacing:.5px}
h1 span{color:var(--ice);font-weight:600}
.sub{color:var(--dim);font-size:13px;margin:0 0 18px}
.sub code{color:var(--ice);background:rgba(110,168,255,.1);padding:1px 6px;border-radius:5px;font-size:12px}
.grid{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin:0 0 22px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px 16px;
  backdrop-filter:blur(8px)}
.card .k{color:var(--dim);font-size:12px;letter-spacing:.4px}
.card .v{font-size:24px;font-weight:650;margin-top:4px}
.card .v small{font-size:12px;color:var(--dim);font-weight:400;margin-left:4px}
section{margin:0 0 26px}
h2{font-size:14px;color:var(--ice);letter-spacing:1.2px;margin:0 0 10px;font-weight:600}
h2::before{content:"// ";color:rgba(143,227,255,.45)}
table{width:100%;border-collapse:collapse;font-size:13.5px}
thead th{text-align:left;color:var(--dim);font-weight:500;font-size:12px;padding:8px 10px;
  border-bottom:1px solid var(--line);white-space:nowrap}
tbody td{padding:10px;border-bottom:1px solid rgba(110,168,255,.09);vertical-align:top}
tbody tr:last-child td{border-bottom:none}
tbody tr:hover{background:rgba(110,168,255,.05)}
a{color:var(--accent);text-decoration:none;word-break:break-all}
a:hover{text-decoration:underline}
.tag{display:inline-block;padding:1px 8px;border-radius:999px;font-size:11.5px;border:1px solid;white-space:nowrap}
.done{color:var(--ok);border-color:rgba(74,222,128,.4);background:rgba(74,222,128,.1)}
.dispatched{color:var(--warn);border-color:rgba(251,191,36,.4);background:rgba(251,191,36,.1)}
.doing{color:var(--accent);border-color:rgba(110,168,255,.4);background:rgba(110,168,255,.1)}
.dropped{color:var(--dim);border-color:rgba(147,164,193,.35);background:rgba(147,164,193,.1)}
.pass{color:var(--ok);font-weight:600}
.fail{color:var(--bad);font-weight:600}
.muted{color:var(--dim)}
ul.list{list-style:none;padding:0;margin:0}
ul.list li{display:flex;gap:12px;padding:9px 0;border-bottom:1px solid rgba(110,168,255,.09);font-size:13.5px}
ul.list li:last-child{border-bottom:none}
ul.list .h{color:var(--ice);font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12.5px;min-width:58px}
ul.list .d{color:var(--dim);font-size:12px;min-width:76px}
ul.list .m{flex:1}
.queue{margin:0;padding-left:18px;font-size:13.5px}
.queue li{margin:9px 0}
.queue .meta{display:block;color:var(--dim);font-size:12px}
footer{color:var(--dim);font-size:12px;border-top:1px solid var(--line);padding-top:14px;margin-top:8px}
footer code{color:var(--ice);background:rgba(110,168,255,.1);padding:1px 5px;border-radius:4px}
@media(max-width:760px){
  body{padding:18px 12px 32px}
  .grid{grid-template-columns:repeat(2,1fr)}
  .card .v{font-size:20px}
  thead{display:none}
  tbody td{display:block;border:none;padding:2px 0}
  tbody tr{display:block;border-bottom:1px solid rgba(110,168,255,.12);padding:10px 0}
  tbody td::before{content:attr(data-label);display:block;color:var(--dim);
    font-size:11px;letter-spacing:.5px;margin:0 0 1px}
  tbody tr:last-child{border-bottom:none}
  ul.list li{flex-wrap:wrap;gap:6px}
  ul.list .m{flex:1 1 100%}
}
"""


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def render(tasks: list[dict], commits: list[dict], checks: int | None) -> str:
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    head = commits[0] if commits else {"hash": "-", "subject": "（无 git 记录）", "date": ""}
    branch = git("rev-parse", "--abbrev-ref", "HEAD") or "-"

    total = len(tasks)
    done = sum(1 for t in tasks if t["status_key"] == "done")
    waiting = total - done
    scores = [int(t["review"]["score"].split("/")[0]) for t in tasks
              if t["review"] and t["review"]["score"]]
    avg = f"{sum(scores) / len(scores):.1f}" if scores else "-"
    passed = sum(1 for t in tasks if t["review"] and t["review"]["verdict"] == "PASS")

    row_html = []
    for t in tasks:
        review = t["review"]
        if review:
            verdict = review["verdict"] or "—"
            v_cls = "pass" if verdict == "PASS" else ("fail" if verdict else "muted")
            score = review["score"] or "—"
            review_cell = f'<span class="{v_cls}">{esc(verdict)}</span> <span class="muted">{esc(score)}</span>'
            review_link = f'<a href="{esc(review["file"])}">评审</a>'
        else:
            review_cell = '<span class="muted">待评审</span>'
            review_link = '<span class="muted">—</span>'

        result_link = f'<a href="{esc(t["result"])}">结果</a>' if t["result"] else '<span class="muted">—</span>'
        row_html.append(f"""
      <tr>
        <td data-label="任务"><div>{esc(t['title'])}</div><a href="{esc(t['file'])}" class="muted" style="font-size:12px">{esc(t['file'])}</a></td>
        <td data-label="指派">{esc(ASSIGNEE_ZH.get(t['assignee'], t['assignee']))}</td>
        <td data-label="状态"><span class="tag {t['status_key']}">{t['status']}</span></td>
        <td data-label="评审">{review_cell}</td>
        <td data-label="文件">{result_link} · {review_link}</td>
      </tr>""")

    commit_html = "".join(
        f'<li><span class="h">{esc(c["hash"])}</span><span class="d">{esc(c["date"])}</span>'
        f'<span class="m">{esc(c["subject"])}</span></li>'
        for c in commits
    ) or '<li><span class="m muted">暂无提交记录</span></li>'

    queue_html = "".join(
        f'<li><span class="tag {q["tag_key"]}">{q["tag"]}</span> {esc(q["label"])}'
        f'<span class="meta">{esc(q["meta"])}</span></li>'
        for q in pending_queue(tasks)
    )

    checks_html = f"{checks}/{checks}" if checks else "未知"
    checks_note = "静态统计 main.py 的 [n/N] 标记" if checks else "未找到自检标记"

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Muse 中转站 · 状态看板</title>
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
  <h1>Muse 中转站 · <span>状态看板</span></h1>
  <p class="sub">生成于 {now} · 分支 <code>{esc(branch)}</code> · HEAD <code>{esc(head['hash'])}</code> {esc(head['subject'])}</p>

  <div class="grid">
    <div class="card"><div class="k">任务总数</div><div class="v">{total}</div></div>
    <div class="card"><div class="k">已完成</div><div class="v">{done}<small>/ {total}</small></div></div>
    <div class="card"><div class="k">待回写</div><div class="v">{waiting}</div></div>
    <div class="card"><div class="k">评审平均分</div><div class="v">{avg}<small>PASS {passed}</small></div></div>
    <div class="card"><div class="k">网关自检</div><div class="v">{checks_html}<small>项</small></div></div>
  </div>

  <section>
    <h2>任务状态</h2>
    <table>
      <thead><tr><th>任务</th><th>指派</th><th>状态</th><th>评审</th><th>文件</th></tr></thead>
      <tbody>{''.join(row_html)}
      </tbody>
    </table>
  </section>

  <section>
    <h2>待办队列</h2>
    <ul class="queue" style="list-style:none;padding:0">{queue_html}</ul>
  </section>

  <section>
    <h2>最近提交</h2>
    <ul class="list">{commit_html}</ul>
  </section>

  <footer>
    数据口径：任务来自 <code>tasks/</code>，完成状态按结果文件 <code>&lt;任务&gt;.result.md</code> 是否存在判定，
    评审分取自 <code>*.review.md</code> 首行 VERDICT；自检项数{checks_note}。
    重新生成：<code>python3 tools/status_board.py</code>（只读仓库，覆盖本页）。
  </footer>
</div>
</body>
</html>
"""


def main() -> None:
    tasks = collect_tasks()
    commits = recent_commits()
    checks = selftest_count()
    OUT_FILE.write_text(render(tasks, commits, checks), encoding="utf-8")
    done = sum(1 for t in tasks if t["status_key"] == "done")
    print(f"[status] 任务 {len(tasks)}（已完成 {done}）· 自检 {checks or '?'} 项 → {rel(OUT_FILE)}")


if __name__ == "__main__":
    main()
