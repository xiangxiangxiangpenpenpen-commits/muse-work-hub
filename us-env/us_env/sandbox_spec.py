"""Windows Sandbox 规格校验与 ``.wsb`` 离线生成。

本模块只校验数据并写 XML 文件，不启动 Sandbox、不调用进程/PowerShell、
不访问网络，也不验证真实代理路径。``networking=True`` 仅表示申请联网；
调用方必须显式传入后续 preflight 得到的 ``proxy_path="VERIFIED"``，否则
生成失败关闭。显式标记只是后续片之间的接口，不是本模块的代理验证结果。

真实默认状态根目录为 ``%LOCALAPPDATA%/UsEnv``；测试可用 ``USENV_STATE_DIR``
或 ``state_dir`` 重定向。会话文件为 ``round3/<transaction-id>/session.wsb``。
"""

from __future__ import annotations

import ctypes
import errno
import hashlib
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field, fields
from pathlib import Path
from xml.sax.saxutils import escape


_NAME_RE = re.compile(r"[A-Za-z0-9_-]{1,64}\Z", re.ASCII)
_TRANSACTION_RE = _NAME_RE
_DRIVE_ABSOLUTE_RE = re.compile(r"[A-Za-z]:[\\/](.+)\Z", re.DOTALL)
_EXECUTABLE_WITH_ARGUMENT_RE = re.compile(r"\.(?:exe|com|bat|cmd|msi|ps1)(?=\s)", re.IGNORECASE)
_OPTION_ARGUMENT_RE = re.compile(r"\s+[-/]\S")
_SHELL_META = frozenset("&|<>^;$`'\"*?")
_PROTECTED_COMPONENTS = frozenset({
    "windows", "program files", "program files (x86)", "programdata",
    "desktop", "documents", "downloads", "pictures", "videos", "music",
    "桌面", "文档", "下载", "图片", "视频", "音乐",
    "cookies", "cookie", "history", "login data", "web data", "sync data",
    "local storage", "session storage", "sessions", "indexeddb", "user data",
    ".mozilla", ".thunderbird", "google-chrome", "microsoft-edge", "brave-browser",
})
_PROXY_STATES = frozenset({"VERIFIED", "INVALID", "UNKNOWN"})


class SandboxError(Exception):
    """带稳定错误码且不主动回显完整路径的离线 Sandbox 错误。"""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(f"{code}: {message}")


class SandboxSpecError(SandboxError):
    """SandboxSpec 或事务标识校验失败。"""


class WsbGenerationError(SandboxError):
    """WSB 生成、回读或无覆盖发布失败。"""


@dataclass
class SandboxSpec:
    name: str
    executable: str
    mapped_folders: list[str] = field(default_factory=list)
    networking: bool = True


@dataclass
class SandboxReport:
    """第三轮生命周期报告契约；本离线生成片不伪造生命周期结果。"""

    ok: bool
    dry_run: bool
    sandbox_id: str = ""
    errors: list[str] = field(default_factory=list)
    note: str = (
        "phase=spec;guest_executable_state=UNKNOWN;network_state=UNKNOWN;"
        "rollback_state=NOT_STARTED"
    )


def _xml_character_error(value: str) -> bool:
    for char in value:
        point = ord(char)
        if point in (0x9, 0xA, 0xD):
            continue
        if not (0x20 <= point <= 0xD7FF or 0xE000 <= point <= 0xFFFD or
                0x10000 <= point <= 0x10FFFF):
            return True
    return False


def _validate_name(value: object) -> str:
    if not isinstance(value, str):
        raise SandboxSpecError("NAME_NOT_STRING", "name 必须是字符串")
    normalized = value.strip()
    if not normalized:
        raise SandboxSpecError("NAME_EMPTY", "name trim 后不能为空")
    if len(normalized) > 64:
        raise SandboxSpecError("NAME_TOO_LONG", "name trim 后最多 64 字符")
    if not _NAME_RE.fullmatch(normalized):
        raise SandboxSpecError("NAME_INVALID_CHARACTER", "name 仅允许 ASCII 字母、数字、-、_")
    return normalized


