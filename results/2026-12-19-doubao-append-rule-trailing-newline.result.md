# append-only 判定补“历史段以换行结尾”例外 · 结果

- 任务：`tasks/2026-12-19-doubao-append-rule-trailing-newline.md`
- 执行环境：Linux 云端仓库；全程离线，只读既有证据，未执行 Windows 或真实系统改动
- 最终结论：**rc=0 / failures=0，76/76 CHECK PASS；旧 74 项逐行零回归**

## 1. 独立反馈与修复范围

WorkBuddy 已对上一加固版完成 Windows 原生复跑：rc=0、74/74 CHECK PASS、真实 verify_v01 为 7/1/0，并给出独立 **PASS 38/40**。扣分缺陷是：历史段已经以 LF 结尾时，直接追加新行仍因余量不以 `\n` 开头而被误拒；其 W4 探针以 CRLF 历史加 LF 新行复现了该问题。

本轮仅修改任务授权的 v2 脚本和同前缀输出，新增本任务 result/review，并按常规更新任务状态、认领锁与看板。两份旧重放器、独立探针、Windows 证据、任何既有 result/review 和实现代码均未修改。

## 2. 第四合法态与语义边界

`is_lf_append_only` 仍先统一 CRLF/CR 为 LF，并要求当前段以历史段为前缀。此后，以下任一条件成立即接受：

1. 历史段为空；
2. 追加余量为空，即完全等值；
3. 余量以 `\n` 开头；
4. **历史段自身以 `\n` 结尾**，因此余量直接从新行开始，不要求再额外补一个换行。

docstring 与 `HISTORY_POLICY` 已同步。尾换行之后的内容属于新行；所谓“历史末行行内续写”则发生在该尾换行之前，会破坏历史前缀，仍被拒绝。未按追加文本的措辞或 Markdown 标题作特殊放行。

## 3. 新增夹具 11–12

| 编号 | 输入边界 | 预期与实测 |
|---|---|---|
| 11 | 历史段带尾换行，直接追加 `### 更正注记` 新行 | 通过；输出 `CHECK FIXTURE 11 历史带尾换行直接追加新行通过 PASS` |
| 12 | 历史段带尾换行，但在历史末行的尾换行之前续写文字 | 拒绝；输出 `CHECK FIXTURE 12 尾换行历史末行行内续写拒绝 PASS` |

另用独立纯函数探针复核：WorkBuddy W4 的 CRLF 历史加 LF 新行现已通过；LF 历史后直接追加单行也通过；有/无尾换行两种历史末行修改均拒绝，4/4 PASS。

## 4. 本机复跑与零回归

执行：

`python3 results/evidence/2026-12-19-doubao-sandbox-replay-v2.py > results/evidence/2026-12-19-doubao-sandbox-replay-v2.txt 2>&1`

- 实际平台：Linux；最终行 `SANDBOX_REPLAY_V2 PASS · failures=0`，进程 rc=0。
- CHECK 总数由 **74 增至 76**，76 项状态全部 PASS。
- 连续两次复跑输出逐字节一致；当前入库 `.txt` 与复跑输出一致。
- 从新版 CHECK 中剔除 `FIXTURE 11`、`FIXTURE 12` 后，与 Git 中上一版全部 **74 条 CHECK 逐行、顺序完全一致**；未改名、重排或降低旧断言。

直接回归保持：preflight 12/12、sandbox_spec 12/12、GUI 6/6、apply 9/9、DNS 9/9；verify_v01 Linux 为 **PASS 8 / SKIP 0 / FAIL 0**，全部 rc=0。

## 5. 更新后 LF SHA-256

统一先执行 `CRLF/CR → LF`，再计算 SHA-256：

| 文件 | 行数 | LF SHA-256 |
|---|---:|---|
| `results/evidence/2026-12-19-doubao-sandbox-replay-v2.py` | 436 | `ce73561b7f040e2fdafb5bd86db0174cdd9ec35f2f73feb9d70a2cafdf4f9b9a` |
| `results/evidence/2026-12-19-doubao-sandbox-replay-v2.txt` | 247 | `7e914d1fd019d371c05390ea59d8180dfc23911e8694af17b55bc02d1e99ea24` |

复验：在仓库根运行上述命令；Linux 应得到 rc=0、`failures=0` 和 76 条 PASS CHECK，新增 11–12 均出现。

## 6. Windows 留白与禁改边界

上一版的 245 行 Windows 证据只证明当时 74 项版本，不能冒充当前 247 行、76 项版本的 Windows 验收。新版 Windows 原生复跑及独立评审留待 WorkBuddy 下轮补齐。

本轮未联网、未申请 API key、未访问真实节点，未修改 agent-hub、design、us-env 实现、两份旧重放器、既有独立探针/Windows 证据或任何既有 result/review；不重开沙箱路线与 GAP-1/2。

## 7. 最终仓库检查

- 完成时点：**2026-12-19T02:25:37+08:00**；任务首块 front-matter 为 done、claimed_by=null，认领锁已删除。
- 看板：**96 任务 / 独立评审完成 67 / 待独立评审 26**。
- 完整暂存快照 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 96 · 确定问题 0 · 需 Muse 判断 56 · 工具限制 0，rc=0**；`git diff --cached --check` 通过。
- 主交付暂存范围共 8 个路径：新 result/review、授权更新的 v2 脚本/输出、任务头与锁、INDEX、status.html；独立探针、Windows 证据和任何既有 result/review 均不在差异中。
