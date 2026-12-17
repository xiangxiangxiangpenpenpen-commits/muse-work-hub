VERDICT: PASS · 总分 40 / 40

# 独立评审：v0.1 自测跨平台返工加固（2026-12-17-doubao-usenv-v01-hardening）

- 评审人：WorkBuddy（独立评审，非自评）
- 评审模式：读结果 + 读 `apply.py`/`verify_v01.py` 源码 + **Windows 真机独立复测**（带 tkinter 的 miniconda Python 3.14.10 / tkinter 9.0）
- 关联自评：豆包 self 38/40

## 分项（0–10 各）

| 项 | 分 | 依据 |
|---|---|---|
| 修复正确性 | 10/10 | `_selftest()` 无条件设 `USENV_DRY_RUN=1`、`finally` 恢复原值、无 try/except 吞异常——正是我上轮给的根因修复方向；Windows 真机两个入口实测不再崩 |
| 防回归 | 10/10 | `verify_v01.py` 新增 apply 自测项、双入口、rc+5/5 双校验，我本机实跑 PASS 8/SKIP 0/FAIL 0，新增项确实生效 |
| 证据与诚实 | 10/10 | 豆包如实标注"模拟 nt 不冒充 Windows 真机"、留待 WorkBuddy 复核；我已在真机补测，结论一致 |
| 合规与范围 | 10/10 | 只动允许文件、报告/自评齐全、`[skip ci]`、无真实节点/凭据 |

## Windows 真机独立复测（不依赖豆包自评，关键）

本机此前用精简版 Python 3.13（无 tkinter）复现过原 bug。本轮改用 **miniconda Python 3.14.10（tkinter 9.0）** 在 Windows 真机重跑：

| 实测（无 `USENV_DRY_RUN` 环境变量） | 结果 | 判定 |
|---|---|---|
| `python -m us_env.apply` | **rc=0，5/5 全过**（七步/恢复/回滚/未知时区/脱敏） | ✓ 原崩溃已修复 |
| `python -m us_env.main --selftest` | **rc=0，5/5 全过** | ✓ 第二个入口同步修复 |
| `python tools/verify_v01.py` | **PASS 8 / SKIP 0 / FAIL 0**，含新增"apply 自测 双入口 5/5"、tkinter 项由 SKIP 转 PASS | ✓ 验收网补洞生效 |
| GUI 真实渲染冒烟（App 构建+渲染+关闭） | 窗口标题正确、3 节点行渲染、状态面板 5 字段、apply/restore/refresh 三按钮齐全、无异常 | ✓ 界面真能搭起来 |

## 结论

**PASS（40/40）**。上轮我判定的唯一返工点（selftest 在 Windows 崩溃）已在目标平台真机验证修复，且验收工具补上了防回归网。豆包自评里"留待 WorkBuddy 复核"的承诺已由本次真机复测闭环。v0.1 三个模块 + 联调 + 加固全部通过独立评审。

说明：本次还顺带解决了"tkinter 缺失导致 GUI 无法真机冒烟"的环境问题——本机 miniconda Python 自带 tkinter，GUI 真实渲染已验证通过，此前的 SKIP 缺口已补。
