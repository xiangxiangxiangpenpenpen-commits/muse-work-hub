# drill JSONL 健壮性返工结果

## 评审意见处理

WorkBuddy 对 `e2e-failure-archive` 的独立 PASS 38/40 提出两个非阻塞扣分项，本轮均已关闭。

### 1. 审计计数不再依赖字面串格式

`tools/e2e_drill.py` 的两处 `archive_audit_before / archive_audit_after` 已统一改用 `count_audit_event()`。

改动前：

```python
audit_text.count('"event": "parse_failure_archive"')
```

改动后：逐行 `json.loads(line)`，只对 JSON 对象判断 `record.get("event") == "parse_failure_archive"`。因此字段顺序、紧凑/带空格序列化均不影响计数。JSON 解析失败的行输出 `[e2e_drill] WARNING`、累计 warning 并跳过，不进入主断言；其它事件与合法的非对象 JSON 不误计。

额外边界实测输入包含紧凑 JSON、字段乱序且冒号带空格、坏 JSON、其它事件和非对象 JSON：目标事件正确计为 **2**，坏行 warning 为 **1**，其它行不计数。输出：`/tmp/drill-jsonl-parser-check.txt`。

### 2. 留档补 UTC 对照

`agent-hub/agenthub/hub.py` 保留原字段及其格式：

```text
- 留档时间：2026-12-17T06:25:50+08:00
```

并新增：

```text
- 留档时间(UTC)：2026-12-16T22:25:50Z
```

UTC 由同一个带时区的本地 `datetime` 换算，不是另取一次当前时间，避免跨秒时两个字段不一致。文件名仍取原文字节 SHA-256 前 8 位，完整哈希、原文、路径和错误字段均未改。

## 自测与真实演练

- 新增第 42 项：检查本地与 UTC 行同时存在，解析后二者表示同一时刻，并复核内容哈希文件名不变。
- 云主机执行 `PYTHONDONTWRITEBYTECODE=1 python3 -m agenthub.main --selftest`：**42/42，rc=0**，旧 41 项全部通过。输出：`/tmp/drill-jsonl-robust-selftest.txt`。
- 真实隔离 CLI 从包含本次修改的本地提交克隆，执行 `python3 tools/e2e_drill.py`：**PASS 16 · FAIL 0 · GAP 0 · INFO 0 · EXIT_CODE=0**。输出：`/tmp/drill-jsonl-robust-e2e.txt`。
- 第一轮 `parse_failure_archive=1`，第二轮仍为 **1→1**；两轮 JSONL warning 均为 0。
- 留档文件名、内容 SHA-256、正常结果哈希与 HEAD 均保持幂等；真实仓库前后 213 个文件项逐文件一致。

## 范围与待独立复核

只修改任务授权的 `hub.py`、`main.py`、`tools/e2e_drill.py`，未改认领锁、DAG、适配器、`audit.py` 事件枚举或 `run_once()`。Windows 侧复跑与独立评审留待 WorkBuddy / Muse，不冒充已实测。
