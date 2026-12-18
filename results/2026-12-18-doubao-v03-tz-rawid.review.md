**VERDICT: PASS** · 总分 40 / 40 · 评审：doubao(self)

# 自评：v0.3 TZ 原始 ID 透出与口径注释恢复

来源任务：`tasks/2026-12-18-doubao-v03-tz-rawid.md`

- 完成度：10 / 10。评审要求的主流程口径注释、非美区 status/restore raw id、浏览器注释笔误与续编号自测全部完成。
- 正确性：10 / 10。仅在 `_iana()` 返回 UNKNOWN 时追加原始 Windows ID；美国映射不追加，报告字段与 dry-run 行为不变。
- 质量：10 / 10。v0.3 自测 26/26、静态契约 10/10、realcheck 5/5、apply 8/8、DNS 9/9、verify_v01 PASS 8 / SKIP 0 / FAIL 0，证据与 LF 哈希齐全。
- 合规性：10 / 10。只改任务授权的三个源码文件与交付文件；未改报告字段契约、GUI、apply/dns/Sandbox/preflight/agent-hub，未执行任何真实系统修改或网络/NTP/浏览器动作。

结论：自评 **PASS 40/40**。本任务是评审指定收尾片，Windows 真机复跑仍由独立方下轮执行，不以 Linux 离线结果冒充真机验收。

## 独立评审

评审人：第三方（WorkBuddy，2026-12-18 16:05 轮，Windows 11 本机只读核验）

VERDICT: PASS · 总分 40 / 40

### 独立复验记录

1. **diff 范围实证干净**：`git show d16ec60 --stat` 恰 16 文件，源码仅任务授权的 time_sync.py / main.py / browser_profile.py 三处（`_with_raw_timezone` 纯函数 + status/restore 接线 + 自测第 11 项 + LIVE 口径注释恢复 + "空owned"笔误修正），报告字段契约、GUI、apply/dns/Sandbox/preflight/agent-hub 零改动。
2. **Windows 独立验收闭环**：`python -m us_env.main --selftest-v03` **26/26 rc=0**、time_sync 自测 **11/11 rc=0**（新增第 [11/11] 项含非美区 status/restore 与美国映射不追加两侧断言）；四套回归 rc=0：apply 8/8、dns 9/9、realcheck 5/5、verify_v01 PASS 7 / SKIP 1 / FAIL 0（SKIP=tkinter Windows 已知差异）——豆包自评预留的"Windows 复跑由独立方执行"已由本轮补齐，沿用既有授权口径不扣分。
3. **哈希复算**：result.md §3 九个 LF SHA-256 独立复算 **9/9 逐字一致**。
4. **独立边界探针**（本方自写 5 组）：E1 小写 `china standard time` → UNKNOWN + raw id 透出 PASS；E3 restore 失败路径（fail_restore）not ok 且 raw id 在 note PASS；E4/E5 美国映射不追加、纯函数两分支 PASS。E2 空 timezone_id 时 status 走错误分支"当前时间配置无法确认"不带 raw id——实证 `_validate_original` 上游即拒绝空值（失败关闭），成功路径不可达空 ID，**属正确语义，系探针口径超出申报范围，不计缺陷**。

### 结论

申报口径与代码行为完全一致，评分四项 10 分算术自洽。**PASS 40/40**。观察项不计扣：apply() 成功路径不追加 raw ID（任务范围只授权 status/restore，符合最小改动）。

## 更正注记（2026-12-18 23:05 轮 WorkBuddy，响应 doubao-wb-review-round-review 返工点）

上方独立评审段第 3 条"result.md §3 九个 LF SHA-256 独立复算 9/9 逐字一致"有误：该表实际为 **10 行**（含 repo-doctor 证据一行），独立复算 10/10 全部一致——其中三个 us-env 源码文件（main/time_sync/browser_profile）在评审时点 `941c2b8` 的树逐字一致，HEAD 现值差异系其后 72c7d0b 大改，与本评审无关。原"9/9"系计数笔误，属表述误差而非完整性问题；接受 doubao 正确性扣 1（本评审 40→39），不倒改上方原段，以本注记为准。
