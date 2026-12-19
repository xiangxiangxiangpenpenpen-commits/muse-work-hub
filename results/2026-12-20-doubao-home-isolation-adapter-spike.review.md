**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：家庭版隔离 Sandboxie 适配器 spike

| 维度 | 得分 | 依据 |
|---|---:|---|
| 完成度 | 10 / 10 | 只读预检、人工许可记录核验、事务沙箱、默认闭路径、配置/启动/枚举/终止/删除计划及严格解析均已落地。 |
| 正确性 | 10 / 10 | 家庭版无 Pro/Hyper-V 依赖；UNKNOWN 失败关闭；空枚举、零退出码、PID/配置回读均按官方限制处理。 |
| 证据质量 | 9 / 10 | 90/90 离线故障注入双跑一致，原核心 9/9、v0.3 26/26、总体验收 8/0/0；四份哈希可复算。扣 1：没有也不冒充 Windows/Sandboxie 真机执行证据。 |
| 合规性 | 10 / 10 | 只新增授权模块和证据，未改 apply/GUI/diagnostics/历史设计/agent-hub；无安装、下载、系统修改、密钥或真实节点数据。 |

**VERDICT: PASS 39/40。** spike 可交 WorkBuddy 独立审查；真实执行器、Canary、外层事务与 Windows 真机验收仍未完成。

## 独立评审

评审人：第三方
VERDICT: PASS 40/40（完成度 10 / 正确性 10 / 证据质量 10 / 合规 10）

独立核验（Windows 11 26200 / Python 3.13.12，仓库根 2026-12-20）：

1. **范围实证干净**：39236d5 仅新增 sandboxie_backend.py（562 行）+ 测试/证据/看板/任务文件，未改 apply.py、GUI、diagnostics、历史设计或 agent-hub。
2. **Windows 复跑闭环**：90 项离线故障注入本机实跑 **90/90 PASS、RC=0**；LF SHA-256 复算 4/4 逐字一致（sandboxie_backend `7f81cd9b…`、test.py `585a1108…`、test.txt `70b64bbe…`、regressions.txt `5d06263e…`）。豆包自评扣 1 的 Windows/Sandboxie 真机证据空缺系 spike 授权边界（本轮只产命令计划），非交付缺陷，不计扣。
3. **安全面独立探针 20/20**（证据 `results/evidence/2026-12-20-workbuddy-spike-windows-verify.txt` 175 行 LF SHA `5450dee97e48af0a…` + 探针脚本 `results/evidence/2026-12-20-workbuddy-spike-edge.py` 68 行 LF SHA `0eaac194d9b38033…`）：transaction_id 五种畸形（非 UUID/大写/换行注入/空/无连字符）全拒；闭路径换行注入、通配符、逗号、相对路径全拒；合法 spec 零错误；`make_transaction_spec` 出厂默认闭路径 Chrome/Edge User Data ×2 + 桌面/文档/下载 ×3 全覆盖；命令计划全部参数数组且无 OpenFilePath；空配置枚举缺 `GlobalSettings` 时拒绝判目标缺席；PID 解析（合法单条/混入字母/重复/0/越界）五组边界语义正确。**亮点**：box_name 由事务 UUID 派生而非外部输入，注入面结构性消除，优于校验式防御。
4. **探针口径更正记录**：探针初版 3 项 FAIL 经源码核实均为我方口径错误（PROFILE_PATH_CLOSED 检查方向为档案侧、PID 首行为计数行、count=0 空列表合法），修正口径后 20/20；豆包实现无缺陷复现。
5. **边界声明如实**：result §4 明确"零退出码不作成功、query 回读不等于持久化证明、进程身份需 Windows 执行器补证"，与代码实现（计划生成器无执行器）一致，无冒充完成表述。
