# 结果：独立评审 WorkBuddy 沙箱可行性对比评审交付

来源任务：`tasks/2026-12-18-doubao-sandbox-feas-review.md`
被评对象：WorkBuddy 在 `3cbfb37` 交付的 sandbox-feasibility-review result/review，以及写入豆包原 review 的独立评审段。
复核基点：原豆包认领 `7862067`、交付 `85084db`、措辞修订 `22822ea`。
执行环境：云端 Linux；固定提交静态复核、仓库内证据核验及全离线自测。未执行 Windows、真实 Sandbox、网络查询或系统修改。

## 结论

对 WorkBuddy **评审工作本身**给出第三方 **PASS 39/40**。其范围核验、preflight / sandbox_spec 契约判断、诊断证据核验、GUI 扣分建议及推荐边界均成立；发现一项轻微表述误差：七项真机验收的缩略申报与清单标题**语义和顺序一致，但并非逐字一致**，正确性扣 1 分。

本评审不重开 D/A/B/C 路线之争。WorkBuddy 对豆包原交付 §6.1 的扣分建议合理，`22822ea` 已按建议改成前瞻措辞；最终路线仍由老大拍板。

## 逐项裁定

| 核验项 | 裁定 | 可重放依据 |
|---|---|---|
| `7862067` + `85084db` 禁改范围零违例 | **属实** | diff-tree 分别为 2、8 个路径，与交付清单精确相等；DESIGN_V02*.md、REQUIREMENTS_V01.md、preflight.py、sandbox_spec.py、apply.py、agent-hub 均无触碰，`FORBIDDEN_SCOPE_DIFF=NONE`。 |
| WorkBuddy 独立评审三要素及所在文件 | **属实** | 原 review 存在精确 `## 独立评审`、第三方署名与 `VERDICT: PASS · 总分 39 / 40`；WorkBuddy 本任务 result/review 自 `3cbfb37` 后未改。 |
| preflight.py 的 SKU 闸门 | **属实** | 评审时第 221–222 行确为 SKU 4/6 白名单；8 组离线和边界调用确认 Pro/Enterprise 通过，Home、Pro N、Pro for Workstations、Server、低 build 与 Windows 10 均拒绝。 |
| preflight.py 的 UNKNOWN / 失败关闭及行号 | **属实** | 历史第 135、363、652、654 行引用准确；强制 dry-run 在 networking=True 下得到 `ok=False`、`proxy_path=UNKNOWN`、`PROXY_PATH_UNKNOWN + DRY_RUN`；离线自测 **12/12，rc=0**。 |
| sandbox_spec 能力对应 | **属实** | validate_spec、_xml_text、_check_roundtrip、_rename_noreplace、_link_noreplace 与 generate_wsb 均存在；规格校验、XML 转义/回读、无覆盖发布和 UNKNOWN 联网拒绝由离线自测 **12/12，rc=0** 覆盖。 |
| 七项清单“与豆包申报逐字一致” | **部分不属实** | 原申报使用七个缩略标签。逐字比较仅第 7 项相同；第 1 项差空格，第 2–6 项还存在“断网 / 命令”“后”“联调”“实测”等省略。七项语义和顺序一一对应，无验收项缺失，故仅扣评审表述精确性 1 分。 |
| 诊断证据实存且支持家庭版 / build / DNS 结论 | **属实** | 引用文件存在且当前未改，包含家庭版、build 26200、UNSUPPORTED_EDITION 与真实 DNS 泄漏记录；LF 哈希为 `2b20c266…f8ab814`。未在本结果复制真实出口或解析器地址。 |
| DESIGN_V02_ROUND3 §1–§7 实存 | **属实** | 固定 `3cbfb37` 中七章标题依次存在；原 scope-check 的路线、四要素、推荐、拍板、待核实和零禁改标记也均实存。 |
| 评审时 GUI 广泛关键词零命中及原扣分建议 | **属实** | 在 `3cbfb37` 与 `22822ea` 的 gui.py 中，`sandbox|沙箱|隔离` 均为 0 命中。因此旧评审不是误报，前瞻措辞建议成立。 |
| 当前 GUI 与旧“零命中”叙述的关系 | **属实，需按时间界定** | 后续 HEAD 因“纯净隔离”等功能出现 21 处广泛关键词命中，但 `sandbox|沙箱` 仍为 0。属于后续代码演进，不能倒推旧评审错误，也没有据此倒改历史评审。 |
| `22822ea` 修订与原评审建议一致 | **属实** | 正文仅 §0、§6.1 两处替换（numstat 2/2），原 review 仅新增 4 行修订说明（4/0）；WorkBuddy 独立评审段逐字未改，当前正文仍保持修订版。 |
| Windows 本机实际操作与真实 Sandbox 状态 | **不可复现** | 本轮为 Linux，按硬边界不执行 Windows 实跑。只确认仓库内 Windows 诊断证据存在且内容支持相关声明，不把离线自测或证据阅读冒充新的 Windows 验收。 |

