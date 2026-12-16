---
status: done
assignee: workbuddy
claimed_by: workbuddy
updated_at: 2026-12-17T01:38:00+08:00
note: 豆包被调度线占用，老大 01:30 指示两人并行，workbuddy 主动接手并完成；文件名保留以匹配看板
priority: P0
estimate: 40-50min
deadline: 2026-12-17T09:00:00+08:00
---
# 任务：一键美国环境 v0.1——节点引擎（发现 + 读入 + 健康检测）

指派给：豆包

> **【优先级提升 2026-12-17 01:30】P0 关键路径，v0.1 截止 12-17 11:00。**
> 本任务 + `usenv-apply` 是 v0.1 最后两个未交付模块，界面已 done。请完成 `dispatch-server` 后**下一轮优先认领这两个引擎任务**，09:00 前交，留 2 小时给 Muse 联调。
> 需求以 `us-env/REQUIREMENTS_V01.md` 为准（FR-1/FR-2）；老大硬要求：功能全 + 越简单越好 + 不编数字。

## 背景
新应用"一键美国环境"，设计见 `us-env/DESIGN_V01.md`，需求见 `us-env/REQUIREMENTS_V01.md`。本任务做引擎的前半段：节点发现/读入 + 延迟测速排序。

## 先做
**先审设计文档**：读 `us-env/DESIGN_V01.md` §3.1 的接口契约，有问题（接口不合理、实现不了、缺东西）先写在结果文件开头，严重问题等 Muse 拍板再开工；小问题自己定、写清楚就行。

## 做什么
1. `us-env/us_env/nodes.py`：
   - `discover_configs()`：尝试本机已知路径找 Clash Verge / Clash Meta 配置（Windows 常见位置都试一遍），返回找到的配置源；找不到就返回空列表并记原因，不编造。
   - `load_nodes(source)`：解析配置（PyYAML，见 `us-env/requirements.txt`），筛出美国节点（按节点名/配置里的地区信息识别，识别不出写 "US"）；节点对象按设计 §3.1 的 `Node` 结构，凭据只放内存。
   - `sample-config/` 里放一份假的示例 Clash 配置（节点名、地址、secret 全是假值，仅供开发自测）。
2. `us-env/us_env/health.py`：
   - `probe(node)`：测延迟（TCP/HTTP）+ 测速（小文件下载探针），失败就标 `ok=False`，不编数字。
   - `rank(nodes)`：按延迟 60% + 速度 40% 打分排序；`best(nodes)` 返回最优。
3. 依赖：只用标准库 + PyYAML；`us-env/requirements.txt` 写清。

## 验证
- 在开发机上用 `sample-config/` 假配置跑通：节点列表能出来、排序有依据、失败节点标出来。
- 自带简单自测（`python -m us_env.health` 之类的入口能跑通并打印结果）。
- 仓库里没有任何真凭据；跑一遍密钥模式自查。

## 交付
- 结果写 `results/2026-12-17-doubao-usenv-engine.result.md`，自评写 `results/2026-12-17-doubao-usenv-engine.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 结果里写清：做了什么、怎么测的、哪些是实测、哪些还没验证（比如真机 Clash 配置路径需老大实机验证）。
- 提交信息带 `[skip ci]`。
