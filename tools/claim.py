#!/usr/bin/env python3
"""任务认领锁：用 tasks/<任务名>.claim.json 避免多工人在会话里重复认领。

只用 Python 标准库。新锁通过 O_CREAT|O_EXCL 原子创建；过期锁复核后原子替换。
锁文件需要提交到仓库，才能被其它工人看到；完成或放弃时 release 并再次提交。

用法（仓库根目录）：
    python3 tools/claim.py claim <任务名> <worker> [--ttl 7200]
    python3 tools/claim.py release <任务名>
    python3 tools/claim.py check <任务名>
    python3 tools/claim.py list
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TTL = 2 * 60 * 60


class ClaimError(RuntimeError):
    """可直接展示给工人的认领错误。"""


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_time(value: str) -> datetime:
    dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def normalize_stem(name: str) -> str:
    name = name.strip()
    if name.endswith(".md"):
        name = name[:-3]
    if (not name or name in {".", ".."} or "/" in name or "\\" in name
            or Path(name).name != name):
        raise ClaimError(f"任务名不合法：{name!r}；只传 tasks/ 下的文件名（不带目录）")
    return name


def lock_path(root: Path, stem: str) -> Path:
    return root / "tasks" / f"{stem}.claim.json"


def read_claim(path: Path) -> dict | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ClaimError(f"认领文件损坏，需人工核对后再 release：{path}：{exc}") from exc
    if not isinstance(data, dict):
        raise ClaimError(f"认领文件格式错误：{path}")
    return data


def is_active(claim: dict, now: datetime | None = None) -> bool:
    try:
        expires = parse_time(claim["expires_at"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ClaimError(f"认领文件缺有效 expires_at：{claim}") from exc
    return expires > (now or utc_now())


def claim_data(stem: str, worker: str, ttl: int, now: datetime | None = None) -> dict:
    now = now or utc_now()
    return {
        "version": 1,
        "task": stem,
        "worker": worker,
        "created_at": iso(now),
        "expires_at": iso(now + timedelta(seconds=ttl)),
        "ttl_seconds": ttl,
    }


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    # 新锁必须原子创建，两个工人同时 claim 时只有一个能成功。
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    except FileExistsError:
        raise
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
    except Exception:
        path.unlink(missing_ok=True)
        raise


def replace_expired(path: Path, expected: dict, data: dict) -> None:
    """复核旧锁未变化后原子替换，尽量避免过期接管期间互相覆盖。"""
    current = read_claim(path)
    if current != expected:
        raise ClaimError("认领状态刚发生变化，请重新 check 后再试")
    if is_active(current or {}):
        raise ClaimError(f"任务已被 {current.get('worker', '未知工人')} 认领，尚未过期")
    payload = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def acquire(root: Path, stem: str, worker: str, ttl: int = DEFAULT_TTL) -> tuple[str, dict]:
    stem = normalize_stem(stem)
    worker = worker.strip()
    if not worker:
        raise ClaimError("worker 不能为空")
    if ttl <= 0:
        raise ClaimError("TTL 必须是正整数秒")
    if not (root / "tasks" / f"{stem}.md").is_file():
        raise ClaimError(f"任务文件不存在：tasks/{stem}.md")
    path = lock_path(root, stem)
    data = claim_data(stem, worker, ttl)
    try:
        write_json(path, data)
        return "created", data
    except FileExistsError:
        existing = read_claim(path) or {}
        if is_active(existing):
            raise ClaimError(
                f"任务已被 {existing.get('worker', '未知工人')} 认领，"
                f"到期时间 {existing.get('expires_at')}；未过期不能重复 claim"
            )
        replace_expired(path, existing, data)
        return "took_over", data


def release(root: Path, stem: str) -> bool:
    path = lock_path(root, normalize_stem(stem))
    if not path.exists():
        return False
    path.unlink()
    return True


def active_claims(root: Path) -> list[dict]:
    claims = []
    for path in sorted((root / "tasks").glob("*.claim.json")):
        try:
            data = read_claim(path)
            if data and is_active(data):
                claims.append(data)
        except ClaimError as exc:
            # 单个坏锁不能拖垮整个列表；check / claim 对该锁仍会明确报错。
            print(f"WARNING: 跳过损坏认领文件 {path}：{exc}", file=sys.stderr)
    return claims


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="任务认领锁（默认 TTL 2 小时）")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="command", required=True)
    p_claim = sub.add_parser("claim", help="认领任务")
    p_claim.add_argument("task")
    p_claim.add_argument("worker")
    p_claim.add_argument("--ttl", type=int, default=DEFAULT_TTL, help="秒；默认 7200，测试可用短 TTL")
    p_release = sub.add_parser("release", help="完成或放弃后释放任务")
    p_release.add_argument("task")
    p_check = sub.add_parser("check", help="检查单个任务是否有活跃认领")
    p_check.add_argument("task")
    sub.add_parser("list", help="列出全部活跃认领")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = args.root.resolve()
    try:
        if args.command == "claim":
            action, data = acquire(root, args.task, args.worker, args.ttl)
            verb = "接管过期认领" if action == "took_over" else "认领成功"
            print(f"{verb}：{data['task']} → {data['worker']}；到期 {data['expires_at']}")
            return 0
        if args.command == "release":
            removed = release(root, args.task)
            print("已释放：" + normalize_stem(args.task) if removed else "无活跃锁文件，无需释放")
            return 0
        if args.command == "check":
            stem = normalize_stem(args.task)
            data = read_claim(lock_path(root, stem))
            if data and is_active(data):
                print(f"活跃：{stem} → {data.get('worker')}；到期 {data.get('expires_at')}")
                return 0
            if data:
                print(f"已过期，可接管：{stem} → {data.get('worker')}；到期 {data.get('expires_at')}")
            else:
                print(f"未认领：{stem}")
            return 1
        claims = active_claims(root)
        if not claims:
            print("当前无活跃认领")
            return 0
        for data in claims:
            print(f"{data.get('task')}\t{data.get('worker')}\t到期 {data.get('expires_at')}")
        return 0
    except (ClaimError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
