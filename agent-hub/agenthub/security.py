"""密钥特征扫描（design/06 §5 R4）。

用途：
1. commit 前扫描暂存区 diff，发现疑似密钥特征串则拒绝提交（hub.git_commit）；
2. 审计日志 detail 字段写入前脱敏（audit.redact_secrets）。

实现注意：匹配模式在运行时由字符串片段拼接而成，本文件源码里不会出现
完整的特征串字面量——避免"扫描器自身被扫描命中"的自指问题。
"""

from __future__ import annotations

import re

# (名称, 编译好的正则)。模式串由片段拼接，源码不含完整特征串。
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("github_pat", re.compile("github" + "_pat_" + r"[A-Za-z0-9_]{20,}")),
    ("github_token", re.compile("ghp" + "_" + r"[A-Za-z0-9]{30,}")),
    ("sk_key", re.compile(r"\bsk" + "-" + r"[A-Za-z0-9]{20,}")),
    ("aws_akia", re.compile(r"\bAKIA" + r"[0-9A-Z]{16}\b")),
]


def scan_secrets(text: str) -> list[str]:
    """扫描文本中的疑似密钥特征串。返回命中的模式名列表（去重、有序）。"""
    hits: list[str] = []
    for name, pattern in _PATTERNS:
        if pattern.search(text or ""):
            hits.append(name)
    return hits


def redact_secrets(text: str) -> str:
    """把文本中的疑似密钥特征串替换为 [REDACTED:<名称>]。"""
    out = text or ""
    for name, pattern in _PATTERNS:
        out = pattern.sub(f"[REDACTED:{name}]", out)
    return out
