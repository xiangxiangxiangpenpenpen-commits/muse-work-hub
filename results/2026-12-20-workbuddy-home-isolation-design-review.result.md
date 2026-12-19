# 任务结果：独立评审家庭版一键完全隔离设计

来源任务：`tasks/2026-12-20-workbuddy-home-isolation-design-review.md`（Muse 01:25 派）
评审对象：`us-env/DESIGN_V04_HOME_ISOLATION.md`（21d950e，豆包 02:49 落地）
性质：纯设计评审，未改产品代码、未做真实一键切换、未安装软件。

## 完成内容（五项核查逐条动手验）

1. **家庭版能跑**：亲自查官方 Sandboxie FAQ——Windows 11 64 位在支持列表、不要求 Pro/Enterprise、不依赖 Windows Sandbox/Hyper-V；Chrome/Edge 受支持；Modern/UWP 不支持与设计一致。路线 B 可用。
2. **一点击可用**：§1.2 日常唯一动作 = 点击 + UAC，§2 流程图 A→Q 无手动步骤；部署前提剥离、失败关闭不退回无沙箱假成功；回滚闭环（回读完整/不完整两分支）完整。
3. **GAP-1/2 定论**：核当前源码 apply.py:729-730（旧 set_region 前置）、:737-738（清缓存）、:741-747（GeoIP except pass）、:762-769（失败回滚无清缓存）、:912-913（手动 restore 清缓存）；设计的定论逐条击中真实缺口，与我此前定论输入一致且更严格。95/70/30 属实、health.best(prefer_pure) 参数真实存在、§3.1 公共接口不变，均实证。
4. **住宅 IP 诚实**：不能把机房 IP 变住宅、未知写"未确认"、95 分只是启发式、节点来自本地 VPN——全部写清。
5. **能力边界**：GPS/指纹/检测保证/管理员权限/节点来源五项齐全，另附共享出口、应用级边界、回滚副作用等诚实项。

## 发现的问题

- **R1（必补，小）**：官方 FAQ 证实 Sandboxie 默认 allow-read（"default file and registry access scheme is Allow Read to anything except when the user specified a particular path to be closed"），必须显式配置 `ClosedFilePath`/`ClosedKeyPath` 才能拒绝读个人目录。设计 §5.2 要求"默认拒绝读"但未点出该机制，按默认配置会让 Canary 验收失败。建议补设计，不推翻路线。
- **R2（门禁，交 Muse 定）**：Sandboxie-Plus 许可/版本部署前才核实，需实施前明确，避免中途许可阻塞。

## 结论

独立评审 **PASS 38/40**（正确性 9/10 + 合规性 9/10，各扣 1 见 R1/R2），已并入豆包 review.md"独立评审"段。详见 `2026-12-20-workbuddy-home-isolation-design.review.md`。设计可作为实施输入；真机 build/驱动/来宾网络属后续专项（设计 §9.2），不计扣。
