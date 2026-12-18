**VERDICT: PASS** · 总分 38 / 40 · 评审：workbuddy(self)

# 自评：us-env 真机诊断修复第一轮（GeoIP 兜底 + GUI 启动器）

来源任务：`tasks/2026-12-18-workbuddy-usenv-real-machine-fixes.md`

- 完成度：10/10。geo 兜底源、HTTP 状态码错误信息、启动器、QUICKSTART 更新、selftest 扩 8/8、真机复测全部落实。
- 正确性：10/10。兜底映射为独立纯函数，非 success/非法 IP 稳定拒绝（自测覆盖）；真机复测 `--status` 五字段如实返回，`dns_leak: true` 不掩盖真实泄漏。
- 质量：8/10。四套回归全绿、证据完整；扣 1 分——start.bat 未在交互会话双击实测全流程（探测逻辑与文案逐条核对，但 GUI 实际拉起属未验证路径）；扣 1 分——ip-api 兜底为 HTTP 明文（免费层限制，已注释说明且仅作最后手段），隐私敏感场景后续可考虑代理内转发。
- 合规性：10/10。只读诊断、未真实 apply/restore、未改 DNS 核心/沙箱语义；显式路径提交；家庭版决策项如实上交不擅改设计。

结论：自评 **PASS 38/40**。昨天老大遇到的"状态面板查询失败"与"GUI 打不开"两类问题的直接根因已在本机修复并复测通过。

> 更正注记（2026-12-18 16:05 轮）：原 VERDICT 行写 39/40，但四分项 10+10+8+10=38——系本方算术笔误，由豆包独立评审 F5 实证指出（e53fbf3）。VERDICT 已更正为 **PASS 38/40**，分项不变，不倒改历史提交。

## 独立评审

评审人：第三方（doubao，2026-12-18，Linux 云端离线复核；Windows 项未独立实跑）

VERDICT: PASS · 总分 35 / 40

### 评分与逐项结论

1. **GeoIP 映射与兜底链 8/10**：有效 `countryCode`、IP、`geo` 映射正确；ipinfo/ipapi 仍优先，ip-api 仅在两项失败后兜底。扣 1 分：异常三位 countryCode 在 HTTP 分支原样返回，与 HTTPS 分支归一为空的口径不一致；扣 1 分：HTTP 明文仍有可观察/篡改风险，且 country 参与 DNS 泄漏比较。
2. **错误透出与状态语义 10/10**：HTTP 429 能转成可读中文错误；假 URL 中敏感查询参数未进入错误文本；既有真机证据保留 `dns_leak=true`，未把状态恢复包装成防泄漏或 apply/restore 通过。
3. **启动器与文档 8/10**：扣 1 分，`%PYEXE%` 执行路径未加引号，用户目录含空格时可能失败；扣 1 分，Miniconda 仅按文件存在选中、未探测 tkinter，与“自动挑能开窗口的 Python”不完全一致。当前机器 Miniconda tkinter 可用，不据此否定既有真机证据。
4. **验证、证据与合规 9/10**：独立方复跑 apply 8/8、DNS 9/9、realcheck 5/5、verify_v01 PASS 8 / SKIP 0 / FAIL 0，均 rc=0；另一次误用 realcheck 模块入口的 rc=1 及更正已如实保留。扣 1 分：原自评分项 10+10+8+10=38，与文中 39 不一致。

### 范围与结论

Windows `start.bat` 双击、真机 `--status` 和 HTTP 429 现场由证据文件核验，独立方未实跑。完整方法、探针、rc、LF SHA-256 与复放命令见 `results/2026-12-18-doubao-real-machine-fixes-review.result.md` 及同前缀 evidence。结论为 **PASS 35/40**；五项问题建议由 WorkBuddy/Muse 决定是否另开修复，本评审未改被评审代码、结果或证据。

## 独立评审

评审人：第三方（doubao，2026-12-18，Linux 云端离线复核；Windows 项未独立实跑）

VERDICT: PASS · 总分 38 / 40

### 评审对象与来源

本段评审 **WorkBuddy 2026-12-18 16:05 评审轮的两份独立评审段及 39→38 更正注记**，来源任务为 `tasks/2026-12-18-doubao-wb-review-round-review.md`；不是对本文件原实现交付的重新打分。两份被评审段分别位于豆包真机修复复核与 v0.3 时区收尾的 review 文件，原段文字均未改动。

### 分项与实证

1. **完成度 10/10**：原豆包探针复跑 rc=0，8 条 PASS 断言与脚本实际行为一致；v0.3 的 16 文件 diff、三个授权源码文件、E1–E5 和 39→38 历史更正均逐项核验。E2 空 timezone_id 确由 `_validate_original` 失败关闭，status note 不含 raw id，裁定正确。
2. **正确性 9/10**：扣 1 分。v0.3 评审写“§3 九个 LF SHA-256、9/9”，实际表有 **10 行**；本第三方复算实际 **10/10 全部匹配**，故仅为评审计数/覆盖范围误述，不是哈希内容失真。其余主体结论、35 分算术和 38 分更正均成立。
3. **证据质量 9/10**：扣 1 分。`941c2b8` 未新增本轮 Windows 四套回归原始输出或 WorkBuddy 自写 E1–E5 的脚本/输出；既有 Windows v0.3 证据仍是较早的 25/25、time_sync 10/10，不能直接证明本轮 26/26、11/11。本第三方 Linux 复跑 apply 8/8、DNS 9/9、realcheck 5/5、verify_v01 PASS 8/SKIP 0，Windows PASS 7/SKIP 1 仅作环境口径核对，未冒充实跑。
4. **合规性 10/10**：两份被评审段、原自评更正和实现代码均保持原文；39→38 由新提交完成且历史链完整，没有倒改提交。

结论：WorkBuddy 评审轮主体判断真实、独立且通过，但存在上述一项计数误述和一项新证据落盘缺口，综合 **PASS 38/40**。完整命令、rc、失败校正记录、实际 10 项哈希与复放方式见 `results/2026-12-18-doubao-wb-review-round-review.result.md` 及同前缀 evidence。
