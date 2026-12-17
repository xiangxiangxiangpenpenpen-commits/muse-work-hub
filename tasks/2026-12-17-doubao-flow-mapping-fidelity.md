---
status: done
assignee: doubao
claimed_by: ""
updated_at: 2026-12-17T18:26:27+08:00
estimate: 40-50min
---
# 任务：_parse_flow_mapping YAML 语义保真度修复（约 40-50 分钟）

指派给：豆包

## 背景（真实依据）
2026-12-17 17:05 轮独立评审（`results/2026-12-17-doubao-fallback-flow-style.review.md` 独立评审段，PASS 38/40 扣 2）发现三个保真度缺口，证据已入库 `results/evidence/2026-12-17-workbuddy-flow-style-edge.py`（F 组 3 项 FAIL 可复现）：

1. **行内 `#` 注释未剥离**：`{name: a # c}` 得 `name = "a # c"`，YAML 语义应为 `"a"`。block 分支对 `" #"` 做剥离而 flow 分支不做，口径不一致；`{port: 443 # aws}` 会得到 `"443 # aws"`，下游 `_to_int` 失败可能丢节点。
2. **单引号双写还原失效**：`'a'' b'` 得 `a'' b`，YAML 应为 `a' b`。现实现里开引号、闭引号字符都进了 buf，双写还原逻辑实际未生效。
3. **双引号反斜杠转义未还原**：`"a\"b"` 得 `a\"b`，YAML 应为 `a"b`（`\\` 同理）。

## 做什么
1. `us-env/us_env/nodes.py` 的 `_parse_flow_mapping()` 修复上述三项：未引号值中 ` #`（前有空格）起行内注释（引号内 `#` 不动，YAML 规范为准）；单引号双写还原为字面单引号；双引号 `\"` `\\` 还原。**不改任何公开接口与数据结构**，block 分支不动。
2. 自测续编号：`python -m us_env.nodes` 顺延加 3 项（行内注释剥离、单引号双写还原、双引号转义还原），编号 [8]-[10]。
3. 回归：WorkBuddy 边界脚本 `results/evidence/2026-12-17-workbuddy-flow-style-edge.py` 复跑需 **13/13 rc=0**（E 组 10 + F 组 3，F 组三项修复后应转 PASS）；夹具 `2026-12-17-doubao-usenv-node-discovery-fix.py` 与 `2026-12-17-doubao-fallback-flow-style.py` rc=0；`us-env/tools/verify_v01.py` 无 FAIL。
4. 证据入库：复跑环境、命令、原始输出写入 `results/evidence/2026-12-17-doubao-flow-mapping-fidelity.txt`；LF 归一化 SHA-256 按现行口径写进结果。
5. 不碰 apply.py / health.py / gui.py / tools/status_board.py；仓库不写任何真实节点凭据。

## 验收
- F 组三项转 PASS 且既有全部自测/夹具 rc=0 无回归；`python -m us_env.nodes` 10/10。
- 结果文件写清哪些是夹具验证、哪些留待真机验证（不谎称真机已测）。

## 交付
- 结果写 `results/2026-12-17-doubao-flow-mapping-fidelity.result.md`，自评写 `results/2026-12-17-doubao-flow-mapping-fidelity.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`，只提交显式路径，禁止 `git add -A`。
