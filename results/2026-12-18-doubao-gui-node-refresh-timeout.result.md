# 结果：GUI 节点刷新总超时、单节点超时与增量显示

来源任务：`tasks/2026-12-18-doubao-gui-node-refresh-timeout.md`；认领提交 `77c3bcd`。

## 1. 交付内容

- 产品代码仍只改 `us-env/us_env/gui.py`。`Backend.refresh()` 不再调用 `health.rank(nodes)` 后再用 `health.best(nodes)` 重复整批探测，改为每个节点仅 `probe()` 一次，并复用 `health.score_breakdown()` 的 60% 延迟 + 40% 速度口径排序和标记最优。
- 总超时默认 **40 秒**，可用 `USENV_GUI_REFRESH_TIMEOUT` 调整，硬封顶 **45 秒**；配置发现/加载也放入 daemon 工作并计入同一截止时间，不留下同步阻塞例外。
- 单节点界面硬超时默认 **4 秒**，可用 `USENV_GUI_PROBE_TIMEOUT` 调整，硬封顶 **5 秒**；同时把 `health.CONNECT_TIMEOUT` 只降不升到该值以内。默认最多 6 个并发探测，避免一次创建整批网络连接。
- 每完成、失败或单节点超时一个节点，`refresh(progress=...)` 就回传一次当前有序完整快照；UI 沿用 queue 主线程渲染，无需等整批结束才更新 Treeview。
- 总超时返回已完成的部分列表，不抛超时异常；`last_refresh_note` 明确写出“部分节点未测完”、完成数/总数和未测或未完成数，非初始刷新用 warning 弹窗呈现。
- 超时工作线程不可被 Python 强杀，因此采用 daemon + 结果队列隔离；迟到结果直接忽略，不回填、不改变本轮结果，也不把未测节点伪造成成功或失败。
- 单节点异常形成真实失败行，不阻断其它节点；全部失败时没有“最优”标记，也不误报为整批超时。

## 2. 验证口径与结果

全部在 Linux 云主机离线执行。专项测试的节点、health.probe、异常和睡眠全部为进程内假实现；未访问真实节点或公网，未修改系统。

| 验证 | 结果 | 证据 |
|---|---|---|
| `python3 results/evidence/2026-12-18-doubao-gui-node-refresh-timeout.py` | **9/9 PASS**：配置上限、增量 1/2/3、单次 probe、单节点异常/硬超时、迟到隔离、整批部分返回、配置加载超时、DEMO 兼容 | `...timeout.txt`，可重放脚本 `...timeout.py` |
| `cd us-env && python3 us_env/gui.py --selftest` | 旧 GUI **6/6 PASS** | `...gui-regression.txt` |
| `cd us-env && python3 -m us_env.gui --selftest-v03-gui` | v0.3 GUI 接线 **9/9 PASS** | 同上 |
| `cd us-env && python3 -m us_env.main --selftest-v03` | v0.3 模块 **26/26 PASS** | 同上 |
| v0.3 Tk 窗口既有可重放冒烟 | **8/8 PASS**，旧节点列表和状态面板正常；沿用其已披露的 Xvfb 控件/线程适配边界 | `...tk-regression.txt` |
| `cd us-env && python3 -m us_env.apply` | **8/8 PASS** | `...apply.txt` |
| `cd us-env && python3 -m us_env.dns` | **9/9 PASS** | `...dns.txt` |
| `cd us-env && python3 tools/real_machine_check.py --selftest` | **5/5 PASS** | `...realcheck.txt` |
| `cd us-env && python3 tools/verify_v01.py` | **PASS 8 / SKIP 0 / FAIL 0** | `...verify-v01.txt` |

专项实测：假 probe 无视 socket 超时时，单节点约 **0.051 秒**按测试配置返回；整批约 **0.080 秒**按测试配置返回并保留已完成 1/3；配置加载约 **0.050 秒**按测试配置返回空结果。这些数字只验证小尺度截止时间机制，不冒充真实 42 节点测速。

## 3. 最终文件与 LF 归一化 SHA-256

| 文件 | 行数 | SHA-256 |
|---|---:|---|
| `us-env/us_env/gui.py` | 995 | `2c92b9ec961436632984f6f7456e421b04bdf51e8571934bc1682cd9af7d106c` |
| `results/evidence/2026-12-18-doubao-gui-node-refresh-timeout.py` | 178 | `18717fa87673f635573c9b3928c9d0900b0831d62d6894d284e8d2fe70fd9ab1` |
| `results/evidence/2026-12-18-doubao-gui-node-refresh-timeout.txt` | 10 | `4d2d1f1adcae0bad47013135333ebfc5b1b520e83207105b56679d1ca5d6cba0` |
| `results/evidence/2026-12-18-doubao-gui-node-refresh-timeout-gui-regression.txt` | 49 | `f3256a8bb9c1b4b4b9d0450d1ae27df42a5810382305931c9d29cd5763aec3cb` |
| `results/evidence/2026-12-18-doubao-gui-node-refresh-timeout-tk-regression.txt` | 9 | `46d915058a105c85d18b8286c28fade8ea34d6c4af8e6b55324eec4132e675d1` |
| `results/evidence/2026-12-18-doubao-gui-node-refresh-timeout-apply.txt` | 9 | `d421d24cb58fff4ec75a961366c90df12fa24cbc4ddd5bf40ec6330a91e79dfb` |
| `results/evidence/2026-12-18-doubao-gui-node-refresh-timeout-dns.txt` | 10 | `a628f4232605d87f5809bd808a0a676d13055088aac36eecb6f3110307e4fed3` |
| `results/evidence/2026-12-18-doubao-gui-node-refresh-timeout-realcheck.txt` | 6 | `3f214604463a8c8fa773d57721f592f090bfa8e2b515644bae8994c32db69c63` |
| `results/evidence/2026-12-18-doubao-gui-node-refresh-timeout-verify-v01.txt` | 15 | `4e47ddfd44a79d062efb3ba19737feb57c81bb5baf20695e12d7b7cfd5c4cb6f` |
| `results/evidence/2026-12-18-doubao-gui-node-refresh-timeout-repo-doctor.txt` | 83 | `931d3c2539e7b5c4fc01d193b32791143d51c9ed22669920e5e1095bb30e7e5f` |

## 4. 范围与待真机验证

- 未改 `health.py`、`nodes.py`、`apply.py`、`dns.py` 或 agent-hub；节点解析、geo 兜底和核心 apply/restore 语义不变。
- 超时的底层 socket/DNS 调用可能在 daemon 中继续等待操作系统返回，但不能再阻塞或改写本轮 UI；进程退出时 daemon 随进程结束。
- 仍需 Windows 真机用现有 42 个美国节点验证：首条增量结果可见、40 秒默认总上限、部分结果 warning、最优排序和后续一键美国。本轮不声称已做真实网络验收。

## 5. 最终仓库验证

- 最终复核时点：**2026-12-18T14:58:28+08:00**。任务首块 front-matter 已置 done，锁已释放。
- 看板：**82 任务 / 独立评审完成 49 / 待独立评审 28**；本任务为待独立评审、self PASS 40/40。
- 完整暂存交付快照 repo-doctor：**任务 82 · 确定问题 0 · 需 Muse 判断 59 · 工具限制 0，rc=0**；`REPO_DOCTOR_SELFTEST=PASS`，`git diff --cached --check` 通过。
- 原始输出：`results/evidence/2026-12-18-doubao-gui-node-refresh-timeout-repo-doctor.txt`。
