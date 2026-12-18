#!/usr/bin/env python3
"""WorkBuddy 独立边界探针：round3 spec-wsb（Windows 视角）。

覆盖豆包 Linux 自测未覆盖或只能间接覆盖的分支：
W1 Windows rename 竞态错误映射（FileExistsError -> WSB_ALREADY_EXISTS）
W2 transaction_id 穿越拒绝且无目录残留
W3/W4 受保护目录边界（盘符根 / 大小写变体 DESKTOP）
W5/W6 proxy_path 状态机（networking=False 时 INVALID/默认 UNKNOWN 均可生成）
W7 中文来宾路径 XML 保真
W8 映射目录大小写去重（Windows normcase）
W9 SandboxReport 字段与默认 note 契约
W10 state_dir 接受 Path 对象
全部只读源码 + 临时目录，零网络/进程/系统修改。
"""
from __future__ import annotations

import os
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))

from us_env import sandbox_spec as m

PASS = 0
FAIL: list[str] = []


def check(label: str, fn) -> None:
    global PASS
    try:
        fn()
    except Exception as exc:  # noqa: BLE001
        FAIL.append(f"{label}: {type(exc).__name__}: {exc}")
        print(f"[FAIL] {label}: {type(exc).__name__}: {exc}")
    else:
        PASS += 1
        print(f"[PASS] {label}")


def expect(code: str, fn) -> None:
    try:
        fn()
    except m.SandboxError as exc:
        assert exc.code == code, f"期望 {code} 实得 {exc.code}"
    else:
        raise AssertionError(f"应拒绝 {code}")


def w1() -> None:
    with tempfile.TemporaryDirectory() as td:
        state = Path(td)
        spec = m.SandboxSpec("w1", r"C:\Tools\app.exe", [], False)

        real_rename = os.rename

        def racing(src, dst):
            # 竞态窗口：rename 前 target 被第三方占位（Windows os.rename 不覆盖语义）
            Path(dst).write_bytes(b"third-party")
            return real_rename(src, dst)

        with mock.patch.object(os, "rename", racing):
            try:
                m.generate_wsb(spec, "w1_race", state)
            except m.SandboxError as exc:
                assert exc.code == "WSB_ALREADY_EXISTS", exc.code
            else:
                raise AssertionError("竞态应失败关闭")
        target = state / "round3" / "w1_race" / "session.wsb"
        assert target.read_bytes() == b"third-party", "旧文件必须原样保留"
        assert not list(target.parent.glob(".session.*.tmp")), "临时文件必须清理"


def w2() -> None:
    with tempfile.TemporaryDirectory() as td:
        state = Path(td)
        spec = m.SandboxSpec("w2", r"C:\Tools\app.exe", [], False)
        for bad in ("../evil", "..", ".", "", "a/b", "a\\b", "x" * 65):
            expect("TRANSACTION_ID_INVALID", lambda bad=bad: m.generate_wsb(spec, bad, state))
        assert not (state / "round3" / "evil").exists()
        assert not (state / "evil").exists()
        # 合法边界
        p, _ = m.generate_wsb(spec, "a" * 64, state)
        assert p.exists()


def w3() -> None:
    drive_root = Path(os.environ.get("SystemDrive", "C:") + os.sep)
    expect("MAPPED_FOLDER_PROTECTED", lambda: m.validate_spec(
        m.SandboxSpec("w3", r"C:\Tools\app.exe", [str(drive_root)], False)))


def w4() -> None:
    with tempfile.TemporaryDirectory() as td:
        desk = Path(td) / "DESKTOP"
        desk.mkdir()
        expect("MAPPED_FOLDER_PROTECTED", lambda: m.validate_spec(
            m.SandboxSpec("w4", r"C:\Tools\app.exe", [str(desk)], False)))


def w5() -> None:
    with tempfile.TemporaryDirectory() as td:
        state = Path(td)
        spec = m.SandboxSpec("w5", r"C:\Tools\app.exe", [], False)
        p, _ = m.generate_wsb(spec, "w5_invalid", state, proxy_path="INVALID")
        assert ET.parse(p).getroot().findtext("Networking") == "Disable"
        p2, _ = m.generate_wsb(spec, "w5_unknown", state)
        assert p2.exists()
        expect("PROXY_PATH_STATE_INVALID", lambda: m.generate_wsb(
            spec, "w5_bad", state, proxy_path="yes"))


def w6() -> None:
    with tempfile.TemporaryDirectory() as td:
        state = Path(td)
        spec = m.SandboxSpec("w6", r"C:\工具\应用测试.exe", [], False)
        p, _ = m.generate_wsb(spec, "w6_unicode", state)
        root = ET.parse(p).getroot()
        assert root.findtext("LogonCommand/Command") == r"C:\工具\应用测试.exe"


def w7() -> None:
    with tempfile.TemporaryDirectory() as td:
        shared = Path(td) / "shared"
        shared.mkdir()
        spec = m.SandboxSpec("w7", r"C:\Tools\app.exe", [str(shared)], False)
        spec2 = m.SandboxSpec("w7", r"C:\Tools\app.exe", [str(shared).upper()], False)
        n1 = m.validate_spec(spec)
        n2 = m.validate_spec(spec2)
        assert len(n1.mapped_folders) == 1 and len(n2.mapped_folders) == 1
        # 一次校验里混合大小写 -> 去重为 1
        n3 = m.validate_spec(m.SandboxSpec(
            "w7", r"C:\Tools\app.exe", [str(shared), str(shared).upper()], False))
        assert len(n3.mapped_folders) == 1, n3.mapped_folders


def w8() -> None:
    r = m.SandboxReport(ok=True, dry_run=True)
    assert [f.name for f in __import__("dataclasses").fields(m.SandboxReport)] == [
        "ok", "dry_run", "sandbox_id", "errors", "note"]
    assert r.errors == [] and r.sandbox_id == ""
    assert "rollback_state=NOT_STARTED" in r.note


def w9() -> None:
    with tempfile.TemporaryDirectory() as td:
        state = Path(td)
        spec = m.SandboxSpec("w9", r"C:\Tools\app.exe", [], False)
        p, h = m.generate_wsb(spec, "w9_pathobj", state)  # state_dir 传 Path 对象
        assert p.exists()
        import hashlib
        assert hashlib.sha256(p.read_bytes()).hexdigest() == h


for label, fn in [("W1 Windows-rename-race-fail-closed", w1),
                  ("W2 transaction-id-traversal", w2),
                  ("W3 drive-root-protected", w3),
                  ("W4 desktop-case-variant", w4),
                  ("W5 proxy-state-machine-offline", w5),
                  ("W6 unicode-guest-path", w6),
                  ("W7 case-dedup-normcase", w7),
                  ("W8 sandbox-report-contract", w8),
                  ("W9 state-dir-path-object", w9)]:
    check(label, fn)

print(f"=== WorkBuddy 边界探针 PASS {PASS} / FAIL {len(FAIL)} ===")
sys.exit(1 if FAIL else 0)