def _validate_executable(value: object) -> str:
    if not isinstance(value, str):
        raise SandboxSpecError("EXECUTABLE_NOT_STRING", "executable 必须是字符串")
    if not value:
        raise SandboxSpecError("EXECUTABLE_EMPTY", "executable 不能为空")
    if value != value.strip():
        raise SandboxSpecError("EXECUTABLE_SURROUNDING_WHITESPACE", "executable 不得含首尾空白")
    if value.startswith(("\\\\", "//")):
        raise SandboxSpecError("EXECUTABLE_UNC", "拒绝 UNC 或设备命名空间路径")
    if "%" in value or "$" in value:
        raise SandboxSpecError("EXECUTABLE_ENVIRONMENT_VARIABLE", "拒绝未展开的环境变量")
    if any(char in value for char in _SHELL_META) or any(ord(char) < 0x20 for char in value):
        raise SandboxSpecError("EXECUTABLE_SHELL_METACHARACTER", "拒绝 shell 元字符、引号、通配符或控制字符")
    if _xml_character_error(value):
        raise SandboxSpecError("EXECUTABLE_XML_CHARACTER", "路径含 XML 1.0 不可表示字符")
    if _EXECUTABLE_WITH_ARGUMENT_RE.search(value) or _OPTION_ARGUMENT_RE.search(value):
        raise SandboxSpecError("EXECUTABLE_ARGUMENTS", "只接受单个来宾绝对路径，不接受参数串")
    match = _DRIVE_ABSOLUTE_RE.fullmatch(value)
    if not match or not match.group(1).strip("\\/"):
        raise SandboxSpecError("EXECUTABLE_NOT_ABSOLUTE", "仅接受驱动器盘符开头的来宾绝对路径")
    if ":" in value[2:]:
        raise SandboxSpecError("EXECUTABLE_ALTERNATE_STREAM", "拒绝备用数据流或额外冒号")
    return value


def _protected_folder(path: Path) -> bool:
    """对宽泛个人目录、系统目录和浏览器/登录态目录失败关闭。"""
    try:
        home = Path.home().resolve(strict=True)
    except (OSError, RuntimeError):
        home = Path.home().absolute()
    if path == path.parent or path == home or path == home.parent:
        return True
    components = {part.rstrip("\\/").casefold() for part in path.parts}
    return bool(components & _PROTECTED_COMPONENTS)


def _validate_mapped_folders(value: object) -> list[str]:
    if not isinstance(value, list):
        raise SandboxSpecError("MAPPED_FOLDERS_NOT_LIST", "mapped_folders 必须是 list[str]")
    normalized: list[str] = []
    seen: set[str] = set()
    for index, raw in enumerate(value):
        if not isinstance(raw, str) or not raw:
            raise SandboxSpecError("MAPPED_FOLDER_NOT_STRING", f"映射项 {index} 必须是非空字符串")
        if _xml_character_error(raw):
            raise SandboxSpecError("MAPPED_FOLDER_XML_CHARACTER", f"映射项 {index} 含 XML 不可表示字符")
        try:
            raw.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise SandboxSpecError("MAPPED_FOLDER_ENCODING", f"映射项 {index} 无法 UTF-8 编码") from exc
        candidate = Path(raw)
        if not candidate.is_absolute():
            raise SandboxSpecError("MAPPED_FOLDER_NOT_ABSOLUTE", f"映射项 {index} 必须是宿主绝对路径")
        try:
            resolved = candidate.resolve(strict=True)
        except (FileNotFoundError, NotADirectoryError) as exc:
            raise SandboxSpecError("MAPPED_FOLDER_NOT_FOUND", f"映射项 {index} 不存在") from exc
        except (OSError, RuntimeError) as exc:
            raise SandboxSpecError("MAPPED_FOLDER_UNRESOLVABLE", f"映射项 {index} 无法规范化解链接") from exc
        try:
            is_directory = resolved.is_dir()
        except OSError as exc:
            raise SandboxSpecError("MAPPED_FOLDER_TYPE_UNKNOWN", f"映射项 {index} 类型无法确认") from exc
        if not is_directory:
            raise SandboxSpecError("MAPPED_FOLDER_NOT_DIRECTORY", f"映射项 {index} 不是目录")
        if _protected_folder(resolved):
            raise SandboxSpecError("MAPPED_FOLDER_PROTECTED", f"映射项 {index} 属于拒绝映射的通用/敏感目录")
        key = os.path.normcase(str(resolved))
        if key not in seen:
            seen.add(key)
            normalized.append(str(resolved))
    return normalized


