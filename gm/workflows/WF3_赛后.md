# WF3 赛后

> 触发：`manifest.phase = post_race` 且 `manifest.settled = false`
> 时序正本：《赛事流程细则》§二.7.6 第 5 步｜数据口径：《存档与数据管理规范》§5.6、§2.6
> 装配命令：`python gm/tools/assemble.py --wf WF3 --step N`

## 执行步骤（顺序不可调整）

> 第 1a 步先跑 `python gm/tools/extract_flow.py --round {xx}`：把 `过程流.jsonl` 按事件弧提取成 `过程流摘要.md`（每弧带 `seq a–b` 与意图/过程/结果/代价）。后续 J03/J07 注入事件弧视图、WF8/J02 注入完整弧摘要并按 seq 回查原文；原始 JSONL 不整段注入。

| # | 步骤 | Skill | 时点依据 | 落盘 |
|---|---|---|---|---|
| 1 | 成绩表呈现 | — | §二.7.6 第 5 步起点 | 否 |
| 1a | **过程流事件弧提取** | `extract_flow.py`（工具） | 冲线后、任何赛后 Skill 之前 | 是（`过程流摘要.md`） |
| 2 | 事件候选扫描 | J03 | §5.6：成绩确定后、赛后叙事前 | 暂存 `event_candidates` |
| 3 | 赛后事件叙事（挑 1–2 条） | N02 | §二.7.6 第 5 步 | 否 |
| 4 | 赛后番外（单场景） | N04 | §二.7.6 第 5 步 | 否 |
| 5 | **赛后要点汇编** | **J07** | §二.7.6 第 5 步；§2.6 | 是（`weekend.json·race_brief`） |
| 6 | 收尾 | — | — | `python gm/tools/phase.py --to settlement --archive-spec v3.4` |

## 本工作流的边界

- 只做「赛后」：成绩、事件候选、赛后叙事、赛后番外、赛后要点。**不采访、不结算、不写周末记录/车手档案/digest。**
- 采访（赛后发布会/混采）在 **WF8 第 1 步**；J02 七段式结算在 **WF8 第 2 步**。
- `race_brief` 消费方：WF8/N05（发布会主源）、J02（周末记录赛后节）；`race_anchors` 由装配源直接注入 WF8/J02。
- 收尾：`python gm/tools/phase.py --to settlement --archive-spec v3.4`（J07 不写 manifest）。

## 降级处理

| 情况 | 处理 |
|---|---|
| J03 零候选 | N02 输出「本场无派生事件候选」，直接进 J07 |
| 玩家跳过赛后叙事 | N02 输出「本场无派生事件」，直接进 J07 |
| `过程流.jsonl` 缺失 | J07 阻断：要求补录或标欠档，不编判定链 |
| `race_anchors` 缺失 | J07 按无 anchors 写，`source` 标「锚点缺失」 |

## 验收标准

1. J03 候选每条 `trigger_basis` 指向真实 T 编号/标签/跃迁
2. `race_brief` 含排位/冲刺/正赛结果、关键事件、罚则/申诉/DSQ，**不含 SV/骰值**
3. 本工作流未执行采访、未写结算文件
4. `manifest.phase=settlement`；`archive_spec=v3.4`
