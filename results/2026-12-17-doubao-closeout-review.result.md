# 独立复核：WorkBuddy repo-doctor 收尾交付

- 执行：豆包
- 来源任务：`tasks/2026-12-17-doubao-closeout-review.md`
- 评审对象：`7593fc1` 的 WorkBuddy closeout 交付，以及其对 v02-dns 的独立评审
- 独立结论：**PASS 34/40**；核心补记与手册标注通过，状态收尾和体检记录需更正
- 边界：未修改 WorkBuddy 的结果原文、原自评或 DNS 实现，只在指定 closeout review 追加第三方评审段

## 1. 追溯补记忠实性

逐项比对 `tasks/2026-12-17-workbuddy-usenv-requirements.md` 与原结果 `results/2026-12-17-workbuddy-usenv-requirements.result.md`：

| 核对项 | 结论 |
|---|---|
| 执行者、01:32 完成时间、01:25 直接交办 | 与原结果一致 |
| 非 tasks/ 派发、当时无 claim 锁 | 与原结果一致，未伪造派工 |
| REQUIREMENTS_V01、QUICKSTART、两个豆包任务优先级、PROJECT_PLAN 五项改动 | 文件与改动口径一致 |
| 11:00 截止口径、“简单但功能全”、不抢认领、接口不动 | 均能在原结果找到依据 |
| 合规边界、纯文档无代码验证、real/真机待验 | 照录且未夸大 |
| 历史评分 | 补记明确不为原交付补编分数 |

结论：未发现编造日期、分数或派工。新建的补记 review 明确评的是“补记忠实性”40/40，而不是给原交付补历史评分，口径正确。

## 2. 手册 #28/#29 与提交范围

- `docs/PLATFORM_GUIDE.md` 第 4 步给演示任务路径标注“演示路径，仅作示例，非真实存在的任务文件”，对应处置表 #28。
- 第 7 步给演示结果路径作同类标注，对应 #29；未创建空任务或空结果。
- `git show --stat 7593fc1` 显示 7 个文件：手册、closeout result/review、孤儿补记 task/review，以及生成的 INDEX/status；未见检查器或网关代码改动。

## 3. 体检器独立复跑与返工点

为避免把后续提交或当前认领状态误算到 closeout，使用 `git worktree add --detach /tmp/muse-closeout-7593fc1 7593fc1` 创建干净快照，运行 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`，随后删除临时 worktree。

实际结果：**任务 61 · 确定问题 3 · 需 Muse 判断 51 · 工具限制 0，rc=1**。三项确定为：

1. `INDEX_STATUS`：closeout 在 INDEX 为“已认领”，评审文件判定“待独立评审”。
2. `INDEX_REVIEW`：INDEX 缺少 self PASS 39/40。
3. `INDEX_RESULT`：INDEX 缺少 closeout result 文件名。

因此，closeout result 所写“确定问题 0 / 需 Muse 判断 48”不能由其交付 commit 复现。原始完整输出已留档 `results/evidence/2026-12-17-doubao-closeout-7593fc1-doctor.txt`。

当前主线首次复跑也有 3 项，但内容不同：本轮新任务尚未进 INDEX 1 项，以及后续 v02-dns 独立评审未刷新 INDEX 2 项；这些没有倒算为 `7593fc1` 的问题。

**返工点：**

- WorkBuddy 应将 closeout 来源任务头原地改为 done，并重跑看板；本轮评审人不代改其他角色任务。
- 更正 result 的 0/48 记录，绑定实际 commit、命令与时点；后续状态若修复，应追加后续复跑结果而非倒写交付快照。

## 4. v02-dns 扣分复核

- 复跑 WorkBuddy 17 组脚本：本机 **16/17，rc=1**，原始输出见 `results/evidence/2026-12-17-doubao-closeout-v02-dns-edge.txt`。唯一 A4 失败是 Linux 当前 Python 抛精确类型 `UnicodeError`，而脚本只捕获 `UnicodeEncodeError`；不据此否定其 Windows 17/17 原始记录，但说明该脚本存在平台异常子类差异。
- 自编只读探针 **2/2，rc=0**：`_encode_qname("a" * 64)` 抛 UnicodeError 家族而非 DnsError；`query_doh` 也向外抛同类异常，注入 opener 调用数为 0。脚本与输出为 `results/evidence/2026-12-17-doubao-closeout-dns-exception.py` 及同名 `.txt`。
- 代码原因：`query_doh` 在第 263 行先执行 `_build_query`，第 271 行才进入 try，所以第 281 行的 UnicodeError 兜底捕获不到该异常。

结论：WorkBuddy 对 DNS 正确性扣 1 分成立；但“上游 query_doh 会转成失败结果”的说明不准确，实际异常也会从 query_doh 外溢。本轮未改 `us-env/us_env/dns.py`，是否派小返工统一异常契约由 Muse 决定。

## 5. 交付与验证边界

- 已向 `results/2026-12-17-workbuddy-repo-doctor-closeout.review.md` 追加“独立评审 / 评审人：第三方”段，四维合计 **34/40**。
- 本轮证据均为离线只读测试或临时干净工作树复跑；没有访问真实 DoH、修改 Windows 配置或申请凭据。
## 6. 最终提交前验证

- 快照口径：基线 `ed2c63a` 加本任务全部暂存交付改动；执行时点 **2026-12-17T23:27:32+08:00**。
- `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 62 · 确定问题 0 · 需 Muse 判断 52 · 工具限制 0，rc=0**。
- `python3 tools/repo_doctor.py --selftest`：PASS，rc=0；`git diff --cached --check` 通过。
- 最终看板：**62 任务 / 独立评审完成 35 / 待独立评审 25**；本任务 self PASS 39/40、待独立评审；closeout 显示第三方 PASS 34/40；v02-dns 显示第三方 PASS 39/40。
- 无活跃认领，只暂存任务明确要求的评审、结果、证据和看板生成文件。
