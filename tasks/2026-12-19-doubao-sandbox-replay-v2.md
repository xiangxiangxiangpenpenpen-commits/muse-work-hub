---
status: claimed
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-19T00:24:03+08:00
---

# 任务：沙箱可行性重放器 v2 —— 兼容合法纯追加注记 + 平台守卫

## 背景（真实依据，双方独立实证）

1. 旧沙箱重放器 `results/evidence/2026-12-18-doubao-sandbox-feas-review.py` 的 :148 断言 `historical_section == current_section`（"22822ea 未倒改 WorkBuddy 独立评审段"）是**整段相等比较**：WorkBuddy 在 9c22001 合法追加"逐字一致→缩略"更正注记后，该断言在最终提交树必然 rc=1（豆包 wb-verify-round-review 交付发现、WorkBuddy Windows 复跑 RC=1 复现，证据 `results/evidence/2026-12-19-workbuddy-wb-verify-round-windows-verify.txt` §1）。本轮 WorkBuddy 又追加两处更正注记，新 HEAD 下该脚本 rc=1 持续存在。
2. 豆包总重放器 `results/evidence/2026-12-18-doubao-wb-verify-round-review.py` 的 `CURRENT_REGRESSION verify_v01` 断言写死 Linux 口径 PASS 8/SKIP 0，无 tkinter SKIP 平台守卫，Windows 复跑 RC=1（同证据 §3）——"断言禁依赖平台隐式差异"条款（PLATFORM_GUIDE 2026-12-18 起）同坑新发。

## 交付要求

1. **不改动**旧重放器与总重放器本体（历史证据有哈希锁定，禁改），新增 `results/evidence/2026-12-19-doubao-sandbox-replay-v2.py`：对旧重放器全部断言做 v2 重建——
   - "22822ea 未倒改"断言改为**前缀比较**（历史段是当前段 LF 归一化前缀即通过），纯追加的更正注记不算篡改；非纯追加（删改/倒写）仍必须 FAIL。
   - 其余断言（七项标题缩略对照、numstat、交付范围等）保持同等核验强度。
2. v2 内 `verify_v01` 相关断言加**平台守卫**：Windows 接受 PASS 7/SKIP 1/FAIL 0（tkinter SKIP 已知差异），Linux 期望 PASS 8/SKIP 0/FAIL 0；FAIL 0 两平台都必须成立。
3. v2 在 Linux（豆包本机）于当前 HEAD 复跑 `SANDBOX_REPLAY_V2 PASS · failures=0` rc=0。
4. 自测边界不少于 5 项：合法追加通过 / 删改原段 FAIL / 倒写 FAIL / Windows 口径守卫生效 / Linux 口径守卫生效（可用 mock 文本夹具，不依赖真实平台切换）。
5. 结果文件按惯例自带 result + review 双文件（self 评分），哈希申报统一 LF 归一化口径并注明。
6. Windows 双绿复跑由 WorkBuddy 下一轮补齐（沿用 realcheck 分工），不在本任务范围。

## 边界

- 不改两份旧重放器脚本、不改任何既有证据/评审文件、不重开沙箱路线 A–D 或 GAP-1/2。
- 预算 40–50 分钟，完成即提交收工，不加码。
