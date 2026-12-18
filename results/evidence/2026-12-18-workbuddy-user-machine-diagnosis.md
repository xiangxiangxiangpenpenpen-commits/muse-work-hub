# WorkBuddy 老大真机诊断记录（2026-12-18 13:43–14:05）

背景：老大反馈"昨天使用有很多问题"。以下全部为只读诊断（未真实 apply/restore、未改系统配置）。

## 1. 机器环境（tools/real_machine_check.py，只读预检）

- 系统：Microsoft Windows 11 **家庭版**，build 10.0.26200（记录文件 results/evidence/real-machine/precheck-20261218T054428Z.md）
- 管理员：否（NOT_ADMIN）；Clash 进程 3 个；TUN 适配器 1 个（Up）
- 关键发现：**家庭版无 Windows Sandbox 功能**。DESIGN_V02_ROUND3 §2.3 明确第三轮仅接受 Pro/Enterprise（UNSUPPORTED_EDITION）→ 沙箱路线在本机真机验收无法进行，需老大决策（见 tasks/2026-12-18-doubao-sandbox-edition-feasibility.md）

## 2. 复现"昨天的问题"

- `python -m us_env.main --status`：ip 空、geo "查询失败"、errors=[状态查询失败（HTTPError）×2]
- 根因实测：ipinfo.io → **HTTP 429**，ipapi.co → **HTTP 429**（双限流；共享出口 IP 下极常见），全部失败后状态面板一片红
- ip-api.com 免费层实测：https 403（仅 Pro 支持），**http 200 正常**返回归属（JP）

## 3. 网络真实状态（与 v0.2 目标对照）

- 出口 IP：JP（AWS 东京，非美国——当前 Clash 选中的日本节点）
- EDNS 探针（edns.ip-api.com）：解析器 geo = **China - China Telecom**（122.228.2.5）
- 结论：**真实 DNS 泄漏存在**——TUN 开着但 DNS 没走代理路径。防泄漏 DNS 核心（v0.2 DoH+防火墙）尚未真机 apply，属真机清单第 1 项 UNKNOWN。修复后 `--status` 如实报 `dns_leak: true`。

## 4. Python/GUI 环境

- PATH 上 python = WorkBuddy 内置 3.13.14（**无 tkinter**）→ GUI 报"Tkinter 不可用"
- WindowsApps python = Microsoft Store 占位符（未安装）
- **miniconda3 Python 3.14.10：tkinter 9.0 可用**（GUI 实测可导入 us_env.gui/apply）
- 修复：新增 us-env/start.bat 自动按 miniconda3 → anaconda3 → py -3 → python 顺序挑选带 tkinter 的 Python

## 5. 节点引擎真机实测（只读，load_nodes）

- 自动发现 Clash Verge 配置源 12 个；解析成功 3 个含节点：合计 **42 个美国节点**（如 🇺🇸美国01-0.1倍 等）
- 结论：节点引擎在老大真机上工作正常，"演示模式"不是节点缺失导致

## 6. 修复验证（2026-12-18 14:0x）

- `python -m us_env.apply`（selftest）：**8/8 PASS rc=0**（新增 ip-api 兜底映射用例）
- `python -m us_env.main --status` 真机复测：ip=16.208.162.202、geo="Osaka, Ōsaka, Japan"、country_code=JP、dns_leak=true、ok=true——兜底源生效，状态面板恢复可用
- realcheck --selftest 5/5、dns 9/9、verify_v01 PASS 7/SKIP 1/FAIL 0（首次运行 FAIL 1 为网络项抖动，复跑全绿）
