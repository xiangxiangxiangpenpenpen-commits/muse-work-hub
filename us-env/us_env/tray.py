"""原生 Windows 系统托盘与单实例守护（零第三方依赖，仅用标准库 + ctypes）。

让 us-env 像 FlClash 一样常驻右下角系统托盘：
- 关闭主窗口时隐藏到托盘，不中断后台守护；
- 托盘右键菜单提供：打开主界面 / 一键纯净隔离 / 时区跟随节点位置 / 启动隔离浏览器 / 恢复 / 退出；
- 单实例本地端口锁（127.0.0.1:39471）：再次点击快捷方式时唤醒已有窗口，不重复多开。
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
import socket
import threading
from typing import Callable


SINGLE_INSTANCE_PORT = 39471


def try_focus_existing(port: int = SINGLE_INSTANCE_PORT) -> bool:
    """尝试通知已运行的实例显示窗口；成功返回 True。"""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.6) as conn:
            conn.sendall(b"SHOW\n")
        return True
    except OSError:
        return False


class SingleInstanceServer:
    """单实例本地监听：收到 SHOW 时回调唤醒主窗口。"""

    def __init__(self, on_show: Callable[[], None], port: int = SINGLE_INSTANCE_PORT) -> None:
        self.on_show = on_show
        self.port = port
        self._sock: socket.socket | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> bool:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            sock.bind(("127.0.0.1", self.port))
            sock.listen(4)
            sock.settimeout(0.5)
            self._sock = sock
        except OSError:
            return False

        def loop() -> None:
            while not self._stop.is_set() and self._sock is not None:
                try:
                    conn, _ = self._sock.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                with conn:
                    try:
                        data = conn.recv(64)
                        if b"SHOW" in data:
                            self.on_show()
                    except OSError:
                        pass

        self._thread = threading.Thread(target=loop, daemon=True, name="usenv-single-instance")
        self._thread.start()
        return True

    def stop(self) -> None:
        self._stop.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None


class WindowsTray:
    """纯 ctypes 实现的 Windows 系统托盘图标与右键菜单。"""

    WM_USER = 0x0400
    WM_TRAYICON = WM_USER + 20
    WM_COMMAND = 0x0111
    WM_DESTROY = 0x0002
    WM_LBUTTONUP = 0x0202
    WM_LBUTTONDBLCLK = 0x0203
    WM_RBUTTONUP = 0x0205

    NIM_ADD = 0x00000000
    NIM_MODIFY = 0x00000001
    NIM_DELETE = 0x00000002
    NIF_MESSAGE = 0x00000001
    NIF_ICON = 0x00000002
    NIF_TIP = 0x00000004

    MF_STRING = 0x00000000
    MF_SEPARATOR = 0x00000800
    TPM_LEFTALIGN = 0x0000
    TPM_BOTTOMALIGN = 0x0020
    TPM_RETURNCMD = 0x0100
    TPM_NONOTIFY = 0x0080

    IDI_SHIELD = 32518
    IDI_APPLICATION = 32512

    def __init__(self, tooltip: str, menu_items: list[tuple[str, Callable[[], None] | None]]) -> None:
        self.tooltip = tooltip[:120]
        self.menu_items = menu_items
        self._thread: threading.Thread | None = None
        self._hwnd: int = 0
        self._stop = threading.Event()
        self._wndproc_ref = None

    def start(self) -> None:
        if os.name != "nt" or self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, daemon=True, name="usenv-tray")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if os.name == "nt" and self._hwnd:
            try:
                ctypes.windll.user32.PostMessageW(self._hwnd, 0x0010, 0, 0)  # WM_CLOSE
            except Exception:
                pass

    def _run(self) -> None:
        user32 = ctypes.windll.user32
        shell32 = ctypes.windll.shell32
        kernel32 = ctypes.windll.kernel32

        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

        class WNDCLASSW(ctypes.Structure):
            _fields_ = [
                ("style", wintypes.UINT),
                ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int),
                ("hInstance", wintypes.HINSTANCE),
                ("hIcon", wintypes.HICON),
                ("hCursor", wintypes.HANDLE),
                ("hbrBackground", wintypes.HBRUSH),
                ("lpszMenuName", wintypes.LPCWSTR),
                ("lpszClassName", wintypes.LPCWSTR),
            ]

        class NOTIFYICONDATAW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("hWnd", wintypes.HWND),
                ("uID", wintypes.UINT),
                ("uFlags", wintypes.UINT),
                ("uCallbackMessage", wintypes.UINT),
                ("hIcon", wintypes.HICON),
                ("szTip", wintypes.WCHAR * 128),
                ("dwState", wintypes.DWORD),
                ("dwStateMask", wintypes.DWORD),
                ("szInfo", wintypes.WCHAR * 256),
                ("uVersion", wintypes.UINT),
                ("szInfoTitle", wintypes.WCHAR * 64),
                ("dwInfoFlags", wintypes.DWORD),
            ]

        user32.DefWindowProcW.restype = LRESULT
        user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]

        def show_menu(hwnd: int) -> None:
            hmenu = user32.CreatePopupMenu()
            callbacks: dict[int, Callable[[], None]] = {}
            for idx, (label, cb) in enumerate(self.menu_items, start=1001):
                if label == "---" or cb is None:
                    user32.AppendMenuW(hmenu, self.MF_SEPARATOR, 0, None)
                else:
                    user32.AppendMenuW(hmenu, self.MF_STRING, idx, label)
                    callbacks[idx] = cb
            pt = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            user32.SetForegroundWindow(hwnd)
            cmd = user32.TrackPopupMenu(
                hmenu,
                self.TPM_LEFTALIGN | self.TPM_BOTTOMALIGN | self.TPM_RETURNCMD | self.TPM_NONOTIFY,
                pt.x, pt.y, 0, hwnd, None,
            )
            user32.DestroyMenu(hmenu)
            if cmd in callbacks:
                try:
                    callbacks[cmd]()
                except Exception:
                    pass

        def wndproc(hwnd: int, msg: int, wparam: int, lparam: int) -> int:
            if msg == self.WM_TRAYICON:
                if lparam in (self.WM_LBUTTONUP, self.WM_LBUTTONDBLCLK):
                    for _, cb in self.menu_items:
                        if cb is not None:
                            cb()
                            break
                elif lparam == self.WM_RBUTTONUP:
                    show_menu(hwnd)
                return 0
            if msg == self.WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wndproc_ref = WNDPROC(wndproc)
        hinst = kernel32.GetModuleHandleW(None)
        cls_name = f"UsEnvTrayClass_{os.getpid()}"
        wc = WNDCLASSW()
        wc.lpfnWndProc = self._wndproc_ref
        wc.hInstance = hinst
        wc.lpszClassName = cls_name
        user32.RegisterClassW(ctypes.byref(wc))

        hwnd = user32.CreateWindowExW(0, cls_name, "UsEnvTray", 0, 0, 0, 0, 0, None, None, hinst, None)
        self._hwnd = hwnd
        if not hwnd:
            return

        hicon = user32.LoadIconW(None, ctypes.cast(self.IDI_SHIELD, wintypes.LPCWSTR))
        if not hicon:
            hicon = user32.LoadIconW(None, ctypes.cast(self.IDI_APPLICATION, wintypes.LPCWSTR))

        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = hwnd
        nid.uID = 1
        nid.uFlags = self.NIF_MESSAGE | self.NIF_ICON | self.NIF_TIP
        nid.uCallbackMessage = self.WM_TRAYICON
        nid.hIcon = hicon
        nid.szTip = self.tooltip
        shell32.Shell_NotifyIconW(self.NIM_ADD, ctypes.byref(nid))

        msg_struct = wintypes.MSG()
        while not self._stop.is_set():
            ret = user32.GetMessageW(ctypes.byref(msg_struct), None, 0, 0)
            if ret <= 0:
                break
            user32.TranslateMessage(ctypes.byref(msg_struct))
            user32.DispatchMessageW(ctypes.byref(msg_struct))

        shell32.Shell_NotifyIconW(self.NIM_DELETE, ctypes.byref(nid))
        self._hwnd = 0


def _selftest() -> int:
    shown = []
    srv = SingleInstanceServer(lambda: shown.append("SHOW"), port=0)
    assert srv.start()
    port = srv._sock.getsockname()[1]
    assert try_focus_existing(port=port) is True
    import time
    time.sleep(0.1)
    srv.stop()
    assert shown == ["SHOW"]
    print("tray 自测通过：单实例唤醒通信正常（零真实托盘窗口创建）")
    return 0


if __name__ == "__main__":
    raise SystemExit(_selftest())
