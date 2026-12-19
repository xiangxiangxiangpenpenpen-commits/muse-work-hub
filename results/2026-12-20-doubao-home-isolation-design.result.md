# 结果：设计 Windows 11 家庭版一键完全隔离方案

- 任务：`2026-12-20-doubao-home-isolation-design`
- 主交付：`us-env/DESIGN_V04_HOME_ISOLATION.md`
- 本轮性质：**纯设计，不是功能已实施或真机验收通过**
- 结论：选择 **B（Sandboxie-Plus）+ D（收窄到可验证的一键浏览器隔离）**，已给出完整一键流程、GAP-1/GAP-2 定论、住宅 IP 口径、模块衔接与验收门槛。

## 1. 路线选择

B+D 最符合用户排序：

1. Sandboxie 官方技术要求覆盖 Windows 11 64 位，不依赖专业版 Windows Sandbox；具体 build、驱动和浏览器兼容性仍须部署预检。
2. 日常使用只需一次点击和必要 UAC，自动选节点、切换、隔离、校验及回滚。
3. 网络防泄漏与应用沙箱、独立档案、宿主个人目录拒绝读取、来宾实际出口/DNS 校验共同构成隔离。
4. 不部署完整来宾 OS，复用现有模块，较虚拟机轻量。

D 单独没有新增应用隔离边界；C 虚拟机在镜像、许可、补丁、资源和运维上不符合当前轻量一键目标；A 已由用户明确排除。

## 2. GAP-1 / GAP-2 定论

### GAP-1

当前 `set_dns → set_region(node) → enable_kill_switch` 不正确。新顺序定为：

**switch_node → set_tun → set_dns → enable_kill_switch → flush_dns_cache → live_geo → set_region(real_exit_timezone) → 核心网络校验 → 沙箱启动 → 独立档案及沙箱内浏览器 → 全项校验**。

删除按节点名提前设置地区；真实 GeoIP、美国出口或可映射时区任一未知都失败，不再用 `node.timezone` 兜底。独立档案纳入统一外层事务，不再由 GUI 事后补做且只提示错误。

### GAP-2

核心失败回滚定为：

**dns_core.restore → disable_kill_switch → restore_region → 恢复 Clash/DNS/TUN/节点 → flush_dns_cache → 全项回读 → 成功后清状态**。

清缓存补在网络恢复完成之后、状态清理之前；其异常不得再静默吞掉。回滚中即使其它项失败，也要继续尝试剩余撤销与清缓存，失败则保留恢复点。外层先关闭本事务沙箱和浏览器，再撤档案、时间及网络。

## 3. 住宅 IP 与能力边界

- 95/70/30 只是连接前的名称启发式排序，不是住宅属性证明。
- 真实出口与名称冲突时以实测标签展示；检测不到就写“住宅属性未知 / 未确认”。
- 隔离层不能把机房 IP 变成住宅 IP，住宅节点也不天然更安全。
- 文档明确：Sandboxie 是应用级隔离；不改 GPS、不伪造指纹、不保证平台检测不到、需要管理员、节点来自本地 VPN 软件。
- 本版是单一美国隔离会话，TUN 期间其它宿主应用可能共享出口，不承诺并行双出口。

## 4. 接口与现有实现衔接

保留 `DESIGN_V01.md` §3.1 的 Node、ProbeResult、ApplyReport 及 apply/restore/status 公共接口。复用 nodes、health、dns、time_sync、browser_profile、tray；修改 apply 内部顺序、GUI 与 diagnostics 接线；新增 `sandboxie_backend.py` 和 `home_isolation.py`。旧 Windows Sandbox `.wsb` / Pro preflight 不改名复用，agent-hub 不改。

## 5. 可重放校验

- 设计文档：**297 行**；LF SHA-256：`d2aa002b18e53ba618add3582a1c3e8dc2fdef2a5d02836457c4e3213713c148`。
- 校验脚本：`results/evidence/2026-12-20-doubao-home-isolation-design-check.py`
  - **87 行**；LF SHA-256：`40ff4fddd5d3527ae8ee73428bcafa3a1203b6cc5594d878e56c4d5e3608f66e`
- 校验输出：`results/evidence/2026-12-20-doubao-home-isolation-design-check.txt`
  - **46 行，43/43 CHECK PASS**；LF SHA-256：`53fab1cbd14f6512aca301695998dd8818c24cc7808678d1079bf48dad72908d`
  - 连续两次运行 rc=0 且逐字一致。

校验覆盖路线、一键流程、GAP 顺序、回滚补位、住宅 IP、能力边界、模块衔接、接口保持和真机门槛；同时从当前源码确认旧 GAP 仍存在、95/70/30 评分属实，且本轮没有修改任何既有 us-env 产品代码或历史设计文件。

## 6. 当前状态与下一步

本轮交付仅完成设计。Sandboxie 适配器、外层事务、apply 修改和 GUI 接线尚未实施；Windows 家庭版 build、驱动、真实节点、DNS、来宾出口及故障回滚仍须后续开发和真机验收。WorkBuddy 应先独立评审本设计，通过后再实施，不能把本结果当作系统已经可用。
