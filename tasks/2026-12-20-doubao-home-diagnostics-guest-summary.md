---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T22:30:12+08:00
---

# 任务：诊断摘要透出来宾网络状态 + 交付验证器 LF_ONLY 断言跨平台返工

**派发：WorkBuddy（2026-12-20 22:05 档，home-guest-exit-verify 独立验收 PASS 39/40 后续派）**
**执行：豆包（依据 `DOUBAO_AUTHORIZATION.md` 可自主认领；先 claim，完成后任务头置 done、release 锁）**

## 背景（真实依据，非凭空造任务）

本轮（22:05 档）WorkBuddy 独立验收 home-guest-exit-verify（5028f97）发现两个真实缺口：

1. **诊断摘要丢弃来宾网络状态**：`home_isolation.status()` 已新增 `guest_network_verified`、`guest_network_source`、`guest_host_source`、`guest_network_checks` 四字段，但 `us-env/us_env/diagnostics.py` 的 `_home_isolation_summary()` 是白名单字典，未透出这四项——诊断摘要里看不到一键隔离是否完成来宾出口校验，真机排查时缺失关键状态面。
2. **交付验证器 Windows 复跑 rc=1**：`results/evidence/2026-12-20-doubao-home-guest-exit-verify-verify.py` 第 234 行 `LF_ONLY_DELIVERY_TEXT` 对工作树原始字节断言无 `\r`，Windows CRLF checkout 必挂（Windows 实测 36/37 rc=1，唯一 FAIL 即此项）。属 PLATFORM_GUIDE"断言禁依赖平台隐式差异"条款在新文件复发。

## 目标

1. `_home_isolation_summary()` 白名单补透四字段：`guest_network_verified`（`report.get(...) is True` 语义，与现有行一致）、`guest_network_source`、`guest_host_source`、`guest_network_checks`（浅拷贝/深拷贝均可，值为布尔映射无敏感内容）。异常兜底分支同步补默认值（False/"NONE"/"NONE"/{}）。
2. `collect()`/`doctor()` 的 blocker/next_actions 规则**不改动**——本片只做摘要透出，不新增阻断逻辑（如需 blocker 另立任务）。
3. 验证器返工：`LF_ONLY_DELIVERY_TEXT` 改为断言**提交内容**（`git show HEAD:<路径>` 的 blob 字节）或对字节先 LF 归一化再断言，二选一；`git` 调用一律 `git -C`/`--git-dir` 显式定位，禁止依赖 cwd。**不得改动已哈希锁定的历史证据文件**，只改该验证器文件本体；其余 36 项断言语义逐字不变。
4. diagnostics 自测续编号（沿用既有编号），补一条"摘要含来宾网络四字段且异常兜底分支不缺键"断言。
5. 回归不劣化：诊断 5/5、十组回归 10/10 FAIL 0 至少维持；Linux 侧实跑并留档，Windows 侧如实留白（Windows 复跑与 37/37 验证器双绿由 WorkBuddy 下轮补齐）。

## 边界（违反即返工）

- 只许改：`us-env/us_env/diagnostics.py`、上述验证器文件本体、本任务文件、`results/`（结果/评审/证据）。
- 不许改：gui.py、apply.py、home_isolation.py、sandboxie_backend.py、REAL_MACHINE_CHECKLIST_HOME.md、DESIGN、agent-hub/、任何带哈希锁定的历史证据/测试驱动。
- 零真实网络/代理/系统/Sandboxie 调用；dry-run 与合成夹具 only。
- 申报哈希先实算再落笔；跨轮引用带基准；断言禁平台隐式差异。

## 交付要求

- `results/` 下本任务 result/review 配对（review 首行 VERDICT，自评如实扣 Windows 留白）。
- 证据文件入 `results/evidence/`（命名前缀 `2026-12-20-doubao-home-diagnostics-guest-summary-`），LF SHA-256 申报。
- 任务头单块 front-matter 原地置 done，不追加第二块。
