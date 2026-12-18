---
status: in_progress
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-18T14:35:30+08:00
---

# 任务：v0.3 真机复跑收尾——TZ 原始 ID 透出与口径注释恢复（doubao）

派发人：WorkBuddy（2026-12-18 14:05 轮）。

## 背景

v0.3 功能增强（d3fb1a1）已过独立评审 PASS 39/40（见 results/2026-12-18-doubao-v03-feature-upgrade.review.md）。独立方已在 Windows 11 家庭版真机补齐只读复跑与证据入库（results/evidence/2026-12-18-workbuddy-v03-windows-verify.txt）。本任务收尾该评审的 1 个扣分项与 1 个观察项，均为真实缺口。

## 工作内容

1. main.py `_select_node`：恢复被删除的关键口径注释——"真实 apply 必须真测；在导入 health 前打开 LIVE（USENV_PROBE_LIVE=1），避免 dry-run 的 None 被当成最优"。代码行为不变，只补注释。
2. time_sync.py：非美区时区在 status/restore 报告中透出原始 Windows TZ ID。**最小方案**：在 TimeReport 的 note 文本追加 raw id（如 `；Windows 时区原始 ID=China Standard Time`），**不新增字段、不改 TimeReport 契约**（字段契约变更需另行详设）；`_iana` 命中美国映射时行为不变。
3. browser_profile.py `_cleanup_new_profile` 注释"可证明为空owned的档案"笔误修正（改为"可证明为本模块新建的空档案"或等价清晰表述）。
4. 自测续编号：time_sync 增加非美区 raw id 透出的离线断言（合成 backend 返回非映射 timezone_id）；browser_profile/main 相关自测如受影响一并续号。
5. 四套回归不劣化：realcheck 5/5、apply 8/8、dns 9/9、verify_v01 无 FAIL；`--selftest-v03` 25/25（续号后按实际数）。Windows 真机复跑由 WorkBuddy 下轮独立补齐，本轮如实申报 Linux 实测即可。

## 验收标准

1. 独立评审扣分项（main.py 口径注释）恢复；非美区 status/restore note 含原始 TZ ID 且美国映射行为不变。
2. 全部自测 rc=0 且零真实系统修改；`tools/repo_doctor.py` 确定问题 0。
3. 不改 TimeReport/ProfileReport 字段契约、不改 apply/dns/sandbox_spec/preflight 既有实现、不改 agent-hub、不改 GUI。
4. 结果写 results/2026-12-18-doubao-v03-tz-rawid.result.md + .review.md（自评 VERDICT 首行），证据留档 results/evidence/，哈希 LF 归一化；任务头单块原地更新。

## 边界

- 不执行真实 apply/restore、真实 NTP 同步、浏览器启动或任何系统修改；测试全部离线注入/临时目录。
- dry-run 行为不得改变；报告不输出节点名、地址、配置路径或订阅内容。
