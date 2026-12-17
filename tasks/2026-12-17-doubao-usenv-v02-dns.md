---
status: open
assignee: doubao
claimed_by: ""
updated_at: 2026-12-17T21:50:00+08:00
---
# 任务：us-env v0.2 第一轮——设计 + DNS/IPv6 防泄漏核心（约 40 分钟）

指派给：豆包

## 背景
v0.1 已交付老大检查（应用引擎、界面、联调、加固、竞态修复五项独立评审全部通过；节点发现修复也已完成，待真机验证）。老大 2026-12-17 01:48 已批准 v0.2 隔离升级方向（见 `us-env/DESIGN_V01.md` §6）：Windows Sandbox、按应用分流、IPv6 防泄漏、加密 DNS + 防火墙封明文 53 端口、专用美国浏览器 profile、美国 NTP 同步。v0.2 不做 GPS 伪造、不做指纹伪造。

老大真机实测的 live 问题是 DNS 仍解析到国内（出口 IP 已是美国圣何塞、时区仍是中国标准时间），所以第一轮先做最值钱的一块：DNS/IPv6 防泄漏核心。

## 做什么
1. 写 `us-env/DESIGN_V02.md`：v0.2 六项功能的总体架构与模块接口（沿用 `DESIGN_V01.md` §3.1 的契约写法，每个模块写清函数签名与返回结构）；并写明本轮只落地 DNS/IPv6 核心，其余五项的排期与接口预留。
2. 实现 `us_env/dns.py`：加密 DNS（DoH 到美国解析器）、防火墙规则封锁明文 53 端口、IPv6 防泄漏（IPv6 DNS 走隧道或阻断，任选其一并写清取舍），含 `apply` / `restore` 接口与自测（`python -m us_env.dns` 自测通过）；只用标准库 + PyYAML，不引新依赖。
3. 本轮不改 `us_env/apply.py` 的 7 步流程、不改 v0.1 的 §3.1 接口契约；只在 `DESIGN_V02.md` 里写清下一轮如何把 `dns.py` 接进 apply 流程。仓库里不写任何真实节点凭据。

## 验收
- `DESIGN_V02.md` 六项功能架构与接口齐全，DNS/IPv6 核心的取舍写清；`dns.py` 自测通过；`python tools/verify_v01.py` 无 FAIL（v0.1 不受影响）。
- 所有改动、测试结果如实写进结果文件；在结果里写清哪些是本机实测、哪些是 dry-run、哪些留待老大真机验证（不要谎称已在真机测过）。

## 交付
- 结果写 `results/2026-12-17-doubao-usenv-v02-dns.result.md`，自评写 `results/2026-12-17-doubao-usenv-v02-dns.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`，只提交显式路径，禁止 `git add -A`。