def validate_spec(spec: SandboxSpec) -> SandboxSpec:
    """返回独立、规范化的新规格；原对象不被修改，任一项失败即整体拒绝。"""
    if not isinstance(spec, SandboxSpec):
        raise SandboxSpecError("SPEC_TYPE", "spec 必须是 SandboxSpec")
    if type(spec.networking) is not bool:
        raise SandboxSpecError("NETWORKING_NOT_BOOL", "networking 只接受严格 bool")
    return SandboxSpec(
        name=_validate_name(spec.name),
        executable=_validate_executable(spec.executable),
        mapped_folders=_validate_mapped_folders(spec.mapped_folders),
        networking=spec.networking,
    )


def _xml_text(value: str) -> str:
    # XML 文本中引号本可不转义；这里五种字符全部转义，便于审计和回读比对。
    return escape(value, {'"': "&quot;", "'": "&apos;"})


def _render_wsb(spec: SandboxSpec) -> bytes:
    """仅做 XML 安全序列化；调用公共生成器前必须先通过 validate_spec。"""
    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        "<Configuration>",
        f"  <Networking>{'Enable' if spec.networking else 'Disable'}</Networking>",
        "  <PrinterRedirection>Disable</PrinterRedirection>",
        "  <ClipboardRedirection>Disable</ClipboardRedirection>",
    ]
    if spec.mapped_folders:
        lines.append("  <MappedFolders>")
        for folder in spec.mapped_folders:
            lines.extend([
                "    <MappedFolder>",
                f"      <HostFolder>{_xml_text(folder)}</HostFolder>",
                "      <ReadOnly>true</ReadOnly>",
                "    </MappedFolder>",
            ])
        lines.append("  </MappedFolders>")
    lines.extend([
        "  <LogonCommand>",
        f"    <Command>{_xml_text(spec.executable)}</Command>",
        "  </LogonCommand>",
        "</Configuration>",
    ])
    return ("\n".join(lines) + "\n").encode("utf-8")


def _check_roundtrip(root: ET.Element, spec: SandboxSpec) -> None:
    expected_tags = ["Networking", "PrinterRedirection", "ClipboardRedirection"]
    if spec.mapped_folders:
        expected_tags.append("MappedFolders")
    expected_tags.append("LogonCommand")
    if root.tag != "Configuration" or [child.tag for child in root] != expected_tags:
        raise WsbGenerationError("WSB_XML_STRUCTURE", "XML 回读节点结构与规格不符")
    expected_network = "Enable" if spec.networking else "Disable"
    actual_fixed = (
        root.findtext("Networking"), root.findtext("PrinterRedirection"),
        root.findtext("ClipboardRedirection"),
    )
    if actual_fixed != (expected_network, "Disable", "Disable"):
        raise WsbGenerationError("WSB_XML_FIXED_VALUES", "XML 回读网络/打印机/剪贴板值不符")
    mapped = root.find("MappedFolders")
    if not spec.mapped_folders:
        if mapped is not None:
            raise WsbGenerationError("WSB_XML_EMPTY_MAPPING", "空映射不得生成 MappedFolders 节点")
    else:
        if mapped is None:
            raise WsbGenerationError("WSB_XML_MAPPING_MISSING", "MappedFolders 回读缺失")
        entries = list(mapped)
        actual = [(entry.findtext("HostFolder"), entry.findtext("ReadOnly")) for entry in entries
                  if entry.tag == "MappedFolder"]
        expected = [(folder, "true") for folder in spec.mapped_folders]
        if len(entries) != len(expected) or actual != expected:
            raise WsbGenerationError("WSB_XML_MAPPING_VALUES", "映射目录或只读标记回读不符")
    if root.findtext("LogonCommand/Command") != spec.executable:
        raise WsbGenerationError("WSB_XML_COMMAND", "LogonCommand 回读与来宾绝对路径不符")


