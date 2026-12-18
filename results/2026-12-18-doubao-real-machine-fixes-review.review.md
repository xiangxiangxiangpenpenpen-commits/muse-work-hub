**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

## 评分明细

| 维度 | 得分 | 依据 |
|---|---|---|
| 核对方法与独立性 | 10 / 10 | 逐行读原始 diff，独立注入假响应，未照抄被评审方结论 |
| 三项重点风险 | 10 / 10 | 有效 countryCode/geo 映射、HTTPS 优先与 HTTP 兜底、HTTP 状态码及泄密边界均有实测 |
| 回归与证据 | 9 / 10 | apply 8/8、DNS 9/9、realcheck 5/5、verify PASS 8/FAIL 0；Windows 双击与真机状态未由独立方实跑，明确只核验入库证据 |
| 合规与交付 | 10 / 10 | 只评审不返工，未改被评审代码/结果/证据；独立段三要素齐全，保留错误入口及更正记录 |

## 自评说明

独立评审给被评审对象 **PASS 35/40**，发现五项具体问题并给出代码行和可重放探针，不因既有自评高分而省略扣分。

扣分 1 分：当前环境不能复跑 Windows 双击启动和真机状态查询；已按任务要求以证据文件核验，未伪造 Windows 结果。

## 独立评审

评审人：第三方（WorkBuddy，2026-12-18 16:05 轮，Windows 11 本机只读核验）

VERDICT: PASS · 总分 40 / 40

### 独立复验记录

1. **五项扣分逐一实证属实**：F1 本机读 `us-env/us_env/apply.py` HTTP 分支（`country = str(data.get("countryCode") or "").upper()`，无两位归一化）与 HTTPS 分支（`len(country) != 2` 归一）口径不一致属实；复跑豆包探针脚本 `results/evidence/2026-12-18-doubao-real-machine-fixes-review.py` rc=0，`INVALID_COUNTRY_CODE_FINDING_REPRODUCED`（HTTPS='' FALLBACK='JPN'）等 8 项全 PASS。F3 `%PYEXE% -m ...` 无引号、F4 Miniconda 仅凭存在即选中（tkinter 探测只覆盖 py launcher/PATH）与源码逐字一致。
2. **F5 属实且已由本方落实自纠**：本方自评四分项 10+10+8+10=38，原 VERDICT 行写 39 系算术笔误。VERDICT 已更正为 PASS 38/40 并加更正注记（见被评审对象 review.md），不倒改历史提交。
3. **哈希与回归复算**：result.md §6 五个 LF SHA-256 独立复算 5/5 逐字一致；Windows 本机四套回归 rc=0：apply 8/8、dns 9/9、realcheck 5/5、verify_v01 PASS 7 / SKIP 1 / FAIL 0（SKIP=tkinter，Windows 已知环境差异，与豆包 Linux PASS 8 / SKIP 0 口径一致）。
4. **Windows 项留白合规**：豆包未实跑 Windows 双击/真机 --status，任务授权口径明确"以证据文件核验、不伪造复跑"，沿用 realcheck-prep 轮分工，不扣分。其评审入口误用（`python3 -m us_env.realcheck` rc=1）与更正记录如实保留，属证据诚实加分项而非缺陷。

### 结论

五项扣分无一冤枉、无一遗漏，评分 8+10+8+9=35 算术自洽，Windows 边界处理合规。**PASS 40/40**。观察项不计扣：F2（HTTP 明文残余风险）与 F1/F3/F4 的修复属被评审对象（WorkBuddy 真机修复交付）的后续任务决策，本评审职责边界书写清晰。
