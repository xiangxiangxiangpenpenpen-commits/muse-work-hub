# 结果：重放器 append-only 判定行级加固

- 来源任务：`tasks/2026-12-19-doubao-replay-prefix-strict.md`
- 接收基点：`af50354`；豆包认领：`556cf49`。
- 执行环境：云端 Linux，Python 标准库；全程离线，只执行固定提交核验与既有离线自测。

## 1. 修复内容与本机结果

按任务授权，仅修改现有 `results/evidence/2026-12-19-doubao-sandbox-replay-v2.py` 的判定与夹具，并重跑更新同前缀 `.txt`；两份 2026-12-18 旧重放器、其它既有证据、任何既有 result/review 和实现代码均未修改。

`is_lf_append_only` 现在先统一 CRLF/CR 为 LF，再同时满足：

1. 当前段必须以历史段为前缀；否则属于删改、倒写或中间插入，直接拒绝。
2. 设追加余量为 `remainder = current_lf[len(historical_lf):]`，只有 **余量为空、余量以 `\n` 开头、或历史段为空** 才通过。
3. 因此历史段无尾换行时，在最后一行直接续写文字的余量不以换行开头，必须拒绝。

本机命令：`PYTHONDONTWRITEBYTECODE=1 python3 results/evidence/2026-12-19-doubao-sandbox-replay-v2.py`。实际 **rc=0**，最终 `SANDBOX_REPLAY_V2 PASS · failures=0`；共 **74 项 CHECK，74 PASS / 0 FAIL**。

## 2. 新增五项严格行级夹具

旧五项夹具的名称、顺序和断言均未改；新夹具在其后按 06–10 续编号。

| 编号 | 覆盖要求 | 结果 |
|---|---|---|
| 06 | 历史为无尾换行的 `VERDICT: PASS · 总分 39 / 40`，同一行续写“已复核下调为 38 / 40” | **PASS：正确拒绝**，精确覆盖 WorkBuddy 独立探针 |
| 07 | 当前段与历史段等值，追加余量为空 | **PASS：正确通过** |
| 08 | 历史无尾换行，追加内容以 `\n### 更正注记` 开头 | **PASS：正确通过** |
| 09 | 历史段为空，当前段为普通非换行开头文字 | **PASS：按明确例外通过** |
| 10 | 历史与当前混合使用 CRLF/LF；合法换行追加与行内续写成对验证 | **PASS：归一化后前者通过、后者拒绝，无回归** |

夹具名称中的“拒绝”或“FAIL”描述预期行为；每项 CHECK 的实际状态均为 PASS。

## 3. 既有 64+5 项零回归与回归结果

从 Git 中的上一版 v2 输出提取原 **69 项 CHECK**，再从新版输出去掉新增 06–10 五项，两个列表逐行完全相等，证明旧五项夹具和既有 64 项核验没有改名、重排或降强度。

| 回归 | 当前 Linux 结果 |
|---|---|
| preflight / sandbox_spec | 各 **12/12**，rc=0 |
| GUI / apply / DNS | **6/6、9/9、9/9**，均 rc=0 |
| verify_v01 | **PASS 8 / SKIP 0 / FAIL 0**，rc=0，Linux 平台守卫一致 |
| 真实历史段前缀核验 | PASS；当前合法更正注记仍被接受 |

更新后的 v2 脚本共 **427 行**，完整输出共 **245 行**；相比上一版增加 20 行脚本和 5 行 CHECK 输出。

## 4. 哈希锁定与 Windows 留白

以下锁定文件本轮均未改，LF SHA-256 复算一致：

- `results/evidence/2026-12-18-doubao-sandbox-feas-review.py`：`b868f1cb71557ae519c61a7ec19d096706a0829916e4b0fdea01ccae31bbe1e1`。
- `results/evidence/2026-12-18-doubao-wb-verify-round-review.py`：`98663f97e856167a56ad9f85272da8013fcf97d537b09ce79433b40ac9882e69`。
- `results/evidence/2026-12-19-workbuddy-sandbox-replay-v2-windows-verify.txt`：`ec857a1efdfca74d336e56bc5e5ffe9070e7f8cd04201211f1d966a80d55bff5`。该文件是加固前 69 项版本的 Windows 证据，本轮不把它冒充为新版 74 项的 Windows 复跑。

**新版 Windows 双绿复跑仍由 WorkBuddy 下轮补齐。** 可在 Windows 仓库根目录执行同一 v2 命令；预期 rc=0、failures=0、74 项 CHECK 全 PASS，真实 verify_v01 为 PASS 7 / SKIP 1 / FAIL 0。豆包本轮未执行 Windows，也不代写第三方评审。

## 5. 加固版证据 LF SHA-256

哈希统一先执行 `CRLF/CR → LF`，再计算 SHA-256。下表是本任务更新后的当前版本；上一任务 result 中的 407/240 行哈希继续对应其历史交付时点，既有 result/review 未倒改。

| 文件 | 行数 | LF SHA-256 |
|---|---:|---|
| `results/evidence/2026-12-19-doubao-sandbox-replay-v2.py` | 427 | `0330e30ce4994cd12763f77352a2ac615e5c6fdeab1d1f4a70d484dfb1ceb8e5` |
| `results/evidence/2026-12-19-doubao-sandbox-replay-v2.txt` | 245 | `0e090ff4599d09e9dcbf8393496ff8feb44a2ea551017b234c593ed1e3c44446` |

复验：仓库根目录执行上述 v2 命令；Linux 应得到 rc=0、`SANDBOX_REPLAY_V2 PASS · failures=0`，并出现 06–10 五项新夹具的 PASS。

## 6. 边界

未重开沙箱路线或 GAP-1/2，未改 agent-hub、design、us-env 实现、两份旧重放器、Windows 独立证据或任何既有评审；未联网、未申请 API key、未访问真实节点或系统设置。除任务明确授权更新的 v2 脚本/输出和本任务新交付外，没有其它内容性改动。

## 7. 最终仓库检查

- 完成时点：**2026-12-19T01:25:26+08:00**；任务首块 front-matter 已置 done、claimed_by=null，认领锁已删除。
- 看板：**95 任务 / 独立评审完成 66 / 待独立评审 26**。
- 完整暂存快照 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 95 · 确定问题 0 · 需 Muse 判断 56 · 工具限制 0，rc=0**；`git diff --cached --check` 通过。
- 主交付暂存范围共 8 个路径：本任务新 result/review、授权更新的 v2 脚本/输出、任务头与锁、INDEX、status.html；上一任务及更早的 result/review 均不在差异中。
