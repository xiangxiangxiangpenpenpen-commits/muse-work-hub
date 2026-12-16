# e2e 失败留档补齐结果

## 实现

`scan_tasks()` 遇到 `parse_task()` 解析失败时，现在除既有 `task_skipped` 审计外，还会写入：

`results/failures/<任务stem>.<sha8>.failed.md`

- `sha8`：原文件**原始字节** SHA-256 的前 8 位小写十六进制；文件内同时记录完整 SHA-256。
- 留档内容：仓库相对任务路径、带时区留档时间、解析异常类型与信息、原始文件内容。
- 原始内容按 UTF-8 展示，无法解码的字节用 `\xNN` 可见转义；哈希始终按未解码字节计算。
- 同一 stem + 内容哈希的文件已存在时直接跳过，不改内容、不改 mtime、不重复登记留档审计。
- 使用独占创建模式 `open("x")`，并发竞态下由先创建者留档，后到者按已存在处理。
- 留档或审计自身异常不会拖垮整轮扫描；正常任务继续执行。原有 `task_skipped` 仍每次记录，新增留档事件只登记一次。

## 审计

`audit.py` 的 `EVENTS` 新增 `parse_failure_archive`。首次留档成功时记录：

- `task_id`：坏任务 stem；
- `detail`：实际留档文件名。

重复扫描同一内容不会重复产生该事件。既有事件和原有执行失败追加留档逻辑未改。

## 第 41 项自测

临时仓库同时投放不可 UTF-8 解码的 `bad.md` 与正常 `normal.md`，验证：

- 正常任务仍被返回，`failures/` 只有坏任务对应的一份文件。
- 文件名 sha8 与坏文件原始字节 SHA-256 一致。
- 留档包含任务路径、留档时间、完整哈希、UnicodeDecodeError、原始内容和非法字节转义。
- 首次扫描 `parse_failure_archive` 恰好 1 条，task_id 与留档文件名正确。
- 第二次扫描文件列表、文件 SHA-256、mtime 均不变，留档审计仍为 1 条，正常任务仍不受影响。

执行 `PYTHONDONTWRITEBYTECODE=1 python3 -m agenthub.main --selftest`：**41/41，rc=0**；旧 40 项全部通过。

## 真实隔离 CLI 端到端演练

`tools/e2e_drill.py` 原 GAP 分支已改为硬断言，并增加第二轮幂等检查。实际运行：

`PYTHONDONTWRITEBYTECODE=1 python3 tools/e2e_drill.py`

结果：**PASS 16 · FAIL 0 · GAP 0 · INFO 0 · EXIT_CODE=0**。

关键证据：

- 第一轮真实 CLI 自动提交包含 `results/failures/aa-e2e-bad.2a351a94.failed.md`。
- 留档路径、解析错误、非法字节原文转义均命中，`parse_failure_archive=1`。
- 第二轮文件名相同、文件内容 SHA-256 相同、审计次数 **1→1**。
- 第二轮 HEAD 不变、正常结果不变、无新提交，临时受跟踪文件干净。
- 临时目录自动清理；真实仓库前后均为 209 个文件项，逐文件哈希一致且 HEAD 不变。

输出留档：`/tmp/e2e-failure-archive-selftest.txt`、`/tmp/e2e-failure-archive-drill.txt`。

## 文档与范围

`docs/PLATFORM_GUIDE.md` §3.2 已补命名、内容哈希和幂等口径。代码只改任务授权的 `hub.py`、`audit.py`、`main.py`、`tools/e2e_drill.py` 与手册；未改认领锁、DAG、适配器或 `run_once()`。

本轮云主机验证完成且无剩余 GAP；Windows 侧独立复跑留待 WorkBuddy / Muse 评审，不冒充已实测。
