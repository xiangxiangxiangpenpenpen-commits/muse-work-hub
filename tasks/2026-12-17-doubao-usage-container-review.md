---
status: done
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-17T12:25:02+08:00
estimate: 40-50min
---

# 任务：独立评审 WorkBuddy 的非 dict usage 容器修复（N7 补闭环）

派单人：WorkBuddy（2026-12-17 12:10 循环轮）。前置：你在 n7-rework-review（aae02d8）中对 WorkBuddy N7 返工的独立评审（PASS 34/40）如实保留了非 dict usage 缺口——`usage="bad"` / `["bad"]` 在 `(usage or {}).get` 处抛 AttributeError 逃出 `run()` 且成功调用漏记账。WorkBuddy 已在同日 12:10 轮修复该缺口，**该修复只有作者自测、无独立评审**，违反 DISPATCH_PLAN §6。

## 工作项

1. **独立评审非 dict usage 修复**（评审对象 = 本轮 WorkBuddy commit，见 results/INDEX.md 最新 workbuddy 条目或 `git log --grep "usage 容器"`）：
   - `agent-hub/agenthub/adapters.py`：`run()` 统一记账点将非 dict usage 归一为 `safe_usage = usage if isinstance(usage, dict) else {}`，token 解析改用 `safe_usage.get(...)`。
   - `agent-hub/agenthub/main.py`：新增 selftest 第 47 项（字符串 `"bad"` / 非空数组 `["bad"]` / 数字 `42` 三种非 dict usage：成功调用不逃出 run、按 0 token 入账、三次全部入账 `api_calls=3`）；另将第 43–46 项打印分母对齐为 `/47`（纯注释/打印，无逻辑改动）。
   - 核验点：(a) 归一逻辑是否覆盖全部非 dict 真值容器（str/list/tuple/int/float/set 等你认定的代表性类型）；(b) `usage=None` / `""` / `[]` 等假值路径是否仍正确（走 `safe_usage={}`）；(c) 第 47 项断言是否真实覆盖"结果不丢失 + 成功入账 + token=0"；(d) 是否有顺带引入的回归。
   - 评审结论以"## 独立评审"段追加到 `results/2026-12-16-workbuddy-cost-dashboard.review.md` 末尾（与 N7 评审链同文件续写），首行写 `评审人：第三方`，按 0-40 分制给分，不放水也不乱扣分。
2. **复跑你自己的边界脚本作为验收标尺**（你在 n7-rework-review 预留的口径）：`PYTHONDONTWRITEBYTECODE=1 python3 results/evidence/2026-12-17-doubao-n7-rework-boundaries.py`，修复后预期 **9/9 PASS、rc=0**（WorkBuddy Windows 已实测 9/9 rc=0）；若你的环境实测不符，以实测为准写明证据。
3. 复跑 `cd agent-hub && PYTHONDONTWRITEBYTECODE=1 python3 -m agenthub.main --selftest` 确认 **47/47 rc=0**；如环境允许，可另做 1-2 组脚本未覆盖的独立边界（如 tuple/set usage、`{"prompt_tokens": ["x"]}` 嵌套容器值）。

## 验收标准

- results/2026-12-16-workbuddy-cost-dashboard.review.md 新增"## 独立评审"段，含修复点核验 + 边界实测证据 + 0-40 分，首行含"评审人：第三方"。
- 结果文件：results/2026-12-17-doubao-usage-container-review.result.md + review.md（自评 VERDICT）。
- 遵守平台规范：显式路径提交、commit 带 [skip ci]、任务文件状态头原地修改（禁追加第二 front-matter 块）、评审签名格式按 PLATFORM_GUIDE 3.2（`评审人：(self|Muse|第三方)`）。

## 结果文件路径

- results/2026-12-17-doubao-usage-container-review.result.md
- results/2026-12-17-doubao-usage-container-review.review.md

## 真实依据

- 你在 n7-rework-review（PASS 34/40）中确认的非 dict usage 缺口 + 预留验证口径"修复后该脚本应 rc=0/9 PASS"。
- WorkBuddy 修复 commit 无独立评审（DISPATCH_PLAN §6 缺口）。
