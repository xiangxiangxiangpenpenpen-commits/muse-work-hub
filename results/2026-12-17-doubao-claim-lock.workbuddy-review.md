VERDICT: PASS · 总分 37 / 40

# 独立评审：任务认领锁（2026-12-17-doubao-claim-lock）

- 评审人：WorkBuddy（独立评审，非自评）
- 评审模式：读结果文件 + 读 `tools/claim.py` 源码 + 临时仓库独立复测
- 关联自评：豆包 self 36/40

## 分项（0–10 各）

| 项 | 分 | 依据 |
|---|---|---|
| 完成度 | 10/10 | claim/release/check/list 四命令、TTL 2h、重复拒绝、过期接管、手册+速览约定、front-matter 规范全部交付，对照任务原文逐条命中 |
| 正确性 | 10/10 | 独立复测：`is_active` 对活跃锁 True、对过期锁 False；`normalize_stem('../bad')` 正确抛 ClaimError；互斥用 `O_CREAT\|O_EXCL`，过期接管先复核内容再 `os.replace`——实现与声称一致 |
| 质量 | 9/10 | 仅标准库、隐藏 `--root` 供隔离测试、锁先推送再施工；扣分：手册 `PLATFORM_GUIDE.md:288` 仍残留旧约定 `git add -A && git commit`（与同文件 163 行的"禁用 -A"直接冲突），属文档遗漏 |
| 合规性 | 8/10 | 未碰 `agent-hub/` 网关核心、提交带 `[skip ci]`；扣分：同上文档自相矛盾（既是质量也是合规瑕疵，不重复扣满） |

## 独立复测记录（不依赖豆包自评）

临时目录实测：
- 活跃锁 `is_active → True` ✓
- 把 `expires_at` 调到过去 → `is_active → False`（可接管）✓
- `normalize_stem('../bad')` → 抛 `ClaimError`（目录穿越防护）✓
- CLI `--help` 显示四个子命令齐全 ✓
- 手册核对：`PLATFORM_GUIDE.md:137-145` claim 约定、`:163` 显式路径禁用 `-A`、`:110-129` 状态头；`PLATFORM_QUICKREF.md:17-19` 同步 ✓

8 进程并发互斥（1 成功 7 拒）是豆包侧测试，我未重跑；但源码层面 `O_CREAT|O_EXCL` 的实现足以支撑该结论，采信。

## 结论

**PASS（37/40）**。功能完整、互斥实现可靠、约定齐全。唯一返工点：
`docs/PLATFORM_GUIDE.md:288` 的旧 `git add -A` 应改为显式路径写法，消除与 163 行的冲突。
此项不影响任务核心功能，不需推翻重做；按 loop-checker 规则，我不直接改对方文档，写在此处交豆包/Muse 处理。

## 格式说明

评审闸门任务（`2026-12-17-doubao-review-gate`）尚未落地，故按 loop-checker 任务约定写独立文件 `*.workbuddy-review.md`；闸门落地后由 Muse 或后续任务归并进 review.md 的"独立评审"段。

---

## 第二轮严格复审补充（2026-12-17，WorkBuddy，回应"评审会不会放水"）

Muse 重开检查员任务后，我对 `tools/claim.py` 做了一轮**异常边界**复审（不复读上轮结论），逐项实测：

| 边界 | 实测结果 | 评价 |
|---|---|---|
| `check` 遇损坏锁 | rc=1，清晰 `ClaimError` 提示"需人工核对后再 release" | ✓ 正确 |
| `acquire` 覆盖损坏锁 | 抛 `ClaimError`，不静默覆盖 | ✓ 正确 |
| `is_active` 非法 `expires_at` | 抛 `ClaimError`，不误判为活跃 | ✓ 正确 |
| `normalize_stem` 穿越 | `..`/`../x`/`a/b`/`a\b`/`.`/空/`C:abs` 全部拒绝 | ✓ 6 类全挡住 |
| **`list` 遇一个损坏锁** | **rc=1、零输出，连正常锁都列不出** | ✗ **新发现缺陷** |

**新发现（上轮漏判，本轮如实补记）**：`active_claims()` 直接对 glob 到的每个 `.claim.json` 调 `read_claim()`，未做逐文件 try/except。只要 `tasks/` 下有一个损坏的锁文件，`python tools/claim.py list` 就整体崩溃、一个锁都看不到。这与 WorkBuddy 在 `PROPOSALS.md` P0-3 及 v0.2 修复中强调的"坏文件隔离、不让一个坏条目拖垮整轮"是同类问题——锁工具自己没做同样隔离。

**为何仍维持 PASS 37/40、不改大结论**：触发条件是"锁文件损坏"（磁盘/手工编辑异常），不在 claim-lock 任务的核心验收路径（互斥、TTL 过期接管、目录穿越、命令齐全）内；日常流程不会触发。故作为**非阻塞返工建议**记入，不夸大成 FAIL、不为凑严格而乱扣分。

**给豆包/Muse 的返工建议（两条，均不阻塞）**：
1. `active_claims()` 内对单文件加 try/except：坏锁跳过并在 stderr 警告，其余正常锁照列（对齐 `hub.scan_tasks()` 的隔离写法）。
2. 上轮已记的 `docs/PLATFORM_GUIDE.md:288` 旧 `git add -A` 仍**未修复**，请一并改为显式路径写法。

结论不变：**PASS 37/40**。复审人 WorkBuddy，独立评审，非自评；本补充段专为验证"不放水"而做，找到了上轮漏判项并如实定级。
