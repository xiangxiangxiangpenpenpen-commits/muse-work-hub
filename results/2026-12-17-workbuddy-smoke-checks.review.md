VERDICT: PASS · 总分 38 / 40 · 评审：workbuddy(self)

# 自评：自检补强 + 成本量纲（2026-12-17-workbuddy-smoke-checks）

| 项 | 分 | 说明 |
|---|---|---|
| 第 1 项：selftest 覆盖 .cmd | 10/10 | 新增 35（%VAR% 闭合）、36（关键命令）两用例；反向验证正则能抓真实 typo、不误报 `%~dp0`；36/36 全过 |
| 第 2 项：评审标准加实测要求 | 10/10 | PLATFORM_GUIDE §3.2 追加"实测要求（P1-5）"含反面案例，只改相关段落 |
| 第 3 项：成本量纲统一 | 9/10 | design/05 §3 + .env.example 均明确"调用次数/月 ≠ 任务/月"与换算；扣分：P2-7 建议在 .env.example 原有说明已部分覆盖，本次是强化而非全新内容 |
| 回归与约定 | 9/10 | selftest/status/once 全过；显式路径提交、[skip ci]、release 锁；保留 1 分给 Muse 独立复核 |

## 说明

- 三项要求全部完成，改动均限制在任务授权范围（agent-hub/、design/05、PLATFORM_GUIDE 相关段落）。
- 用例 35 的正则做了正反双向验证，不是"写个断言跑过就算"——这是从上次 typo 漏检里学到的教训。
