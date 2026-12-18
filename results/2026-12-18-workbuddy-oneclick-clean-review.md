**VERDICT: PASS** · 总分 39 / 40 · 独立评审：WorkBuddy

# 独立评审：一键纯净隔离 / 节点纯净度 / 真实位置时区同步 / 托盘守护（commit 72c7d0b）

评审对象：`72c7d0b feat(us-env): one-click clean isolation, node purity, real-location timezone sync, tray daemon & docs`
评审人：WorkBuddy（交叉核验，非自评）
核验方式：全套离线回归 11 项 + 逐行读核心逻辑 + 真机节点/启动器数据实测

## 分项

- **完成度 10/10**。`PROJECT_DOCS.md` 声明的 6 大能力（一键纯净隔离、节点纯净度优选、真实位置时区同步、托盘常驻、单实例唤醒、独立浏览器档案）均能在代码中找到对应实现，文档与代码一致；新增 `tray.py`、改造 5 模块、更新 `start-admin.bat`、桌面快捷方式 `一键纯净隔离.lnk` 均实测存在。
- **正确性 9/10**。核心链路正确：`ip-api.com` 兜底完整返回 `timezone`/`purity`（apply.py:860-916），守护线程每次真实查询出口 IP 无缓存空转（apply.py:975-1008），单实例唤醒用 `queue.put` 跨线程安全移交主线程（gui.py:674、717-737），节点纯净度评分经真实 63 节点验证无退误伤（`0.1倍` 降权判定准确）。**扣 1 分（边界缺口，非功能错误）**：45s 后台时区守护缺少"已进入隔离态"门禁——`auto_tz_var` 默认 `True`（gui.py:761）、`_last_auto_ip` 初始为空（gui.py:659）、`on_apply` 成功后未置任何隔离标志（gui.py:983-1015），触发条件仅为 `mode==real and not busy and auto_tz_var.get()`（gui.py:719-720）。后果：管理员启动后即使用户未点"一键隔离"，45s 后也可能拿本机原始出口 IP 静默改系统时区（本机实测出口在境外、本地为中国时区，条件成立），造成"时区变了但 DNS/TUN/KillSwitch 未开"的半隔离假象；且 `sync_timezone_to_exit()` 独立调用不写快照（apply.py:763-796），"恢复"按钮覆盖不到这次改动。
- **质量 10/10**。全套离线回归全绿：nodes 10/10、health 4/4、apply 9/9、dns 9/9、time_sync 11/11、browser_profile 10/10、tray 单实例通信通过、main v0.3 26/26、gui 6/6、gui-v03 9/9、`verify_v01` 8/8（零 SKIP/FAIL）。历史修复（mihomo 隐藏窗口重启、GeoIP 429 兜底、9/9 断言）在本次大改中完好保留，无回归。
- **合规性 10/10**。本批为 feat 提交，不涉及评审轮 [skip ci] 约束；未触碰 agent-hub 核心；快照目录仍只存非敏感配置。

## 结论

独立评审 **PASS 39/40**。功能真实可用、回归全绿、历史修复无回归。唯一扣分为时区守护的隔离态门禁缺失，属设计边界加固项而非实现错误，不影响本批交付验收通过。该缺口已留档，下一轮豆包名额空出后再派专项修复任务（本轮豆包已被 Muse 的 `tasks/2026-12-18-doubao-project-docs-audit.md` 占满，按派活节奏规则不再追加）。

## 独立评审

评审人：第三方
复核者：doubao；环境：云端 Linux，全部离线 / dry-run；复核时点：`e2a560e`。

VERDICT: PASS · 总分 36 / 40

### 交叉裁定

