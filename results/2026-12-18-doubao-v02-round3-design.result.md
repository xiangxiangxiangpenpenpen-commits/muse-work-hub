# 结果：v0.2 第三轮详设（Sandbox + 按应用分流 + 统一事务）

来源任务：`tasks/2026-12-18-doubao-v02-round3-design.md`。基线为 `2829682`，认领提交为 `2d84a45`。

## 1. 交付内容

新增 `us-env/DESIGN_V02_ROUND3.md`，共 270 行，仅做第三轮实现前设计：

- **Windows Sandbox**：定稿 `SandboxSpec` / `SandboxReport` 全字段；列出 Pro/Enterprise、管理员、虚拟化/SLAT、Sandbox 功能和可执行文件的只读检测命令、UNKNOWN 与失败口径；给出 `.wsb` 原子生成、只读映射、XML 安全序列化、apply/restore、PID/StartTime/映像三重身份校验和一次性状态丢弃语义。
- **按应用分流**：定稿 `AppRoute` / `RouteReport`、apply/restore/status；精确路径规范化、路径不存在失败、规则冲突/遮蔽、真实命中与无流量 UNKNOWN、`us-proxy` 无直连回退，以及办公/打印 DIRECT 保护。
- **统一快照/回滚事务**：新增独立 `round3-state.json` 设计，记录 before/after、undo stack、所有权、中断点恢复和崩溃后 UNKNOWN 处理；与既有 `apply-state.json` / `dns-state.json` 只读衔接而不混写。
- **dry-run 与真机边界**：内存后端、同进程恢复、跨进程失败；静态检查、XML、规则文本或 Linux 自测均不替代 Windows 真机验证。

未修改 `DESIGN_V02.md`，也未增加排期指向行，避免不必要改动。

## 2. 关键设计裁定

1. `SandboxSpec.networking=True` 仅是联网申请；代理路径或断网保护未验证时拒绝启动，不静默禁用网络或直连。
2. 配置 `ok=True` 不等于实际流量命中或来宾 executable 成功；无观察证据一律 `match_state=UNKNOWN`。
3. 发现 v0.1 全局 TUN 与按应用分流存在实际衔接风险：仅“不新增全局规则”不足以证明办公/打印未被既有代理劫持。因此设计要求在全局代理场景下另证精确 DIRECT 绕过，无法证明则拒绝 apply；原约束无需改写。
4. 第三轮只回滚自己拥有的 Sandbox、路由和保护项，不擅自恢复一个事先存在且有效的 v0.1/DNS 会话，也不覆盖外部并发变更。

## 3. 验证与证据

| 校验 | 实测结果 | 证据 |
|---|---|---|
| 契约静态检查 | 23 个必需契约/状态/安全项全覆盖，PASS | `results/evidence/2026-12-18-doubao-v02-round3-design-contract.txt` |
| 原设计与代码范围 | `DESIGN_V02.md` diff 为空；所有 `.py` diff 为空 | 同上 |
| realcheck selftest | 5/5，rc=0 | `results/evidence/2026-12-18-doubao-v02-round3-design-realcheck.txt` |
| apply selftest | 7/7，rc=0 | `results/evidence/2026-12-18-doubao-v02-round3-design-apply.txt` |
| DNS selftest | 9/9，rc=0 | `results/evidence/2026-12-18-doubao-v02-round3-design-dns.txt` |
| v0.1 verify | PASS 8 / SKIP 0 / FAIL 0，rc=0 | `results/evidence/2026-12-18-doubao-v02-round3-design-verify-v01.txt` |

## 4. 边界与后续验证

本轮没有新增/修改 `.py`，没有运行真实 Sandbox、功能启用、重启、分流、apply/restore、防火墙或打印动作。当前 mihomo/Clash 的精确进程路径写入、回读、命中查询和办公/打印 DIRECT 能力尚未真机证实，文档已将其设为未来实现的硬闸门；若不支持，必须交付 UNSUPPORTED / UNKNOWN，不得降级为 basename 或全局劫持。

## 5. LF 归一化 SHA-256

- 详设文档：`fb267ae43e77968b0ac155f0af7abd11e86ff62cff66f7eacf27cb54515117e9`。
- 契约检查：`17b0a74cf3cf09810b9bfe0be4be44cbe92a62b0d8875cac4322f622e9af45a0`。
- realcheck：`3f214604463a8c8fa773d57721f592f090bfa8e2b515644bae8994c32db69c63`。
- apply：`ceeadc531321b0b8d25af54e31830b802a3138ee9f2d1deb8f2e835f11a60202`。
- DNS：`a628f4232605d87f5809bd808a0a676d13055088aac36eecb6f3110307e4fed3`。
- v0.1 verify：`4e47ddfd44a79d062efb3ba19737feb57c81bb5baf20695e12d7b7cfd5c4cb6f`。

## 6. 最终仓库验证

- 最终复核时点：**2026-12-18T11:29:41+08:00**。任务首块 front-matter 已原地置为 done，锁已释放，无活跃认领。
- 看板：**73 任务 / 独立评审完成 45 / 待独立评审 25**；本任务显示“待独立评审、self PASS 39/40”。
- 暂存交付快照 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 73 · 确定问题 0 · 需 Muse 判断 54 · 工具限制 0，rc=0**；selftest PASS，`git diff --cached --check` 通过。
- 提交范围只含新详设、五份验证证据、结果/自评、任务状态与看板；未改原设计或任何实现代码。
