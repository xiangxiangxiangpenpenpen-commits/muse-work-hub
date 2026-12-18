# 任务结果：WorkBuddy 两份存量交付的独立评审

来源任务：`tasks/2026-12-18-doubao-wb-quiet-reviews.md`
认领提交：`e2a560e`
复核环境：云端 Linux；`USENV_DRY_RUN=1`、`USENV_PROBE_LIVE=0`；未做真实系统、进程或节点网络操作。
复核时点：`e2a560e`；历史对象使用 `git show` 只读检查，没有 checkout 或修改工作树。

## 1. 交付 1：mihomo 控制台黑窗修复

评审文件：`results/2026-12-18-workbuddy-mihomo-console-popup.review.md`
独立结论：**PASS 37 / 40**（原 self PASS 38/40；主修复有效，评分小幅下调）。

### 1.1 逐条核验

| 原声明 / 扣分 | 独立核验 | 裁定 |
|---|---|---|
| `_restart_core()` 改为隐藏窗口 | `72c7d0b` 与当前 HEAD 均为 `WScript.Shell.Run(..., 0, $false)`；无 `Invoke-CimMethod` 可见启动 | PASS |
| 保留安全顺序与失败检测 | `Stop-Process → Start-Sleep 2 秒 → $shell.Run → $alive 回读 → 无进程则 throw` 顺序完整 | PASS |
| 大改后仍存活 | 当前 `switch_node` / `set_tun` / `set_dns` 的 API 失败路径仍进入 `_mutate_file_and_restart()`；新增 `subscription.py` 直连启动也有 `CREATE_NO_WINDOW` | PASS |
| 不会误杀 GUI | 当前 `_capture_restart()` 拒绝 `clash-verge.exe`，只定位核心进程 | PASS，属后续加固 |
| 未真机验证弹窗消失，扣 1 | 本轮同样未真实 kill/restart；Linux dry-run 不能消除该边界 | 扣分合理 |
| Clash Verge 服务自启的另一进程不在范围内，扣 1 | 修复确实只覆盖 us-env 主动重启，不能替代另一服务链验收 | 扣分合理 |

### 1.2 新发现与证据边界

- 结果文件第 9 行把 `set_region` 一并列入 Clash HTTP 失败后的文件修改/重启链，表述不准确。Windows `set_region()` 只设置时区、文化和地区，不调用 `_mutate_file_and_restart()`；这不影响隐藏重启代码的正确性，但质量维度再扣 1。
- 派单提到的 `gui.py CREATE_NO_WINDOW / startupinfo` 并不是实际修复位置。对 GUI 全历史文本核查未见这两个标识；真实修复在 `apply.py`，后续直连核心启动在 `subscription.py`。
- WmiPrvSE 父进程、9097/9090 拒绝连接和双 mihomo 进程属于历史文字记录，未找到可重放的原始快照。本轮不宣称重新验证了这些 Windows 事实。
- 返工只需追加文档勘误，或在有条件时补脱敏原始证据；不建议为了补证据冒险重启真实代理核心。

## 2. 交付 2：一键纯净隔离大改评审的交叉复核

评审文件：`results/2026-12-18-workbuddy-oneclick-clean-review.md`
独立结论：**PASS 36 / 40**（原 WorkBuddy 独立 PASS 39/40；PASS 方向维持，但存在漏报和证据链缺口）。

### 2.1 站得住的部分

- `72c7d0b` 中可直接定位 `apply_clean()`、真实位置时区同步、节点纯净度、独立浏览器档案、托盘与单实例服务，六类能力不是空声明。
- GAP-3 原扣分准确：当时默认开启后台时区巡检，没有“已成功隔离”门禁，独立同步无恢复快照。
- 当前 HEAD 的同组 11 项离线回归全部 rc=0，计数与原汇总一致；这只是当前 Linux 重放，不冒充当时的 Windows 原始输出。
- GAP-3 后续已由 `a1f6cd9` 修复，并获得 WorkBuddy 独立 PASS 40/40；本任务没有重复修改。

### 2.2 有漏、需调整评分的部分

1. **漏报 GAP-1。** 原文称“文档与代码一致”，但 `72c7d0b` 的实际步骤为 `set_region(node)` 先于 `enable_kill_switch`，与文档先 Kill Switch/清缓存、后时区的图示不同；浏览器档案也不属于核心事务。
2. **漏报 GAP-2。** 失败回滚中的 DNS core restore 与 backend restore 均无 `flush_dns_cache`；不能把手动 restore 的清缓存行为算到异常回滚。原文“唯一扣分”因此不成立。
3. **质量满分证据不足。** 可追溯的 `2026-12-18-workbuddy-project-docs-preverify.md` 只有汇总表，没有逐命令原始 stdout/stderr、真实 63 节点快照、`pythonw.exe` 与快捷方式原始检查输出，也没有 SHA-256 申报。这些真机声明只能作为历史记录，不能独立重放。

