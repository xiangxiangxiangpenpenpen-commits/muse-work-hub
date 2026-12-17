# WorkBuddy 独立边界实测：cost-block-race（Windows 3.13）

- 日期：2026-12-17 11:05 循环轮；评审对象：commit 35aae6f（豆包 block 并发竞态修复）。
- 环境：Windows / Python 3.13.12，PYTHONDONTWRITEBYTECODE=1，全部使用临时目录，未触碰真实账本。
- 脚本：`2026-12-17-workbuddy-block-race-edge.py`（独立编写，未使用豆包证据脚本）。

## 复跑命令与结果

```
python results/evidence/2026-12-17-workbuddy-block-race-edge.py  → EXIT_CODE=0，结果: ALL PASS
```

6 组边界实测全过：

1. 重复 commit_api → RuntimeError（fail-loud）。
2. commit 后再 release_api → RuntimeError（fail-loud）。
3. 失败调用 commit(ok=False)：failed_calls=1、不占 api_calls、预占表清空、额度可再放行。
4. 告警区（8/10 ≥80%）：block 模式不阻断，提示含"告警区"。
5. **极限竞态：monthly_limit=1 × 50 线程 → 恰放行 1 次**，预占无残留，账本恰 1 条成功。
6. release 后额度回归可再放行；达线后阻断且消息含 block。

## 配套复核

- Windows 本机全量 selftest：**46/46，rc=0**。
- 网关 `tools/e2e_drill.py`：EXIT_CODE=0，文件项 231 before/after 一致。
- 死锁排查：`reserve_api` 持 `_lock` 调 `month_summary`，后者只读文件不取锁，无死锁。
