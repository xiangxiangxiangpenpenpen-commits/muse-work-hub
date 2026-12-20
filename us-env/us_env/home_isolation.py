"""Windows 11 家庭版一键隔离外层事务（核心 apply + Sandboxie）。

公共入口：``engage(node)`` / ``disengage()`` / ``status()``。
本模块只编排既有核心与 sandboxie_backend 的官方命令计划； dry-run 使用内存
核心和注入式生命周期，不写状态目录、不执行 PowerShell/SbieIni/Start。

状态直接扩展既有 apply-state.json（dry-run 为对应内存字典），不新建第二套
状态文件。真实 Sandboxie 内容删除缺少可审计回读时保持 UNKNOWN 和恢复点，
绝不显示“已完全恢复”。本模块完成不代表 Windows 真机矩阵已经验收或功能交付。
"""
from __future__ import annotations

import copy
import json
import ntpath
import os
import subprocess
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

from . import apply as apply_engine
from . import sandboxie_backend as sb


_PHASE_LABELS = {
    "not_delivered": "未交付",
    "engaging": "隔离中",
    "isolated": "已隔离",
    "rolling_back": "回滚中",
    "failed": "失败",
    "unknown": "UNKNOWN",
}
_LOCK = threading.RLock()
_LAST_REPORT: dict[str, Any] = {}
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
_GUEST_CHECK_NAMES = (
    "exit_ip", "dns_proxy", "doh_direct_blocked", "port_53_direct_blocked",
    "proxy_stop_no_direct",
)


