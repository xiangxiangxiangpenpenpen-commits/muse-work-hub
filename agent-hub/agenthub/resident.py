"""常驻运行器（任务 2026-12-16-workbuddy-resident-runner）。

让网关在云电脑上一直跑着，不用每次手动触发（PROJECT_PLAN.md 第 5 项）：

1. 单轮异常不死进程：run_once / 队列消费抛任何异常都只影响本轮——捕获、
   写审计日志（runner_error，本任务对 design/06 §4 枚举的扩充，先例是
   cost_alert）、按连续失败次数指数退避后继续下一轮；退避有硬上限节流，
   不会死循环刷屏日志。
2. 健康信号：每轮结束写心跳到 agent-hub/data/heartbeat.json（data/ 不进
   git），含上次运行时间、状态、连续失败次数、队列深度、下次运行延迟；
   --status 读取心跳展示运行状态。
3. 干净停机：Ctrl+C（KeyboardInterrupt）不做为异常吞掉，直接跳出主循环
   正常退出（退出码 0）；正在跑的任务由幂等表兜底——claimed 超过 600s
   未心跳会被回收为 failed，下一轮可重试（design/03），任务不会卡死或丢失。

启动方式见仓库根目录 scripts/start-resident.cmd（崩溃自动重启的外层循环
在脚本里实现：退出码 0 = 干净退出不重启，非 0 = 崩溃退避后重启）。
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime
from pathlib import Path

from .audit import AuditLogger, default_audit_path

# 退避参数：连续失败时 delay = base × 2^failures，封顶 BACKOFF_CAP 秒
BACKOFF_MULTIPLIER = 2
BACKOFF_CAP = 1800  # 30 分钟：节流上限，防止连续失败刷屏/打爆 API

MAX_ERROR_CHARS = 200  # 心跳里错误信息截断（与审计 detail 同口径）


def default_heartbeat_path() -> Path:
    """心跳落盘路径：agent-hub/data/heartbeat.json（不进 git）。"""
    return Path(__file__).resolve().parent.parent / "data" / "heartbeat.json"


class ResidentRunner:
    """常驻主循环：单轮异常隔离 + 指数退避节流 + 心跳健康信号。"""

    def __init__(self, hub, base_interval: int = 300,
                 backoff_cap: int = BACKOFF_CAP,
                 heartbeat_path: Path | None = None,
                 audit: AuditLogger | None = None):
        self.hub = hub
        self.base_interval = max(1, int(base_interval))
        self.backoff_cap = max(self.base_interval, int(backoff_cap))
        self.heartbeat_path = Path(heartbeat_path) if heartbeat_path else default_heartbeat_path()
        self.audit = audit  # None 时不写审计（测试用）
        # 健康状态（心跳与 --status 的数据源）
        self.consecutive_failures = 0
        self.last_run_at: datetime | None = None
        self.last_success_at: datetime | None = None
        self.last_status = "never_run"  # never_run / ok / failed
        self.last_error = ""

    # ---- 退避 ----

    def next_delay(self) -> int:
        """下一轮等待秒数：连续失败指数退避，封顶 backoff_cap 节流。"""
        delay = self.base_interval * (BACKOFF_MULTIPLIER ** self.consecutive_failures)
        return min(delay, self.backoff_cap)

    # ---- 单轮 ----

    def run_cycle(self, max_concurrent: int = 3, pre_run=None) -> str:
        """跑一轮（可选先消费队列）。任何异常只影响本轮，进程不死。

        返回本轮状态："ok" / "failed"。
        """
        started = datetime.now()
        self.last_run_at = started
        try:
            if pre_run is not None:
                pre_run()
            self.hub.run_once(max_concurrent=max_concurrent)
        except Exception as exc:  # noqa: BLE001 - 常驻进程必须兜住单轮一切异常
            self.consecutive_failures += 1
            self.last_status = "failed"
            self.last_error = str(exc)[:MAX_ERROR_CHARS]
            print(f"[runner] 本轮异常（连续第 {self.consecutive_failures} 次）：{self.last_error}")
            if self.audit is not None:
                # detail 走审计白名单（脱敏 + 200 字符截断），不含 prompt/密钥
                self.audit.log("runner_error",
                               detail=f"第 {self.consecutive_failures} 次连续失败：{self.last_error}")
        else:
            self.consecutive_failures = 0
            self.last_status = "ok"
            self.last_success_at = datetime.now()
            self.last_error = ""
        self.write_heartbeat()
        return self.last_status

    # ---- 心跳 ----

    def queue_depth(self) -> int:
        """当前队列深度（design/01；队列仅常驻模式存在，否则恒 0）。"""
        q = getattr(self.hub, "queue", None)
        try:
            return q.size() if q is not None else 0
        except Exception:  # noqa: BLE001 - 健康信号不能因统计失败而炸掉
            return -1

    def write_heartbeat(self) -> dict:
        """把健康状态原子写入 heartbeat.json（tmp + os.replace，防半行）。"""
        info = {
            "ts": datetime.now().isoformat(timespec="seconds"),
            "pid": os.getpid(),
            "status": self.last_status,
            "consecutive_failures": self.consecutive_failures,
            "last_run_at": self.last_run_at.isoformat(timespec="seconds") if self.last_run_at else None,
            "last_success_at": (self.last_success_at.isoformat(timespec="seconds")
                                if self.last_success_at else None),
            "last_error": self.last_error,
            "queue_depth": self.queue_depth(),
            "next_run_in_seconds": self.next_delay(),
        }
        self.heartbeat_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.heartbeat_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.heartbeat_path)
        return info

    @staticmethod
    def read_heartbeat(path: Path | None = None) -> dict | None:
        """读回心跳（--status 用）。文件缺失或损坏返回 None。"""
        path = path or default_heartbeat_path()
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
        except (json.JSONDecodeError, OSError):
            return None

    # ---- 主循环 ----

    def run_forever(self, max_concurrent: int = 3, pre_run=None) -> None:
        """常驻主循环。Ctrl+C（KeyboardInterrupt）干净退出，退出码 0。"""
        print(f"[runner] 常驻模式启动：基间隔 {self.base_interval}s，"
              f"退避上限 {self.backoff_cap}s。Ctrl+C 干净退出。")
        try:
            while True:
                self.run_cycle(max_concurrent=max_concurrent, pre_run=pre_run)
                delay = self.next_delay()
                if self.consecutive_failures:
                    print(f"[runner] 连续失败 {self.consecutive_failures} 次，"
                          f"退避后 {delay}s 再试")
                try:
                    time.sleep(delay)
                except KeyboardInterrupt:
                    break
        except KeyboardInterrupt:
            pass
        print("[runner] 已干净退出（正在跑的任务由幂等表兜底：claimed 超时 "
              "600s 后回收为 failed，下一轮可重试，design/03）。")
