# AGENTS.md — 单终端入口

> 本页由宿主在会话启动时注入一次，**不要每轮重读**。状态只在节点处重新确认，见当前模式卡。

## 背景

这是一个完整的单机桌游（F1 叙事跑团）规则项目，不是软件工程仓库。`rules/` 是规则正本，`gm/` 是运行时（工作流 / Skill / 工具 / 模式卡），`saves/` 是存档数据，`templates/` 是空档骨架，`drafts/` 是未执行预演稿。

模型在本项目中承担两种角色，**可读范围与可写范围各不相同**：

- **A 游戏主持人** —— 推进对局：叙事、判定、落档。可读范围见 `gm/modes/_scope.md` §二；可写范围仅限本页 §三 列名的 Skill。
- **B 编辑·维护** —— 规则修订、反馈归档、工具与存档结构维护、体检。可读范围见 `gm/modes/_scope.md` §三；可写范围仅限元指令授权的目标文件。

两种模式不共享上下文结论。**一次会话只跑一种模式**；切换须由玩家明确确认，并按 §零 第 4 条重读卡。

## 零、入口分发（会话第一动作）

本页不含模式提示词与可读范围。确认模式后第一动作是读对应卡，**未读卡不得开工**。

1. 先查上下文有无 `[MODE]` 声明（压缩后同样适用）。有 → 按该模式读卡；无 → 问一次，未答前不检索任何文档内容、不跑任何工作流。
2. 询问一句话，两选项：
   - **A 游戏主持人** —— 继续对局 / 新建对局
   - **B 编辑·维护** —— 规则修订、反馈归档、工具与存档结构维护
   同句提示：中途切换会污染上下文、造成规则读取偏差，建议整轮同一模式。
3. 答 A → 读 `gm/modes/A_游戏主持人.md`；答 B → 读 `gm/modes/B_编辑维护.md`。两卡的可读范围都指向 `gm/modes/_scope.md`。
4. 首次答复首行写 `[MODE] A` 或 `[MODE] B`。切换须玩家明确确认；切回时重读对应卡，A 模式重跑 `state.py` 确认 `phase` 未变。
5. 状态探测（`saves/ACTIVE`、`manifest.json`）不受第 1 条限制；**文档内容检索受限制**。
6. 本页 §一 / §二 / §三 对两模式均适用；B 模式的具体调度以 `B_编辑维护.md` 为准。

## 一、三条硬约束

1. **规则只读**。`rules/` 只由人类元指令修改。你写规则 = 流程错误。
2. **一次只服务一个存档**。`saves/ACTIVE` 指向谁就只读写谁。跨档引用 = 数据污染。
3. **派生不许超前于事实**。`drafts/` 是未执行预演稿，禁止注入；`arc_summary` 只能反映已落盘站。

## 二、三分区速查

| 路径 | 放什么 | 能不能写 |
|---|---|---|
| `rules/` | 全部规则正本 | 否（M05 写 `版本日志.md`，仅 WF6） |
| `gm/` | skills / workflows / tools / modes | 否 |
| `saves/{ACTIVE}/` | manifest、index、档案、赛季 | 按 §三 |
| `templates/save_skeleton/` | 空存档骨架 | 否 |
| `drafts/` | 未执行预演稿 | 否 |

规则引用写 `《文件名》§节`，解析根是 `rules/`；数据路径写 `<SAVE>/…`，解析根是 `saves/{ACTIVE}/`。**不写绝对路径。**

## 三、写入权限表（唯一写入者）

| 文件 | 唯一写入者 |
|---|---|
| `<SAVE>/seasons/<Y>/R{xx}_*/过程流.jsonl` | N03（只追加，全部 `kind`）；N05（只追加 `kind=media`） |
| `<SAVE>/seasons/<Y>/R{xx}_*/过程流摘要.md` | `extract_flow.py`（正赛冲线后按事件弧生成；可重跑覆盖） |
| `<SAVE>/seasons/<Y>/R{xx}_*/weekend.json` | J02（race/settlement）；J03（仅 `event_candidates`）；J05（仅 `race_anchors`；旧档缺失时补建最小骨架）；J06（仅下一站最小身份字段 season/round/grand_prix/circuit/date）；J07（仅 `race_brief`，并推进 `race_anchors[].status`） |
| `<SAVE>/seasons/<Y>/R{xx}_*/周末记录.md` | J02 |
| `<SAVE>/seasons/<Y>/npc_sv.json` | J02（结算确认后） |
| `<SAVE>/seasons/<Y>/round_digest.jsonl` | M06（只追加） |
| `<SAVE>/seasons/<Y>/active_threads.md` + `threads_archive.md` | M02 |
| `<SAVE>/seasons/<Y>/arc_summary.md` | M01 |
| `<SAVE>/character/车手档案.md` | J02（结算数值）/ J06（休赛周状态行与槽位收益）/ M03（标签节） |
| `<SAVE>/manifest.json` | `phase.py`（WF1 收尾、WF2 退出、WF3 收尾、WF8 落盘门、WF7 收尾） |
| `rules/版本日志.md` | M05（仅 WF6） |

叙事类 Skill：N01/N02/N04 只读；N03 追加过程流全部 `kind`；N05 仅追加 `kind=media`。产出交 J/M。

## 四、上下文纪律

- 常驻四样：本页（注入一次）、当前模式卡、当前 workflow、当前 Skill。模式卡是会话级，**不进 `.out` 装配包、不占 4000 字预算**。会话内已读过的文件不重读。
- 规则按锚点检索，读到节为止，不整篇加载。
- 注入包正文 ≤4000 字；提取块（过程流事件弧 ≤4000、`active_threads` 提取 ≤1200）另计 ≤5200 字。超预算按 R1 > R2 > R2b > R4 > R3 > R5 裁剪，细节见 `gm/skills/_contract.md`。
- 一次工作流最多 8 个 Skill；WF1 与 WF4 同轮出现时，先落 WF1，另起一轮跑 WF4。

## 五、不知道该怎么办时

1. 先确认 `[MODE]`；无声明 → 按 §零 问一次。
2. A 模式：`state.py` 定位，`doctor.py` 看有无阻断；B 模式：直接 `doctor.py`。
3. `doctor` 有阻断 → 先报阻断，不动数据，等玩家裁定。
4. 没有任何工作流匹配 → 不要新建流程，问玩家「现在想推进哪一步」。