class HomeIsolationError(RuntimeError):
    """带稳定错误码的编排异常；不携带节点 raw/secret/订阅内容。"""

    def __init__(self, code: str, *, errors: list[str] | None = None,
                 unknowns: list[str] | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.errors = list(errors or [])
        self.unknowns = list(unknowns or [])


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _dry() -> bool:
    return os.name != "nt" or os.environ.get("USENV_DRY_RUN", "").casefold() in {"1", "true", "yes"}


def _unique(items: list[str]) -> list[str]:
    return list(dict.fromkeys(str(item) for item in items if str(item)))


def _state_path() -> Path:
    base = Path(os.environ.get("USENV_STATE_DIR") or
                (Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "UsEnv"))
    return base / "apply-state.json"


def _load_state() -> dict[str, Any]:
    if _dry():
        backend = apply_engine._DRY_BACKEND
        value = copy.deepcopy(backend.snapshot_data) if backend is not None else {}
    else:
        path = _state_path()
        if not path.is_file():
            return {}
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise HomeIsolationError("HOME_STATE_UNREADABLE", unknowns=["HOME_STATE_UNKNOWN"]) from exc
    if not isinstance(value, dict):
        raise HomeIsolationError("HOME_STATE_INVALID", unknowns=["HOME_STATE_UNKNOWN"])
    return value


def _save_state(state: Mapping[str, Any]) -> None:
    value = copy.deepcopy(dict(state))
    if apply_engine._contains_sensitive(value) or any(
            key in value for key in ("raw", "secret", "password", "uuid", "restart_command")):
        raise HomeIsolationError("HOME_STATE_SENSITIVE_FIELD_REJECTED")
    if _dry():
        backend = apply_engine._DRY_BACKEND
        if backend is None:
            raise HomeIsolationError("CORE_DRY_STATE_MISSING")
        backend.save_snapshot(value)
        return
    path = _state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    apply_engine._atomic_text(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def _clear_state() -> None:
    if _dry():
        backend = apply_engine._DRY_BACKEND
        if backend is not None:
            backend.clear_state()
    else:
        _state_path().unlink(missing_ok=True)


def _report(phase: str, *, dry_run: bool | None = None, ok: bool = False,
            transaction_id: str = "", box_name: str = "", recovery_point: bool = False,
            recovery_required: bool = False, core_restored: bool = False,
            errors: list[str] | None = None, unknowns: list[str] | None = None,
            steps: list[str] | None = None, note: str = "") -> dict[str, Any]:
    return {
        "schema_version": 1,
        "state_version": apply_engine.STATE_VERSION,
        "phase": phase,
        "phase_label": _PHASE_LABELS[phase],
        "ok": ok,
        "delivered": False,
        "dry_run": _dry() if dry_run is None else dry_run,
        "active": phase == "isolated",
        "transaction_id": transaction_id,
        "box_name": box_name,
        "recovery_point": recovery_point,
        "recovery_required": recovery_required,
        "core_restored": core_restored,
        "errors": _unique(list(errors or [])),
        "unknowns": _unique(list(unknowns or [])),
        "steps": list(steps or []),
        "checked_at": _utc_now(),
        "note": note,
    }


def _remember(report: Mapping[str, Any]) -> dict[str, Any]:
    global _LAST_REPORT
    _LAST_REPORT = copy.deepcopy(dict(report))
    return copy.deepcopy(_LAST_REPORT)


def status() -> dict[str, Any]:
    """只读返回家庭版阶段与恢复点；状态不可读一律 UNKNOWN，不联网、不写盘。"""
    try:
        state = _load_state()
    except HomeIsolationError as exc:
        return _remember(_report("unknown", errors=[exc.code], unknowns=exc.unknowns or ["HOME_STATE_UNKNOWN"],
                                 recovery_point=True, recovery_required=True,
                                 note="状态无法确认，未显示已恢复或已隔离"))
    if not state:
        if _LAST_REPORT.get("recovery_required") or _LAST_REPORT.get("active"):
            return _remember(_report("unknown", errors=["HOME_STATE_MISSING"],
                                     unknowns=["HOME_STATE_UNKNOWN"], recovery_required=True,
                                     note="原事务状态缺失，无法确认沙箱或核心是否已恢复"))
        if _LAST_REPORT:
            report = _report(str(_LAST_REPORT.get("phase") if _LAST_REPORT.get("phase") in _PHASE_LABELS else "unknown"),
                             ok=bool(_LAST_REPORT.get("ok")),
                             transaction_id=str(_LAST_REPORT.get("transaction_id") or ""),
                             box_name=str(_LAST_REPORT.get("box_name") or ""),
                             recovery_required=bool(_LAST_REPORT.get("recovery_required")),
                             core_restored=bool(_LAST_REPORT.get("core_restored")),
                             errors=list(_LAST_REPORT.get("errors") or []),
                             unknowns=list(_LAST_REPORT.get("unknowns") or []),
                             steps=list(_LAST_REPORT.get("steps") or []),
                             note=str(_LAST_REPORT.get("note") or ""))
            report["dns_core"] = apply_engine._dns_core_status()
            return _remember(report)
        report = _report("not_delivered", ok=True, note="未交付：没有家庭版活动事务或恢复点")
        report["dns_core"] = apply_engine._dns_core_status()
        return _remember(report)
    home = state.get("home_isolation")
    if not isinstance(home, dict):
        return _remember(_report("unknown", errors=["HOME_ISOLATION_STATE_MISSING"],
                                 unknowns=["CORE_STATE_OWNERSHIP_UNKNOWN"], recovery_point=True,
                                 recovery_required=True,
                                 note="发现非本模块所有的核心状态；未接管、未清除，需由原入口恢复"))
    phase = str(home.get("phase") or "unknown")
    if phase not in _PHASE_LABELS:
        phase = "unknown"
    errors = list(home.get("errors") or [])
    unknowns = list(home.get("unknowns") or [])
    if phase == "unknown" and "HOME_PHASE_UNKNOWN" not in unknowns:
        unknowns.append("HOME_PHASE_UNKNOWN")
    spec = home.get("spec") if isinstance(home.get("spec"), dict) else {}
    report = _report(
        phase,
        ok=phase == "isolated" and not errors and not unknowns,
        transaction_id=str(home.get("transaction_id") or ""),
        box_name=str(spec.get("box_name") or ""),
        recovery_point=True,
        recovery_required=phase in {"engaging", "isolated", "rolling_back", "failed", "unknown"},
        core_restored=home.get("core_restored") is True,
        errors=errors,
        unknowns=unknowns,
        steps=list(home.get("steps") or []),
        note=("事务编排已隔离；真机矩阵未验收，功能仍未交付" if phase == "isolated" else
              "存在家庭版恢复点；UNKNOWN/失败不得视为已完全恢复"),
    )
    report["stage"] = str(home.get("stage") or "UNKNOWN")
    report["sandbox_configured"] = home.get("sandbox_configured") is True
    report["browser_launched"] = home.get("browser_launched") is True
    report["guest_network_verified"] = home.get("guest_network_verified") is True
    report["guest_network_source"] = str(home.get("guest_network_source") or "NONE")
    report["guest_host_source"] = str(home.get("guest_host_source") or "NONE")
    report["guest_network_checks"] = copy.deepcopy(home.get("guest_network_checks") or {})
    report["dns_core"] = apply_engine._dns_core_status()
    return _remember(report)


def _new_entry(transaction_id: str) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "transaction_id": transaction_id,
        "phase": "engaging",
        "stage": "core_applied",
        "created_at": _utc_now(),
        "updated_at": _utc_now(),
        "core_restored": False,
        "sandbox_configured": False,
        "browser_launched": False,
        "guest_network_verified": False,
        "guest_network_source": "NONE",
        "guest_host_source": "NONE",
        "guest_network_checks": {},
        "browser_pids": [],
        "spec": None,
        "tools": {},
        "errors": [],
        "unknowns": [],
        "steps": ["core_apply"],
    }


def _put_entry(entry: Mapping[str, Any], *, isolation_active: bool = False) -> None:
    state = _load_state()
    if not state:
        raise HomeIsolationError("CORE_STATE_MISSING", unknowns=["CORE_ROLLBACK_UNKNOWN"])
    value = copy.deepcopy(dict(entry))
    value["updated_at"] = _utc_now()
    state["home_isolation"] = value
    # 核心 apply 会先写 True；外层未完成前必须关闭后台时区守护门禁。
    state["isolation_active"] = bool(isolation_active)
    _save_state(state)


def _update_entry(transaction_id: str, **changes: Any) -> dict[str, Any]:
    state = _load_state()
    home = state.get("home_isolation")
    if not isinstance(home, dict) or home.get("transaction_id") != transaction_id:
        raise HomeIsolationError("HOME_TRANSACTION_MISMATCH", unknowns=["HOME_STATE_UNKNOWN"])
    home.update(copy.deepcopy(changes))
    home["updated_at"] = _utc_now()
    state["isolation_active"] = home.get("phase") == "isolated"
    _save_state(state)
    return home


def _spec_from_state(home: Mapping[str, Any]) -> sb.SandboxSpec | None:
    raw = home.get("spec")
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise HomeIsolationError("SANDBOX_SPEC_INVALID", unknowns=["SANDBOX_CLEANUP_UNKNOWN"])
    try:
        values = dict(raw)
        values["closed_file_paths"] = tuple(values["closed_file_paths"])
        values["closed_key_paths"] = tuple(values["closed_key_paths"])
        spec = sb.SandboxSpec(**values)
    except (KeyError, TypeError, ValueError) as exc:
        raise HomeIsolationError("SANDBOX_SPEC_INVALID", unknowns=["SANDBOX_CLEANUP_UNKNOWN"]) from exc
    errors = sb.validate_spec(spec)
    if errors:
        raise HomeIsolationError("SANDBOX_SPEC_INVALID", errors=errors,
                                 unknowns=["SANDBOX_CLEANUP_UNKNOWN"])
    return spec


def _build_spec(transaction_id: str, preflight: Mapping[str, Any]) -> sb.SandboxSpec:
    local = os.environ.get("LOCALAPPDATA") or r"C:\Users\UsEnvDryRun\AppData\Local"
    profile = os.environ.get("USERPROFILE") or r"C:\Users\UsEnvDryRun"
    browser = str(preflight.get("browser") or "")
    browser_path = str(preflight.get("browser_path") or "")
    user_data = ntpath.join(local, "UsEnv", "home-isolation", transaction_id, "BrowserUserData")
    return sb.make_transaction_spec(
        transaction_id=transaction_id, browser=browser, browser_path=browser_path,
        user_data_dir=user_data, local_app_data=local, user_profile=profile,
    )


def _tools_from_preflight(preflight: Mapping[str, Any]) -> dict[str, str]:
    return {
        "start_exe": str(preflight.get("start_exe") or ""),
        "sbieini_exe": str(preflight.get("sbieini_exe") or ""),
    }


class SandboxieLifecycle:
    """真实命令执行器；只执行 sandboxie_backend 生成的参数数组并严格回读。"""

    @staticmethod
    def _run(command: list[str]) -> str:
        if _dry():
            raise HomeIsolationError("REAL_COMMAND_BLOCKED_IN_DRY_RUN")
        try:
            proc = subprocess.run(
                command, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=45, check=False,
                creationflags=_NO_WINDOW,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise HomeIsolationError("SANDBOX_COMMAND_FAILED") from exc
        if proc.returncode != 0:
            raise HomeIsolationError("SANDBOX_COMMAND_FAILED")
        return proc.stdout

    @staticmethod
    def _tools(tools: Mapping[str, Any]) -> tuple[str, str]:
        start = str(tools.get("start_exe") or "")
        ini = str(tools.get("sbieini_exe") or "")
        sb._checked_tools(start, ini)
        return start, ini

    def configure(self, *, spec: sb.SandboxSpec, tools: Mapping[str, Any]) -> dict[str, Any]:
        start, ini = self._tools(tools)
        inventory = self._run(sb.box_inventory_command(ini))
        sb.assert_box_absent(inventory, spec.box_name)
        for command in sb.configuration_plan(spec, ini):
            self._run(command)
        expected = {
            "Enabled": ["y"],
            "ClosedFilePath": list(spec.closed_file_paths),
            "ClosedKeyPath": list(spec.closed_key_paths),
        }
        for command in sb.configuration_readback_plan(spec, ini):
            setting = command[-1]
            if not sb.readback_matches(setting, expected[setting], self._run(command)):
                raise HomeIsolationError("SANDBOX_CONFIG_READBACK_MISMATCH")
        return {"steps": ["sandbox_configure", "sandbox_config_readback"]}

    def __init__(self, *, identity_inspector: Any = None) -> None:
        # 缺省由同一个真实命令执行器运行固定 PowerShell 计划；离线测试可注入
        # 带 run(command) -> QueryResult 的合成 inspector。接口/输出缺失绝不回退 PID-only。
        self._identity_inspector = identity_inspector

    def _identity_snapshot(self, pids: tuple[int, ...]) -> dict[int, dict[str, Any]] | None:
        try:
            command = sb.process_identity_command(pids)
            if self._identity_inspector is None:
                output = self._run(command)
            else:
                run = getattr(self._identity_inspector, "run", None)
                if not callable(run):
                    return None
                result = run(command)
                if (not isinstance(result, sb.QueryResult)
                        or type(result.returncode) is not int or result.returncode != 0):
                    return None
                output = result.stdout
            return sb.parse_process_identities(output)
        except Exception:
            return None

    def _pid_snapshot(self, spec: sb.SandboxSpec, start: str) -> tuple[str, tuple[int, ...]]:
        try:
            output = self._run(sb.process_list_command(spec, start))
            return output, sb.parse_pid_list(output)
        except HomeIsolationError as exc:
            raise HomeIsolationError(
                "SANDBOX_BROWSER_IDENTITY_UNKNOWN", errors=[exc.code],
                unknowns=["BROWSER_PROCESS_IDENTITY_UNKNOWN", "PROCESS_PID_ENUM_UNKNOWN"],
            ) from exc
        except (TypeError, ValueError) as exc:
            raise HomeIsolationError(
                "SANDBOX_BROWSER_IDENTITY_UNKNOWN",
                unknowns=["BROWSER_PROCESS_IDENTITY_UNKNOWN", "PROCESS_PID_ENUM_UNKNOWN"],
            ) from exc

    def launch(self, *, spec: sb.SandboxSpec, tools: Mapping[str, Any]) -> dict[str, Any]:
        start, _ = self._tools(tools)
        # 启动前基线用于排除 box 内既有进程；新增 PID 的首次身份是启动基线，
        # 第二次独立枚举/身份查询是当前观测。Start.exe 本身不提供新 PID 的创建证据。
        _, before_pids = self._pid_snapshot(spec, start)
        before = set(before_pids)
        self._run(sb.browser_launch_command(spec, start))
        pids: tuple[int, ...] = ()
        output = ""
        for attempt in range(10):
            output, current = self._pid_snapshot(spec, start)
            pids = tuple(pid for pid in current if pid not in before)
            if pids:
                break
            if attempt < 9:
                time.sleep(0.25)
        if not pids:
            raise HomeIsolationError(
                "SANDBOX_BROWSER_IDENTITY_UNKNOWN",
                unknowns=["BROWSER_PROCESS_IDENTITY_UNKNOWN", "PROCESS_PID_ENUM_UNKNOWN"],
            )
        expected_identities = self._identity_snapshot(pids)
        output, _ = self._pid_snapshot(spec, start)
        observed_identities = self._identity_snapshot(pids)
        # 两张表都缺失时不得调用兼容入口：None/None 会触发旧 PID-only 分支。
        confirmed = False if expected_identities is None and observed_identities is None else (
            sb.process_identity_confirmed(
                spec, start, output, pids,
                expected_identities=expected_identities,
                observed_identities=observed_identities,
            )
        )
        if not confirmed:
            identity = sb.process_identity_report(
                spec, start, output, pids, expected_identities, observed_identities,
            )
            raise HomeIsolationError(
                "SANDBOX_BROWSER_IDENTITY_UNKNOWN", errors=list(identity["errors"]),
                unknowns=_unique(["BROWSER_PROCESS_IDENTITY_UNKNOWN"] + list(identity["unknowns"])),
            )
        return {
            "steps": ["browser_launch", "browser_pid_readback", "browser_identity_readback"],
            "pids": list(pids), "identity_mode": "pid_image_start_time",
        }

    def verify_guest_network(self, *, spec: sb.SandboxSpec, tools: Mapping[str, Any],
                             host_exit_ip: str) -> dict[str, Any]:
        """五类来宾出口门禁；宿主结果只作比较，来宾证据必须来自本事务 Start /box。"""
        start, _ = self._tools(tools)
        if sb.normalize_exit_ip(host_exit_ip) is None:
            raise HomeIsolationError(
                "GUEST_NETWORK_VERIFY_FAILED", unknowns=["GUEST_HOST_EXIT_UNKNOWN"],
            )
        steps: list[str] = []
        try:
            active_output = self._run(sb.guest_active_probe_command(spec, start))
        except Exception as exc:
            raise HomeIsolationError(
                "GUEST_NETWORK_VERIFY_FAILED",
                errors=[exc.code if isinstance(exc, HomeIsolationError) else "GUEST_ACTIVE_PROBE_FAILED"],
                unknowns=["GUEST_ACTIVE_PROBE_UNKNOWN"],
            ) from exc
        active = sb.parse_guest_active_probe(active_output, spec, host_exit_ip)
        if active is None:
            raise HomeIsolationError(
                "GUEST_NETWORK_VERIFY_FAILED", unknowns=["GUEST_ACTIVE_OUTPUT_UNKNOWN"],
            )
        if not active["ok"]:
            raise HomeIsolationError(
                "GUEST_NETWORK_VERIFY_FAILED", errors=list(active["errors"]),
                unknowns=list(active["unknowns"]),
            )
        steps.append("guest_exit_active_probe")

        try:
            stopped_output = self._run(sb.guest_proxy_stopped_probe_command(spec, start))
        except Exception as exc:
            raise HomeIsolationError(
                "GUEST_NETWORK_VERIFY_FAILED",
                errors=[exc.code if isinstance(exc, HomeIsolationError) else "GUEST_STOPPED_PROBE_FAILED"],
                unknowns=["GUEST_STOPPED_PROBE_UNKNOWN", "GUEST_PROXY_RECOVERY_UNKNOWN"],
            ) from exc
        stopped = sb.parse_guest_stopped_probe(stopped_output, spec)
        if stopped is None:
            raise HomeIsolationError(
                "GUEST_NETWORK_VERIFY_FAILED",
                unknowns=["GUEST_STOPPED_OUTPUT_UNKNOWN", "GUEST_PROXY_RECOVERY_UNKNOWN"],
            )
        if not stopped["ok"]:
            raise HomeIsolationError(
                "GUEST_NETWORK_VERIFY_FAILED", errors=list(stopped["errors"]),
                unknowns=list(stopped["unknowns"]),
            )
        steps.extend(["guest_proxy_stopped_probe", "guest_proxy_restart_readback"])
        # 进程存活不等于代理路径恢复；进入 isolated 前重新取得完整 active 来宾证据。
        try:
            recovery_output = self._run(sb.guest_active_probe_command(spec, start))
        except Exception as exc:
            raise HomeIsolationError(
                "GUEST_NETWORK_VERIFY_FAILED",
                errors=[exc.code if isinstance(exc, HomeIsolationError) else "GUEST_RECOVERY_PROBE_FAILED"],
                unknowns=["GUEST_RECOVERY_PROBE_UNKNOWN"],
            ) from exc
        recovery = sb.parse_guest_active_probe(recovery_output, spec, host_exit_ip)
        if recovery is None:
            raise HomeIsolationError(
                "GUEST_NETWORK_VERIFY_FAILED", unknowns=["GUEST_RECOVERY_OUTPUT_UNKNOWN"],
            )
        if not recovery["ok"]:
            raise HomeIsolationError(
                "GUEST_NETWORK_VERIFY_FAILED", errors=list(recovery["errors"]),
                unknowns=list(recovery["unknowns"]),
            )
        steps.append("guest_exit_recovery_probe")
        checks = dict(active["checks"])
        checks.update(stopped["checks"])
        return {
            "ok": True, "source": "sandboxie_start", "host_source": "core_apply_live_geo",
            "checks": checks, "steps": steps + ["guest_network_verified"],
            "errors": [], "unknowns": [],
        }

    def cleanup(self, *, spec: sb.SandboxSpec, tools: Mapping[str, Any]) -> dict[str, Any]:
        start, ini = self._tools(tools)
        steps: list[str] = []
        errors: list[str] = []
        unknowns: list[str] = []
        try:
            self._run(sb.terminate_command(spec, start))
            steps.append("sandbox_terminate")
        except Exception:
            errors.append("SANDBOX_TERMINATE_FAILED")
        try:
            output = self._run(sb.process_list_command(spec, start))
            if sb.parse_pid_list(output):
                unknowns.append("SANDBOX_TERMINATE_READBACK_NONEMPTY")
            else:
                steps.append("sandbox_terminate_readback")
        except Exception:
            unknowns.append("SANDBOX_TERMINATE_READBACK_UNKNOWN")

        delete_succeeded = False
        try:
            self._run(sb.delete_contents_command(spec, start))
            steps.append("sandbox_delete_contents")
            delete_succeeded = True
        except Exception:
            errors.append("SANDBOX_DELETE_FAILED")

        # delete_sandbox 可能只完成 phase-1 改名；先由 Sandboxie 展开本事务根，
        # 再独立检查原根和 __Delete_<box>_* 待删除目录，绝不猜测 C:\Sandbox。
        content_root = None
        try:
            content_root = sb.parse_content_root(
                self._run(sb.content_root_query_command(spec, ini)), spec,
            )
            if content_root is None:
                raise ValueError("SANDBOX_CONTENT_ROOT_UNKNOWN")
        except Exception:
            unknowns.append("SANDBOX_CONTENT_ROOT_UNKNOWN")
        content_empty = False
        if content_root is not None:
            try:
                state = sb.parse_content_root_readback(
                    self._run(sb.content_root_readback_command(spec, content_root)),
                )
                if state is None:
                    raise ValueError("SANDBOX_CONTENT_READBACK_UNKNOWN")
                if state["root_present"] or state["pending_count"]:
                    unknowns.append("SANDBOX_CONTENT_RESIDUE_PRESENT")
                else:
                    content_empty = True
                    steps.append("sandbox_delete_readback")
            except Exception:
                unknowns.append("SANDBOX_CONTENT_READBACK_UNKNOWN")

        # 配置节名只取 spec.box_name；移除前后均严格枚举，rc=0 不代替回读。
        config_inventory_known = False
        try:
            sb.box_inventory_contains(self._run(sb.box_inventory_command(ini)), spec.box_name)
            config_inventory_known = True
            steps.append("sandbox_config_inventory")
        except Exception:
            unknowns.append("SANDBOX_CONFIG_INVENTORY_UNKNOWN")
        config_remove_succeeded = False
        try:
            self._run(sb.remove_box_section_command(spec, ini))
            config_remove_succeeded = True
            steps.append("sandbox_config_remove")
        except Exception:
            errors.append("SANDBOX_CONFIG_REMOVE_FAILED")
        config_after_absent = False
        try:
            if sb.box_inventory_contains(self._run(sb.box_inventory_command(ini)), spec.box_name):
                unknowns.append("SANDBOX_CONFIG_SECTION_RESIDUE")
            else:
                config_after_absent = True
                if config_remove_succeeded:
                    steps.append("sandbox_config_remove_readback")
        except Exception:
            unknowns.append("SANDBOX_CONFIG_READBACK_UNKNOWN")

        content_confirmed = delete_succeeded and content_empty
        config_confirmed = config_inventory_known and config_remove_succeeded and config_after_absent
        if not config_confirmed:
            unknowns.append("SANDBOX_CONFIG_REMOVE_UNCONFIRMED")
        # §0.3 第 4 条失败关闭：删除发起、内容根和配置节全部确认前不得摘牌。
        if not (content_confirmed and config_confirmed):
            unknowns.append("SANDBOX_CONTENT_DELETE_UNCONFIRMED")
        return {"steps": steps, "errors": _unique(errors), "unknowns": _unique(unknowns)}


class DryRunLifecycle:
    """明确的内存生命周期 fixture；不执行命令、不创建文件。"""

    def configure(self, *, spec: sb.SandboxSpec, tools: Mapping[str, Any]) -> dict[str, Any]:
        return {"steps": ["dry_sandbox_configure", "dry_sandbox_config_readback"]}

    def launch(self, *, spec: sb.SandboxSpec, tools: Mapping[str, Any]) -> dict[str, Any]:
        return {"steps": ["dry_browser_launch", "dry_browser_pid_readback"], "pids": [4242]}

    def verify_guest_network(self, *, spec: sb.SandboxSpec, tools: Mapping[str, Any],
                             host_exit_ip: str) -> dict[str, Any]:
        return {
            "ok": True, "source": "dry_run_synthetic", "host_source": "dry_run_synthetic",
            "checks": {name: True for name in _GUEST_CHECK_NAMES},
            "steps": ["dry_guest_active_probe", "dry_guest_proxy_stopped_probe",
                      "dry_guest_network_verified"],
            "errors": [], "unknowns": [],
        }

    def cleanup(self, *, spec: sb.SandboxSpec, tools: Mapping[str, Any]) -> dict[str, Any]:
        return {"steps": ["dry_sandbox_terminate", "dry_terminate_readback",
                          "dry_delete_contents", "dry_delete_readback"],
                "errors": [], "unknowns": []}


def _default_lifecycle() -> Any:
    return DryRunLifecycle() if _dry() else SandboxieLifecycle()


def _core_restore() -> dict[str, Any]:
    steps: list[str] = []
    errors: list[str] = []
    unknowns: list[str] = []
    try:
        report = apply_engine.restore()
        steps.extend(str(item) for item in getattr(report, "steps", []))
        if not getattr(report, "ok", False):
            errors.extend(str(item) for item in getattr(report, "errors", []) or ["CORE_RESTORE_FAILED"])
        else:
            steps.append("core_restore")
    except apply_engine.ApplyError:
        # restore() 抛出该稳定异常类型时，均无法确认核心已完整恢复；
        # 不依赖可能被翻译或改写的异常消息文本。
        errors.append("CORE_RESTORE_FAILED")
        unknowns.append("CORE_RESTORE_READBACK_UNKNOWN")
    except Exception:
        errors.append("CORE_RESTORE_FAILED")
    return {"steps": steps, "errors": _unique(errors), "unknowns": _unique(unknowns)}


def _disengage_locked(*, lifecycle: Any = None, expected_tid: str = "",
                      engage_error: str = "") -> dict[str, Any]:
    state = _load_state()
    if not state:
        return _remember(_report("not_delivered", ok=True, note="没有家庭版事务需要恢复"))
    home = state.get("home_isolation")
    if not isinstance(home, dict):
        return _remember(_report("unknown", errors=["HOME_ISOLATION_STATE_MISSING"],
                                 unknowns=["CORE_STATE_OWNERSHIP_UNKNOWN"], recovery_point=True,
                                 recovery_required=True,
                                 note="核心状态不属于本事务，未盲目清理"))
    tid = str(home.get("transaction_id") or "")
    if expected_tid and tid != expected_tid:
        return _remember(_report("unknown", errors=["HOME_TRANSACTION_MISMATCH"],
                                 unknowns=["HOME_STATE_UNKNOWN"], recovery_point=True,
                                 recovery_required=True))
    spec_box = home.get("spec") if isinstance(home.get("spec"), dict) else {}
    box_name = str(spec_box.get("box_name") or "")
    steps = list(home.get("steps") or [])
    # 每次恢复尝试独立判定；上一轮 errors/unknowns 不得污染已成功重试。
    errors: list[str] = []
    unknowns: list[str] = []
    if engage_error:
        home["trigger_error"] = engage_error
    home.update(phase="rolling_back", stage="rollback_started", errors=_unique(errors),
                unknowns=_unique(unknowns), updated_at=_utc_now())
    state["home_isolation"] = home
    state["isolation_active"] = False
    _save_state(state)

    lifecycle = lifecycle or _default_lifecycle()
    try:
        spec = _spec_from_state(home)
        if spec is None:
            steps.append("sandbox_not_created")
        else:
            cleaned = lifecycle.cleanup(spec=spec, tools=home.get("tools") or {})
            steps.extend(str(item) for item in cleaned.get("steps") or [])
            errors.extend(str(item) for item in cleaned.get("errors") or [])
            unknowns.extend(str(item) for item in cleaned.get("unknowns") or [])
    except Exception as exc:
        errors.append(exc.code if isinstance(exc, HomeIsolationError) else "SANDBOX_CLEANUP_FAILED")
        unknowns.append("SANDBOX_CLEANUP_UNKNOWN")

    core_restored = home.get("core_restored") is True
    if not core_restored:
        restored = _core_restore()
        steps.extend(restored["steps"])
        errors.extend(restored["errors"])
        unknowns.extend(restored["unknowns"])
        core_restored = not restored["errors"] and not restored["unknowns"]
    errors = _unique(errors)
    unknowns = _unique(unknowns)

    if not errors and not unknowns and core_restored:
        try:
            if home.get("core_restored") is True:
                _clear_state()
            remaining = _load_state()
            if remaining:
                raise HomeIsolationError("HOME_STATE_CLEAR_FAILED")
        except Exception:
            errors.append("HOME_STATE_CLEAR_FAILED")
            unknowns.append("HOME_STATE_CLEAR_UNKNOWN")

    if not errors and not unknowns:
        return _remember(_report(
            "not_delivered", ok=True, transaction_id=tid, box_name=box_name,
            core_restored=True, steps=steps,
            note="本事务沙箱与核心恢复均已确认；未交付状态",
        ))

    # 核心 restore 可能已删除 apply-state；若沙箱仍未清理，写回原核心快照作为可重试恢复点。
    home.update(
        phase="unknown" if unknowns else "failed", stage="rollback_incomplete",
        core_restored=core_restored, errors=errors, unknowns=unknowns,
        steps=steps, updated_at=_utc_now(),
    )
    state["home_isolation"] = home
    state["isolation_active"] = False
    try:
        _save_state(state)
        recovery_point = True
    except Exception:
        recovery_point = False
        unknowns = _unique(unknowns + ["RECOVERY_POINT_WRITE_UNKNOWN"])
    return _remember(_report(
        "unknown" if unknowns else "failed", ok=False, transaction_id=tid, box_name=box_name,
        recovery_point=recovery_point, recovery_required=True, core_restored=core_restored,
        errors=errors, unknowns=unknowns, steps=steps,
        note="未完全恢复：保留恢复点供重试；不得显示已完全恢复",
    ))


def disengage(*, lifecycle: Any = None) -> dict[str, Any]:
    """逆序清理本事务沙箱再恢复核心；任何失败都继续其它安全撤销。"""
    with _LOCK:
        try:
            return _disengage_locked(lifecycle=lifecycle)
        except HomeIsolationError as exc:
            return _remember(_report("unknown", errors=[exc.code],
                                     unknowns=exc.unknowns or ["HOME_STATE_UNKNOWN"],
                                     recovery_point=True, recovery_required=True,
                                     note="恢复状态无法确认，未执行盲目清理"))
        except Exception:
            return _remember(_report("unknown", errors=["HOME_DISENGAGE_FAILED"],
                                     unknowns=["HOME_STATE_UNKNOWN"], recovery_point=True,
                                     recovery_required=True,
                                     note="恢复异常，恢复点保留；未显示已完全恢复"))


def engage(node: Any, *, deployment_record: Mapping[str, Any] | None = None,
           inspector: Any = None, preflight_fn: Callable[..., Mapping[str, Any]] | None = None,
           lifecycle: Any = None) -> dict[str, Any]:
    """核心九步 → Sandboxie 预检 → 独立配置/启动；失败关闭并整体回滚。

    依赖参数用于离线故障注入。真实调用只传 ``node`` 与人工部署许可记录；
    返回 ok=True 也只表示编排阶段成立，``delivered`` 在真机验收前恒为 False。
    """
    with _LOCK:
        transaction_id = str(uuid.uuid4())
        entry: dict[str, Any] | None = None
        core_started = False
        lifecycle = lifecycle or _default_lifecycle()
        try:
            existing = _load_state()
            if existing:
                raise HomeIsolationError("ACTIVE_OR_LEGACY_STATE_REQUIRES_RESTORE")
            core_started = True
            core_report = apply_engine.apply(node)
            if not getattr(core_report, "ok", False):
                raise HomeIsolationError("CORE_APPLY_FAILED")
            entry = _new_entry(transaction_id)
            _put_entry(entry)

            inspect = preflight_fn or sb.preflight
            preflight = inspect(inspector, deployment_record=deployment_record)
            if not isinstance(preflight, Mapping):
                raise HomeIsolationError("SANDBOX_PREFLIGHT_INVALID")
            preflight_errors = [str(item) for item in preflight.get("errors") or []]
            if (preflight.get("ok") is not True or preflight_errors
                    or (not _dry() and preflight.get("dry_run") is not False)):
                raise HomeIsolationError("SANDBOX_PREFLIGHT_FAILED",
                                         errors=preflight_errors or ["SANDBOX_PREFLIGHT_FAILED"])
            spec = _build_spec(transaction_id, preflight)
            spec_errors = sb.validate_spec(spec)
            if spec_errors:
                raise HomeIsolationError("SANDBOX_SPEC_INVALID", errors=spec_errors)
            tools = _tools_from_preflight(preflight)
            entry.update(spec=asdict(spec), tools=tools, stage="sandbox_preflight_passed")
            _put_entry(entry)

            configured = lifecycle.configure(spec=spec, tools=tools)
            entry = _update_entry(transaction_id, sandbox_configured=True,
                                  stage="sandbox_configured",
                                  steps=list(entry["steps"]) + list(configured.get("steps") or []))
            launched = lifecycle.launch(spec=spec, tools=tools)
            pids = launched.get("pids") or []
            if not pids:
                raise HomeIsolationError("BROWSER_PROCESS_IDENTITY_UNKNOWN",
                                         unknowns=["BROWSER_PROCESS_IDENTITY_UNKNOWN"])
            entry = _update_entry(
                transaction_id, stage="guest_network_verifying",
                browser_launched=True, browser_pids=[int(pid) for pid in pids],
                steps=list(entry["steps"]) + list(launched.get("steps") or []),
            )
            verify = getattr(lifecycle, "verify_guest_network", None)
            if not callable(verify):
                raise HomeIsolationError(
                    "GUEST_NETWORK_VERIFY_UNAVAILABLE", unknowns=["GUEST_NETWORK_VERIFY_UNAVAILABLE"],
                )
            verified = verify(
                spec=spec, tools=tools, host_exit_ip=str(getattr(core_report, "ip", "") or ""),
            )
            expected_source = "dry_run_synthetic" if _dry() else "sandboxie_start"
            expected_host = "dry_run_synthetic" if _dry() else "core_apply_live_geo"
            checks = verified.get("checks") if isinstance(verified, Mapping) else None
            if (not isinstance(verified, Mapping) or verified.get("ok") is not True
                    or verified.get("source") != expected_source
                    or verified.get("host_source") != expected_host
                    or verified.get("errors") or verified.get("unknowns")
                    or not isinstance(checks, Mapping) or set(checks) != set(_GUEST_CHECK_NAMES)
                    or any(checks.get(name) is not True for name in _GUEST_CHECK_NAMES)):
                raise HomeIsolationError(
                    "GUEST_NETWORK_REPORT_INVALID", unknowns=["GUEST_NETWORK_REPORT_INVALID"],
                )
            _update_entry(
                transaction_id, phase="isolated", stage="orchestration_isolated",
                guest_network_verified=True, guest_network_source=expected_source,
                guest_host_source=expected_host, guest_network_checks=dict(checks),
                steps=list(entry["steps"]) + list(verified.get("steps") or []),
                errors=[], unknowns=[],
            )
            result = status()
            result.update(ok=True, delivered=False,
                          note=("dry-run：外层事务与状态机完成，未执行真实沙箱/系统写入；功能未交付"
                                if _dry() else "外层编排完成；Windows 真机矩阵未验收，功能未交付"))
            return _remember(result)
        except Exception as exc:
            code = exc.code if isinstance(exc, HomeIsolationError) else "HOME_ENGAGE_FAILED"
            injected_errors = list(exc.errors) if isinstance(exc, HomeIsolationError) else []
            injected_unknowns = list(exc.unknowns) if isinstance(exc, HomeIsolationError) else []
            if entry is None:
                # 核心自身失败或首个 home 状态写入失败：不虚构 Sandboxie 所有权，仅尽力恢复核心。
                rollback = {"steps": [], "errors": [], "unknowns": []}
                try:
                    if core_started and _load_state():
                        rollback = _core_restore()
                except Exception:
                    rollback["unknowns"].append("CORE_ROLLBACK_UNKNOWN")
                errors = _unique([code] + injected_errors + rollback["errors"])
                unknowns = _unique(injected_unknowns + rollback["unknowns"])
                try:
                    recovery = bool(_load_state())
                except Exception:
                    recovery = True
                    unknowns = _unique(unknowns + ["HOME_STATE_UNKNOWN"])
                return _remember(_report(
                    "unknown" if unknowns else "failed", transaction_id=transaction_id,
                    recovery_point=recovery, recovery_required=recovery,
                    core_restored=not recovery, errors=errors, unknowns=unknowns,
                    steps=list(rollback["steps"]), note="核心应用失败，家庭版未交付",
                ))
            rollback = _disengage_locked(lifecycle=lifecycle, expected_tid=transaction_id,
                                         engage_error=code)
            errors = _unique([code] + injected_errors + list(rollback.get("errors") or []))
            unknowns = _unique(injected_unknowns + list(rollback.get("unknowns") or []))
            recovery = bool(rollback.get("recovery_required"))
            result = _report(
                "unknown" if unknowns else "failed", transaction_id=transaction_id,
                box_name=str(rollback.get("box_name") or ""),
                recovery_point=bool(rollback.get("recovery_point")), recovery_required=recovery,
                core_restored=bool(rollback.get("core_restored")), errors=errors,
                unknowns=unknowns, steps=list(rollback.get("steps") or []),
                note=("预检/沙箱阶段失败，核心已回滚；家庭版未交付" if not recovery else
                      "预检/沙箱阶段失败且整体回滚未完全确认；保留恢复点，家庭版未交付"),
            )
            return _remember(result)


def _selftest() -> int:
    """最小入口自检；完整故障矩阵在 results/evidence 对应任务脚本。"""
    previous = os.environ.get("USENV_DRY_RUN")
    os.environ["USENV_DRY_RUN"] = "1"
    try:
        report = status()
        assert report["phase"] in _PHASE_LABELS and report["delivered"] is False
        assert callable(engage) and callable(disengage) and callable(status)
        print("home_isolation 接口/只读状态自检通过；完整故障注入见任务证据")
        return 0
    finally:
        if previous is None:
            os.environ.pop("USENV_DRY_RUN", None)
        else:
            os.environ["USENV_DRY_RUN"] = previous


if __name__ == "__main__":
    raise SystemExit(_selftest())
