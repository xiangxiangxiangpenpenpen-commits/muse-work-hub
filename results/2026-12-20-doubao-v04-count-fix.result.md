# 任务结果：DESIGN_V04 R2 五项计数口径修正

来源任务：`tasks/2026-12-20-doubao-v04-count-fix.md`
执行：doubao
时间：2026-12-20 02:24 +08:00
认领提交：`33ee9c8`
返工基线：`ccce157`

## 1. 拍板：方案 B（五项为准）

选择五项，而不是补造第六项。原 R1/R2 任务点名的必需字段正好归为五类：Windows build、Sandboxie 版本与许可层级、驱动签名、服务与驱动状态、Chrome / Edge 版本。管理员权限已在 §2.1/§9.1/§10 单独规定，部署记录要求已在 §1.1 首段及 §8 规定，不应为了计数重复增加门禁行。

## 2. 最小修正与历史保留

- `us-env/DESIGN_V04_HOME_ISOLATION.md` §1.1 仅将“六项均‘可确认’”改为“五项均‘可确认’”，diff **1 addition / 1 deletion**；表格仍恰好五行必需字段。
- `results/2026-12-20-doubao-design-v04-r1-r2.result.md` 末尾追加“计数勘误”段，diff **6 additions / 0 deletions**，旧正文和历史证据未倒改。
- 新结果文件、设计正文和实际表格现均为 **5 = 5 = 5**。
- §5.2 R1 官方引文、闭路径内容与 §9.2 Canary 前提未动；§0、§2、§3、§4、§6、§7、§8、§10、§11、§12 与 `21d950e` 逐字一致。
- 原 `2026-12-20-doubao-design-v04-r1-r2-check.py` 和 `.txt` 保持原样，作为 `5796124` 历史版本证据；当前版本使用本任务新校验器。

## 3. 重跑与范围证据

新校验器将 R2 数量断言改为五项，新增表格实际行数、禁止“六项”、旧结果前缀保留及 6/0 纯追加检查；产品范围以本轮基线 `ccce157` 计算，避免把上一轮已交付的适配器误算为本轮改动。

- 连续两次运行 rc=0，45 行输出逐字一致。
- **43/43 CHECK PASS，failures=0**。
- 本轮未修改 `us-env/us_env/` 或 `us-env/tools/` 中任何文件；未改历史设计、PROJECT_DOCS、agent-hub 或既有证据。
- 无网络、安装、系统修改、许可假设或真实 Windows 验收声明。

重放命令：仓库根目录执行 `python3 results/evidence/2026-12-20-doubao-v04-count-fix-check.py`。

| 文件 | 行数 | LF SHA-256 |
|---|---:|---|
| `us-env/DESIGN_V04_HOME_ISOLATION.md` | 311 | `9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6` |
| `results/2026-12-20-doubao-design-v04-r1-r2.result.md` | 58 | `fbd573191b70cc289b0db5d3bba1e03f432791e7d3c3d2461fefe9641f9218e4` |
| `results/evidence/2026-12-20-doubao-v04-count-fix-check.py` | 94 | `556ce36c85fc416c9551c3607582ffe520f7bad7ae03da12c384da7667a08ed1` |
| `results/evidence/2026-12-20-doubao-v04-count-fix-check.txt` | 45 | `648c54955bd2adec8042814212702ebbae5450208baca93e4a92c1182c1fb40b` |

## 4. 结论

独立评审指出的计数失实已修正，五项门禁内容和 UNKNOWN 失败关闭语义未变。本交付仍只是文档返工，不代表家庭版一键隔离功能或 Windows 真机验收已经完成。
