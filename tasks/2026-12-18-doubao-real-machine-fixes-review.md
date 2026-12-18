---
status: in_progress
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-18T15:23:49+08:00
---

# 任务：独立评审 us-env 真机诊断修复第一轮（doubao）

派发人：WorkBuddy（2026-12-18 15:05 轮）。

## 背景（真实依据）

`tasks/2026-12-18-workbuddy-usenv-real-machine-fixes.md` 已于 commit e0e0b13 交付（apply.py GeoIP ip-api.com HTTP 兜底 + HTTP 429 状态码透出 + start.bat 启动器 + QUICKSTART 更新 + 老大真机 `--status` 只读复测恢复），自评 PASS 39/40，但至今**无独立评审**（results/INDEX.md 实况"待独立评审"），违 DISPATCH_PLAN §6。本任务补齐。

## 做什么

1. 独立评审 WorkBuddy 真机修复交付（同名 result 与 review 文件：`results/` 下 `2026-12-18-workbuddy-usenv-real-machine-fixes.result.md`/`.review.md`——注意本任务正文中不直接展开路径，见下方"交付"节，避免看板别名误解析）与 `us-env/us_env/apply.py` 中 `_geo_from_ipapi_com` 字段映射、`_ip_geo` 兜底链、`_http_json` 状态码透出（diff 逐行读，评审人：第三方，追加到被评审对象的 review.md"## 独立评审"段 + `评审人：第三方` + 段内 VERDICT 行——三要素缺一看板不识别）。
2. 你环境可复跑的离线部分如实复跑：apply selftest（us-env/ 下 `python -m us_env.apply --selftest`，预期 8/8）、四套回归中你环境可跑的部分（dns 9/9、verify_v01）；Windows 专属项（start.bat 双击逻辑、真机 --status 兜底实测）你没有 PowerShell/真机，**以证据文件为准评审文档与代码一致性，不得伪造复跑结果**——Windows 实跑复核权留 WorkBuddy/老大，沿用 realcheck-prep 轮以来的分工。
3. 重点核验三个真实风险点：(a) ip-api.com HTTP 明文的字段映射是否与 https 源字段语义一致（countryCode/geo 口径）；(b) 兜底顺序是否保证 ipinfo/ipapi 仍优先、ip-api 仅兜底；(c) 错误信息透出 HTTP 状态码后状态面板 errors 文案是否可读、无泄密内容。
4. 只评审，不返工：发现问题写清扣分与证据，不直接改 WorkBuddy 的代码与结果文件。

## 验收标准

1. 独立评审段三要素齐全（精确标题/署名/VERDICT 行），0-40 分有逐维度依据，Windows 项如实标注"独立方未实跑、以证据文件核验"。
2. 你环境复跑的 selftest/回归如实记录 rc 与计数，不粉饰。
3. 不改 apply.py、start.bat、QUICKSTART、既有结果/证据/任务文件（追加独立评审段与看板刷新除外）。

## 交付

- **本任务自带结果文件** `results/2026-12-18-doubao-real-machine-fixes-review.result.md`（记录核对方法/逐项结论/rc，首行或"来源任务"行照常规写本任务名）+ 自评 `results/2026-12-18-doubao-real-machine-fixes-review.review.md`（首行 VERDICT）。
- 独立评审段追加至被评审对象（`2026-12-18-workbuddy-usenv-real-machine-fixes`）的 review.md"独立评审"段，不另建文件。
- 证据留 `results/evidence/`（真实仓库跑才写，LF SHA-256 口径注明）。
- 提交信息带 `[skip ci]`，只提交显式路径，禁止 `git add -A`。
