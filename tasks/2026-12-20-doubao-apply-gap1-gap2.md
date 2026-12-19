---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T02:33:00+08:00
---

# 任务：核心 apply GAP-1/2 顺序与回滚实施

**来源：豆包依据 `DOUBAO_AUTHORIZATION.md` 自主规划；落实 DESIGN_V04 §3/§4 已评审定论。**

## 目标

修改 `us-env/us_env/apply.py` 内部编排：不再按节点名提前设置地区；真实出口失败关闭；成功链严格清 DNS 缓存；核心失败回滚在网络恢复后强制清缓存，任一撤销失败不跳过后续步骤，回滚不完整保留恢复点。公共 `apply(node)` / `restore()` / `status()` 签名与既有报告字段不变。

## 要求

1. 目标顺序为 switch_node → set_tun → set_dns → enable_kill_switch → flush_dns_cache → live_geo → set_region(real_exit_timezone) → 核心网络校验。GeoIP 异常、非美国、时区缺失或不可映射不得回退 node.timezone 凑通过。
2. 回滚按所有权执行 dns_core.restore、disable_kill_switch、restore_region、Clash/DNS/TUN/节点恢复、flush_dns_cache、回读；所有可安全执行的撤销项尽力执行，错误去重记录，任何失败或 UNKNOWN 保留状态。
3. 手动 restore 与自动回滚语义一致，严格清缓存不再静默吞异常；不改变现有状态 schema 和公共接口。
4. 同步更新 `PROJECT_DOCS.md` 与 `REAL_MACHINE_CHECKLIST.md` 中仍要求旧顺序的当前目标/验收期望；不倒改 DESIGN_V01-V04。
5. 新增离线顺序与故障注入证据，覆盖 GeoIP 失败、清缓存失败、各撤销项失败仍继续、状态保留和成功清理；运行原核心/v0.3/verify_v01 回归。

## 边界

- 只改 `apply.py`、上述两份现行说明、本任务结果/自评/证据和看板；不接 GUI、不改 Sandboxie 适配器、不改 agent-hub。
- dry-run/Linux 只证明编排与状态机，不冒充 Windows 真实 DNS、TUN、节点或回滚成功。
- 不读取真实节点或订阅，不申请 API key，不做真实系统修改。
