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

    # v2 契约（WorkBuddy 2026-12-18，独立评审依据）：PROJECT_DOCS.md（总设计文档，头 commit
    # 72c7d0b）§3 已将 launch() 列入 browser_profile 正式接口——启动隔离浏览器需要 subprocess。
    # 旧版本项断言"全模块禁 subprocess"随之过时（实证：旧契约在 4001e0b 过、在 HEAD 因
    # 72c7d0b 新增 launch() 局部 import subprocess 而失败）。新口径：
    #   网络/套接字类导入仍全模块禁用；subprocess 仅允许 launch() 函数体内局部导入。
    net_forbidden = {"socket", "urllib", "requests"}
    bp_tree = tree("browser_profile.py")
    bp_imports = imports("browser_profile.py")
    assert not (bp_imports & net_forbidden), bp_imports & net_forbidden
    launch_fn = next(n for n in ast.walk(bp_tree)
                     if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                     and n.name == "launch")
    launch_imports = {a.name.split(".")[0]
                      for n in ast.walk(launch_fn) if isinstance(n, ast.Import)
                      for a in n.names}
    assert "subprocess" in launch_imports and launch_imports <= {"subprocess"}, launch_imports
    # 严格判定：全模块 subprocess Import 节点集合 == launch 内集合（即没有 launch 外的导入）
    def _collect_import_nodes(root):
        return [n for n in ast.walk(root)
                if isinstance(n, ast.Import)
                and any(a.name.split(".")[0] == "subprocess" for a in n.names)]
    all_sub_imports = _collect_import_nodes(bp_tree)
    in_launch = _collect_import_nodes(launch_fn)
    assert len(all_sub_imports) == len(in_launch), (
        f"launch 外发现 subprocess 导入 {len(all_sub_imports) - len(in_launch)} 处")
    assert "shutil.rmtree" not in (PKG / "browser_profile.py").read_text(encoding="utf-8")
    print("[2/10] OK 浏览器模块无网络库；subprocess 仅 launch() 内局部导入；不递归删除档案")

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
