# dispatch 401 链路与证据留档结果

## 401 端到端补强

### 客户端

`tools/dispatch.py` 自测由 6 项增至 **7 项**：启动带 token 的真实 HTTP server 后，使用错误 token 走真实 CLI `submit`：

- 返回码 `rc=1`；
- stderr 同时含 `401` 与可读的 token 错误；
- 任务文件没有落盘；
- 恢复正确 token 后，同一投递参数再次执行返回 `rc=0`，任务成功落盘。

### 服务端

`tools/dispatch_server.py` 保留 6 项分类，在原 401 项中补齐“错拒对收”：错误 token 返回 401 后，正确 token 复投返回 **201 created**，随后 health/status 仍可免鉴权读取。状态断言改为核对完整任务集合，不依赖新增文件名的排序。

### 全链路

`tools/dispatch_e2e.py` 新增真实 CLI 错误 token 步骤：非零退出、stderr 含 401/token、未生成任务文件，随后 `status` 仍返回原 open 任务。后续步骤顺延，总数由 11 步增至 **12 步**，“真实仓库未被触碰”仍是最后一项。

## 证据留档

三套自测在真实仓库运行成功后，会把逐项 OK 行、总分句、带时区时间戳和运行时 git HEAD 前 8 位追加到：

- `results/evidence/2026-12-17-dispatch-client.txt`
- `results/evidence/2026-12-17-dispatch-server.txt`
- `results/evidence/2026-12-17-dispatch-e2e.txt`

文件使用追加模式，不覆盖历史。`dispatch.py` / `dispatch_server.py` 的 `--repo` 指向其他路径时不写；无 origin 的临时隔离副本也不写。`docs/PLATFORM_GUIDE.md` 已补相同口径。

`dispatch_e2e.py` 先完成原有逐文件 SHA-256 与 HEAD 不变断言，再追加上述唯一约定的证据文件；证据是正式交付物，不是临时测试任务、锁或结果污染。

## 实测

### 真实仓库连续三轮

- client：**7/7**，三轮均 rc=0；
- server：**6/6**，三轮均 rc=0，含 401 → 正确 token 201；
- e2e：**12/12**，三轮均 rc=0，含真实 CLI 401 后状态查询。

三份证据文件均实测追加 **3 段**，每段均含时间戳、HEAD `228ed96b` 和对应总分句，没有覆盖既有段落；最终统一为单换行结尾，`git diff --check` 通过。原始输出同时保留在 `/tmp/dispatch-real-{client,server,e2e}-{1,2,3}.txt`。

### 隔离副本

从本次代码提交本地 clone，移除 origin 后依次运行三套自测，结果仍为 **7/7、6/6、12/12**；临时副本未生成 `results/evidence/`。另外 client/server 使用 `--repo` 隔离入口复跑也未在真实仓库生成证据。

### 网关回归

`PYTHONDONTWRITEBYTECODE=1 python3 tools/e2e_drill.py`：**PASS 16 · FAIL 0 · GAP 0 · INFO 0 · EXIT_CODE=0**，真实仓库前后 219 个文件项逐文件一致。输出：`/tmp/dispatch-401-evidence-gateway-drill.txt`。

本轮只改三套 dispatch 测试及手册，未改 `create_task`、鉴权策略、agent-hub 核心或 claim 锁。Windows 侧复跑与独立评审留待 WorkBuddy / Muse，不冒充已实测。
