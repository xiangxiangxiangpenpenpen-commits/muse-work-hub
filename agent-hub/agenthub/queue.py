"""零依赖 JSONL 文件队列（design/01，常驻模式专用）。

形态边界（design/01 §0）：**队列只对常驻形态有意义**——GitHub Actions 每次
run 是独立容器，事件由 GitHub 的 run 调度天然排队，容器内排队毫无意义。
因此 run_once 不走队列（Actions 行为不变）；队列只在 --poll / 长驻模式启用
（main.py 中 poll 模式默认开启，可用环境变量 QUEUE_ENABLED=false 关闭）。

实现（design/01 §2 推荐起步方案）：JSONL **追加日志** + 内存态重建。
- 追加写天然抗崩溃：最坏丢半行，读取时跳过损坏行（§2 原文约定）；
- 每次状态变化追加一行（op ∈ enq/retry/ack/dead），启动时重放日志重建内存态；
- 消费位点与 in-flight 集合是**进程内状态**，刻意不落盘——崩溃后 in-flight
  事件仍在日志里（未 ack），重启自动回到待处理集合，配合幂等表（design/03）
  的任务级去重，崩溃续跑**不丢不重**：事件最多被重新处理一次，重复处理无副作用；
- 超过 3 次尝试的事件移入死信 `queue.dead.jsonl`，人工处理，不自动丢任务（§4）；
- 日志行数远超活跃事件时自动压实（重写为快照），防长驻日志无限膨胀。

升级路径（design/01 §5，只留口子不实现）：需要 >2 个消费者并行或单日事件
> 500 时切换 RedisStreamQueue——实现同名五方法（语义见下方 Protocol），
配 QUEUE_BACKEND=file|redis，迁移脚本把未消费 JSONL 行批量 XADD。
本类即该 Protocol 的 FileQueue 实现。
"""

from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import datetime, timedelta
from pathlib import Path

# design/01 §4：最大尝试 3 次；退避 = min(30 * 2**attempt, 600) 秒
MAX_ATTEMPTS = 3
MAX_BACKOFF_SECONDS = 600
# 日志行数超过活跃事件数的该倍数（且绝对数超阈值）时自动压实
COMPACT_MIN_LINES = 1000
COMPACT_RATIO = 5


def backoff(attempt: int) -> int:
    """退避延迟（design/01 §4）：min(30 * 2**attempt, 600) 秒。"""
    return min(30 * (2 ** max(1, attempt)), MAX_BACKOFF_SECONDS)


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def default_queue_dir() -> Path:
    """队列落盘目录：agent-hub/data/（已被 .gitignore 排除，不进 git）。"""
    return Path(__file__).resolve().parent.parent / "data"


