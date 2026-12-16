"""幂等存储（design/03）：SQLite 投递记录，本机常驻模式专用。

关键约束（design/03 §1）：GitHub Actions 每次 run 是全新容器，results/ 以外的状态
不会留存——因此 Actions 模式的幂等继续依靠 ① concurrency group ② results 文件
存在性检查（刻意取舍，非遗漏）。本模块只服务常驻模式，作为执行互斥层叠加在
results 存在性检查（人读层）之上。

数据结构（design/03 §3）：PRIMARY KEY (delivery_id, task_id)，
status ∈ claimed | done | failed；failed 允许再次投递时重试。

另有 deliveries 表（design/06 §5 R2 防重放）：GitHub Webhook 无时间戳请求头，
防重放走"delivery ID + 幂等表拒收重复投递"（按修正版，非时间窗方案）——
同一 X-GitHub-Delivery 第二次投递一律拒收。
"""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime
from pathlib import Path

# design/03 §3：10 分钟（正常一轮 AI 调用 < 3 分钟，取 2 倍余量）
CLAIM_TIMEOUT_SECONDS = 600
# design/03 §5：done/failed 记录保留 90 天；总行数上限，超出按 updated_at 最旧删除
TTL_DAYS = 90
MAX_ROWS = 10_000


def _now() -> str:
    # 与 SQLite datetime('now','localtime') 输出同格式，保证 reclaim/cleanup SQL
    # 的字符串比较语义正确
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class IdempotencyStore:
    """投递级幂等表：原子领取 + 超时回收 + TTL 清理。

    线程模型：连接用 check_same_thread=False（心跳线程需跨线程刷新），
    所有事务由 self._lock 串行化（同一连接的事务边界是全局的，并发 commit 会竞态）；
    进程间并发由 WAL + busy_timeout + PRIMARY KEY 冲突保证（design/03 §4）。
    """

    def __init__(self, db_path: Path):
        db_path = Path(db_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self.conn = sqlite3.connect(str(db_path), timeout=30, check_same_thread=False)
        with self._lock:
            self.conn.execute("PRAGMA journal_mode=WAL")  # 读写不互斥
            self.conn.execute("PRAGMA busy_timeout=30000")
            self.conn.execute(
                "CREATE TABLE IF NOT EXISTS idempotency ("
                " delivery_id TEXT NOT NULL,"
                " task_id     TEXT NOT NULL,"
                " status      TEXT NOT NULL,"
                " attempt     INTEGER DEFAULT 1,"
                " updated_at  TEXT NOT NULL,"
                " PRIMARY KEY (delivery_id, task_id))"
            )
            # design/06 §5 R2：webhook 投递登记表（防重放）
            self.conn.execute(
                "CREATE TABLE IF NOT EXISTS deliveries ("
                " delivery_id TEXT PRIMARY KEY,"
                " first_seen  TEXT NOT NULL)"
            )
            self.conn.commit()

    def try_claim(self, delivery_id: str, task_id: str) -> bool:
        """原子领取（design/03 §4）。True=领到可执行；False=跳过。

        - 新记录：INSERT OR IGNORE 成功即领取（PRIMARY KEY 冲突保证互斥）；
        - 已 done：不可重跑（与 results 存在性一致）；
        - 已 claimed 且未超时：不抢（另一轮正在跑；超时回收由 reclaim_stale 负责）；
        - 已 failed（含 reclaim 转入的）：允许重试，attempt+1。
        """
        now = _now()
        with self._lock:
            cur = self.conn.execute(
                "INSERT OR IGNORE INTO idempotency(delivery_id, task_id, status, attempt, updated_at)"
                " VALUES (?,?, 'claimed', 1, ?)",
                (delivery_id, task_id, now),
            )
            self.conn.commit()
            if cur.rowcount == 1:
                return True

            row = self.conn.execute(
                "SELECT status FROM idempotency WHERE delivery_id=? AND task_id=?",
                (delivery_id, task_id),
            ).fetchone()
            if row is None or row[0] != "failed":
                return False
            cur = self.conn.execute(
                "UPDATE idempotency SET status='claimed', attempt=attempt+1, updated_at=?"
                " WHERE delivery_id=? AND task_id=? AND status='failed'",
                (now, delivery_id, task_id),
            )
            self.conn.commit()
            return cur.rowcount == 1

    def mark_done(self, delivery_id: str, task_id: str) -> None:
        self._set_status(delivery_id, task_id, "done")

    def register_delivery(self, delivery_id: str) -> bool:
        """webhook 投递登记（design/06 §5 R2 防重放，按修正版）。

        True = 首次投递，放行；False = 该 delivery 已存在，拒收（重放）。
        限制说明：GitHub Webhook 无时间戳请求头，无法做时间窗校验，
        防重放只能靠 delivery ID + 本表（design/06 §5 R2）。
        """
        with self._lock:
            cur = self.conn.execute(
                "INSERT OR IGNORE INTO deliveries(delivery_id, first_seen) VALUES (?,?)",
                (delivery_id, _now()),
            )
            self.conn.commit()
            return cur.rowcount == 1

    def delivery_seen(self, delivery_id: str) -> bool:
        """查询投递是否已登记过（排查/测试用）。"""
        with self._lock:
            row = self.conn.execute(
                "SELECT 1 FROM deliveries WHERE delivery_id=?", (delivery_id,)
            ).fetchone()
            return row is not None

    def get_attempt(self, delivery_id: str, task_id: str) -> int | None:
        """查询某 (delivery, task) 的 attempt（审计日志用）。无记录返回 None。"""
        with self._lock:
            row = self.conn.execute(
                "SELECT attempt FROM idempotency WHERE delivery_id=? AND task_id=?",
                (delivery_id, task_id),
            ).fetchone()
            return int(row[0]) if row else None

    def mark_failed(self, delivery_id: str, task_id: str) -> None:
        self._set_status(delivery_id, task_id, "failed")

    def heartbeat(self, delivery_id: str, task_id: str) -> None:
        """长任务心跳：刷新 updated_at，防止执行中的 claimed 被误回收（design/03 §3）。"""
        with self._lock:
            self.conn.execute(
                "UPDATE idempotency SET updated_at=?"
                " WHERE delivery_id=? AND task_id=? AND status='claimed'",
                (_now(), delivery_id, task_id),
            )
            self.conn.commit()

    def reclaim_stale(self, timeout_seconds: int = CLAIM_TIMEOUT_SECONDS) -> int:
        """超时回收（design/03 §3）：超时 claimed → failed（允许重试）。返回回收行数。

        崩溃残留的 claimed 行由此解除，不会永久卡住任务。
        """
        with self._lock:
            cur = self.conn.execute(
                "UPDATE idempotency SET status='failed', updated_at=:now"
                " WHERE status='claimed'"
                "   AND updated_at < datetime('now', :lag, 'localtime')",
                {"now": _now(), "lag": f"-{int(timeout_seconds)} seconds"},
            )
            self.conn.commit()
            return cur.rowcount

    def cleanup(self, ttl_days: int = TTL_DAYS, max_rows: int = MAX_ROWS) -> int:
        """清理（design/03 §5）：TTL 90 天 + 上限 10,000 行，仅删 done/failed。
        claimed 不进 TTL 清理（由 reclaim 先转 failed）。返回删除行数。
        deliveries 表（design/06 防重放登记）一并按 TTL 清理。
        """
        with self._lock:
            removed = 0
            cur = self.conn.execute(
                "DELETE FROM idempotency WHERE status IN ('done','failed')"
                "   AND updated_at < datetime('now', :lag, 'localtime')",
                {"lag": f"-{int(ttl_days) * 86400} seconds"},
            )
            removed += cur.rowcount
            count = self.conn.execute("SELECT COUNT(*) FROM idempotency").fetchone()[0]
            if count > max_rows:
                extra = count - max_rows
                cur = self.conn.execute(
                    "DELETE FROM idempotency WHERE rowid IN ("
                    " SELECT rowid FROM idempotency WHERE status IN ('done','failed')"
                    " ORDER BY updated_at ASC LIMIT :extra)",
                    {"extra": extra},
                )
                removed += cur.rowcount
            cur = self.conn.execute(
                "DELETE FROM deliveries"
                "   WHERE first_seen < datetime('now', :lag, 'localtime')",
                {"lag": f"-{int(ttl_days) * 86400} seconds"},
            )
            removed += cur.rowcount
            self.conn.commit()
            return removed

    def _set_status(self, delivery_id: str, task_id: str, status: str) -> None:
        with self._lock:
            self.conn.execute(
                "UPDATE idempotency SET status=?, updated_at=? WHERE delivery_id=? AND task_id=?",
                (status, _now(), delivery_id, task_id),
            )
            self.conn.commit()

    def close(self) -> None:
        with self._lock:
            self.conn.close()
