"""Webhook 接收端安全层（design/06 §2、§5 R2/R3）。

职责（按修正版 design/06）：
1. HMAC-SHA256 签名强校验（R3）：secret 仅从环境变量读取，零落盘；
2. 密钥轮换双 secret 并存（R3/§2 SOP）：GitHub Webhook 配置只支持一个 secret，
   不存在官方的双 secret 并存期——平滑过渡由接收端自己实现：同时接受
   新（当前）+ 旧（上一代）两个 secret，GitHub 侧始终只配当前生效的那个。
   轮换 SOP：
       第 1 步  接收端先上线"新 secret 校验"（与旧 secret 并存接受）← 本模块
       第 2 步  更新 GitHub Webhook 配置为新 secret → 观察签名失败日志归零
       第 3 步  接收端移除旧 secret 支持（清空 PREVIOUS 环境变量）→ 轮换完成
       回滚    第 3 步之前任何一步签名失败率异常，把 GitHub Webhook 配置
               改回旧 secret 即可（接收端移除旧 secret 支持前可随时回滚）
3. 防重放（R2，按修正版）：GitHub Webhook **不提供时间戳请求头**，无法做
   时间窗校验——防重放只能走"X-GitHub-Delivery + 幂等表拒收重复投递"
   （design/06 §5 R2 限制说明，非时间窗方案）。同一 delivery ID 第二次
   投递一律拒收。

签名失败只记审计日志（webhook_sig_invalid），绝不执行任何任务（R3）。
"""

from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass

from .audit import AuditLogger
from .idempotency import IdempotencyStore

# 环境变量约定（design/06 §2：secret 只进环境变量）
CURRENT_SECRET_ENV = "HUB_WEBHOOK_SECRET"          # 当前生效 secret（GitHub 侧所配）
PREVIOUS_SECRET_ENV = "HUB_WEBHOOK_SECRET_PREVIOUS"  # 轮换过渡期的旧 secret（可为空）


@dataclass
class WebhookDecision:
    """一次 webhook 投递的裁决结果。"""

    accepted: bool
    reason: str  # ok / bad_signature / replay
    event: str = ""


def verify_signature(payload: bytes, signature: str,
                     current_secret: str, previous_secret: str = "") -> bool:
    """校验 X-Hub-Signature-256（GitHub 格式：sha256=<hex>）。

    轮换期双 secret 并存：任一 secret 校验通过即放行（design/06 §2 SOP 第 1 步）。
    使用 hmac.compare_digest 恒时比较，防时序侧信道。
    """
    if not current_secret or not signature:
        return False
    given = signature.strip()
    if given.lower().startswith("sha256="):
        given = given[len("sha256="):]
    if not given:
        return False
    for secret in (current_secret, previous_secret):
        if not secret:
            continue
        expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
        if hmac.compare_digest(given.lower(), expected):
            return True
    return False


class WebhookGuard:
    """签名校验 + 防重放 + 审计的组合闸门。

    依赖 IdempotencyStore 的 deliveries 表拒收重复投递（R2）；
    全部裁决结果写审计日志（design/06 §4：webhook_received /
    webhook_sig_invalid）。
    """

    def __init__(self, store: IdempotencyStore, audit: AuditLogger,
                 current_secret: str | None = None,
                 previous_secret: str | None = None):
        self.store = store
        self.audit = audit
        # 未显式传入时读环境变量（零落盘：secret 只存在于进程内存）
        self.current_secret = (
            current_secret if current_secret is not None
            else os.environ.get(CURRENT_SECRET_ENV, "").strip()
        )
        self.previous_secret = (
            previous_secret if previous_secret is not None
            else os.environ.get(PREVIOUS_SECRET_ENV, "").strip()
        )

    def handle(self, delivery_id: str, event: str, payload: bytes,
               signature: str) -> WebhookDecision:
        """处理一次 webhook 投递。判定顺序：签名 → 重放 → 放行。"""
        # R3：签名强校验；失败只记日志，不执行任何任务
        if not verify_signature(payload, signature, self.current_secret,
                                self.previous_secret):
            self.audit.log("webhook_sig_invalid", delivery_id=delivery_id,
                           detail=f"签名校验失败 event={event}")
            return WebhookDecision(accepted=False, reason="bad_signature", event=event)

        # R2（按修正版）：delivery ID + 幂等表拒收重复投递。
        # 限制说明：GitHub Webhook 无时间戳请求头，无时间窗方案可用。
        if not self.store.register_delivery(delivery_id):
            self.audit.log("webhook_received", delivery_id=delivery_id,
                           detail=f"重放拒收（delivery 已存在）event={event}")
            return WebhookDecision(accepted=False, reason="replay", event=event)

        self.audit.log("webhook_received", delivery_id=delivery_id, detail=event)
        return WebhookDecision(accepted=True, reason="ok", event=event)

    def rotate_secret(self, new_secret: str, note: str = "") -> None:
        """轮换 SOP 第 1 步的代码侧动作（design/06 §2）：

        旧 secret 降级为并存接受的 previous；新 secret 成为 current。
        GitHub 侧在此之后改配新 secret（第 2 步），观察 webhook_sig_invalid
        归零后再移除旧 secret（第 3 步）；期间可随时回滚（第 4 步）。
        secret 本身只进内存/环境变量，审计日志只记事件与备注。
        """
        if not new_secret:
            raise ValueError("新 secret 不能为空")
        self.previous_secret = self.current_secret or self.previous_secret
        self.current_secret = new_secret
        self.audit.log("secret_rotation",
                       detail=note or "已切换为新 secret，旧 secret 进入并存接受期"
                               "（GitHub 侧改配新 secret 后观察签名失败归零，"
                               "再移除旧 secret 支持完成轮换）")
