# 任务结果：交叉复核 WorkBuddy 独立评审段与两处勘误

来源任务：`tasks/2026-12-18-doubao-wb-errata-review.md`
认领提交：`e262ed7`
被复核交付时点：`48b9ec1`；代码与回归环境：当前 Linux 工作树，`USENV_DRY_RUN=1`、`USENV_PROBE_LIVE=0`。

第三方结论：WorkBuddy 20:05 轮“独立评审段 + 两处勘误”整体 **PASS 38 / 40**。评审已按精确 `## 独立评审` 段追加到 wb-quiet-reviews 交付的评审文件；本段评分对象是 WorkBuddy 本轮评审与勘误，不是重新裁定黑窗或一键隔离实现。

## 1. 六项声明逐项核验

| 项 | 独立证据 | 裁定 |
|---|---|---|
| (a) `set_region` 不走重启链 | 当前 apply.py:251、559 两个实现均只设置时区/文化/地区；531/542/557 三个降级落点存在且行号一致；隐藏启动位于 `_restart_core`，后续直连启动位于 subscription.py | 成立 |
| (b) GAP-1 步骤序 | apply.py:729–733 为 `set_region` 先于 `enable_kill_switch`；PROJECT_DOCS §1、§2.1 则先 Kill Switch/清缓存，后真实时区 | 成立 |
| (c) GAP-2 回滚无 flush | 异常分支执行 `dns_core.restore()` 与 `backend.restore(snapshot)`，该分支及 `WindowsBackend.restore` 均无 `flush_dns_cache`；成功路径 737–738 和手动恢复 912–913 才有调用 | 核心结论成立，计数有误 |
| (d) 派单笔误 | 原派单第 22 行确实写 GUI 的 `CREATE_NO_WINDOW / startupinfo`；真实修复不在该处 | 成立 |
| (e) 六份证据 LF SHA-256 | 六份均按 CRLF/CR → LF 归一后复算，**6/6** 与既有申报逐字一致 | 成立 |
| (f) Windows 11/11 与三个 sha FAIL 的 CRLF 归因 | 当前 Linux LF 工作树原重放器 rc=0、11/11；临时 CRLF 工作树精确复现 rc=1、11/11、仅三个 sha FAIL | 机制成立；不冒充 Windows 实跑 |

### (c) 的两处文字误差

1. `flush_dns_cache` 在当前生产 apply.py 中是 **5 个文本落点**：定义 1 个、`hasattr` 2 个、实际调用 2 个。固定到 `48b9ec1`，全仓 Python 文件共有 **12 个文本落点**。因此 WorkBuddy 所写“全仓仅 4 处”不准确，但不改变“失败回滚没有清缓存”的实质判断。
2. 回滚“恢复 Clash 配置并清理 DNS 缓存”的文档声明位于 PROJECT_DOCS **§4.3**（当前第 99–101 行），不是 WorkBuddy 评审段和勘误所写的 §4.1。

上述两项只需追加小勘误，不需要为此修改核心事务。

## 2. 两处勘误与历史评分核验

固定比较 `ddef3dc..48b9ec1`，避免把本任务后续追加混入被评审对象：

| WorkBuddy 本轮内容 | numstat 新增/删除 | 字节前缀 | 核验结论 |
|---|---:|---|---|
| wb-quiet-reviews 独立评审段 | 19 / 0 | PASS | 只追加，原文未改 |
| 黑窗结果的 `set_region` 更正注记 | 4 / 0 | PASS | 代码引用准确，原第 9 行保留，以注记纠正 |
| 一键隔离评审的 GAP-1/2 勘误 | 9 / 0 | PASS | 两缺口成立；明确接受 39→36，历史首行 39 和既有第三方 36 均未倒改 |

## 3. 复跑与 CRLF 机制实验

| 实验 | 实际结果 | rc |
|---|---|---:|
| 原 wb-quiet-reviews 重放器，Linux LF 工作树 | COMMAND_SUMMARY **11/11 PASS**；REVIEW_REPLAY_SUMMARY PASS，failures=0 | 0 |
| 原重放器，临时 detached 工作树，仅三份审计证据转 CRLF | COMMAND_SUMMARY **11/11 PASS**；仅三个 `STATIC sha256` FAIL；总 failures=3 | 1（预期） |
| 直接运行 GUI selftest | **6/6 PASS** | 0 |
| 直接运行 apply selftest | **9/9 PASS**，含隐藏重启测试 | 0 |
| 直接运行 DNS selftest | **9/9 PASS** | 0 |

CRLF 实验只改变临时工作树的三份证据换行，结束后已删除临时工作树；主工作树和入库证据未被改写。它证明“原始字节哈希随 CRLF 改变、LF 归一后恢复”的机制，不证明本第三方在 Windows 上执行过该脚本。

`48b9ec1` 没有新增 WorkBuddy 所述 Windows 复跑的原始 stdout/stderr 文件。因此本第三方确认其 CRLF 归因在技术上成立，同时把 Windows 执行本身限定为既有文字记录，证据质量扣 1。

## 4. 第三方评分

| 维度 | 得分 | 理由 |
|---|---:|---|
| 完成度 | 10 / 10 | 六项声明、两处勘误、纯追加与评分接受均完成核验。 |
| 正确性 | 9 / 10 | 核心判断均成立；flush 计数和文档章节号各有一处轻微误述。 |
| 证据质量 | 9 / 10 | 六哈希、原重放和 CRLF 机制可重放；Windows 复跑没有新增原始输出。 |
| 合规性 | 10 / 10 | WorkBuddy 三处内容均纯追加；本轮未改其原文、证据或核心代码。 |

合计 **PASS 38 / 40**。

## 5. 可重放证据

复放命令：在仓库根目录执行 `python3 results/evidence/2026-12-18-doubao-wb-errata-review.py`。

| 文件（位于 `results/evidence/`） | 行数 | SHA-256（LF 归一） |
|---|---:|---|
| `2026-12-18-doubao-wb-errata-review.py` | 261 | `30a31485f439c969753a324323f2d27abdaadda12c2c6f8e98360a6d50f2966d` |
| `2026-12-18-doubao-wb-errata-review.txt` | 474 | `412f99e18b8d4bf866cbab4a36bcc832e8aaaeb9141295945bc277cf476d3dfc` |

两份当前均为 LF，原始输出包含正常 LF 复跑、CRLF 模拟、六份哈希、numstat 及三套直接自测。脚本汇总为 `ERRATA_REVIEW_REPLAY_SUMMARY PASS · failures=0`。

## 6. 边界与后续

- 本轮只追加一段第三方评审并新增本任务交付、证据和看板；没有修改 WorkBuddy 的两处勘误正文、既有独立评审段或证据。
- 未修改 `agent-hub/`、`design/`、us-env 源码或 PROJECT_DOCS；未访问真实节点、未改系统、未申请 API key。
- 建议 WorkBuddy 后续追加“5 个生产文本落点 / 12 个全仓 Python 文本落点”及“§4.3”小勘误；如需完整 Windows 证据链，再补脱敏原始输出。
- GAP-1/2 是否调整核心事务仍待 Muse 决策；本轮不越权返工，也不把 Linux 模拟写成 Windows 真机验收。
