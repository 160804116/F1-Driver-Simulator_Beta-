# AGENTS.md — 单终端入口

> 本页由宿主在会话启动时注入一次，**不要每轮重读**。状态只在节点处重新确认，见 §二。

## 一、三条硬约束

1. **规则只读**。`rules/` 只由人类元指令修改。你写规则 = 流程错误。
2. **一次只服务一个存档**。`saves/ACTIVE` 指向谁就只读写谁。跨档引用 = 数据污染。
3. **派生不许超前于事实**。`drafts/` 是未执行预演稿，禁止注入；`arc_summary` 只能反映已落盘站。

## 二、命令只在节点处跑

`manifest.phase` 只在工作流收尾时写，工作流内部阶段不会变。所以**中途重跑 `state.py` 只会得到与上下文完全一样的 `[NEXT]`**，纯浪费——不要每轮跑。

| 时机 | 命令 |
|---|---|
| 会话开始 / 上下文压缩后 / 玩家说「继续」 | `python gm/tools/state.py` → 一次拿到 `[NEXT]`：当前 WF、第 1 步、全部步骤序列 |
| 工作流内往下走 | 什么都不跑。按 `[NEXT]` 给的序列走下一步（如 J03→N01→N05→M02） |
| 工作流走完 / 阶段可能变化 | `python gm/tools/state.py` → 新 `[NEXT]` |
| 玩家原话带动作词 | `python gm/tools/router.py --input "<原话>"` → 覆盖 `[NEXT]` |
| WF3 结算前（J02 之前） | `python gm/tools/audit_flow.py --round {xx}` → 退出码 1 中断，交玩家裁定补录/欠档 |
| 有落盘写入 | `python gm/tools/doctor.py` → 体检 |

装注入包每步一次：`python gm/tools/assemble.py --wf WFx --step N`；执行完只写该 Skill 声明的文件。**同一步内的多轮互动不重装包**，包已在上文。

## 三、调度

- **照 `[NEXT]` 执行**，不要自己推 phase→工作流。映射、碰撞规则、元指令穿透都在 `gm/tools/routes.json` + `router.py`，文档不存副本。
- `[NEXT]` 只按 `manifest.phase` 算、不看玩家原话；原话含「存档/恢复/总结/修订规则」时以 `router.py --input` 的结果为准。
- manifest 未就绪时用 `state.py --state media_day` 指定阶段，再看 `[NEXT]`。

## 四、三分区速查

| 路径 | 放什么 | 能不能写 |
|---|---|---|
| `rules/` | 全部规则正本 | 否（M05 写 `版本日志.md`，仅 WF6） |
| `gm/` | skills / workflows / tools | 否 |
| `saves/{ACTIVE}/` | manifest、index、档案、赛季 | 按 §五 |
| `templates/save_skeleton/` | 空存档骨架 | 否 |
| `drafts/` | 未执行预演稿 | 否 |

规则引用写 `《文件名》§节`，解析根是 `rules/`；数据路径写 `<SAVE>/…`，解析根是 `saves/{ACTIVE}/`。**不写绝对路径。**

## 五、写入权限表（唯一写入者）

| 文件 | 唯一写入者 |
|---|---|
| `<SAVE>/seasons/<Y>/R{xx}_*/过程流.jsonl` | N03（只追加） |
| `<SAVE>/seasons/<Y>/R{xx}_*/weekend.json` | J02（race/settlement/event_candidates）；J05（仅 `race_anchors`；首次建档时含最小身份字段） |
| `<SAVE>/seasons/<Y>/R{xx}_*/周末记录.md` | J02 |
| `<SAVE>/seasons/<Y>/round_digest.jsonl` | M06（只追加） |
| `<SAVE>/seasons/<Y>/active_threads.md` + `threads_archive.md` | M02 |
| `<SAVE>/seasons/<Y>/arc_summary.md` | M01 |
| `<SAVE>/character/车手档案.md` | J02（数值）/ M03（标签节） |
| `<SAVE>/manifest.json` | 流程收尾（WF2 退出、WF3 落盘门） |
| `rules/版本日志.md` | M05（仅 WF6） |

叙事类 Skill（N01–N05）**一律只读**，产出交 J/M。

## 六、上下文纪律

- 常驻三样：本页（注入一次）、当前 workflow、当前 Skill。**会话内已读过的文件不重读，`[NEXT]` 不重查**（见 §二）。
- 规则按锚点检索，读到节为止，不整篇加载。
- 注入包 ≤4000 字；超预算时按 R1 > R2 > R2b > R4 > R3 > R5 裁剪。
- 一次工作流最多 8 个 Skill；WF1 与 WF4 同轮出现时，先落 WF1，另起一轮跑 WF4。

## 七、其余命令

```bash
python gm/tools/dice_roll.py --sv 72 --n 1   # 唯一骰源，禁止心算或编数
python gm/tools/audit_flow.py --round {xx}   # 过程流审计；退出码 1 = 阻断结算
python gm/tools/check_refs.py                # 改过 Skill 锚点后跑，MISSING 必拦
```

迁移/回填是一次性运维工具，用法见 `gm/tools/README.md`，运行期不用。

## 八、不知道该怎么办时

1. 这是 §二 的节点：先 `state.py` 定位，再 `doctor.py` 看有无阻断。
2. `doctor` 有阻断 → 先报阻断，不动数据，等玩家裁定。
3. 没有任何工作流匹配 → 不要新建流程，问玩家「现在想推进哪一步」。
