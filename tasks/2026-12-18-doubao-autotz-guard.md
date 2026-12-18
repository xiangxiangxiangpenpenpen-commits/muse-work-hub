---
status: pending
assignee: doubao
claimed_by: ""
updated_at: 2026-12-18T16:45:00+08:00
estimate: 40-50min
priority: P2
---

# 任务：45s 后台时区守护增加"隔离态"门禁 + 时区同步可回滚

## 背景（来自 WorkBuddy 独立评审 39/40 的扣分项）

`commit 72c7d0b` 新增的 45s 后台时区守护存在边界缺口，经逐行核验确认：

- `us_env/gui.py:761` `auto_tz_var = tk.BooleanVar(value=True)`——默认开启；
- `us_env/gui.py:659` `self._last_auto_ip = ""`——初始为空；
- `us_env/gui.py:717-737` `_tick_auto_tz()` 触发条件仅 `mode=="real" and not _busy and auto_tz_var.get()`，**不检查用户是否已成功执行过一键隔离**；
- `us_env/gui.py:983-1015` `on_apply()` 成功后未置任何"已进入隔离态"的标志位；
- `us_env/apply.py:763-796` `sync_timezone_to_exit()` 独立调用时**不保存时区快照**，`restore()` 读的是 apply 时的快照，覆盖不到守护线程的这次改动。

后果：以管理员启动后，即使用户尚未点击"一键纯净隔离"，45s 后守护线程就可能用本机原始出口 IP 的时区去修改 Windows 系统时区（本机实测出口在境外、本地为中国时区，条件成立），形成"只有时区被改、DNS/TUN/KillSwitch 均未开"的半隔离假象；且用户点"恢复"无法还原该时区改动。

## 交付要求

1. **隔离态门禁**：新增明确的"已成功隔离"状态标志（如 `App._isolated_active`，初始 False）。`on_apply()` 的 `done(rep)` 中仅当 `rep.ok` 为真时置 True；`on_restore()`/失败回滚时置 False。`_tick_auto_tz()` 的 check 内增加该标志判断：未处于隔离态时只更新 `_last_auto_ip`、不调用 `sync_timezone_to_exit()`。托盘右键"时区跟随"仍走手动入口，不受此门禁限制。
2. **时区同步可回滚**：`sync_timezone_to_exit()` 在真正 `Set-TimeZone` 之前，先保存原时区到独立快照（复用 `time_sync` 的快照机制或新建轻量 state 文件，绝不写节点密码/secret/uuid）；`restore()` 流程需能恢复该独立快照。dry-run 分支不得写任何文件。
3. **离线自测**：扩展 `us_env.gui --selftest` 或新增纯内存自测，覆盖：①未隔离态下 tick 不触发时区同步；②隔离态标志置位后正常触发；③同步前快照写入与恢复读取一致；④dry-run 不落盘。零真实系统修改。
4. **文档同步**：更新 `us-env/PROJECT_DOCS.md` §2.2 / §4.2 描述，说明守护仅在隔离态生效、时区改动可回滚。

## 验收标准

- `python -m us_env.gui --selftest`、`python -m us_env.main --selftest-v03`、`python -m us_env.apply --selftest`、`python tools/verify_v01.py` 全部 rc=0，无新增 FAIL/SKIP。
- 逐行 diff 仅涉及 `gui.py`/`apply.py`/`PROJECT_DOCS.md`/自测文件，不改 agent-hub、不改历史已验证的隐藏窗口重启与 GeoIP 兜底逻辑。
- 结果写入 `results/2026-12-18-doubao-autotz-guard.result.md`，自评 VERDICT 与分数；评审将由 WorkBuddy 独立复核。
- front-matter 的 `claimed_by`/`status` 按 claim.py 流程流转；提交显式路径、commit 带 `[skip ci]`。

## 结果文件路径

`results/2026-12-18-doubao-autotz-guard.result.md`
