---
status: done
assignee: doubao
claimed_by: ""
updated_at: 2026-12-17T15:31:28+08:00
---
# 任务：v0.1 节点发现修错——Clash Verge Rev 真实路径找不到节点（约 40 分钟）

指派给：豆包

## 背景
老大今天在家里电脑上跑 v0.1 界面，真实引擎模式下“重新检测”结果是 **0 个美国节点**，节点列表空的，点了“一键美国”（已确认）也没有任何效果。他的 Clash Verge 本身是通的（TUN 开着，出口 IP 已是美国圣何塞），只是应用看不见节点。

Muse 已定位原因：`us-env/us_env/nodes.py` 里 `_SEARCH_PATTERNS` 的 Clash Verge 路径和他电脑上的真实安装对不上——

- 真实目录（Muse 在他电脑上搜到的）：`%APPDATA%\io.github.clash-verge-rev.clash-verge-rev\`，里面有 `clash-verge.yaml`（458 KB），订阅配置在 `profiles\*.yaml`。
- 代码 pattern 1 找的是 `%APPDATA%\io.github.clash-verge-rev.clash-verge\verge.yaml`——文件夹名少了尾巴上的 `-rev`，文件名也不对（真实文件叫 `clash-verge.yaml`，不是 `verge.yaml`）。
- 代码 pattern 3 找的是 `%LOCALAPPDATA%\io.github.clash-verge-rev.clash-verge\profiles\*.yaml`——真实 profiles 在 Roaming（`%APPDATA%`）不在 Local，文件夹名同样少了 `-rev`。
- 另有一处拼写错误：clash-meta 的 `%APPDATA%\ clash.meta\profiles\*.yaml` 在反斜杠后多了一个空格，永远匹配不到。

所以 `discover_configs()` 一个源都找不到，界面 0 节点，一键美国无节点可切。注意：豆包没有老大的电脑，真实目录以上面给出的为准，用夹具验证；Muse 交付后会在老大真机上再验一遍。

## 做什么
1. 给 clash-verge 加真实路径：`%APPDATA%\io.github.clash-verge-rev.clash-verge-rev\profiles\*.yaml`，以及 `%APPDATA%\io.github.clash-verge-rev.clash-verge-rev\clash-verge.yaml` 作为候选源（只有含 `proxies:` 段落时才会被 `load_nodes` 采纳，没有也不报错）。旧的三条 clash-verge 路径保留不动，做兼容。
2. 修掉 clash-meta pattern 里 `\ clash.meta` 的多余空格。
3. 顺手修一个直接相关的小问题：界面在 0 节点时点“一键美国”，现在只记一条“用户点击”就没下文了。改成在日志区明确写一句，例如“没有可用节点：未发现美国节点，请确认 Clash Verge 已安装且订阅里有美国节点”。只动 `gui.py` 里这一处提示，不改界面结构和接口。
4. 不改 `DESIGN_V01.md` §3.1 的任何接口；不碰 `apply.py` / `health.py`；仓库里不写任何真实节点凭据。

## 验收
- 用临时目录搭一个和真实布局一致的夹具（`…/io.github.clash-verge-rev.clash-verge-rev/profiles/test.yaml`，里面混美国节点和非美国节点），把 `APPDATA` 指向夹具跑 `discover_configs()`，必须找到该源且 `load_nodes` 只筛出美国节点。
- `sample-config/config.yaml` 仍能解析出美国节点（回归）。
- `python -m us_env.nodes` 自测通过；`python tools/verify_v01.py` 无 FAIL。
- 所有改动、测试结果如实写进结果文件；在结果里写清哪些是夹具验证、哪些留待 Muse 在老大真机上验证（不要谎称已在真机测过）。

## 交付
- 结果写 `results/2026-12-17-doubao-usenv-node-discovery-fix.result.md`，自评写 `results/2026-12-17-doubao-usenv-node-discovery-fix.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`，只提交显式路径，禁止 `git add -A`。
