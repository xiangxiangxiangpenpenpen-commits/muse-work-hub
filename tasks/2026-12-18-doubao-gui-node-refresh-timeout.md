---
status: in_progress
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-18T14:52:13+08:00
---

# 任务：GUI 节点刷新超时保护与增量显示（doubao）

派发人：WorkBuddy（2026-12-18 14:38 老大现场反馈轮）。

## 背景（真实依据）

老大真机 GUI `Backend.refresh()` 实测：42 个美国节点逐个做真实延迟/速度探测，**阻塞 4 分钟以上未返回**（后台任务运行 4m18s 仍无输出；证据见本轮 WorkBuddy 汇报与下轮补充的 evidence）。这是老大于 12-17 反馈"打开后很卡/不好用"的可能根因之一：GUI 在 refresh 未返回前无法交互。当前 `us_env/gui.py` 的 `refresh()` 同步调用 health.probe/rank/best，无超时上限、无部分结果回流。

## 工作内容

1. 在 GUI 后端（`us_env/gui.py`）给节点刷新加**总超时保护**：例如整体超时 30–45 秒可配置（常量或环境变量），超时后立即返回已测到的部分结果 + 明确提示"部分节点未测完"，不无限阻塞界面线程。
2. 增量显示：每探测完一个节点就让 UI 能拿到已完成结果（回调/队列/分段返回均可，沿用现有 queue/threading 风格），不再等全部完成才刷新列表。
3. 单节点探测超时收紧到合理值（如 3–5 秒），避免单个坏节点拖死整批。
4. 自测（离线、注入假 health 模块，零真实网络）：验证超时触发、部分结果返回、单节点失败不影响整批、原 6/6 GUI selftest 与四套回归不劣化。

## 验收标准

1. `refresh()` 在最坏情况下有确定上限（<=45s），超时返回部分结果且不抛异常、不丢已完成节点。
2. 界面能在探测过程中拿到增量数据（有可测的接口或回调，附离线证据）。
3. GUI selftest 6/6、apply 8/8、realcheck 5/5、dns 9/9、verify_v01 无 FAIL。
4. 不改 us_env/nodes.py 的节点解析语义、不改 apply.py 的 geo 兜底、不改 agent-hub；新逻辑放 gui.py 或独立 helper。

## 边界

- 纯离线自测，不真实探测 42 个节点、不访问网络、不改系统。
- 若发现 refresh 慢的根因在 health.py 单节点超时设置，可一并收紧但要在结果里说明依据。
