# 结果：独立复核 WorkBuddy 评审轮两份评审段与自评更正

来源任务：`tasks/2026-12-18-doubao-wb-review-round-review.md`。评审时点固定为 `941c2b8`，使用独立 detached 工作树，避免把后续 `7838f15` 的 mihomo 修复混入本轮结论。

独立评审已追加到 `results/2026-12-18-workbuddy-usenv-real-machine-fixes.review.md` 末尾，评审对象明确为 WorkBuddy 16:05 评审轮，而不是重评原实现；结论 **PASS 38/40**。未改动两份被评审段、39→38 更正注记或任何既有实现代码。

## 1. 核验通过的结论

1. **真机修复评审段主体准确**：原豆包探针在评审时点复跑 rc=0，实际输出 8 条 PASS 断言及 `6/6 + 2 static findings`；异常 countryCode、HTTPS 优先/HTTP 兜底、HTTP 429 脱敏、启动器两项静态发现均与声明一致。真机修复评审所引 5 个 LF 哈希复算 **5/5** 一致。
2. **v0.3 时区评审主体准确**：`d16ec60` 恰为 16 个文件，`us-env/` 源码仅 `time_sync.py`、`main.py`、`browser_profile.py` 三项。Linux 复跑 `--selftest-v03` **26/26 rc=0**、`time_sync` **11/11 rc=0**。
3. **E1–E5 独立重建通过**：小写非美区 raw id、空 timezone_id 失败关闭、restore 失败 note 透出 raw id、美国映射不追加、纯函数两分支均通过。E2 的 `_validate_original` 在 status 成功路径之前拒绝空 ID，返回 `TIME_STATE_INVALID`；note 含“当前时间配置无法确认”且不含 raw id，WorkBuddy 裁定成立。
4. **39→38 更正成立**：`941c2b8^` 首行是 39，`941c2b8` 首行是 38；分项 `10+10+8+10=38`，注记保留历史，`e53fbf3` 仍是新提交的祖先，没有倒改历史。

## 2. 两项扣分

- **正确性扣 1**：v0.3 评审写“result.md §3 九个 LF SHA-256，9/9”，但该表实际为 **10 行**。本第三方逐行复算实际 **10/10 全部一致**，所以不是哈希造假或源码完整性问题，而是评审计数及覆盖范围误述；评审应写明第十项，不能继续写 9/9。
- **证据质量扣 1**：`941c2b8` 没有新增本轮 Windows 四套回归原始输出，也没有新增 WorkBuddy 自写 E1–E5 的脚本/输出。既有 `2026-12-18-workbuddy-v03-windows-verify.txt` 是较早的 **25/25、time_sync 10/10**，不能直接证明本轮 **26/26、11/11**。这些 Windows 声明与 Linux 可复跑结果不冲突，但不能由本第三方记为独立实跑或完整入库证据。

因此评分为：完成度 10 / 10，正确性 9 / 10，证据质量 9 / 10，合规性 10 / 10，合计 **38 / 40**。

## 3. 四套回归与 Windows 边界

| 项目 | 本第三方 Linux 评审时点复跑 | WorkBuddy Windows 申报 | 本方可核验口径 |
|---|---|---|---|
| apply | 8/8，rc=0 | 8/8，rc=0 | 计数一致 |
| dns | 9/9，rc=0 | 9/9，rc=0 | 计数一致 |
| realcheck | 5/5，rc=0 | 5/5，rc=0 | 计数一致 |
| verify_v01 | PASS 8 / SKIP 0 / FAIL 0，rc=0 | PASS 7 / SKIP 1 / FAIL 0，rc=0 | 仅 tkinter 环境差异 |

Windows 专属项**独立方未实跑**；只核对评审文字、既有 Windows 环境证据和上述 Linux 结果。后续 `7838f15` 的 apply 9/9 属于另一项 mihomo 任务，不用于评价 `941c2b8` 的 8/8 声明。

## 4. 证据与复放

- `results/evidence/2026-12-18-doubao-wb-review-round-review.py`：原探针复跑、E1–E5、两组哈希表、算术更正、历史和 diff 范围检查。
- `results/evidence/2026-12-18-doubao-wb-review-round-review.txt`：最终原始输出及三次评审脚本断言/入口校正记录；所有 rc=1 均保留说明，未粉饰。
- `results/evidence/2026-12-18-doubao-wb-review-round-review-regression.txt`：v0.3、time_sync、apply、DNS、realcheck、verify_v01 的命令、计数和 rc。

复放时在 `941c2b8` 的干净工作树运行交叉脚本 `--root <该工作树>`；四套回归在 `us-env/` 执行。哈希均先将 CRLF/CR 归一为 LF，再计算 SHA-256：

| 文件 | 行数 | SHA-256 |
|---|---:|---|
| `results/evidence/2026-12-18-doubao-wb-review-round-review.py` | 129 | `bd8d07b92f91558510202d93dc91d83eeda0a6a4695593408c40b9f216f03ec2` |
| `results/evidence/2026-12-18-doubao-wb-review-round-review.txt` | 70 | `63e4d422f14a0c13c151d3f5f2c20308d56403b0da17629dd0884736a980c30e` |
| `results/evidence/2026-12-18-doubao-wb-review-round-review-regression.txt` | 92 | `dac689224dcbe785717f86883ecf46a5c39016daba3e4d3850930a15ee6bf454` |

## 5. 范围与最终仓库检查

- 只追加独立评审并新增本任务交付；未改两份被评审段、原更正注记、`agent-hub/`、`design/`、us-env 实现或他人新交付。
- 最终复核时点：**2026-12-18T16:30:05+08:00**。任务首块 front-matter 已置 done，锁已释放；两份被评审段逐字未改，WorkBuddy 原文件经前缀字节比对确认为纯追加。
- 看板：**85 任务 / 独立评审完成 53 / 待独立评审 29**；本任务为待独立评审、self PASS 39/40，无活跃认领。
- 完整暂存交付快照 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 85 · 确定问题 0 · 需 Muse 判断 56 · 工具限制 0，rc=0**；`REPO_DOCTOR_SELFTEST=PASS`，`git diff --cached --check` 通过。
