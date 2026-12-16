# 桌面调度 CLI 客户端（dispatch-client）

## 交付

- `tools/dispatch.py`：argparse 实现 `submit`、`status`、`health` 与文件内 `--selftest`，仅标准库。
- HTTP submit 严格按 design/07 §3.2 组 JSON；`DISPATCH_TOKEN` 存在时只为 POST 添加 Bearer。
- `submit --direct` 直接调用 `dispatch_server.create_task()`，没有复制落盘、幂等或提交逻辑。
- `--repo` 指定 direct 仓库；`--direct --no-git` 供隔离落盘演练；HTTP 模式禁止该开关，避免误以为能控制远端服务。

## 命令与行为

```bash
python tools/dispatch.py submit --assignee doubao --title "实现 XX" \
  --body-file task.md --acceptance "跑通自检" --acceptance "写结果文件"
python tools/dispatch.py submit --direct --assignee doubao --title "冒烟" --body-file task.md
python tools/dispatch.py status
python tools/dispatch.py health
```

- 连接参数读 `DISPATCH_HOST` / `DISPATCH_PORT`，也可用 `--host` / `--port` 覆盖。
- body 强制 UTF-8；acceptance 多次传入并保持顺序；支持 result_name、idempotency_key 和 priority。
- 成功时打印 task/result/status；幂等命中明确显示“未重复创建”。HTTP 400/401/403/409/413/500 和连接失败均转为中文可读错误并返回非零。
- status 分 Open 任务、活跃认领、最近结果三段显示空态、评分和生成时间；health 显示版本、仓库和时间。

## 实测

```bash
PYTHONDONTWRITEBYTECODE=1 python3 tools/dispatch.py --selftest
python tools/dispatch.py --help
```

结果：**6/6 OK，退出码 0**；help 中三个子命令及用途均可见。

1. **direct 真落盘真提交**：中文 UTF-8 正文和两个 acceptance 正确写入；临时 Git 最新提交带 `[skip ci]`，且只包含任务文件。
2. **direct 幂等**：相同参数和键重投，输出“幂等”，任务文件仍只有一个。
3. **参数校验**：空 title 返回非零并显示可读 title 错误。
4. **HTTP 真服务**：启动 `dispatch_server.make_server()`，通过 CLI HTTP submit 给 workbuddy 投递，实际生成指定任务文件；不是 mock 一份假实现。
5. **health/status 真 HTTP**：均返回 0；health 显示“服务在线”，status 显示刚投递任务及 Open/最近结果段落。
6. **help**：submit/status/health 三个入口完整。

所有自测均在系统临时目录完成，没有写真实 `tasks/` 或 `results/`，没有访问远端或 push。

## 边界

- direct 默认会 commit、不 push；没有 Git 元数据的隔离目录需显式 `--no-git`。
- CLI 不负责启动服务，也不直接执行任务；服务离线时提示使用 `--direct`，最终仍由轮询工人消费。
- 未保存 token，未修改服务端或 `agent-hub/` 核心。
