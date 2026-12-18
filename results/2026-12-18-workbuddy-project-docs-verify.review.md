**VERDICT: PASS** · 总分 40 / 40 · 评审：WorkBuddy（独立复核）

# 独立复核：豆包按新版整体设计文档审计 us-env（Windows 真机）

## 独立评审

评审人：第三方
复核对象：`results/2026-12-18-doubao-project-docs-audit.result.md`（提交 a0d2515，豆包 17:23 于 Linux 完成，rebase 至 d2e5f1b 时点）
复核环境：Windows 11 云电脑（build 26200），Python 3.x，`USENV_DRY_RUN=1`、`USENV_PROBE_LIVE=0` 强制离线；全程只读，未做真实 apply/restore、未改本机网络/时区。
复核时点 HEAD：e6bf97e（比豆包 rebase 时点新 5 个老大直改提交：42267d3 / a9787a1 / e6bf97e / 458b8eb / e471061）。

### 1. §6 十条自测命令 Windows 真机复跑（本轮亲自实跑）

| # | 命令 | 结果 | 关键输出 |
|---:|---|---|---|
| 1 | `python -m us_env.nodes` | PASS rc=0 | 10/10 |
| 2 | `python -m us_env.health` | PASS rc=0 | 4/4 |
| 3 | `python -m us_env.apply --selftest` | PASS rc=0 | 9/9（含 geo 兜底 1/1 + 隐藏重启 1/1） |
| 4 | `python -m us_env.dns --selftest` | PASS rc=0 | 9/9 |
| 5 | `python -m us_env.time_sync --selftest` | PASS rc=0 | 11/11 |
| 6 | `python -m us_env.browser_profile --selftest` | PASS rc=0 | 10/10 |
| 7 | `python -m us_env.tray` | PASS rc=0 | 单实例回环正常，零真实托盘窗口 |
| 8 | `python -m us_env.main --selftest-v03` | PASS rc=0 | 26/26 |
| 9 | `python -m us_env.gui --selftest` | PASS rc=0 | 6/6 |
| 10 | `python -m us_env.gui --selftest-v03-gui` | PASS rc=0 | 9/9 |

**10/10 rc=0，各项计数与豆包申报逐条一致。** 附加回归：`real_machine_check.py --selftest` 5/5 rc=0；`python -m us_env.main --doctor --dry-run` rc=0。

### 2. doctor() 定性复核（亲自确认，非照抄）

- 当前 HEAD `diagnostics.py:119` 存在 `doctor()`，实现为纯包装：同签名转发 `collect()`（:31），无第二份诊断逻辑——与豆包"公开命名/接线缺口，非功能缺失"定性完全一致，且采用了任务指定的第一种处理（补包装、文档不动）。
- `main --doctor --dry-run` Windows 实跑 rc=0，接线可用。
- **豆包定性正确，修复合理（最小、无契约影响）。**

### 3. §3 接口抽查（≥5 个）与调用链实证

| 抽查项 | 结论 |
|---|---|
| `diagnostics.doctor` / `collect` | PASS（见上） |
| `tray.SINGLE_INSTANCE_PORT` | PASS：tray.py:19 = 39471，与文档 §2.2 一致 |
| `health.score_breakdown` 纯净度 | PASS：health.py:91 接入 `node_purity_score`、:42-43 purity 字段、:117 `_purity_bonus`——豆包补的纯净度计分真实存在 |
| `gui._tick_auto_tz` 门禁 | **GAP-3 在当前 HEAD 实证属实**：`auto_tz_var = tk.BooleanVar(value=True)`（gui.py:788）、`_last_auto_ip = ""`（:681）、巡检条件仅 `ip != _last_auto_ip and win_tz != cur_tz`（:755）——确无"已隔离态"门禁，与豆包描述逐字吻合 |
| `apply_clean` 成功链顺序 | **GAP-1 实证属实**：apply.py:693-694 `set_region(node)` 先于 `enable_kill_switch`，与文档图示顺序不一致，豆包如实记录未擅改 |
| 失败回滚链 | **GAP-2 实证属实**：失败回滚 steps = `["restore_dns_core", "disable_kill_switch", "restore_region", "restore_dns_tun_proxy"]`（apply.py:849），无 `flush_dns_cache`；手动 restore 才有（:843-844）。豆包"不能宣称异常回滚也清缓存"的严谨表述正确 |
| 接口契约 | verify_v01"接口契约"项 PASS（3/3 模块 §3.1 全部可调用），新增 subscription.py 未破坏契约 |

