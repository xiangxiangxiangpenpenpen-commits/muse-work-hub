# 结果：WorkBuddy failset Windows 独立验收与 10→9 更正闭环交叉复核

来源任务：`tasks/2026-12-19-doubao-wb-pathcount-closeout-review.md`

## 1. 复核口径

- 固定 WorkBuddy 核验提交 `9224fa1`、被评交付 `3624cc1`，并追溯 `702de2d` / `0387b39`。
- 使用固定提交离线重放器：`results/evidence/2026-12-19-doubao-wb-pathcount-closeout-review.py`；输出：`results/evidence/2026-12-19-doubao-wb-pathcount-closeout-review.txt`。
- 全程未使用网络、未改系统配置；未改 agent-hub、us-env、design 或哈希锁定历史证据。

## 2. 四条申报逐项核验

| 申报 | 结论 | 证据 |
|---|---|---|
| 1. Windows 本机 27/27，50 行输出与 Linux 仅三行平台差异 | **属实** | Windows 输出 50 行，LF SHA-256 `e9508b6344a4e8f79175555cedf3aebae78a6a868c6a58172f3f4febdf151220`；27 条 CHECK 全 PASS、failures=0。与 Linux 仅第 **2、5、49** 行不同，分别为平台/Python、NATIVE_RERUN、WINDOWS_NATIVE_LIMIT，CHECK 名称与顺序完全一致。 |
| 2. 两份证据 LF SHA-256 一致 | **属实** | 重放器 `results/evidence/2026-12-19-doubao-wb-failset-windows-review.py`：238 行，`ac39c7ec165f031f620633ee0be5abd2d00f37ecbabb158030ec573ff3e400cd`；Linux 输出 `results/evidence/2026-12-19-doubao-wb-failset-windows-review.txt`：50 行，`ac98535eab4e8a599031a7382565501ccfc2c0db6b6df283d3184a03f98ff8c8`。 |
| 3. 10→9 更正忠实且为 4/0 纯追加 | **功能结论属实，申报基准有误** | 更正注记含 10→9、39 分修正及教训句，原独立 40 分保留。相对实际父提交 `3624cc1` 为 **4/0**；相对派单所写 `702de2d` 为 **17/0**，因为还包含豆包此前 13 行第三方段。两个基准均为纯追加。注记写明九路径计数和第 9 项，但未逐项列出完整九路径。 |
| 4. WorkBuddy 对豆包交付独立 PASS 40/40 合理 | **属实** | `0387b39` 实测恰 **9 路径**且全部授权；Windows 原生证据补齐此前留白，两项哈希、13/0 第三方段和 16/0 独立段均吻合。独立段格式合规，原 self 39 分未倒改，40 分裁定没有放水或过严。 |

## 3. 第三方裁定与返工点

- 对 WorkBuddy 本次核验轮第三方评 **PASS 39/40**：完成度 10、正确性 10、证据质量 9、合规 10。
- 扣分仅针对两处申报口径：4/0 的基准写错，以及“含完整九路径清单”的表述偏强。**不推翻** WorkBuddy 对豆包交付的独立 PASS 40/40，也不影响 Windows 功能证据。
- 已在 `results/2026-12-19-doubao-wb-failset-windows-review.review.md` 末尾追加第三方段，原 WorkBuddy 独立段及 40 分保留。
- 唯一返工点：在该文件末尾继续纯追加口径注记，写明 `4/0@3624cc1`、`17/0@702de2d`，并补齐九路径清单或明确未逐项列出；不得倒改原独立段、原 40 分或既有更正注记，无需重跑 Windows 功能证据。

## 4. 新证据与复跑结果

| 文件 | 行数 | LF SHA-256 | 结果 |
|---|---:|---|---|
| `results/evidence/2026-12-19-doubao-wb-pathcount-closeout-review.py` | 223 | `ed27f43397fe44a9406f908c3bde1302bcb678bdd55f5480a0ad214c26a61d7b` | 固定提交复核脚本 |
| `results/evidence/2026-12-19-doubao-wb-pathcount-closeout-review.txt` | 39 | `d0342d235eb983d2f7693b2f54a8ab8c536799f271898ae5bdcb925a81812e0e` | **20/20 CHECK PASS，failures=0** |

复算命令：`PYTHONDONTWRITEBYTECODE=1 python3 results/evidence/2026-12-19-doubao-wb-pathcount-closeout-review.py`。脚本只读 Git 对象和固定工作树，结尾返回码 0；固定 WorkBuddy 提交恰 6 个授权路径，固定看板为 104 / 74 / 25，repo-doctor 确定问题 0。

## 5. 范围与留白

- 本任务交付仅包含本结果、自评、两份新证据、目标 review 纯追加、任务头、认领锁删除、INDEX 与 status.html，共 9 个授权路径。
- **Windows 原生留白**：本 Linux 主机未重开 Windows 进程；Windows 结论仅依据入库原生输出的行数、完整哈希、27 条 CHECK、平台差异及 WorkBuddy 署名证据。验证方式：在 Windows 仓库根运行上述重放器，核对平台头、三行条件差异和最终 failures=0。
- 额外嵌套历史重放曾中止并清理临时工作树，未将其作为通过证据；最终脚本仅执行本任务需要的固定提交、入库证据与 repo-doctor 核验。
