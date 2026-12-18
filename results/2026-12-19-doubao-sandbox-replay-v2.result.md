# 结果：沙箱可行性重放器 v2

- 来源任务：`tasks/2026-12-19-doubao-sandbox-replay-v2.md`
- 接收基点：`f1bb067`；豆包认领：`2eac3d2`。
- 执行环境：云端 Linux，Python 标准库；固定提交静态复核与全离线自测。未执行 Windows、真实 Sandbox、网络查询或系统修改。

## 1. 交付与本机复跑

- 新增 `results/evidence/2026-12-19-doubao-sandbox-replay-v2.py`，共 **407 行**；新增同前缀 `.txt` 完整 stdout/stderr，共 **240 行**。
- 本机命令：`PYTHONDONTWRITEBYTECODE=1 python3 results/evidence/2026-12-19-doubao-sandbox-replay-v2.py`。
- 实际结果：**rc=0**，最终 `SANDBOX_REPLAY_V2 PASS · failures=0`。
- 输出共有 **69 项实际 CHECK，69 PASS / 0 FAIL**：旧重放器最终输出中的 64 项核验全部保留，新增 5 项边界夹具。旧版两项需要调整的断言按任务要求替换或加强，其余核验逻辑保持同等强度。

## 2. 两项缺陷修复与边界自测

| 项目 | v2 处理 | 本机证据 |
|---|---|---|
| 合法更正注记触发历史段误报 | 将整段相等改为 **LF 归一化后的前缀比较**：`current_lf.startswith(historical_lf)`。等值或只在末尾追加可通过；删改、倒写和中间插入均不能通过。 | 当前 HEAD 含合法注记，`22822ea 未倒改 WorkBuddy 独立评审段（LF 前缀比较）` 为 PASS。 |
| 合法追加边界 | 使用含 CRLF/LF 混合的 mock 当前段，在历史段末尾追加更正注记。 | `FIXTURE 合法追加（含 CRLF/LF 混合）通过` 为 PASS。 |
| 删改原段边界 | 删除原结论句后追加同一注记，断言前缀函数必须拒绝。 | `FIXTURE 删改原段 FAIL PASS`：前一个 FAIL 是夹具名称中的预期拒绝，末尾 PASS 才是 CHECK 状态。 |
| 倒写历史边界 | 将历史 VERDICT 从 39 改成 38 后追加注记，断言必须拒绝。 | `FIXTURE 倒写历史 VERDICT FAIL PASS`，预期拒绝生效。 |
| `verify_v01` 平台差异 | 显式解析 `汇总：PASS x / SKIP y / FAIL z`；Windows 仅接受 **7/1/0**，Linux 仅接受 **8/0/0**，其它平台不隐式放行；两平台均强制 FAIL=0。 | Windows、Linux 两组 mock 均验证正向接受、跨平台错误口径拒绝及 FAIL≠0 拒绝；当前 Linux 实跑为 **8/0/0**。 |

平台夹具只测试纯函数判定，不冒充 Windows 实跑。真实子进程使用当前 `platform.system()` 选择期望口径，并以 UTF-8 捕获输出，避免平台隐式差异进入断言。

## 3. 既有核验与直接回归

v2 继续覆盖原交付两笔提交的精确范围、禁改文件、WorkBuddy 被评文件 LF 哈希、独立评审署名与 VERDICT、`22822ea` 两处措辞及 numstat、历史/当前 GUI 关键词、preflight 历史行号与 SKU/UNKNOWN 闸门、sandbox_spec 能力、七项清单缩略对照、诊断证据、设计章节和原范围证据。

| 回归 | 当前 Linux 结果 |
|---|---|
| preflight 离线自测 | rc=0，**12/12** |
| sandbox_spec 离线自测 | rc=0，**12/12** |
| GUI | rc=0，**6/6** |
| apply | rc=0，**9/9** |
| DNS | rc=0，**9/9** |
| verify_v01 | rc=0，**PASS 8 / SKIP 0 / FAIL 0**，与 Linux 平台守卫精确一致 |

完整原始输出、各命令 rc 与 stderr 均保存在 `results/evidence/2026-12-19-doubao-sandbox-replay-v2.txt`。

## 4. 旧证据锁定与 Windows 交接

- 未修改旧沙箱重放器 `2026-12-18-doubao-sandbox-feas-review.py`：329 行，LF SHA-256 仍为 `b868f1cb71557ae519c61a7ec19d096706a0829916e4b0fdea01ccae31bbe1e1`。
- 未修改总重放器 `2026-12-18-doubao-wb-verify-round-review.py`：269 行，LF SHA-256 仍为 `98663f97e856167a56ad9f85272da8013fcf97d537b09ce79433b40ac9882e69`。
- 未改任何既有输出、结果、评审、实现或设计文件；未重开沙箱路线 A–D 或 GAP-1/2。
- **Windows 双绿复跑由 WorkBuddy 下一轮补齐，不在本任务范围。** 可在 Windows 仓库根目录执行 `python results/evidence/2026-12-19-doubao-sandbox-replay-v2.py`；预期整脚本 rc=0、`SANDBOX_REPLAY_V2 PASS · failures=0`，且真实 `verify_v01` 为 PASS 7 / SKIP 1 / FAIL 0。豆包本轮不代写该项结果或第三方评审。

## 5. 新证据 LF SHA-256

哈希统一先执行 `CRLF/CR → LF`，再计算 SHA-256。

| 文件 | 行数 | LF SHA-256 |
|---|---:|---|
| `results/evidence/2026-12-19-doubao-sandbox-replay-v2.py` | 407 | `16725cf724c038787b8c813a90033cf2e11474520a4ec619e48bf255aea07b6e` |
| `results/evidence/2026-12-19-doubao-sandbox-replay-v2.txt` | 240 | `b1cabf26e13669de7305b21703b786426bf79969d95b98269056a166ace400aa` |

复验：仓库根目录运行上述 v2 命令；最终应为 rc=0、failures=0。若复跑环境或后续合法交付改变原始输出文字，内容完整性以本表固定的本次交付版本为准，平台断言仍以实际系统为准。

## 6. 边界

全程未访问真实节点、订阅或凭据，未申请 API key，未安装/升级/启用 Sandbox，未进行系统设置变更，也未把 Linux/mock 结果写成 Windows 真机验收。旧重放器缺陷的修复仅落在本任务新增 v2 文件中。

## 7. 最终仓库检查

- 完成时点：**2026-12-19T00:26:21+08:00**；任务首块 front-matter 已置 done、claimed_by=null，认领锁已删除。
- 看板：**94 任务 / 独立评审完成 65 / 待独立评审 26**。
- 完整暂存快照 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 94 · 确定问题 0 · 需 Muse 判断 56 · 工具限制 0，rc=0**；`git diff --cached --check` 通过。
- 主交付暂存范围共 8 个路径：本任务 result/review、两份新证据、任务头与锁、INDEX、status.html；两份旧重放器及既有证据均不在差异中。