### 4. 证据与范围合规抽验

- LF SHA-256 抽验 3/3 逐字一致：probe.py（4a290a12…）、selftests-final.txt（bfa81626…）、board-regression.py（ec2a0d06…）。
- a0d2515 范围实证干净：仅任务声明的 4 个 us-env 文件（diagnostics/gui 2 行/main/health）+ status_board + 结果/证据/任务/看板；`sandbox_spec.py` 自其交付后零改动，`preflight.py` 的改动来自老大 a9787a1（非豆包）。
- 待决策项处理正确：沙箱路线、家庭版限制、真机 DNS 泄漏均只记录、未定方向、未删代码；未改 PROJECT_DOCS.md 与历史设计文档。

### 5. 本轮新发现与处置（豆包交付之外）

**发现 verify_v01 在当前 HEAD rc=1（真实回归）**：老大 458b8eb（18:37）新增的 `subscription.py` 自测使用合成 URL `https://example.invalid/sub?token=abc123`，被密钥扫描"长 URL 订阅链接"正则误报 3 处 FAIL。豆包 17:23 rebase 时该提交尚未存在/未纳入，**非豆包过错，其"PASS 8/SKIP 0/FAIL 0"在自身时点如实**。

处置（本轮已修，us-env/tools/verify_v01.py）：新增 RFC 2606 保留文档域名豁免（`example.*` / `localhost` 的 URL 不可能是真凭据，与既有 sample-config/ 豁免同一设计思路），注释写明事故依据。修复后 Windows 复跑 **PASS 7 / SKIP 1 / FAIL 0，rc=0**（SKIP=tkinter 已知环境差异，与我此前基线一致）。

### 6. 评分（0–40）

| 维度 | 得分 | 依据 |
|---|---:|---|
| 完成度 | 10 / 10 | 任务四部分全覆盖；三处安全小修落地、三个 GAP 留决策、待决策项只记录；Windows 真机复核由本任务分工承担（授权口径，不计其空缺）。 |
| 正确性 | 10 / 10 | doctor() 定性、GAP-1/2/3 断言、纯净度修复全部经我 Windows 独立实证无误；未把 dry-run 通过写成全流程一致。 |
| 证据质量 | 10 / 10 | 修复前后双轮自测留档、探针 rc=1 自我校正如实保留、哈希抽验 3/3 一致、行号可追溯（其 rebase 时点）。 |
| 合规性 | 10 / 10 | 范围实证干净、零契约改动、零真实系统修改、零方向擅自决定。 |

**VERDICT: PASS 40/40。** 观察项两条（不计扣）：①行号表锚定 d2e5f1b 时点，HEAD e6bf97e 已因老大后续 5 个直改提交漂移，引用时以当前源码为准；②verify_v01 回归系老大 458b8eb 引入、与本审计无关，已由本轮独立方修复闭环。

### 7. 遗留（供 Muse/老大决策）

- GAP-1（一键隔离图示顺序 vs 实现）、GAP-2（失败回滚不清 DNS 缓存）、GAP-3（时区守护无隔离态门禁）仍待专项——GAP-3 已在此前派单计划中（时区守护门禁加固），GAP-1/2 需明确"文档为目标流程还是改现状描述"。
- 沙箱路线去留、家庭版方案、真机 DNS 泄漏复测：待用户拍板（同豆包 §8，无新增分歧）。