def _validate_transaction_id(transaction_id: object) -> str:
    if not isinstance(transaction_id, str) or not _TRANSACTION_RE.fullmatch(transaction_id):
        raise SandboxSpecError("TRANSACTION_ID_INVALID", "transaction_id 仅允许 1–64 位字母、数字、-、_")
    return transaction_id


def _state_root(state_dir: str | os.PathLike[str] | None) -> Path:
    if state_dir is not None:
        return Path(state_dir)
    configured = os.environ.get("USENV_STATE_DIR")
    if configured:
        return Path(configured)
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "UsEnv"


def _link_noreplace(temporary: Path, target: Path) -> None:
    """无 renameat2 的平台以原子硬链接发布；不会覆盖，随后移除临时名字。"""
    os.link(temporary, target)
    os.unlink(temporary)


def _rename_noreplace(temporary: Path, target: Path) -> None:
    """原子改名且绝不覆盖；Linux 用 renameat2，Windows 原生 rename 不覆盖。"""
    if os.name == "nt":
        os.rename(temporary, target)
        return
    if sys.platform.startswith("linux"):
        try:
            renameat2 = ctypes.CDLL(None, use_errno=True).renameat2
        except AttributeError:
            _link_noreplace(temporary, target)
            return
        renameat2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                              ctypes.c_char_p, ctypes.c_uint]
        renameat2.restype = ctypes.c_int
        # AT_FDCWD=-100, RENAME_NOREPLACE=1；只做本模块自有文件改名。
        result = renameat2(-100, os.fsencode(temporary), -100, os.fsencode(target), 1)
        if result == 0:
            return
        error_number = ctypes.get_errno()
        if error_number not in {errno.ENOSYS, errno.EINVAL}:
            raise OSError(error_number, os.strerror(error_number))
    _link_noreplace(temporary, target)


def generate_wsb(
    spec: SandboxSpec,
    transaction_id: str,
    state_dir: str | os.PathLike[str] | None = None,
    *,
    proxy_path: str = "UNKNOWN",
) -> tuple[Path, str]:
    """生成新 ``session.wsb``，返回 ``(路径, 原始字节 SHA-256)``。

    顺序固定为：校验 → 临时文件 → XML 解析及语义回读 → 哈希 → 原子无覆盖改名。
    已存在目标或任一步失败均不覆盖旧文件；错误信息不主动回显完整路径。
    """
    normalized = validate_spec(spec)
    transaction_id = _validate_transaction_id(transaction_id)
    if proxy_path not in _PROXY_STATES:
        raise SandboxSpecError("PROXY_PATH_STATE_INVALID", "proxy_path 仅接受 VERIFIED/INVALID/UNKNOWN")
    if normalized.networking and proxy_path != "VERIFIED":
        raise SandboxSpecError(
            "PROXY_PATH_NOT_VERIFIED",
            "联网申请只有显式 VERIFIED 标记才可生成；本模块不验证代理，也不会自动禁网或直连",
        )
    session_dir = _state_root(state_dir) / "round3" / transaction_id
    target = session_dir / "session.wsb"
    if target.exists():
        raise WsbGenerationError("WSB_ALREADY_EXISTS", "会话文件已存在，拒绝覆盖")
    try:
        session_dir.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(prefix=".session.", suffix=".tmp", dir=session_dir)
    except OSError as exc:
        raise WsbGenerationError("WSB_TEMP_CREATE_FAILED", "无法创建自有会话目录或临时文件") from exc
    temporary = Path(temporary_name)
    try:
        try:
            payload = _render_wsb(normalized)
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            parsed = ET.parse(temporary).getroot()
            _check_roundtrip(parsed, normalized)
            sha256 = hashlib.sha256(temporary.read_bytes()).hexdigest()
            _rename_noreplace(temporary, target)
        except FileExistsError as exc:
            raise WsbGenerationError("WSB_ALREADY_EXISTS", "会话文件已存在，拒绝覆盖") from exc
        except WsbGenerationError:
            raise
        except ET.ParseError as exc:
            raise WsbGenerationError("WSB_XML_PARSE_FAILED", "临时 XML 无法解析回读") from exc
        except OSError as exc:
            if exc.errno == errno.EEXIST:
                raise WsbGenerationError("WSB_ALREADY_EXISTS", "会话文件已存在，拒绝覆盖") from exc
            raise WsbGenerationError("WSB_FILE_OPERATION_FAILED", "临时文件写入、回读或原子发布失败") from exc
        finally:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                # 若原操作已成功，临时名通常已不存在；清理失败不得改称会话已覆盖。
                pass
    except (SandboxError, ET.ParseError, OSError):
        raise
    except Exception as exc:
        raise WsbGenerationError("WSB_GENERATION_FAILED", "未知生成失败，未宣称产物有效") from exc
    return target, sha256


