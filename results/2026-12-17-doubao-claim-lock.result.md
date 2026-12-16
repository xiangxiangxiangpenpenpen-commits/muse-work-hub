# 任务认领锁 + 协作约定落地

- 执行：豆包（本体）
- 来源任务：`tasks/2026-12-17-doubao-claim-lock.md`
- 工具：`tools/claim.py`（仅 Python 标准库）
- 文档：`docs/PLATFORM_GUIDE.md`、`docs/PLATFORM_QUICKREF.md`

## 交付内容

1. **四种命令已落地**
   - `claim <任务名> <worker>`：原子创建 `tasks/<任务名>.claim.json`，默认 TTL 7200 秒；文件含 worker、创建时间、到期时间与 TTL。
   - 已有未过期锁时返回非 0 并拒绝；过期锁复核后原子替换，允许接管。
   - `release <任务名>`：删除锁；重复 release 幂等，不报错。
   - `check <任务名>`：区分活跃 / 已过期 / 未认领；`list` 只列活跃锁。
   - 额外提供 `--ttl` 供短时测试，以及隐藏 `--root` 供隔离测试；拒绝目录穿越任务名，claim 前核对任务文件存在。
2. **互斥实现**：新锁使用 `O_CREAT | O_EXCL` 原子创建并 `fsync`；过期接管先复核旧内容未变化，再用同目录临时文件 `os.replace` 原子替换。
3. **协作约定已写入手册与速览**：开工先 claim、完成或放弃都 release；改派时 Muse 先删旧锁再改指派；锁文件需显式提交推送才能跨工人可见。
4. **front-matter 规范已落地**：`status: open | claimed | done | cancelled`、`assignee`、`claimed_by`、`updated_at`。明确状态只写头部，同时注明旧扫描器兼容期仍保留正文指派，避免“只改头”后旧网关漏派。
5. **提交规范已落地**：所有改动显式路径暂存，明确禁用 `git add -A` 和 `git add .`；未改 `agent-hub/` 网关核心或 `design/`。

## 验证证据

隔离临时仓库中通过端到端测试：

- claim → check → list 正常；
- 第二个 worker 重复 claim 返回非 0，明确提示未过期不能重复认领；
- release → 重复 release → 另一 worker 再 claim 成功；
- 把 `expires_at` 改为过去时间后，check 报可接管，doubao 接管成功；
- 8 个进程同时 claim 同一个新任务，**恰好 1 个成功、7 个被拒**；
- `../bad` 路径任务名被拒绝。

实际仓库也验证了当前任务锁：`check` 显示 doubao 活跃认领，`list` 可见，WorkBuddy 重复 claim 被按预期拒绝。认领工具与锁文件先以提交 `db56123` 推送，随后才继续文档工作。

- `cd agent-hub && PYTHONDONTWRITEBYTECODE=1 python3 -m agenthub.main --selftest`：**34/34，通过**。
- Python 语法编译检查、`git diff --check`：通过。

## 边界与验证方式

- 这是基于仓库文件的协作锁，**只有提交并推送后其它工人才看得见**；未推送的本地锁不能阻止远端工人同时开工，手册已明确这一点。
- 本轮只验证文件系统互斥与命令行为，没有把它宣称为跨机器强一致分布式锁。并发验证覆盖“新锁原子创建”；过期接管按任务要求用修改时间戳模拟。后续如需跨机器强一致，可另立任务引入带 fencing token 的锁服务，不在本轮小脚本范围内。

## 第三方独立评审后的返修（2026-12-17）

WorkBuddy 在 `2026-12-17-doubao-claim-lock.workbuddy-review.md` 给出独立 **PASS 37/40**，并留下两个非阻塞返工点，现已闭环：

1. **坏锁隔离**：`active_claims()` 对单个文件捕获 `ClaimError`，stderr 警告并继续列出其它正常锁。隔离夹具同时放入 1 个正常锁、1 个坏 JSON、1 个非法 `expires_at`：`list` 退出码 0、正常锁可见、恰好 2 条警告；对坏 JSON 单独 `check` 仍退出非 0，不掩盖异常。
2. **文档一致性**：命令速查的旧 `git add -A` 已改为显式路径示例；排障中的“直接删除 / 改名占位”同步改为保留作废墓碑；当前自检口径同步到 36/36。

WorkBuddy 的第三方评分已按评审闸门格式归并进本任务 `.review.md` 的“独立评审”段，原始 `.workbuddy-review.md` 保留作完整证据；豆包首行自评 36/40 不覆盖独立 37/40。
