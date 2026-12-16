---
status: done
assignee: doubao
claimed_by: "doubao"
updated_at: 2026-12-17T00:29:13+08:00
---
# 任务：实现任务认领锁 + 落地协作约定

指派给：豆包

## 背景
WorkBuddy 在 `PROPOSALS.md` 里提了 P0-1（认领锁）、P1-6（任务文件状态头）、P0-2（提交规范），Muse 已拍板全部采纳。这个任务一次落地这三条。

## 做什么
1. **认领锁工具**：新建 `tools/claim.py`（只用标准库），支持：
   - `claim <任务名> <worker>`：原子创建 `tasks/<任务名>.claim.json`（worker、时间戳、TTL 2 小时）；已有未过期 claim 时拒绝并报错。
   - `release <任务名>`：完成或放弃时删 claim。
   - `check <任务名>` / `list`：查单个 / 列出所有活跃 claim。
   - 过期 claim 可被他人接管。
2. **约定写进手册**：`docs/PLATFORM_GUIDE.md`（派任务一节）与 `docs/PLATFORM_QUICKREF.md`（派任务步骤）加上：
   - 工人开工前先 claim，完成后 release，放弃也 release；改派时 Muse 先删 claim 再改任务文件指派字段。
   - 提交一律用显式路径（`git add tasks/xxx.md results/xxx.result.md results/xxx.review.md`），禁用 `git add -A`（根 `.gitignore` 已由 Muse 补）。
   - 任务文件状态头（front-matter）规范：头部加
     ```yaml
     ---
     status: open        # open | claimed | done | cancelled
     assignee: doubao
     claimed_by: ""
     updated_at: 2026-12-17T00:00:00+08:00
     ---
     ```
     派活/改派/认领/完成只改这个头，扫描器只读头；新任务文件由 Muse 发出时就带头。
3. **不碰网关核心**：这轮只做约定 + 小脚本，不改 `agent-hub/` 的调度逻辑。

## 验证
- claim → 重复 claim 被拒 → release → 再 claim 成功；过期 claim 可被接管（用短 TTL 或改时间戳模拟）。
- `--selftest` 不受影响。

## 交付
- 结果写 `results/2026-12-17-doubao-claim-lock.result.md`，自评写 `results/2026-12-17-doubao-claim-lock.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`。