def _expect_code(code: str, invoke) -> None:
    try:
        invoke()
    except SandboxError as exc:
        assert exc.code == code, (code, exc.code, str(exc))
        assert str(exc).startswith(code + ":")
    else:
        raise AssertionError(f"应拒绝并返回 {code}")


def _selftest() -> int:
    """全离线、临时目录自测；不读取或写入真实 UsEnv 状态。"""
    previous_state = os.environ.get("USENV_STATE_DIR")
    try:
        with tempfile.TemporaryDirectory(prefix="us-env-sandbox-spec-") as temporary:
            root = Path(temporary)
            shared = root / "shared"
            shared.mkdir()
            spec = SandboxSpec("  valid_1  ", r"C:\Windows\System32\notepad.exe",
                               [str(shared), str(shared) + os.sep + "."], False)
            normalized = validate_spec(spec)
            assert normalized.name == "valid_1" and normalized.mapped_folders == [str(shared.resolve())]
            assert spec.name == "  valid_1  " and len(spec.mapped_folders) == 2
            assert [item.name for item in fields(SandboxSpec)] == [
                "name", "executable", "mapped_folders", "networking"]
            assert [item.name for item in fields(SandboxReport)] == [
                "ok", "dry_run", "sandbox_id", "errors", "note"]
            print("[1/12] OK 合法规格、trim、规范化去重、原对象不变及 dataclass 字段契约")

            for value, code in (("", "NAME_EMPTY"), ("   ", "NAME_EMPTY"),
                                ("a" * 65, "NAME_TOO_LONG"), ("bad name", "NAME_INVALID_CHARACTER"),
                                ("坏", "NAME_INVALID_CHARACTER"), (1, "NAME_NOT_STRING")):
                _expect_code(code, lambda value=value: validate_spec(
                    SandboxSpec(value, r"C:\Tools\app.exe", [], False)))
            assert validate_spec(SandboxSpec("a", r"C:\Tools\app.exe", [], False)).name == "a"
            assert validate_spec(SandboxSpec("a" * 64, r"C:\Tools\app.exe", [], False)).name == "a" * 64
            print("[2/12] OK 空名/短名边界、超长、空格/非 ASCII 坏字符及非字符串均稳定失败")

            executable_cases = (
                (r"Windows\System32\notepad.exe", "EXECUTABLE_NOT_ABSOLUTE"),
                (r"C:Windows\notepad.exe", "EXECUTABLE_NOT_ABSOLUTE"),
                (r"%WINDIR%\System32\notepad.exe", "EXECUTABLE_ENVIRONMENT_VARIABLE"),
                (r"$env:WINDIR\notepad.exe", "EXECUTABLE_ENVIRONMENT_VARIABLE"),
                (r"\\server\share\app.exe", "EXECUTABLE_UNC"),
                ("//server/share/app.exe", "EXECUTABLE_UNC"),
                (r"C:\Tools\app.exe -n", "EXECUTABLE_ARGUMENTS"),
                (r"C:\Tools\app.exe /n", "EXECUTABLE_ARGUMENTS"),
                (r"C:\Tools\app.exe plainarg", "EXECUTABLE_ARGUMENTS"),
                (r"C:\Tools\app.exe&whoami", "EXECUTABLE_SHELL_METACHARACTER"),
                (r"C:\Tools\app.exe|whoami", "EXECUTABLE_SHELL_METACHARACTER"),
                (r"C:\Tools\app.exe;whoami", "EXECUTABLE_SHELL_METACHARACTER"),
                (r"C:\Tools\app.exe`n", "EXECUTABLE_SHELL_METACHARACTER"),
                ('"C:\\Tools\\app.exe"', "EXECUTABLE_SHELL_METACHARACTER"),
                (r"C:\Tools\app*.exe", "EXECUTABLE_SHELL_METACHARACTER"),
                (r"C:\Tools\app.exe:stream", "EXECUTABLE_ALTERNATE_STREAM"),
                ("C:\\Tools\\app.exe\nwhoami", "EXECUTABLE_SHELL_METACHARACTER"),
            )
            for value, code in executable_cases:
                _expect_code(code, lambda value=value: validate_spec(SandboxSpec("ok", value, [], False)))
            spaced = r"C:\Program Files\My Tool\app.exe"
            assert validate_spec(SandboxSpec("ok", spaced, [], False)).executable == spaced
            print("[3/12] OK 相对/盘符相对、环境变量、UNC、参数串、元字符/控制字符合部拒绝")

            missing = root / "missing"
            plain_file = root / "plain.txt"
            plain_file.write_text("offline", encoding="utf-8")
            for folders, code in (([str(missing)], "MAPPED_FOLDER_NOT_FOUND"),
                                  ([str(plain_file)], "MAPPED_FOLDER_NOT_DIRECTORY"),
                                  (["relative"], "MAPPED_FOLDER_NOT_ABSOLUTE")):
                _expect_code(code, lambda folders=folders: validate_spec(
                    SandboxSpec("ok", r"C:\Tools\app.exe", folders, False)))
            _expect_code("MAPPED_FOLDERS_NOT_LIST", lambda: validate_spec(
                SandboxSpec("ok", r"C:\Tools\app.exe", str(shared), False)))
            print("[4/12] OK 不存在映射、文件而非目录、相对路径及非 list 均失败")

            protected_names = ("Windows", "Program Files", "Desktop", "Documents", "cookies",
                               "History", "Login Data", "User Data")
            for index, name in enumerate(protected_names):
                protected = root / f"protected-{index}" / name
                protected.mkdir(parents=True)
                _expect_code("MAPPED_FOLDER_PROTECTED", lambda protected=protected: validate_spec(
                    SandboxSpec("ok", r"C:\Tools\app.exe", [str(protected)], False)))
            _expect_code("MAPPED_FOLDER_PROTECTED", lambda: validate_spec(
                SandboxSpec("ok", r"C:\Tools\app.exe", [str(Path.home())], False)))
            print("[5/12] OK 整用户目录、系统/通用个人目录及 cookies/history/登录态目录拒绝")

            for value in (1, 0, "true", "", None):
                _expect_code("NETWORKING_NOT_BOOL", lambda value=value: validate_spec(
                    SandboxSpec("ok", r"C:\Tools\app.exe", [], value)))
            print("[6/12] OK truthy/falsy 非 bool 全部拒绝，严格布尔语义无隐式转换")

            special = SandboxSpec("xml", r"C:\Tools\app.exe",
                                  [str(root / "映像 &<>\"'")], False)
            xml_bytes = _render_wsb(special)
            xml_text = xml_bytes.decode("utf-8")
            assert all(entity in xml_text for entity in ("&amp;", "&lt;", "&gt;", "&quot;", "&apos;"))
            parsed = ET.fromstring(xml_bytes)
            assert parsed.findtext("MappedFolders/MappedFolder/HostFolder") == special.mapped_folders[0]
            assert "映像" in xml_text
            _check_roundtrip(parsed, special)
            print("[7/12] OK &<>\"' 五种字符安全转义且中文路径 XML 回读逐字一致")

            state = root / "state"
            empty_spec = SandboxSpec("empty", r"C:\Tools\app.exe", [], False)
            empty_path, empty_hash = generate_wsb(empty_spec, "empty_tx", state)
            empty_bytes = empty_path.read_bytes()
            empty_root = ET.fromstring(empty_bytes)
            assert empty_root.find("MappedFolders") is None
            assert empty_root.findtext("Networking") == "Disable"
            assert empty_root.findtext("PrinterRedirection") == "Disable"
            assert empty_root.findtext("ClipboardRedirection") == "Disable"
            assert empty_root.findtext("LogonCommand/Command") == r"C:\Tools\app.exe"
            assert hashlib.sha256(empty_bytes).hexdigest() == empty_hash
            print("[8/12] OK 空映射省略整节点，固定安全项/禁网/单路径命令及 SHA-256 回读一致")

            mapped_path, mapped_hash = generate_wsb(spec, "mapped_tx", state)
            mapped_root = ET.parse(mapped_path).getroot()
            entries = mapped_root.findall("MappedFolders/MappedFolder")
            assert len(entries) == 1 and entries[0].findtext("ReadOnly") == "true"
            assert entries[0].findtext("HostFolder") == str(shared.resolve())
            assert hashlib.sha256(mapped_path.read_bytes()).hexdigest() == mapped_hash
            print("[9/12] OK 规范化映射逐项只读，去重后配置与回读/哈希一致")

            before = mapped_path.read_bytes()
            _expect_code("WSB_ALREADY_EXISTS", lambda: generate_wsb(spec, "mapped_tx", state))
            assert mapped_path.read_bytes() == before
            assert not list(mapped_path.parent.glob(".session.*.tmp"))
            assert not list(empty_path.parent.glob(".session.*.tmp"))
            print("[10/12] OK 临时文件→XML 回读→哈希→原子无覆盖发布；重试不改旧文件且无临时残留")

            networked = SandboxSpec("network", r"C:\Tools\app.exe", [], True)
            _expect_code("PROXY_PATH_NOT_VERIFIED", lambda: generate_wsb(networked, "network_blocked", state))
            assert not (state / "round3" / "network_blocked").exists()
            network_path, _ = generate_wsb(networked, "network_ready", state, proxy_path="VERIFIED")
            assert ET.parse(network_path).getroot().findtext("Networking") == "Enable"
            _expect_code("PROXY_PATH_STATE_INVALID", lambda: generate_wsb(
                networked, "other_tx", state, proxy_path="yes"))
            print("[11/12] OK 联网默认 UNKNOWN 失败关闭；显式 VERIFIED 仅是后续片接口，不冒充代理实测")

            os.environ["USENV_STATE_DIR"] = str(state)
            redirected, _ = generate_wsb(empty_spec, "env_redirect")
            assert redirected == state / "round3" / "env_redirect" / "session.wsb"
            default_target = (Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) /
                              "UsEnv" / "round3" / "env_redirect" / "session.wsb")
            assert redirected != default_target
            print("[12/12] OK USENV_STATE_DIR 重定向生效，未写真实 UsEnv；全程零网络/进程/系统修改")
            print("=== sandbox_spec 自测通过 12/12（纯离线；未启动 Sandbox，未验证 Windows/代理路径）===")
            return 0
    finally:
        if previous_state is None:
            os.environ.pop("USENV_STATE_DIR", None)
        else:
            os.environ["USENV_STATE_DIR"] = previous_state


if __name__ == "__main__":
    raise SystemExit(_selftest())