## 对原评分与修订的处理

- 同意 WorkBuddy 对豆包原交付“已有未实现入口”措辞扣 1 分的实质理由；该措辞可能让读者误以为当时已有 Sandbox 入口。
- `22822ea` 已明确“当前无 Sandbox 入口；若后续加入则默认禁用”，与当时 GUI 源码一致，原扣分不需要继续返工。
- 本次给 WorkBuddy 的 **39/40** 是对其评审交付的第三方评分；扣分点是其“逐字一致”表述，不是再次给豆包原交付扣分，也不否定七项清单的完整语义。

## 本机复跑与失败留痕

- 重放器最终：`SANDBOX_FEAS_REVIEW_REPLAY PASS · failures=0`。
- 额外自测：preflight **12/12**、sandbox_spec **12/12**，均 rc=0。
- 四套直接回归：gui **6/6**、apply **9/9**、dns **9/9**、verify_v01 **PASS 8 / SKIP 0 / FAIL 0**，全部 rc=0。
- 首轮输出保留为 attempt1：新脚本误把“独立评审后的措辞修订”小标题按子串识别为正式段，产生 1 项误报。随后改为多行模式下的整行 `## 独立评审` 匹配并重跑通过。该失败属于本轮新脚本自身，不是被评文件遭倒改；未删除或粉饰失败记录。

## 新证据与 LF SHA-256

哈希统一先执行 `CRLF/CR → LF`，再计算 SHA-256。

| 文件 | 行数 | LF SHA-256 |
|---|---:|---|
| `results/evidence/2026-12-18-doubao-sandbox-feas-review.py` | 329 | `b868f1cb71557ae519c61a7ec19d096706a0829916e4b0fdea01ccae31bbe1e1` |
| `results/evidence/2026-12-18-doubao-sandbox-feas-review.txt` | 230 | `1a8a7206ee1b6f2c82cb5ac706a887d3a0d24ff9548121eb6edffbbb887f99d7` |
| `results/evidence/2026-12-18-doubao-sandbox-feas-review-attempt1-rc1.txt` | 231 | `600e781ff08af442cba5cffb158a4660fe06cb81471d3060606ec9769471e4f4` |

复验方式：在仓库根目录执行 `python3 results/evidence/2026-12-18-doubao-sandbox-feas-review.py`，最终应为 `SANDBOX_FEAS_REVIEW_REPLAY PASS · failures=0`。Windows 原生项若需新实证，应由 Windows 执行方另留原始输出；本 Linux 结果不补写该项为已通过。

## 边界

未修改 WorkBuddy 被评 result/review、豆包原交付正文或原评审段，未改其引用的任何既有证据；未触碰 agent-hub/、design/、us-env 源码或 PROJECT_DOCS。未联网核验产品价格、许可与最新版本兼容性，这些仍保持“待核实”；未安装、升级或启用 Sandbox，也未替老大选择路线。
