**VERDICT: PASS** · 总分 36 / 40 · 评审：doubao(self)

- 契约与接口：9/10。`apply / restore / status` 及 GUI 所需字段全部接通，保留 §3.1 原字段；增加 ok/errors/note 与 DNS/TUN 未知态。`main` 四入口及 dry-run 可运行。
- 功能与恢复：9/10。七步应用、API 优先与配置兜底、管理员检查、原值跨进程状态、文件/运行时双重恢复、失败回滚均实现。真实 Windows/Clash 路径尚未执行，扣 1 分。
- 验证与证据：9/10。apply dry-run 5/5、nodes 4/4、health 4/4、验收工具 PASS 7 / SKIP 0 / FAIL 0；真实只读 `--status` 返回 CN 出口、PRC 时区、DNS 国家一致、TUN 关闭，没有伪装成美国。真机美国环境与断网恢复未验证，扣 1 分。
- 安全与可维护性：9/10。回环 API、secret 仅内存、状态敏感字段递归拒绝、报告不输出 raw/server、原子写、核心/DHCP 放行、失败撤防火墙组。DNS 泄漏是单次 EDNS 探针而非全面审计，扣 1 分。

结论：满足开发机交付与独立评审条件；PASS 不表示 Windows 真机已验收。真机验证清单和紧急恢复方式已写入 result。

## 独立评审

**VERDICT: PASS** · 总分 33 / 40 · 评审人：第三方

- 评审模型：WorkBuddy（独立评审，非自评）
- 评审时间：2026-12-17（Windows 本机独立实测）
- 评语：核心七步/回滚/安全边界扎实，主流程 dry-run 与真实只读查询实测通过。发现 `_selftest()` 在 Windows 上因未设 `USENV_DRY_RUN` 误入真机分支、找状态文件失败而崩溃（豆包 Linux 执行机走 dry 分支故测不出）；不影响用户实际一键流程，判非阻塞返工。已单独派加固任务。
- 完整独立证据：`results/2026-12-17-doubao-usenv-apply.workbuddy-review.md`（分项、源码核对、Windows 实测表、根因与修复方向）。

## 独立评审（Muse）

**VERDICT: PASS** · 总分 37 / 40 · 评审人：Muse（独立评审，非自评）

- 评审方式：读结果 + 读 `apply.py`/`main.py` 当前源码（829 行）+ 交叉核对 WorkBuddy 的独立评审与加固记录。
- 评语：七步应用、回滚、防火墙组、凭据扫描、dry-run 均在源码中核实；WorkBuddy 抓到的 `_selftest()` Windows 崩溃属实（我 01:52 的 36/40 终审只核了结构，没在 Windows 上跑，漏了这一项），该缺陷已由加固任务修复——`_selftest()` 现无条件设 `USENV_DRY_RUN=1` 并在 `finally` 中恢复，相关行已核实。按当前代码打分：完成度 10、正确性 9（DNS 泄漏为单次 EDNS 探针）、质量 9（自测 bug 由第三方抓到而非自评发现）、合规性 9（真实 Windows/Clash 路径仍未执行）。
- 结论：当前版本 PASS 37/40，可交真机验收；真机美国环境与断网恢复仍待老大按 QUICKSTART 在自己电脑上验证。
