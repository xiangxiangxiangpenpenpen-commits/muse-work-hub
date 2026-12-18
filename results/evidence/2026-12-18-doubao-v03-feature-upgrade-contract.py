#!/usr/bin/env python3
"""v0.3 功能增强静态契约 + dry-run CLI 冒烟；只读源码和临时目录。"""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
US_ENV = ROOT / "us-env"
PKG = US_ENV / "us_env"


def tree(name: str) -> ast.Module:
    return ast.parse((PKG / name).read_text(encoding="utf-8"), filename=name)


def imports(name: str) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree(name)):
        if isinstance(node, ast.Import):
            found.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module.split(".")[0])
    return found


def run_cli(env: dict[str, str], *args: str) -> tuple[subprocess.CompletedProcess, dict]:
    proc = subprocess.run([sys.executable, "-m", "us_env.main", *args], cwd=US_ENV, env=env,
                          capture_output=True, text=True, encoding="utf-8", timeout=90, check=False)
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"CLI 非 JSON：{args} rc={proc.returncode} out={proc.stdout[-300:]}") from exc
    return proc, data


def main() -> int:
    for name in ("browser_profile.py", "time_sync.py", "diagnostics.py", "main.py"):
        tree(name)
    print("[1/10] OK 四个新增/修改 Python 文件 AST 解析通过")

    assert not (imports("browser_profile.py") & {"subprocess", "socket", "urllib", "requests"})
    assert "shutil.rmtree" not in (PKG / "browser_profile.py").read_text(encoding="utf-8")
    print("[2/10] OK 浏览器模块无进程/网络调用，不递归删除档案")

    time_tree = tree("time_sync.py")
    subprocess_runs = [node for node in ast.walk(time_tree)
                       if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                       and isinstance(node.func.value, ast.Name)
                       and node.func.value.id == "subprocess" and node.func.attr == "run"]
    assert len(subprocess_runs) == 1
    assert all(not (kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True)
               for call in subprocess_runs for kw in call.keywords)
    assert not (imports("time_sync.py") & {"socket", "urllib", "requests"})
    print("[3/10] OK 时间模块唯一 subprocess 位于 Windows 后端、无 Shell、无网络库")

    assert not (imports("diagnostics.py") & {"subprocess", "socket", "urllib", "requests"})
    assert "preflight(networking=False)" in (PKG / "diagnostics.py").read_text(encoding="utf-8")
    print("[4/10] OK 诊断零进程/网络后端，Sandbox 默认不申请联网")

    main_source = (PKG / "main.py").read_text(encoding="utf-8")
    for option in ("--status", "--apply", "--restore", "--gui", "--selftest", "--doctor",
                   "--sandbox-preflight", "--profile-apply", "--profile-status", "--profile-restore",
                   "--time-apply", "--time-status", "--time-restore", "--selftest-v03"):
        assert f'"{option}"' in main_source
    print("[5/10] OK 原五个命令保持，v0.3 九个新入口齐全")

    with tempfile.TemporaryDirectory(prefix="usenv-v03-contract-") as temporary:
        env = os.environ.copy()
        env.update(PYTHONDONTWRITEBYTECODE="1", USENV_DRY_RUN="1", USENV_STATE_DIR=temporary,
                   LOCALAPPDATA=temporary, APPDATA=temporary, USERPROFILE=temporary)

        proc, doctor = run_cli(env, "--doctor", "--dry-run")
        assert proc.returncode == 0 and doctor["ok"] and doctor["dry_run"]
        assert doctor["configuration"]["source_count"] == 0
        assert "NO_US_NODE_AVAILABLE" in doctor["blockers"]
        assert "WINDOWS_FULL_APPLY_RESTORE_NOT_TESTED" in doctor["unknowns"]
        print("[6/10] OK --doctor dry-run 输出阻塞/UNKNOWN，零配置不伪造节点")

        proc, time_report = run_cli(env, "--time-apply", "--dry-run", "--timezone", "America/New_York",
                                    "--ntp-server", "time.nist.gov")
        assert proc.returncode == 0 and time_report["ok"] and time_report["dry_run"]
        assert time_report["last_sync"] is None and time_report["timezone"] == "America/New_York"
        print("[7/10] OK --time-apply dry-run 仅模型成功，last_sync=null")

        proc, profile = run_cli(env, "--profile-apply", "--dry-run", "--browser", "edge")
        assert proc.returncode == 0 and profile["ok"] and profile["dry_run"]
        assert profile["profile_path"] and not str(profile["profile_path"]).startswith(temporary)
        assert "未修改真实浏览器档案" in profile["note"]
        print("[8/10] OK --profile-apply dry-run 使用独立临时根，不触真实 LOCALAPPDATA")

        proc, sandbox = run_cli(env, "--sandbox-preflight", "--dry-run")
        assert proc.returncode == 1 and sandbox["dry_run"] and not sandbox["ok"]
        assert "DRY_RUN" in sandbox["errors"] and sandbox["proxy_path"] == "UNKNOWN"
        print("[9/10] OK --sandbox-preflight dry-run 不宣称真实能力通过")

        proc, restored = run_cli(env, "--time-restore", "--dry-run")
        assert proc.returncode == 1 and restored["errors"] == ["TIME_STATE_NOT_FOUND"]
        assert not list(Path(temporary).glob("*.json"))
        print("[10/10] OK 跨进程 dry-run restore 明确失败，未写真实/重定向状态文件")
    print("=== v0.3 静态契约 + CLI 冒烟通过 10/10（全离线/临时目录）===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
