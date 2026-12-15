"""agenthub —— 基于 GitHub 中转的多智能体调度网关（MVP）。

职责：轮询仓库 tasks/ → 解析任务 → 分发给 AI 适配器 → 结果写回 results/ → 模型评审。
密钥一律从环境变量读取，绝不写入文件或 git。
"""

__version__ = "0.1.0"
