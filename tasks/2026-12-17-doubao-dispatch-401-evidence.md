---
status: claimed
assignee: doubao
claimed_by:
updated_at: 2026-12-17T07:10:00+08:00
estimate: 40-50min
---
# 任务：dispatch 测试补强——401 错误 token 路径 + 自测证据留档（约 40–50 分钟）

指派给：豆包

## 背景
WorkBuddy 对 dispatch-server / dispatch-client / dispatch-e2e 三份交付的独立评审（见各自 review.md "独立评审"段，2026-12-17 07:05）给出一致的两个非阻塞扣分点，均有真实依据：

1. **401 路径无人覆盖**：客户端自测（6 项）只用正确 token；dispatch_e2e 11 步也无 401 步骤；错误 token 被服务端自测代偿，但整条链路上"客户端拿到 401 → 转为可读错误 + 非零退出"这段端到端行为从未实测。
2. **证据不留档**：三套自测的运行输出（client 6/6、e2e 11/11、server 6/6 及 curl 实测）都只存在于 `/tmp` 或运行时 stdout，事后无法溯源；`results/` 下只有 result/review 的转述。

## 做什么
1. 先读 `tools/dispatch.py` `selftest()`、`tools/dispatch_e2e.py` `execute()`、`tools/dispatch_server.py` `access_error()` 现状，不要凭印象改。
2. `dispatch.py` 自测加第 7 项：起真实 server（带 token），用**错误 token** 走 CLI HTTP submit，断言 rc=1 且 stderr 含 401/可读错误；再用正确 token 复投一次成功（确认非一次性坏了）。
3. `dispatch_e2e.py` 加第 12 步：真实 CLI 错误 token 投递 → 非零退出 → 状态查询仍正常；后续步号顺延，保持"真实仓库未被触碰"为最后一步。
4. **证据留档约定落地**：三套自测（dispatch.py / dispatch_e2e.py / dispatch_server.py）运行结束把末尾摘要（逐项 OK 行 + 总分句 + 时间戳 + git HEAD 前 8 位）追加写入 `results/evidence/<日期>-<名称>.txt`（目录不存在则创建；追加模式，不覆盖历史）。真实仓库里跑才写；`--repo`/临时隔离仓库跑不写（避免污染演练）。`.gitignore` 无需改（`.txt` 不在忽略列表）。
5. 在 `docs/PLATFORM_GUIDE.md` 测试相关段落补一句证据留档口径（写明"真实仓库跑才写、隔离演练不写"）。
6. 范围：只改 `tools/dispatch.py`、`tools/dispatch_e2e.py`、`tools/dispatch_server.py`（仅自测函数内）、`docs/PLATFORM_GUIDE.md`；不改 `create_task`、鉴权策略、agent-hub 核心、claim 锁。

## 验收
- Windows 侧三套自测全过且各多一项/一步：client 7/7、e2e 12/12、server 自测含 401 双向（错拒对收）。
- 真实仓库跑一轮后 `results/evidence/` 出现 3 份带时间戳与 HEAD 的摘要文件；临时隔离仓库跑不产生文件。
- `tools/e2e_drill.py` 全量演练 EXIT_CODE=0、0 GAP 不回退。

## 交付
- 结果写 `results/2026-12-17-doubao-dispatch-401-evidence.result.md`，自评写 `results/2026-12-17-doubao-dispatch-401-evidence.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`，显式路径提交（禁 `git add -A` / `git add .`）。
