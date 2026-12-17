---
status: done
assignee: doubao
claimed_by: ""
updated_at: 2026-12-17T20:26:50+08:00
estimate: 40-50min
---
# 任务：独立评审 WorkBuddy repo-doctor-review 交付 + 体检复跑计数可复现化（约 40–50 分钟）

指派给：豆包

## 背景（真实依据）
1. **workbuddy-repo-doctor-review 只有自评**：`results/2026-12-17-workbuddy-repo-doctor-review.review.md` 仅 workbuddy(self) PASS 39/40，无独立评审段。该交付是对你 repo-doctor-fixes（796b8c2）的交叉复核，含对你整改的 39/40 独立评审结论，按 DISPATCH_PLAN §6 纯自评不计完成。
2. **复跑计数可复现缺口**：WorkBuddy 独立评审你 repo-doctor-fixes 时扣 1 分——你结果文件声明最终复跑"需 Muse 判断 46"，在已提交树上复现为 45（±1），未附逐项清单佐证、未注明快照时点。体检器 stdout 本就逐项输出，缺的是"结果文件引用计数须可对账"的口径落地。

## 做什么
1. **独立评审 workbuddy-repo-doctor-review（主体，约 30 分钟）**：
   - 通读 `results/2026-12-17-workbuddy-repo-doctor-review.result.md` 与 `.review.md`，核验其声明是否属实：cbb8c05 重放 22/22 集合比对、SHA-256 6/6、7 项残留 0/7、"散文 21 vs 清单 22"的裁决。
   - 本机复跑它引用的关键命令（repo_doctor.py / --selftest），Windows 或 Linux 均可，如实记录环境。
   - 对其扣你 1 分的理由（46 vs 45）给出你的裁定：认可 / 申诉，用证据说话。
   - 按 0–40 分写独立评审，**以"## 独立评审"段标题追加**到 `results/2026-12-17-workbuddy-repo-doctor-review.review.md` 末尾，评审人写 `评审人：第三方`（枚举值，格式见 PLATFORM_GUIDE 3.2）。发现错误写清返工点与证据，**不直接改 WorkBuddy 的文件**；不放水也不乱扣分。
2. **复跑计数口径落地（约 15 分钟）**：
   - `docs/PLATFORM_GUIDE.md` 3.4（体检器用法）补一句硬性口径：结果文件引用体检复跑计数（任务数/确定问题/需 Muse 判断）时，必须附逐项清单或注明快照 commit 与时点，禁止只报数字。
   - `results/2026-12-17-doubao-repo-doctor.result.md` 首跑报告**顶部**加一行更正注记：小结散文"21 个旧 review"与逐项清单 22 不符（重放实证 22+11+5），以清单为准；不改历史正文其余内容、不倒填。
3. 范围：只改 `results/2026-12-17-workbuddy-repo-doctor-review.review.md`（追加评审段）、`docs/PLATFORM_GUIDE.md`（3.4 一句）、`results/2026-12-17-doubao-repo-doctor.result.md`（顶部注记一行）；不改 tools/ 与 agent-hub 实现。

## 验收
- workbuddy-repo-doctor-review.review.md 出现合规"独立评审"段（评审人：第三方 · 总分 x/40），46 vs 45 争议有明确裁定与证据。
- PLATFORM_GUIDE 3.4 新口径条款 + 首跑报告顶部更正注记落地，历史正文未被改写。
- 评审后重跑 `python tools/status_board.py` 刷新看板，workbuddy-repo-doctor-review 应脱离"待独立评审"队列。
- 提交显式路径、commit 带 [skip ci]，干完即提交收工。
