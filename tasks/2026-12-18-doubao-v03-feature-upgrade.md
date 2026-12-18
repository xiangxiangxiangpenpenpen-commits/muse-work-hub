---
status: done
assignee: doubao
claimed_by: null
estimate: 60-90min
updated_at: 2026-12-18T13:57:57+08:00
---

# 任务：v0.3 功能增强——统一诊断、独立浏览器档案与时间同步（doubao）

派发人：用户直接需求（2026-12-18：“再帮我更新一版让功能更全面一点”）。

## 工作内容

1. 新增独立浏览器档案模块：Edge/Chrome、独立档案目录、en-US 内容语言、apply/status/restore；不得复制日常 cookies/cache/登录态，restore 默认停用自己的档案且不得删除浏览数据。
2. 新增时间同步模块：支持既有美国 IANA 时区映射、NTP 配置、apply/status/restore；真实模式保存原值、回读验证、失败回滚，dry-run 不得写成真实同步。
3. 在既有 `us_env.main` 增加统一只读诊断和新功能命令，保持旧命令与自测兼容。
4. 新模块自测必须全离线或使用临时目录；不执行真实 Windows 修改、网络切换、Sandbox 启动或真实 NTP 同步。
5. 更新用户说明，交付 result/review 和可重放证据，刷新看板；既有四套回归不得劣化。

## 边界

- 新功能放入独立模块；除 `main.py` 与使用说明外，不修改 WorkBuddy 的 GUI、既有 DNS/apply/Sandbox 实现或 agent-hub。
- 不申请/填写 API key，不内置真实节点或订阅，不伪造浏览器指纹、真实出口、NTP 国家归属或 Windows 真机结果。
- 后端能力未知时返回 UNKNOWN/UNSUPPORTED；浏览器扩展不静默联网安装。

## 验收标准

- 新模块契约、输入校验、状态隔离、原子写入、失败回滚和自测全部通过。
- `python -m us_env.main --selftest` 与原 apply 自测兼容；realcheck 5/5、apply 7/7、DNS 9/9、verify_v01 无 FAIL。
- repo-doctor 确定问题 0，工作区最终干净，提交带 `[skip ci]`。