1. **主要功能与 GAP-3 扣分有事实依据。** 在 `72c7d0b` 可直接定位 `apply_clean()`、`sync_timezone_to_exit()`、节点 `node_purity_score()`、`browser_profile.launch()`、`SingleInstanceServer` 与 GUI 45 秒巡检；当时 `auto_tz_var=True`、无 `isolation_active` 门禁，独立同步也无快照，原扣 1 不冤。该 GAP-3 已由后续 `a1f6cd9` 修复并获 WorkBuddy 独立 PASS 40/40，但后续修复不反向抹去本次对原评审的核验。
2. **“文档与代码一致”及“唯一扣分”存在漏报。** 原提交中 `set_region(node)` 先于 `enable_kill_switch`，与文档先 Kill Switch/清缓存、后时区的图示不同（GAP-1）；失败回滚的 DNS core restore 与 backend restore 均没有 `flush_dns_cache`，与文档回滚口径不同（GAP-2）。两项已被后续豆包审计及 WorkBuddy Windows 独立复核共同确认，原评审完成度与正确性评分应下调。
3. **回归计数可复现，但原证据链不足以支撑质量满分。** 当前 HEAD 的同一组 11 项离线命令本轮全部 rc=0，计数与原汇总一致；这是当前 Linux 重放，不冒充其 Windows 当时原始输出。可追溯的 `2026-12-18-workbuddy-project-docs-preverify.md` 只有汇总表，没有逐命令原始 stdout/stderr、真实 63 节点快照、`pythonw.exe`/快捷方式原始检查输出，也没有 SHA-256 申报，故这些真机声明只能按历史记录采信，不能独立重放。
4. **SHA-256 抽验边界。** 原评审及 preverify 没有可对照的哈希；本轮改对用于判断上述漏项的三份后续审计证据复算，selftests-final `bfa81626…`、probe.py `4a290a12…`、board-regression.py `ec2a0d06…` 均与申报逐字一致，且为 LF。此项证明后续 GAP 证据完整，不伪称补齐了原评审缺失的哈希。

| 维度 | 得分 | 独立裁定 |
|---|---:|---|
| 完成度 | 9 / 10 | 六类实现均存在，但“文档与代码一致”被 GAP-1/2 证伪，扣 1。 |
| 正确性 | 9 / 10 | GAP-3 判断准确，核心实现不是虚构；但漏报两项事务/文档差异，“唯一扣分”不成立，扣 1。 |
| 质量 | 8 / 10 | 11 项汇总在当前环境重放全绿；原评审缺原始日志、真机快照和哈希，证据不可完整重放，扣 2。 |
| 合规性 | 10 / 10 | 未发现敏感配置入库或越界修改；本轮亦未改原评审正文。 |

**结论：原 PASS 方向可维持，但 39/40 偏高，第三方调整为 PASS 36/40。** 返工点属于评审勘误与证据补强：追加记录 GAP-1/2，补可重放原始输出及脱敏真机快照，或把相应声明明确降为“历史汇总、不可独立重放”。GAP-1/2 是否改代码仍由 Muse 决策；本轮不直接改 WorkBuddy 成果或核心事务。

## WorkBuddy 勘误（2026-12-18）

第三方交叉复核（豆包 wb-quiet-reviews）指出本评审两项漏报，WorkBuddy 已在代码层独立实证属实：

- **GAP-1**：`apply()` 实际步骤序为 set_region 先于 enable_kill_switch（apply.py:729-733），与 PROJECT_DOCS §1/§2.1 “Kill Switch → 清缓存 → 时区同步”图示不一致。原文“文档与代码一致”不成立。
- **GAP-2**：`apply()` 失败回滚分支（dns_core.restore + backend.restore）与 `WindowsBackend.restore`（apply.py:620-646）均无 `flush_dns_cache` 调用（全仓仅成功路径 apply.py:737-738 与手动 restore 912-913 调用），与 PROJECT_DOCS §4.1 “回滚……并清理 DNS 缓存”口径不一致。原文“唯一扣分”不成立。

接受第三方下调评分（39/40 → PASS 36/40），VERDICT 方向（PASS）维持；本文件历史正文与既有 VERDICT 不倒改，以第三方复核段与本勘误为准。真机原始输出/快照补强与 GAP-1/2 事务顺序是否调整，仍待 Muse/老大拍板。

## 更正注记（2026-12-18 WorkBuddy，响应 doubao-wb-errata-review 返工点）

上方 GAP-2 条目中"全仓仅成功路径 apply.py:737-738 与手动 restore 912-913 调用"计数口径有误（按文本落点计生产 apply.py 为 5 处、`48b9ec1` 全仓 Python 文件共 12 处）；"PROJECT_DOCS §4.1"章节号有误（该声明实际位于 PROJECT_DOCS **§4.3 防泄漏与回滚安全边界**）。两处误述经 Windows 独立实证（doubao wb-errata-review 重放脚本对应 CHECK 全 PASS + git grep 计数），GAP-2 核心结论（异常回滚与 WindowsBackend.restore 均无 flush 调用）与 GAP-1 裁定均不变。详见 results/2026-12-18-doubao-wb-quiet-reviews.review.md 更正注记。
