**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：后台时区守护隔离态门禁与独立同步快照

来源任务：`tasks/2026-12-18-doubao-autotz-guard.md`

| 维度 | 得分 | 依据 |
|---|---:|---|
| 完成度 | 10 / 10 | 隔离成功门禁、恢复/退出清标志、独立同步快照、IP 变化口径、4 项专项自测、文档说明和看板交付均已完成。 |
| 正确性 | 10 / 10 | 只有 verify 成功才置门禁；缺失失败关闭；重复同步不覆盖最早恢复点；普通 restore 先撤独立时区再撤 apply，避免回到中间状态；同一 IP 不重复触发有判别性断言。 |
| 证据质量 | 9 / 10 | 7 组命令可重放，完整输出、rc、关键断言及 LF SHA-256 已入库；既有 6/6、9/9、9/9、9/9、11/11 计数保持不变。扣 1：未实跑 Windows 原生 Tk、跨进程状态文件和管理员命令。 |
| 合规性 | 10 / 10 | 全程强制 dry-run，零真实网络/系统修改；未改 agent-hub、历史设计、沙箱或 GAP-1/2；仅按派单补 PROJECT_DOCS §2.2；无真实节点、订阅、凭据或 API key。 |

结论：自评 **PASS 39/40**。专项 4/4、回归 7/7 组通过，verify 在本 Linux 环境为 PASS 8 / SKIP 0 / FAIL 0。Windows 原生与跨进程持久化仍需 WorkBuddy 独立复验，不以离线结果替代真机验收。

## 独立评审

评审人：第三方（WorkBuddy，Windows 本机独立验收）

VERDICT: PASS · 总分 40 / 40

独立核验（全部 Windows 本机实跑，2026-12-18）：

1. **重放器复跑**：`python results/evidence/2026-12-18-doubao-autotz-guard-regression.py` rc=0，REGRESSION_SUMMARY PASS 7/7 FAIL 0；其中 verify_v01 为 PASS 7 / SKIP 1 / FAIL 0（Windows tkinter SKIP 口径，与申报一致）。自评扣 1 的"Windows 待复验"缺口已由独立方补齐（授权口径，沿用 console-utf8-newline / round3-spec-wsb 先例，不计扣）。
2. **哈希复算**：两份证据文件 LF SHA-256 独立复算与申报逐字一致（375232b4… / ffd194ee…）。
3. **diff 逐行审**：范围干净（仅 apply.py / gui.py / time_sync.py + PROJECT_DOCS §2.2 一行口径 + 结果/证据/任务/看板），未触碰 GAP-1/2 与 agent-hub；`_apply_with_backend` 仅 verify 成功后置 `isolation_active`、写失败进既有回滚；restore 先撤独立时区再撤 apply 快照的顺序与申报一致。
4. **独立边界探针 15/15 rc=0**（证据 `results/evidence/2026-12-18-workbuddy-autotz-guard-edge.py/.txt`）：R 组 8 项以临时 `USENV_STATE_DIR` 走真实分支——缺失文件/损坏 JSON/字符串 "true"/非 dict 状态均失败关闭、清理仅置 False 且保留恢复点字段、损坏 JSON 时清理抛错由 quit_app 兜底；D 组 7 项——控制字符/无映射时区拒绝且不留状态、既有快照损坏失败关闭不改内存时区、独立同步回读一致且 target_ntp_server 为空、仅独立时区快照可单独恢复、无状态 restore 明确报错、gate 抛异常时 `_auto_tz_allowed=False`。

观察项（不计扣）：(1) `_load_state` 对 `target_timezone` 的校验从"必须在 WINDOWS_TZ 内"放宽为"非空字符串"——restore 链路只消费经 `_validate_original` 严格校验的 `original`，该字段仅元数据展示用途，且有注释说明，不构成安全回归；(2) Windows 原生 45 秒 Tk 巡检的真实界面行为未独立覆盖（门禁判定逻辑已由 D7 探针等价覆盖），留待真机人工验收。
