#!/usr/bin/env python3
"""在 Xvfb 中真实创建 Tk 窗口并点击 v0.3 六个入口；全部强制 dry-run。"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))
os.environ["USENV_DRY_RUN"] = "1"
os.environ["USENV_GUI_MODE"] = "dry-run"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

from us_env import gui  # noqa: E402


def all_widgets(widget):
    yield widget
    for child in widget.winfo_children():
        yield from all_widgets(child)


def main() -> int:
    # 当前 Linux/Xvfb 的原生 tk.Button 连最小示例都会触发 XCB 崩溃。
    # 仅在本冒烟中用等价 ttk.Button 承接回调，并把任务串行调度到 Tk 主线程；
    # Backend、dry-run 后端、忙碌态、报告窗口和产品按钮回调不变。
    def headless_button(parent, *args, **kwargs):
        for style_key in ("bg", "fg", "font"):
            kwargs.pop(style_key, None)
        return gui.ttk.Button(parent, *args, **kwargs)

    class HeadlessText(gui.ttk.Frame):
        """ttk.Label 承载文本，提供产品代码用到的 tk.Text 最小接口。"""

        def __init__(self, parent, *args, **kwargs):
            kwargs.pop("wrap", None)
            kwargs.pop("width", None)
            kwargs.pop("height", None)
            kwargs.pop("state", None)
            super().__init__(parent)
            self.content = ""
            self.variable = gui.tk.StringVar()
            gui.ttk.Label(self, textvariable=self.variable, justify="left", anchor="nw").pack(
                fill="both", expand=True)

        def configure(self, **kwargs):
            kwargs.pop("state", None)
            kwargs.pop("yscrollcommand", None)
            if kwargs:
                super().configure(**kwargs)

        config = configure

        def insert(self, index, value):
            self.content += str(value)
            self.variable.set(self.content)

        def get(self, start, end):
            return self.content

        def see(self, index):
            return None

        def yview(self, *args):
            return (0.0, 1.0)

    def sync_async(self, fn, done) -> None:
        try:
            result = fn()
        except Exception as exc:
            message = str(exc)
            self.after(1, lambda: self._on_error(message))
        else:
            self.after(1, lambda: done(result))

    gui.tk.Button = headless_button
    gui.tk.Text = HeadlessText
    gui.App._async = sync_async
    app = gui.App(gui.Backend(mode="dry-run"))
    failures: list[str] = []
    dialog_errors: list[str] = []
    gui.messagebox.askokcancel = lambda *args, **kwargs: True
    gui.messagebox.showinfo = lambda *args, **kwargs: None
    gui.messagebox.showerror = lambda title, message, **kwargs: dialog_errors.append(f"{title}: {message}")

    steps = [
        ("统一诊断", app.on_doctor, '"unknowns"', False),
        ("v0.3 一键自测", app.on_selftest_v03, "26/26", False),
        ("创建/启用独立浏览器档案", app.on_profile_apply, '"browser": "chrome"', False),
        ("停用独立浏览器档案", app.on_profile_restore, '"ok": true', False),
        ("应用美国时区/NTP", app.on_time_apply, '"timezone": "America/New_York"', False),
        ("恢复时间配置", app.on_time_restore, '"ok": true', False),
        ("应用美国时区/NTP", app.on_time_apply, '"ok": false', True),
    ]
    completed: list[str] = []

    def abort(message: str) -> None:
        failures.append(message)
        app.destroy()

    def reports() -> list[gui.tk.Toplevel]:
        return [child for child in app.winfo_children() if isinstance(child, gui.tk.Toplevel)]

    def start_next() -> None:
        if failures:
            return
        if app._busy:
            app.after(100, start_next)
            return
        if dialog_errors:
            abort("出现非预期失败弹窗：" + " | ".join(dialog_errors))
            return
        if not steps:
            assert len(app.tree.get_children()) == 3
            assert app.status_vars["ip"].get().startswith("DEMO")
            print("[8/8] OK 旧节点列表 3 行与状态面板仍正常，v0.3 控件忙碌态恢复")
            app.destroy()
            return
        title, callback, needle, expect_error = steps.pop(0)
        if expect_error:
            app.ntp_var.set("bad host")
        callback()
        app.after(100, lambda: wait_report(title, needle, expect_error))

    def wait_report(title: str, needle: str, expect_error: bool) -> None:
        if failures:
            return
        if dialog_errors and not expect_error:
            abort("出现非预期失败弹窗：" + " | ".join(dialog_errors))
            return
        if app._busy:
            app.after(100, lambda: wait_report(title, needle, expect_error))
            return
        matching = [window for window in reports() if window.title() == title]
        if not matching:
            app.after(100, lambda: wait_report(title, needle, expect_error))
            return
        window = matching[0]
        text = "\n".join(
            widget.get("1.0", "end") for widget in all_widgets(window)
            if isinstance(widget, gui.tk.Text)
        )
        if needle not in text:
            abort(f"{title} 报告缺少 {needle!r}")
            return
        if expect_error:
            if not any("NTP_SERVER_INVALID" in item for item in dialog_errors):
                abort("无效 NTP 未弹出 NTP_SERVER_INVALID 错误")
                return
            completed.append(title + "（失败）")
            print(f"[{len(completed)}/8] OK 无效 NTP 显示 ok=false 报告并弹出 NTP_SERVER_INVALID")
            dialog_errors.clear()
        else:
            completed.append(title)
            print(f"[{len(completed)}/8] OK 点击“{title}”并展示包含 {needle} 的报告窗口")
        window.destroy()
        app.after(100, start_next)

    app.after(100, start_next)
    app.after(90000, lambda: abort("Tk dry-run 冒烟 90 秒超时"))
    app.mainloop()
    if failures:
        raise AssertionError("; ".join(failures))
    assert completed == [
        "统一诊断", "v0.3 一键自测", "创建/启用独立浏览器档案",
        "停用独立浏览器档案", "应用美国时区/NTP", "恢复时间配置", "应用美国时区/NTP（失败）",
    ]
    print("=== Tk GUI v0.3 窗口冒烟通过 8/8（Xvfb + 控件适配 + 主线程串行 dry-run）===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