class FileQueue:
    """JSONL 追加日志队列：Queue Protocol 五方法的文件实现（design/01 §3）。

    线程模型：内存态 + 追加写全部由 self._lock 串行化（poll 模式下
    消费循环与未来 Webhook 接收端线程可能并发操作同一队列）。
    """

    def __init__(self, data_dir: Path):
        data_dir = Path(data_dir)
        data_dir.mkdir(parents=True, exist_ok=True)
        self.path = data_dir / "queue.jsonl"
        self.dead_path = data_dir / "queue.dead.jsonl"
        self._lock = threading.Lock()
        self._events: dict[str, dict] = {}   # qid -> 最新事件记录（不含 op）
        self._inflight: set[str] = set()     # 进程内 in-flight 集合（刻意不落盘）
        self._load()

    # ----- 启动恢复 -----

    def _load(self) -> None:
        """重放追加日志重建内存态；损坏行跳过（design/01 §2 抗崩溃约定）。"""
        if not self.path.exists():
            return
        raw_lines = 0
        for line in self.path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            raw_lines += 1
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue  # 半行损坏：跳过
            op, qid = rec.get("op"), rec.get("id")
            if op == "enq" and qid:
                self._events[qid] = rec
            elif op == "ack" and qid:
                self._events.pop(qid, None)
            elif op == "dead" and qid:
                self._events.pop(qid, None)
            elif op == "retry" and qid:
                ev = self._events.get(qid)
                if ev:
                    ev["attempt"] = rec.get("attempt", ev.get("attempt", 1))
                    ev["next_retry"] = rec.get("next_retry")
            # op == "deq" 无需落盘处理：in-flight 是进程内状态，重启即重回队列
        # 长驻防膨胀：日志远超活跃事件时重写为快照
        if raw_lines > max(COMPACT_MIN_LINES, len(self._events) * COMPACT_RATIO):
            self._compact()

    def _compact(self) -> None:
        with self._lock:
            tmp = self.path.with_suffix(".jsonl.tmp")
            with tmp.open("w", encoding="utf-8") as fh:
                for ev in self._events.values():
                    fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
            os.replace(tmp, self.path)

    def _append(self, record: dict) -> None:
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    # ----- Queue Protocol 五方法（design/01 §3）-----

    def enqueue(self, item: dict) -> str:
        """投递一个事件，返回队列 ID（UUID）。"""
        qid = uuid.uuid4().hex
        rec = {
            "op": "enq",
            "id": qid,
            "ts": _now(),
            "type": item.get("type", "generic"),
            "task": item.get("task", ""),
            "attempt": 1,
            "next_retry": None,
        }
        for key, value in item.items():  # 保留调用方的附加元数据
            if key not in rec:
                rec[key] = value
        with self._lock:
            self._events[qid] = rec
            self._append(rec)
        return qid

    def dequeue(self, limit: int = 1) -> list[dict]:
        """取出一批到期待处理事件（不移除，标记 in-flight）。

        事件到期待满足：不在 in-flight，且无未到期的 next_retry。
        FIFO：按入队顺序（dict 保序）返回。
        """
        with self._lock:
            now = _now()
            out: list[dict] = []
            for qid, ev in self._events.items():
                if qid in self._inflight:
                    continue
                next_retry = ev.get("next_retry")
                if next_retry and next_retry > now:
                    continue
                out.append(dict(ev))
                self._inflight.add(qid)
                if len(out) >= max(1, limit):
                    break
            return out

    def ack(self, qid: str) -> None:
        """处理成功，永久移除。"""
        with self._lock:
            self._inflight.discard(qid)
            if self._events.pop(qid, None) is not None:
                self._append({"op": "ack", "id": qid, "ts": _now()})

    def retry(self, qid: str, delay_seconds: int | None = None) -> None:
        """处理失败：attempt+1 重新入队（按退避延迟）；超过 MAX_ATTEMPTS 进死信。

        delay_seconds=None 时按 design/01 §4 公式自动退避。
        """
        with self._lock:
            ev = self._events.get(qid)
            if ev is None:
                return
            self._inflight.discard(qid)
            new_attempt = int(ev.get("attempt", 1)) + 1
            if new_attempt > MAX_ATTEMPTS:
                dead = {k: v for k, v in ev.items() if k != "op"}
                dead["dead_at"] = _now()
                with self.dead_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(dead, ensure_ascii=False) + "\n")
                self._events.pop(qid, None)
                self._append({"op": "dead", "id": qid, "ts": _now()})
                return
            delay = backoff(new_attempt) if delay_seconds is None else max(0, int(delay_seconds))
            ev["attempt"] = new_attempt
            ev["next_retry"] = (
                datetime.now() + timedelta(seconds=delay)
            ).isoformat(timespec="seconds")
            self._append({
                "op": "retry", "id": qid, "ts": _now(),
                "attempt": new_attempt, "next_retry": ev["next_retry"],
            })

    def size(self) -> int:
        """待处理数量（含 in-flight；不含已 ack / 已进死信）。"""
        with self._lock:
            return len(self._events)

    def inflight_size(self) -> int:
        """当前 in-flight 数量（排查/测试用）。"""
        with self._lock:
            return len(self._inflight)
