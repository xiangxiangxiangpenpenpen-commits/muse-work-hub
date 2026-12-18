"""独立 Edge / Chrome 浏览器档案（v0.3）。

只管理本模块创建的档案，不复制日常 cookies、缓存、扩展或登录态。
真实 restore 通过改名停用档案，保留全部浏览数据；不会删除用户目录。
非 Windows 或 USENV_DRY_RUN=1 使用进程内临时目录，退出后自动清理。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


STATE_VERSION = 1
PROFILE_NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z", re.ASCII)
EXTENSION_RE = re.compile(r"[a-p]{32}\Z", re.ASCII)
MARKER_NAME = ".usenv-owner.json"
_DRY_BACKEND: "ProfileBackend | None" = None


@dataclass
class BrowserProfile:
    browser: str
    profile_name: str = "UsEnv-US"
    language: str = "en-US"
    extensions: list[str] = field(default_factory=list)


@dataclass
class ProfileReport:
    ok: bool
    dry_run: bool
    profile_path: str
    errors: list[str] = field(default_factory=list)
    note: str = ""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _dry_forced() -> bool:
    return os.environ.get("USENV_DRY_RUN", "").casefold() in {"1", "true", "yes"}


def _json_bytes(value: dict[str, Any]) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _write_new_json(path: Path, value: dict[str, Any]) -> None:
    """独占创建并 fsync；崩溃留下不完整文件时后续校验会失败关闭。"""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(_json_bytes(value))
            handle.flush()
            os.fsync(handle.fileno())
    except Exception:
        try:
            path.unlink()
        except OSError:
            pass
        raise


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(_json_bytes(value))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("JSON root must be an object")
    return value


def _validate_spec(spec: BrowserProfile) -> list[str]:
    errors: list[str] = []
    if not isinstance(spec, BrowserProfile):
        return ["PROFILE_SPEC_INVALID"]
    if spec.browser not in {"edge", "chrome"}:
        errors.append("BROWSER_UNSUPPORTED")
    if not isinstance(spec.profile_name, str) or not PROFILE_NAME_RE.fullmatch(spec.profile_name):
        errors.append("PROFILE_NAME_INVALID")
    if spec.language != "en-US":
        errors.append("PROFILE_LANGUAGE_UNSUPPORTED")
    if not isinstance(spec.extensions, list) or any(
            not isinstance(item, str) or not EXTENSION_RE.fullmatch(item) for item in spec.extensions):
        errors.append("EXTENSION_ID_INVALID")
    elif spec.extensions:
        # 不静默访问扩展商店或改写浏览器外部扩展配置。
        errors.append("EXTENSION_INSTALL_UNSUPPORTED")
    if isinstance(spec.extensions, list) and len(spec.extensions) != len(set(spec.extensions)):
        errors.append("EXTENSION_DUPLICATE")
    return list(dict.fromkeys(errors))


class ProfileBackend:
    """文件后端；测试和 dry-run 把根目录重定向到临时目录。"""

    def __init__(self, local_app_data: Path, state_dir: Path, *, dry_run: bool,
                 browser_available: bool | None = None):
        self.local_app_data = local_app_data
        self.state_dir = state_dir
        self.dry_run = dry_run
        self._browser_available = browser_available
        self.fail_state_write = False

    def profile_parent(self, browser: str) -> Path:
        if self.dry_run:
            return self.local_app_data / browser / "User Data"
        relative = ("Microsoft/Edge/User Data" if browser == "edge"
                    else "Google/Chrome/User Data")
        return self.local_app_data / relative

    def profile_path(self, browser: str, name: str) -> Path:
        return self.profile_parent(browser) / name

    def state_path(self, browser: str, name: str) -> Path:
        return self.state_dir / f"{browser}.{name}.json"

    def browser_available(self, browser: str) -> bool:
        if self._browser_available is not None:
            return self._browser_available
        if self.dry_run:
            return True
        names = ("msedge.exe",) if browser == "edge" else ("chrome.exe",)
        if any(shutil.which(name) for name in names):
            return True
        if browser == "edge":
            candidates = [
                self.local_app_data / "Microsoft/Edge/Application/msedge.exe",
                Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)"))
                / "Microsoft/Edge/Application/msedge.exe",
                Path(os.environ.get("PROGRAMFILES", "C:/Program Files"))
                / "Microsoft/Edge/Application/msedge.exe",
            ]
        else:
            candidates = [
                self.local_app_data / "Google/Chrome/Application/chrome.exe",
                Path(os.environ.get("PROGRAMFILES", "C:/Program Files"))
                / "Google/Chrome/Application/chrome.exe",
                Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)"))
                / "Google/Chrome/Application/chrome.exe",
            ]
        return any(path.is_file() for path in candidates)

    def load_state(self, browser: str, name: str) -> dict[str, Any] | None:
        path = self.state_path(browser, name)
        if not path.exists():
            return None
        state = _read_json(path)
        expected = {
            "schema_version", "browser", "profile_name", "language", "extensions",
            "state", "profile_path", "disabled_path", "created_at", "updated_at",
            "preferences_sha256",
        }
        if set(state) != expected or state["schema_version"] != STATE_VERSION:
            raise ValueError("profile state schema")
        if state["browser"] != browser or state["profile_name"] != name:
            raise ValueError("profile state identity")
        if state["language"] != "en-US" or state["extensions"] != []:
            raise ValueError("profile state capability")
        if state["state"] not in {"active", "disabled"}:
            raise ValueError("profile state value")
        if not all(isinstance(state[key], str) for key in
                   ("profile_path", "disabled_path", "created_at", "updated_at", "preferences_sha256")):
            raise ValueError("profile state types")
        parent = self.profile_parent(browser).resolve()
        active = Path(state["profile_path"])
        if active.parent.resolve() != parent or active.name != name:
            raise ValueError("profile active path ownership")
        if state["disabled_path"]:
            disabled = Path(state["disabled_path"])
            if disabled.parent.resolve() != parent or not disabled.name.startswith(name + ".usenv-disabled-"):
                raise ValueError("profile disabled path ownership")
        if state["state"] == "active" and state["disabled_path"]:
            raise ValueError("profile active disabled path")
        if state["state"] == "disabled" and not state["disabled_path"]:
            raise ValueError("profile disabled path missing")
        return state

    def write_state(self, browser: str, name: str, state: dict[str, Any]) -> None:
        if self.fail_state_write:
            raise OSError("injected state write failure")
        _atomic_json(self.state_path(browser, name), state)

    def find_states(self, name: str) -> list[tuple[str, dict[str, Any]]]:
        found: list[tuple[str, dict[str, Any]]] = []
        if not self.state_dir.exists():
            return found
        for browser in ("edge", "chrome"):
            path = self.state_path(browser, name)
            if path.is_file():
                state = self.load_state(browser, name)
                if state is not None:
                    found.append((browser, state))
        return found


def _default_backend() -> ProfileBackend:
    global _DRY_BACKEND
    if os.name == "nt" and not _dry_forced():
        value = os.environ.get("LOCALAPPDATA", "")
        if not value:
            raise OSError("LOCALAPPDATA missing")
        local = Path(value)
        return ProfileBackend(local, local / "UsEnv" / "browser-profiles", dry_run=False)
    if _DRY_BACKEND is None:
        temporary = tempfile.TemporaryDirectory(prefix="usenv-browser-dry-run-")
        root = Path(temporary.name)
        backend = ProfileBackend(root / "profiles", root / "state", dry_run=True)
        backend._temporary = temporary  # 生命周期与进程内后端一致。
        _DRY_BACKEND = backend
    return _DRY_BACKEND


def _marker(spec: BrowserProfile, created_at: str) -> dict[str, Any]:
    return {
        "schema_version": STATE_VERSION,
        "browser": spec.browser,
        "profile_name": spec.profile_name,
        "created_at": created_at,
    }


def _preferences() -> dict[str, Any]:
    # 内容语言 + WebRTC 防真实 IP 泄漏 + 禁止地理定位/通知弹窗，提升独立档案隔离度。
    return {
        "intl": {"accept_languages": "en-US,en"},
        "webrtc": {
            "ip_handling_policy": "disable_non_proxied_udp",
            "multiple_routes_enabled": False,
        },
        "profile": {
            "default_content_setting_values": {
                "geolocation": 2,
                "notifications": 2,
            }
        },
    }


def _verify_profile(spec: BrowserProfile, path: Path, state: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not path.is_dir():
        return ["PROFILE_DIRECTORY_MISSING"]
    try:
        marker = _read_json(path / MARKER_NAME)
        if marker != _marker(spec, state["created_at"]):
            errors.append("PROFILE_OWNER_MISMATCH")
    except (OSError, ValueError, json.JSONDecodeError):
        errors.append("PROFILE_OWNER_UNKNOWN")
    try:
        raw = (path / "Preferences").read_bytes()
        # 浏览器正常运行会改写 Preferences；初始哈希仅作创建审计，不能据此判篡改。
        preferences = json.loads(raw.decode("utf-8"))
        if preferences.get("intl", {}).get("accept_languages") != "en-US,en":
            errors.append("PROFILE_LANGUAGE_MISMATCH")
    except (OSError, ValueError, json.JSONDecodeError, AttributeError):
        errors.append("PROFILE_PREFERENCES_UNKNOWN")
    return list(dict.fromkeys(errors))


def _new_state(spec: BrowserProfile, path: Path, created_at: str,
               preferences_sha256: str) -> dict[str, Any]:
    return {
        "schema_version": STATE_VERSION,
        "browser": spec.browser,
        "profile_name": spec.profile_name,
        "language": spec.language,
        "extensions": [],
        "state": "active",
        "profile_path": str(path),
        "disabled_path": "",
        "created_at": created_at,
        "updated_at": created_at,
        "preferences_sha256": preferences_sha256,
    }


def _cleanup_new_profile(path: Path) -> bool:
    """只清理本轮新建且可证明为本模块新建的空档案；出现额外数据则保留。"""
    if not path.exists():
        return True
    try:
        for name in (MARKER_NAME, "Preferences"):
            item = path / name
            if item.is_file():
                item.unlink()
        path.rmdir()
        return True
    except OSError:
        return False


def _report(backend: ProfileBackend, path: Path | str, errors: list[str], note: str,
            *, ok: bool | None = None) -> ProfileReport:
    dry_note = "dry-run：仅临时目录模型，未修改真实浏览器档案；" if backend.dry_run else ""
    return ProfileReport(
        ok=(not errors if ok is None else ok and not errors),
        dry_run=backend.dry_run,
        profile_path=str(path),
        errors=list(dict.fromkeys(errors)),
        note=dry_note + note,
    )


def apply(spec: BrowserProfile, backend: ProfileBackend | None = None) -> ProfileReport:
    errors = _validate_spec(spec)
    if backend is None:
        try:
            backend = _default_backend()
        except OSError:
            return ProfileReport(False, False, "", ["PROFILE_BACKEND_UNAVAILABLE"], "无法定位用户状态目录")
    if errors:
        return _report(backend, "", errors, "输入校验失败，未创建档案")
    path = backend.profile_path(spec.browser, spec.profile_name)
    if not backend.browser_available(spec.browser):
        return _report(backend, path, ["BROWSER_NOT_INSTALLED"], "未找到浏览器可执行文件")
    try:
        state = backend.load_state(spec.browser, spec.profile_name)
    except (OSError, ValueError, json.JSONDecodeError):
        return _report(backend, path, ["PROFILE_STATE_INVALID"], "状态损坏或归属不符，拒绝接管")

    if state is not None and state["state"] == "active":
        verify = _verify_profile(spec, path, state)
        return _report(backend, path, verify, "档案已处于 active；幂等回读" if not verify else "active 状态回读失败")

    if state is not None:
        disabled = Path(state["disabled_path"])
        if path.exists():
            return _report(backend, path, ["PROFILE_ALREADY_EXISTS"], "启用目标已存在，拒绝覆盖")
        verify = _verify_profile(spec, disabled, state)
        if verify:
            return _report(backend, disabled, verify, "停用档案回读失败，未启用")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            disabled.rename(path)
            restored = dict(state, state="active", disabled_path="", updated_at=_utc_now())
            backend.write_state(spec.browser, spec.profile_name, restored)
        except OSError:
            if path.exists() and not disabled.exists():
                try:
                    path.rename(disabled)
                except OSError:
                    return _report(backend, path, ["PROFILE_ENABLE_FAILED", "PROFILE_ROLLBACK_INCOMPLETE"],
                                   "状态写入失败且目录改名回滚未完成")
            return _report(backend, disabled, ["PROFILE_ENABLE_FAILED"], "停用档案启用失败，原状态保留")
        return _report(backend, path, [], "已重新启用本模块档案，浏览数据保留；用浏览器 --profile-directory=" + spec.profile_name + " 启动")

    if path.exists():
        return _report(backend, path, ["PROFILE_ALREADY_EXISTS"], "目录已存在且无本模块状态，拒绝接管")
    created_at = _utc_now()
    preferences = _json_bytes(_preferences())
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.mkdir(mode=0o700, exist_ok=False)
        _write_new_json(path / "Preferences", _preferences())
        _write_new_json(path / MARKER_NAME, _marker(spec, created_at))
        state = _new_state(spec, path, created_at, hashlib.sha256(preferences).hexdigest())
        backend.write_state(spec.browser, spec.profile_name, state)
    except (OSError, ValueError):
        complete = _cleanup_new_profile(path)
        errors = ["PROFILE_CREATE_FAILED"]
        if not complete:
            errors.append("PROFILE_ROLLBACK_INCOMPLETE")
        return _report(backend, path, errors, "创建失败；仅清理本轮新建文件")
    return _report(backend, path, [], "独立档案已创建；未复制 cookies/cache/登录态，语言仅指内容语言；用浏览器 --profile-directory=" + spec.profile_name + " 启动")


def _select_state(backend: ProfileBackend, profile_name: str,
                  browser: str | None) -> tuple[str, dict[str, Any]] | tuple[None, None]:
    if browser is not None:
        state = backend.load_state(browser, profile_name)
        return (browser, state) if state is not None else (None, None)
    states = backend.find_states(profile_name)
    if len(states) > 1:
        raise ValueError("PROFILE_BROWSER_AMBIGUOUS")
    return states[0] if states else (None, None)


def restore(profile_name: str, browser: str | None = None,
            backend: ProfileBackend | None = None) -> ProfileReport:
    if not isinstance(profile_name, str) or not PROFILE_NAME_RE.fullmatch(profile_name):
        return ProfileReport(False, bool(backend and backend.dry_run), "", ["PROFILE_NAME_INVALID"], "输入校验失败")
    if browser is not None and browser not in {"edge", "chrome"}:
        return ProfileReport(False, bool(backend and backend.dry_run), "", ["BROWSER_UNSUPPORTED"], "输入校验失败")
    try:
        backend = backend or _default_backend()
        selected_browser, state = _select_state(backend, profile_name, browser)
    except ValueError as exc:
        code = "PROFILE_BROWSER_AMBIGUOUS" if str(exc) == "PROFILE_BROWSER_AMBIGUOUS" else "PROFILE_STATE_INVALID"
        return _report(backend, "", [code], "状态无法安全解析")
    except (OSError, json.JSONDecodeError):
        return _report(backend, "", ["PROFILE_STATE_INVALID"], "状态无法安全解析")
    if state is None or selected_browser is None:
        return _report(backend, "", ["PROFILE_NOT_FOUND"], "没有本模块管理的档案")
    spec = BrowserProfile(selected_browser, profile_name)
    if state["state"] == "disabled":
        disabled = Path(state["disabled_path"])
        verify = _verify_profile(spec, disabled, state)
        return _report(backend, disabled, verify, "档案已停用；数据保留" if not verify else "停用档案回读失败")
    path = Path(state["profile_path"])
    verify = _verify_profile(spec, path, state)
    if verify:
        return _report(backend, path, verify, "active 档案身份无法确认，拒绝停用")
    disabled = path.with_name(path.name + ".usenv-disabled-" + uuid.uuid4().hex[:12])
    try:
        path.rename(disabled)
        updated = dict(state, state="disabled", disabled_path=str(disabled), updated_at=_utc_now())
        backend.write_state(selected_browser, profile_name, updated)
    except OSError:
        if disabled.exists() and not path.exists():
            try:
                disabled.rename(path)
            except OSError:
                return _report(backend, disabled, ["PROFILE_DISABLE_FAILED", "PROFILE_ROLLBACK_INCOMPLETE"],
                               "停用后的状态写入失败，目录回滚未完成")
        return _report(backend, path, ["PROFILE_DISABLE_FAILED"], "停用失败；请关闭正在使用该档案的浏览器后重试")
    return _report(backend, disabled, [], "档案已改名停用；未删除任何浏览数据")


def status(profile_name: str, browser: str | None = None,
           backend: ProfileBackend | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "ok": False, "dry_run": False, "browser": browser, "profile_name": profile_name,
        "state": "UNKNOWN", "profile_path": "", "language": "UNKNOWN",
        "extensions": [], "errors": [],
    }
    if not isinstance(profile_name, str) or not PROFILE_NAME_RE.fullmatch(profile_name):
        result["errors"] = ["PROFILE_NAME_INVALID"]
        return result
    if browser is not None and browser not in {"edge", "chrome"}:
        result["errors"] = ["BROWSER_UNSUPPORTED"]
        return result
    try:
        backend = backend or _default_backend()
        result["dry_run"] = backend.dry_run
        selected_browser, state = _select_state(backend, profile_name, browser)
    except ValueError as exc:
        result["errors"] = ["PROFILE_BROWSER_AMBIGUOUS" if str(exc) == "PROFILE_BROWSER_AMBIGUOUS"
                            else "PROFILE_STATE_INVALID"]
        return result
    except (OSError, json.JSONDecodeError):
        result["errors"] = ["PROFILE_STATE_INVALID"]
        return result
    if state is None or selected_browser is None:
        result.update(state="NOT_FOUND", errors=["PROFILE_NOT_FOUND"])
        return result
    spec = BrowserProfile(selected_browser, profile_name)
    result["browser"] = selected_browser
    result["state"] = state["state"].upper()
    result["language"] = state["language"]
    path = Path(state["profile_path"] if state["state"] == "active" else state["disabled_path"])
    result["profile_path"] = str(path)
    result["errors"] = _verify_profile(spec, path, state)
    result["ok"] = not result["errors"]
    return result


def find_browser_executable(browser: str) -> Path | None:
    """在常见 Windows 安装路径查找 Chrome / Edge 可执行文件。"""
    if os.name != "nt":
        return None
    program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
    program_files_x86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    candidates = {
        "chrome": [
            Path(program_files) / "Google" / "Chrome" / "Application" / "chrome.exe",
            Path(program_files_x86) / "Google" / "Chrome" / "Application" / "chrome.exe",
            Path(local_app_data) / "Google" / "Chrome" / "Application" / "chrome.exe",
        ],
        "edge": [
            Path(program_files_x86) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            Path(program_files) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            Path(local_app_data) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        ],
    }.get(browser, [])
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def launch(profile_name: str = "UsEnv-US", browser: str | None = None,
           url: str = "", backend: ProfileBackend | None = None) -> ProfileReport:
    """以独立 user-data-dir 启动干净隔离浏览器（不混入日常 cookies/扩展）。"""
    import subprocess
    backend = backend or _default_backend()
    if not isinstance(profile_name, str) or not PROFILE_NAME_RE.fullmatch(profile_name):
        return _report(backend, "", ["PROFILE_NAME_INVALID"], "档案名不合法")
    selected_browser = browser or "chrome"
    if selected_browser not in {"edge", "chrome"}:
        return _report(backend, "", ["BROWSER_UNSUPPORTED"], "仅支持 edge 或 chrome")
    rep = apply(BrowserProfile(browser=selected_browser, profile_name=profile_name), backend=backend)
    if not rep.ok:
        return rep
    if backend.dry_run or os.name != "nt":
        return ProfileReport(ok=True, dry_run=True, profile_path=rep.profile_path,
                             note=f"dry-run：已准备独立档案 {rep.profile_path}，未启动真实浏览器")
    exe = find_browser_executable(selected_browser)
    if exe is None:
        return _report(backend, rep.profile_path, ["BROWSER_EXECUTABLE_NOT_FOUND"],
                       f"未找到 {selected_browser} 可执行文件，请确认已安装")
    cmd = [
        str(exe),
        f"--user-data-dir={rep.profile_path}",
        "--lang=en-US",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-sync",
    ]
    if url:
        cmd.append(url)
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return ProfileReport(ok=True, dry_run=False, profile_path=rep.profile_path,
                         note=f"已启动隔离浏览器（{selected_browser} / {profile_name}）")


def _selftest() -> int:
    with tempfile.TemporaryDirectory(prefix="usenv-profile-test-") as temporary:
        root = Path(temporary)
        backend = ProfileBackend(root / "profiles", root / "state", dry_run=True)
        spec = BrowserProfile("edge")
        for bad in (BrowserProfile("firefox"), BrowserProfile("edge", "../bad"),
                    BrowserProfile("edge", language="zh-CN"),
                    BrowserProfile("edge", extensions=["a" * 32])):
            assert not apply(bad, backend).ok
        print("[1/10] OK 浏览器、名称、语言与扩展能力失败关闭")

        created = apply(spec, backend)
        assert created.ok and created.dry_run
        path = Path(created.profile_path)
        assert (path / "Preferences").is_file() and (path / MARKER_NAME).is_file()
        assert not (path / "Cookies").exists()
        assert status(spec.profile_name, "edge", backend)["state"] == "ACTIVE"
        print("[2/10] OK 新建独立档案、owner marker、en-US 内容语言与状态回读")

        preferences_path = path / "Preferences"
        preferences = json.loads(preferences_path.read_text(encoding="utf-8"))
        preferences["browser"] = {"show_home_button": True}  # 模拟浏览器正常写入其它设置。
        preferences_path.write_text(json.dumps(preferences), encoding="utf-8")
        again = apply(spec, backend)
        assert again.ok and "active" in again.note
        assert json.loads(preferences_path.read_text(encoding="utf-8"))["browser"]["show_home_button"] is True
        print("[3/10] OK 浏览器正常改写其它 Preferences 后幂等 apply，不清空用户设置")

        private = path / "DoNotDelete.txt"
        private.write_text("keep", encoding="utf-8")
        disabled = restore(spec.profile_name, "edge", backend)
        assert disabled.ok and not path.exists() and Path(disabled.profile_path).is_dir()
        assert (Path(disabled.profile_path) / private.name).read_text(encoding="utf-8") == "keep"
        assert status(spec.profile_name, "edge", backend)["state"] == "DISABLED"
        print("[4/10] OK restore 改名停用且浏览数据原样保留")

        enabled = apply(spec, backend)
        assert enabled.ok and path.is_dir() and private.read_text(encoding="utf-8") == "keep"
        print("[5/10] OK 停用档案可重新启用，不重建或清空数据")

        conflict_spec = BrowserProfile("chrome", "Existing")
        conflict_path = backend.profile_path("chrome", "Existing")
        conflict_path.mkdir(parents=True)
        conflict = apply(conflict_spec, backend)
        assert conflict.errors == ["PROFILE_ALREADY_EXISTS"]
        print("[6/10] OK 无 owner 状态的既有目录拒绝接管")

        backend.state_dir.mkdir(parents=True, exist_ok=True)
        backend.state_path("chrome", "Broken").write_text("{broken", encoding="utf-8")
        broken = apply(BrowserProfile("chrome", "Broken"), backend)
        assert broken.errors == ["PROFILE_STATE_INVALID"]
        print("[7/10] OK 损坏状态失败关闭，不执行目录改名")

        unavailable = ProfileBackend(root / "other", root / "other-state", dry_run=False,
                                     browser_available=False)
        missing = apply(BrowserProfile("chrome"), unavailable)
        assert missing.errors == ["BROWSER_NOT_INSTALLED"] and not missing.dry_run
        print("[8/10] OK 真实模式未安装浏览器明确报错，不创建伪档案")

        failing_spec = BrowserProfile("edge", "Failure")
        backend.fail_state_write = True
        failed = apply(failing_spec, backend)
        backend.fail_state_write = False
        assert failed.errors == ["PROFILE_CREATE_FAILED"]
        assert not backend.profile_path("edge", "Failure").exists()
        print("[9/10] OK 状态写入故障清理本轮新文件，无半成品 active 状态")

        global _DRY_BACKEND
        previous = _DRY_BACKEND
        previous_dry = os.environ.get("USENV_DRY_RUN")
        os.environ["USENV_DRY_RUN"] = "1"
        try:
            _DRY_BACKEND = None
            dry_backend = _default_backend()
            assert dry_backend.dry_run and str(root) not in str(dry_backend.local_app_data)
            dry_created = apply(BrowserProfile("chrome"), dry_backend)
            assert dry_created.ok and dry_created.dry_run
            assert Path(dry_created.profile_path).is_relative_to(dry_backend.local_app_data)
        finally:
            _DRY_BACKEND = previous
            if previous_dry is None:
                os.environ.pop("USENV_DRY_RUN", None)
            else:
                os.environ["USENV_DRY_RUN"] = previous_dry
        print("[10/10] OK 默认后端强制 dry-run 使用进程内临时目录，零真实档案/系统修改")
    print("=== browser_profile 自测通过 10/10（临时目录；未启动浏览器/联网/修改真实档案）===")
    return 0


if __name__ == "__main__":
    raise SystemExit(_selftest())
