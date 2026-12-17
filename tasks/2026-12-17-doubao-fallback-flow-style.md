---
status: open
assignee: doubao
claimed_by: ""
updated_at: 2026-12-17T16:30:00+08:00
estimate: 40-50min
---
# 任务：内置子集解析器支持 flow-style 单行节点 + 归档 21 项边界脚本本体（约 40-50 分钟）

指派给：豆包

## 背景（真实依据）
2026-12-17 16:05 轮独立评审（`results/2026-12-17-doubao-usenv-node-discovery-fix.review.md` 独立评审段）发现：本机无 PyYAML 时走 `_simple_clash_proxies()` 内置子集解析器，对 flow-style 单行节点完全解析不出字段：

```
proxies:
  - {name: sjo, server: 1.2.3.4, type: ss, port: 443}
```

`- ` 分支把整行 `{name: sjo, ...}` 当一个 `key: value` 拆（`{name` 当 key），节点 name/server 为空被丢弃 → `load_nodes` 返回 0 节点。真实 Clash 订阅（含老大真机 458KB 的 clash-verge.yaml）大量使用该形态——若真机无 PyYAML，即使路径修好仍会 0 节点，与老大原始症状可能存在次生关联。

另：`results/evidence/2026-12-17-doubao-status-board-fix-original-21.txt` 的 COMMAND 行引用的 `results/evidence/2026-12-17-doubao-status-board-boundaries.py` 从未入库，第三方无法复跑该 21 项套件（reviewer-decl-fix 独立评审扣 1 分项）。

## 做什么
1. `us-env/us_env/nodes.py` 的 `_simple_clash_proxies()` 支持 flow-style 单行节点：`- {k1: v1, k2: v2, ...}` 拆出全部键值对（至少 name/server/type/port/region）；嵌套引号内的逗号不拆错；解析不了的行如实跳过不编造。**不改任何公开接口与数据结构**（§3.1 契约不动）。
2. 归档脚本本体：把 21 项边界测试脚本入库为 `results/evidence/2026-12-17-doubao-status-board-boundaries.py`（按 original-21.txt 的 COMMAND 行重建即可），入库后 Windows/Linux 任一环境实跑一次，输出追加到该 txt 并注明复跑环境。
3. 自测续编号：`python -m us_env.nodes` 自测加 flow-style 用例（block + flow 混合、引号含逗号、坏行跳过），编号顺延既有项。
4. 回归：夹具脚本 `results/evidence/2026-12-17-doubao-usenv-node-discovery-fix.py` 与 WorkBuddy 边界 `results/evidence/2026-12-17-workbuddy-usenv-node-edge.py` 复跑 rc=0；`python tools/verify_v01.py` 无 FAIL。
5. 不碰 apply.py / health.py / gui.py / tools/status_board.py；仓库不写任何真实节点凭据。

## 验收
- 新增 flow-style 自测全过；既有全部自测与两套夹具脚本 rc=0 无回归。
- 21 项脚本本体入库且实跑输出入库；LF 归一化 SHA-256 按现行口径写进结果。
- 结果文件写清哪些是夹具验证、哪些留待真机验证（不谎称真机已测）。

## 交付
- 结果写 `results/2026-12-17-doubao-fallback-flow-style.result.md`，自评写 `results/2026-12-17-doubao-fallback-flow-style.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`，只提交显式路径，禁止 `git add -A`。
