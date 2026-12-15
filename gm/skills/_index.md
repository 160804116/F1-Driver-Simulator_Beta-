# skills/_index.md — Skill 索引与依赖注入

> 单终端运行：会话开始跑一次 `state.py` 拿 `[NEXT]` → 按序列逐步加载 Skill。工作流内部不重查状态，见 `AGENTS.md` §二。
> **本文件不绑定模型。** 单终端只有一个模型；需要控制的是上下文预算与写权限，不是供应商。

---

## 一、状态行与路由

```bash
python gm/tools/state.py
# [STATE] layout=v3.1 save=cooper_main season=2021 R11 匈牙利 2021-08-01 phase=media_day settled=true arc=2021_A3 ruleset=v2.0 digest=11/11 current=R12
# [NEXT] WF1 赛前发布会 ｜ 第1步 J05 ｜ 共 7 步 J05→J03→N01→N05→N01→N01→M02 ｜ 节点轨: phase=media_day
```

**路由权威值 = `[NEXT]` 行**。`phase→工作流` 与 `工作流→步骤` 只在 `gm/tools/routes.json`（`router.py` / `assemble.py` 共读），本文不存副本。

**`phase` 只认 `manifest.json`。** 工作流收尾用 `python gm/tools/phase.py --to <phase>` 回写，再进下一轮。

---

## 二、Skill 索引

| 编号 | 文件 | 写权限 | 依赖注入 | 上下文预算 |
|---|---|---|---|---|
| N01 | `narrative/N01_赛前发布会生成.md` | 只读 | 故事线 + 近 3 站 digest + 线索相关行 + 标签节 + 本站背景一行 | ≤2500 字 |
| N02 | `narrative/N02_赛后事件叙事.md` | 只读 | `weekend.json·event_candidates` + 相关线索 | ≤2000 字 |
| N03 | `narrative/N03_正赛判定与播报.md` | 追加 `过程流.jsonl`（全部 `kind`，含 `media`/`npc_sv`） | 属性/部件速查（直读）+ 实时比赛状态 + 判定规则节 + NPC 速查表（直读）+ `race_anchors` | ≤3000 字 |
| N04 | `narrative/N04_赛后番外.md` | 只读 | 关系节 + 相关线索 | ≤1500 字 |
| N05 | `narrative/N05_采访交互.md` | 追加 `过程流.jsonl`（仅 `kind=media`） | 当前媒体标签 + 近 3 站 digest 要点 + `race_brief` + 本周 media 行 | ≤1500 字 |
| J02 | `judgment/J02_数值结算.md` | 写 `周末记录.md` + `weekend.json`（race/settlement）+ `npc_sv.json` + `车手档案.md` 数值节 | `过程流事件弧`（按 seq 回查原文） + `race_brief` + `race_anchors` + 档案现值 + `audit_flow.py` 通过 | — |
| J03 | `judgment/J03_题材与事件候选扫描.md` | 写 `weekend.json·event_candidates` | digest 区间 + 线索全量提取 + 标签 + `过程流事件弧`（赛后） | — |
| J04 | `judgment/J04_层级跃迁检测.md` | 只读（产出交 M03） | 层级轨迹 + 当前积分 | — |
| J05 | `judgment/J05_赛前锚点盘点.md` | 写 `weekend.json·race_anchors` | 现实记录 + 线索全量 + 近 3 站 digest | — |
| J06 | `judgment/J06_休赛周结算.md` | 写 `车手档案.md` 数值节 + 下一站 `weekend.json` 最小骨架 | 状态行 + 槽位规则 + 下一站赛历 | — |
| J07 | `judgment/J07_赛后要点汇编.md` | 写 `weekend.json·race_brief` + `race_anchors[].status` | `过程流事件弧`（按弧挑高光；成功等级保留、SV/骰值剔除）+ `race_anchors` + 本站身份 | — |
| M01 | `memory/M01_arc摘要生成.md` | 写 `arc_summary.md` | digest 区间 + 线索全量 + 上份故事线 | ≤4 行 digest |
| M02 | `memory/M02_线索账本更新.md` | 写 `active_threads.md` / `threads_archive.md` | 本场要点 + 候选 | — |
| M03 | `memory/M03_档案标签更新.md` | 写 `车手档案.md` 标签节 | 本场结果 + J04 结论 | — |
| M04 | `memory/M04_存档恢复自检.md` | 只读 | 六件套 | — |
| M05 | `memory/M05_版本日志维护.md` | 写 `rules/版本日志.md` | 元指令原文 + 变更清单 | — |
| **M06** | `memory/M06_站级摘要登记.md` | 写 `round_digest.jsonl` | weekend + 线索增删 + 标签变动 | — |

---

## 三、加载纪律

1. **按节点加载，不预加载**。一次把 14 个 Skill 塞进上下文，等于把单体 Prompt 换个文件名。
2. **一次工作流最多 8 个 Skill**（硬上限；当前最多为 WF1 的 7 步）。超过说明拆分过细。
3. **规则按锚点检索，不整篇加载**。`《X》§y` 即定位，读到节为止。
4. **常驻四样**：`AGENTS.md`、当前模式卡（`gm/modes/`）、当前 workflow、当前 Skill。模式卡是会话级，不进装配包、不占正文预算。
5. **跨工作流不合并**：WF1 与 WF4 同轮出现时，先落 WF1 会话产物，另起一轮跑 WF4。
