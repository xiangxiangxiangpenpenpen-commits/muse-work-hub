"""Clash Verge Rev 节点发现返工夹具；仅使用 .invalid 假节点和临时目录。"""
from __future__ import annotations

import os
import sys
import tempfile
import traceback
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
USENV = REPO / "us-env"
if str(USENV) not in sys.path:
    sys.path.insert(0, str(USENV))

from us_env import gui, nodes  # noqa: E402

VERGE_DIR = "io.github.clash-verge-rev.clash-verge-rev"
OLD_VERGE_PATTERNS = (
    r"%APPDATA%\io.github.clash-verge-rev.clash-verge\verge.yaml",
    r"%APPDATA%\Clash Verge\verge.yaml",
    r"%LOCALAPPDATA%\io.github.clash-verge-rev.clash-verge\profiles\*.yaml",
)


def test_1_real_roaming_layout_discovery_and_filter() -> None:
    with tempfile.TemporaryDirectory() as td:
        appdata = Path(td) / "Roaming"
        profiles = appdata / VERGE_DIR / "profiles"
        profiles.mkdir(parents=True)
        profile = profiles / "test.yaml"
        profile.write_text(
            "proxies:\n"
            "  - name: US San Jose Fixture\n"
            "    type: ss\n"
            "    server: us-fixture.invalid\n"
            "    port: 443\n"
            "  - name: 日本 Tokyo Fixture\n"
            "    type: ss\n"
            "    server: jp-fixture.invalid\n"
            "    port: 443\n",
            encoding="utf-8",
        )
        verge_main = appdata / VERGE_DIR / "clash-verge.yaml"
        verge_main.write_text("mixed-content: true\n", encoding="utf-8")
        meta = appdata / "clash.meta" / "profiles" / "meta.yaml"
        meta.parent.mkdir(parents=True)
        meta.write_text("proxies: []\n", encoding="utf-8")
        env = {
            "APPDATA": str(appdata),
            "LOCALAPPDATA": str(Path(td) / "Local"),
            "USERPROFILE": str(Path(td) / "home"),
        }
        with mock.patch.dict(os.environ, env, clear=False):
            sources = nodes.discover_configs()
            by_path = {source.path: source for source in sources}
            assert profile in by_path and by_path[profile].kind == "clash-verge", by_path
            assert verge_main in by_path and by_path[verge_main].kind == "clash-verge", by_path
            assert meta in by_path and by_path[meta].kind == "clash-meta", by_path
            assert len(sources) == 3, sources
            loaded = nodes.load_nodes(by_path[profile])
            assert len(loaded) == 1, loaded
            assert loaded[0].name == "US San Jose Fixture" and loaded[0].region == "US-CA", loaded
            assert loaded[0].server == "us-fixture.invalid"
            assert nodes.load_nodes(by_path[verge_main]) == []
            for source in sources:
                print(f"FOUND {source.kind} {source.path.relative_to(appdata)}")
            print(f"FILTER US={len(loaded)} NON_US=0 REGION={loaded[0].region}; ROOT_WITHOUT_PROXIES=0")


def test_2_old_patterns_retained_and_meta_spelling_fixed() -> None:
    patterns = dict(nodes._SEARCH_PATTERNS)
    for old in OLD_VERGE_PATTERNS:
        assert old in patterns["clash-verge"], old
    assert r"%APPDATA%\clash.meta\profiles\*.yaml" in patterns["clash-meta"]
    assert all(r"\ clash.meta" not in value for value in patterns["clash-meta"])
    assert r"%APPDATA%\io.github.clash-verge-rev.clash-verge-rev\profiles\*.yaml" in patterns["clash-verge"]
    assert r"%APPDATA%\io.github.clash-verge-rev.clash-verge-rev\clash-verge.yaml" in patterns["clash-verge"]
    print("PATTERNS old_verge=3/3 new_verge=2/2 clash_meta_space=0")


def test_3_sample_config_regression() -> None:
    sample = USENV / "sample-config" / "config.yaml"
    loaded = nodes.load_nodes(sample)
    assert loaded and all(node.region.startswith("US") for node in loaded), loaded
    print(f"SAMPLE_US_NODES={len(loaded)} ALL_US=True")


def test_4_zero_node_apply_logs_clear_message() -> None:
    logs: list[str] = []

    def unexpected(*args, **kwargs):
        raise AssertionError("0 节点提示路径不应启动 apply 或切换 busy 状态")

    fake = SimpleNamespace(
        _busy=False,
        _confirm_admin=lambda action: True,
        tree=SimpleNamespace(get_children=lambda: ()),
        _log=logs.append,
        _busy_ui=unexpected,
        _async=unexpected,
    )
    gui.App.on_apply(fake)
    assert len(logs) == 1, logs
    assert "没有可用节点：未发现美国节点" in logs[0], logs
    assert "Clash Verge" in logs[0] and "订阅里有美国节点" in logs[0], logs
    print("GUI_ZERO_NODE_MESSAGE=True APPLY_STARTED=False")


def main() -> int:
    tests = [
        test_1_real_roaming_layout_discovery_and_filter,
        test_2_old_patterns_retained_and_meta_spelling_fixed,
        test_3_sample_config_regression,
        test_4_zero_node_apply_logs_clear_message,
    ]
    failures = []
    for number, test in enumerate(tests, 1):
        try:
            test()
        except Exception as exc:
            failures.append(test.__name__)
            print(f"FAIL [{number}/4] {test.__name__}: {type(exc).__name__}: {exc}")
            traceback.print_exc(limit=1)
        else:
            print(f"PASS [{number}/4] {test.__name__}")
    print(f"SUMMARY total=4 passed={4-len(failures)} failed={len(failures)}")
    if failures:
        print("FAILED_CASES " + ", ".join(failures))
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
