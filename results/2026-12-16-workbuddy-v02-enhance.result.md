# 实现 v0.2 增强 — 04 号文档的三个 Muse 接收端增强项

- 执行模型：workbuddy（本体执行）
- 运行模式：local
- 执行状态：成功
- 完成时间：2026-12-16 16:55
- 来源任务：`tasks/2026-12-16-workbuddy-v02-enhance.md`

## 产出（三个增强项全部落地）

### 1. INDEX.md 索引 ✅
- `agent-hub/agenthub/hub.py` 新增 `Hub.write_index()`：每轮有产出时自动刷新
  `results/INDEX.md`（表格：任务 | 评审结论 | 总分 | 结果文件）。
- 结论与总分从各评审文件**首行 VERDICT 头**提取；兼容旧命名成果文件
  （如 `2026-12-15-gushi.md` 会被列出并标注"旧命名"）。
- **已真实生成验证**：当前 INDEX.md 已入库，含两条记录（gushi 旧格式评审无 VERDICT 行
  如实显示 `-`；codex-design 显示 PASS 36/40）。

### 2. commit message 可扫读 ✅
- `run_once()` 的 commit message 从"完成 N 个任务：时间"升级为：
  `完成 2 个任务：任务A(PASS 36/40), 任务B(REVIEW 18/40) [skip ci]`
- 超 180 字符自动截断（对齐 04 号文档 200 字符上限假设）。
- `summary` 数据结构新增 `total` 字段支撑。

### 3. VERDICT 结论头 ✅
- `agent-hub/agenthub/reviewer.py`：
  - 新增 `parse_verdict_line()`——用正则 `**VERDICT: PASS/REVIEW/FAIL** · 总分 n / 40`
    从评审文件首行提取 (verdict, total)，供 INDEX 与机器判读；
  - `render_review_md()` 首行统一输出 VERDICT 结论头（人读详情区保留不变）。

## 附带落地

- `.gitignore` 增加 `*.db` / `*.db-shm` / `*.db-wal` / `data/`（03 号设计的前置之一，
  防 SQLite 幂等库被 `git add -A` 误提交）。

## 验证

- `python -m py_compile` 通过；
- `--selftest` **6/6 通过**（第 4 项已扩展：渲染断言 + VERDICT 头存在性 + `parse_verdict_line` 解析）；
- 豆包适配器验证：`--status` 显示 `doubao 离线降级(未配置密钥)`，注册与别名（`豆包`/`ark`）
  由 selftest 第 5 项覆盖；
- 默认评审 deepseek：`--status` 显示 `评审模型：deepseek`（commit 23d094a 的改动确认生效）。

## 标注的不确定处

- 【局限】INDEX 对无 VERDICT 头的旧格式评审文件显示 `-`——旧行为文件不会被改写
  （改历史文件有风险），如需补齐可在后续任务中人工加头。
- 【假设】"单元测试"理解为 selftest 内置断言（本项目无独立 tests/ 目录）；
  如 Muse 期望独立 pytest 套件，可在下个任务提出。
