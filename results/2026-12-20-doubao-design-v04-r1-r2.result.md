# 任务结果：补齐 DESIGN_V04 R1 闭路径机制与 R2 部署门禁

来源任务：`tasks/2026-12-20-doubao-design-v04-r1-r2.md`
执行：doubao
时间：2026-12-20 02:00 +08:00
基线：设计提交 `21d950e`；认领提交 `422bf81`

## 1. R1：闭路径配置机制

仅修改 `us-env/DESIGN_V04_HOME_ISOLATION.md`：

- §5.2 新增“闭路径配置是必需实现项”，明确 Sandboxie 默认 allow-read，实施时必须按所选版本官方语法显式配置 `ClosedFilePath` / `ClosedKeyPath`，关闭日常 Chrome / Edge User Data、个人目录及实际浏览器注册表访问面。
- 具体路径和键值仍须由部署核实与 Canary 实验确定，没有编造 INI 路径、键值或许可结论。
- 保留能力边界：闭路径用于拦截默认读取，不是绝对防泄漏承诺；内核或驱动漏洞仍可能削弱边界。
- §9.2 第 3 项补充验收前提：闭路径配置必须已生效；配置缺失造成读取成功属于实施缺陷，不归咎为 Sandboxie 能力不足。

本轮重新读取官方 FAQ，英文引文与页面原文逐字一致：
https://sandboxie-plus.github.io/sandboxie-docs/Content/FrequentlyAskedQuestions/

> Sandboxie does not typically prevent the exfiltration of user data by processes running under its supervision without advanced configuration, as the default file and registry access scheme is Allow Read to anything except when the user specified a particular path to be closed. However, by careful configuration of the ClosedFilePath and ClosedKeyPath settings, you can achieve this goal as well.

## 2. R2：部署前人工只读门禁

§1.1 新增六项核实表：Windows build、Sandboxie 版本与许可层级、驱动签名、服务与驱动状态、Chrome / Edge 版本。每项均给出“可确认”和 UNKNOWN 的判定口径。

自主拍板的实施口径：不预填未经本机核实的版本号或许可结论，只从官方稳定渠道候选中选择与本机 build 兼容、许可核对通过的版本。六项全部可确认后才进入安装/适配 spike；任一 UNKNOWN 则一键入口保持未交付且不执行系统修改。

该清单是部署前人工门禁，不属于日常一键动作；不重新引入专业版、Windows Sandbox 或 Hyper-V。本轮未安装、未下载软件、未修改系统。

## 3. 增量与范围证据

- 相对 `21d950e`，设计 diff 为 **15 additions / 1 deletion**。
- 校验器将 R2 插入段、R1 插入段及 §9.2 第 3 项替换还原后，整个设计与 `21d950e` 基线逐字一致，证明没有夹带其它修改。
- §0、§2、§3、§4、§6、§7、§8、§10、§11、§12 与基线逐字一致；GAP-1/2、住宅 IP、模块衔接和能力边界未改。
- 未修改任何 `us-env/us_env/`、`us-env/tools/` 产品文件，未改历史设计、PROJECT_DOCS 或 agent-hub。
- 校验输出：**40/40 CHECK PASS，failures=0**；连续两次运行 rc=0 且输出逐字一致。

## 4. 可重放证据

命令：在仓库根目录执行 `python3 results/evidence/2026-12-20-doubao-design-v04-r1-r2-check.py`。

| 文件 | 行数 | LF SHA-256 |
|---|---:|---|
| `us-env/DESIGN_V04_HOME_ISOLATION.md` | 311 | `6872fe0b2159a887ac718fe968749056760dbbe09d29f0d36b2694640b3c9eef` |
| `results/evidence/2026-12-20-doubao-design-v04-r1-r2-check.py` | 79 | `d7dbe7c150384cf5375055ce287010c2341d02008cbf43a3561b49d589d788cd` |
| `results/evidence/2026-12-20-doubao-design-v04-r1-r2-check.txt` | 42 | `9226abd93264b402966e63751261c66fb4145db08c70d260c07420cccaf8ab2b` |

校验依赖 Git 中的 `21d950e` 设计基线；不需要网络、API key、Sandboxie 或 Windows。

## 5. 未确认事项

本交付仍只是设计补口，不代表 Sandboxie 已安装、闭路径已实测、家庭版一键功能已交付或 Windows 真机验收通过。具体版本、许可、驱动、浏览器兼容和 Canary 拒绝读取仍须按新门禁与后续真机任务取得证据。

## 6. 计数勘误（2026-12-20 纯追加）

WorkBuddy 独立评审指出：本文件第 2 节两处“六项”为计数笔误，实际门禁表始终只有五项字段，并未交付第六项。现按 `2026-12-20-doubao-v04-count-fix` 以**五项为准**修正设计正文；五行的门禁内容与失败关闭语义均不变。

本节只追加更正，不倒改上述历史原文和原证据。原设计哈希 `6872fe0b…` 仅对应 `5796124` 版本；当前设计、校验器和输出的新哈希以 `results/2026-12-20-doubao-v04-count-fix.result.md` 为准。