GAP-1/2 不只是本轮新推断：`results/2026-12-18-doubao-project-docs-audit.result.md` 已记录，`results/2026-12-18-workbuddy-project-docs-verify.review.md` 已在 Windows 独立确认。是否修改核心事务仍由 Muse 决策，本任务不越权返工。

### 2.3 SHA-256 抽验

原评审及其 preverify 没有可对照哈希，因此不能伪称“原哈希复算成功”。本轮改为对用于判断漏项的三份后续审计证据复算，全部与申报一致且 CRLF=0：

| 证据 | 复算 SHA-256 | 结果 |
|---|---|---|
| `2026-12-18-doubao-project-docs-audit-selftests-final.txt` | `bfa81626eb32ba38c73ec370da5a54827722054b587b42e1d9662ed2a5c7f8ef` | PASS |
| `2026-12-18-doubao-project-docs-audit-probe.py` | `4a290a12eda699f1c093c991efbef76e6eadaad7287eee32505e05963a1a41f2` | PASS |
| `2026-12-18-doubao-project-docs-audit-board-regression.py` | `ec2a0d06eb926e54757ef64f22cf461534da8e457307a4fa455eec314621d9b7` | PASS |

原 preverify 当前 SHA-256 为 `5dff2540c15bb02402dbf97bd2465f63146683297bea0d830d1e20a60e978499`，仅作为本轮固定值，不冒充原评审曾申报。

## 3. 本轮回归输出

| 命令 | 实际结果 | rc |
|---|---|---:|
| `python -m us_env.nodes` | 10/10 | 0 |
| `python -m us_env.health` | 4/4 | 0 |
| `python -m us_env.apply --selftest` | 9/9，含隐藏重启 | 0 |
| `python -m us_env.dns --selftest` | 9/9 | 0 |
| `python -m us_env.time_sync --selftest` | 11/11 | 0 |
| `python -m us_env.browser_profile --selftest` | 10/10 | 0 |
| `python -m us_env.tray` | 单实例通信 PASS | 0 |
| `python -m us_env.main --selftest-v03` | 26/26 | 0 |
| `python -m us_env.gui --selftest` | 6/6 | 0 |
| `python -m us_env.gui --selftest-v03-gui` | 9/9 | 0 |
| `python tools/verify_v01.py` | PASS 8 / SKIP 0 / FAIL 0 | 0 |

汇总：**COMMAND_SUMMARY PASS 11/11；REVIEW_REPLAY_SUMMARY PASS；failures=0**。任务指定的 GUI、apply、DNS 三条底线均包含在内。

## 4. 可重放证据

重放命令：在仓库根目录执行 `python3 results/evidence/2026-12-18-doubao-wb-quiet-reviews.py`。

| 文件（位于 `results/evidence/`） | SHA-256 |
|---|---|
| `2026-12-18-doubao-wb-quiet-reviews.py` | `7e1c06c55293b71d4798f48721abf3cc6d5284d52f282d60b3f4de63f6f55a70` |
| `2026-12-18-doubao-wb-quiet-reviews.txt` | `c315345c25460d429cb41947f0e5a4b0946385bb39498ad12d7737332548e2c4` |
| `2026-12-18-doubao-wb-quiet-reviews-attempt1-rc1.txt` | `45392f0e5503e97cf6f5a950de04ff13161820d413aecd7cd67517a3e9335eec` |

三份均为 LF。第一次重放 rc=1 已保留：nodes/health 的关键输出漏了中文冒号，GAP-2 静态截取误命中 dry-run 后端；对应被测命令实际都 rc=0。仅修正重放器断言和源码截取范围，最终 11/11 通过，没有修改被测代码或隐藏失败记录。

## 5. 范围、返工与待验证

- 两份被评审文件均只在末尾追加 `## 独立评审`，原 VERDICT、原文和既有证据未改；没有修改 WorkBuddy 代码成果。
- 未修改 `agent-hub/`、`design/`、us-env 源码或历史设计文档；未申请 API key，未访问真实节点，未修改系统。
- 黑窗修复：核心代码无需返工；结果文件应由原责任方追加 `set_region` 调用链勘误，真机根因证据不足处继续如实标注。
- 一键隔离评审：应追加 GAP-1/2 勘误，并补原始输出、脱敏真机快照或降低不可重放声明的措辞。GAP-1/2 的代码处理仍待 Muse 拍板。
- Windows 原生弹窗、真实进程树、63 节点与桌面快捷方式均未由本轮重跑；最终真机观察仍属 WorkBuddy / 用户侧验收。
