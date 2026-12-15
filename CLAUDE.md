# CLAUDE.md

## 这是什么

《F1赛车传奇》单人跑团（GM）系统的工作区，不是常规软件项目。Python 工具只负责状态读取、路由、上下文装配与体检；真正的“玩法”由 Markdown 里的 rules / workflows / skills 驱动。模型在单终端里按 `[NEXT]` 逐步执行 Skill，只写该 Skill 声明的文件。

三层权威文档，分工不要混淆：

| 文件 | 负责 |
|---|---|
| `AGENTS.md` | 入口分发（询问 A/B 模式）+ 跨模式纪律（分区、写入权限、上下文预算） |
| `gm/modes/` | A 游戏主持人与 B 编辑·维护两套模式卡；`_scope.md` 是可读范围唯一正本 |
| `gm/skills/_contract.md` | 上下文装配契约（注入什么、禁什么、冲突怎么裁） |
| 本文件 | 需要读多个文件才能拼出的整体架构与开发/运维命令 |

`AGENTS.md` 只做分发，不含模式提示词。模型确认模式后才读对应卡；两卡的可读范围都指向 `gm/modes/_scope.md`。

## 三分区

| 路径 | 内容 | 可写性 |
|---|---|---|
| `rules/` | 全部规则正本（含 `历史文件/`，运行期不加载） | 只读；唯一例外是 M05 写 `版本日志.md`（仅 WF6） |
| `gm/` | `skills/`、`workflows/`、`tools/`、`.out/` | 只读；`.out/` 是 `assemble.py` 生成的注入包，不手改 |
| `saves/` | `ACTIVE` 指针 + `<ACTIVE>/` 存档数据（当前为 `cooper_main/`） | 按下方“唯一写入者”表 |
| `templates/save_skeleton/` | 空存档骨架，附开新档步骤（见其 `README.md`） | 只读 |
| `drafts/` | 未执行预演稿 | 只读，**禁止注入** |

`rules/` 里也不能放数据，`saves/` 里也不能放规则副本；`doctor.py` 会按这条判阻断。

## 常用命令

全部从仓库根执行，脚本零第三方依赖（Python 3.9+）。路径默认写死为 `F:\Files\f1_md`，换机器时设 `F1_ROOT`。

```bash
export F1_ROOT="F:/Files/f1_md"

# 运行期循环
python gm/tools/state.py                    # 会话开始/压缩后/玩家说“继续”：[STATE] + [NEXT]
python gm/tools/router.py --input "<原话>"   # 玩家原话带动作词时覆盖 [NEXT]
python gm/tools/phase.py --to <phase>       # 阶段切换（manifest.phase 的唯一写入入口）
python gm/tools/extract_flow.py --round 15  # 正赛冲线后：过程流 → 事件弧摘要.md
python gm/tools/assemble.py --wf WF3 --step 2   # 装配本步注入包 → gm/.out/WF3_step2.md
                                                # --print 只是额外回显，仍会写文件
python gm/tools/dice_roll.py --sv 72 --n 1   # 唯一骰源，禁止心算/编数

# WF8 结算前（J02 之前）
python gm/tools/audit_flow.py --round 13     # 过程流审计；1 = 阻断结算

# 落盘后或改锚点后
python gm/tools/doctor.py                   # 全套体检；退出码 1 = 有阻断
python gm/tools/check_refs.py               # Skill 锚点校验；1 = MISSING/DRAFT，2 = 仅 WEAK
```

没有 build / lint / test 套件；`doctor.py` 与 `check_refs.py` 就是本项目的验证器。工具 README 里关于 DRAFT 数量的段落是历史状态，以实跑 `check_refs.py` 为准。

一次性运维工具（运行期不用）：`migrate.py`（旧布局迁移，默认 dry-run）、`backfill_digest.py`（digest / manifest 回填）。详见 `gm/tools/README.md`。

**不要在工作流中途重跑 `state.py`**：`manifest.phase` 只在工作流收尾时由 `phase.py` 写，中途重跑只会得到同样的 `[NEXT]`。按 `[NEXT]` 给出的序列走下一步即可。

## 架构

### 1. 唯一映射源：`gm/tools/routes.json`

`phase → 工作流`（`node_routes` / `meta_routes`）、`工作流 → 步骤 → Skill / 注入源 / 规则锚点`（`workflows`）与允许的阶段切换（`transitions`）只存在这一份。`router.py`、`state.py`、`assemble.py`、`doctor.py`、`phase.py` 都读它；`AGENTS.md`、`_index.md` 不存副本。要改路由、某步的注入源或阶段切换规则，只改 `routes.json`。

### 2. 状态机与路由

状态只认 `<SAVE>/manifest.json` 的 `phase` / `settled` / `last_round` / `arc_id`；缺失时 `layout.py` 才退回 `archive_index.json` 推断。

`router.py` 是权威。活跃工作流内**节点轨优先**：`media_day` / `post_race` / `settlement` 时元指令不重路由；比赛锁定期（`qualifying`/`race`）只有 `存档/暂停/恢复/读档/修订规则/改规则/版本` 能穿透。锁定期里“结算”“赛后再说”等是场景语言，不触发 WF3。

### 3. 工作流文档 vs `routes.json` 步骤数的区别

工作流 `.md` 写的是**含人工检查点**的完整时序（如 WF8 有 9 行，其中“成绩表/确认门/落盘门”没有 Skill）；`routes.json` 的 `steps` 只列**需要装包的 Skill 步骤**（WF3 为 3 步，WF8 为 6 步）。`assemble.py` 和 `router.py` 只认 `routes.json`；执行时按工作流文档补齐无 Skill 的检查点。

### 4. 注入包：`assemble.py`

每个 Skill 步骤执行前装一次包，输出到 `gm/.out/WFx_stepN.md`。固定骨架、顺序不可变，见 `_contract.md` §五。

- 正文预算 ≤4000 字；提取块（过程流事件弧 ≤4000、`active_threads` 提取 ≤1200）另计，合计 ≤5200 字。正文超预算按 R1 > R2 > R2b > R4 > R3 > R5 裁剪。原始 `过程流.jsonl` 不整段注入；事件弧摘要不含 SV/骰值，判定明细按弧头 `seq a–b` 直读原文。
- `[装配不全]` 非空时**不要开工**，先补数据或按契约降级并标注。
- **零数值原则**：包内不得出现任何角色数值（属性、技能、部件账本、关系、战绩）。数值唯一源是 `<SAVE>/character/车手档案.md`，需要时运行时直读，读完即弃，不写入任何落盘文件。`assemble.py` 有机械护栏：`PROFILE_SECTIONS` 含数值节名会直接退出，R5 命中黑名单词会标 `[装配不全] R5 数值泄漏`。
- `[SOURCES]` 的各文件日期不一致，说明存在漂移，先跑 `doctor.py`。

### 5. 数据流与唯一写入者

```text
WF1/WF2 J05 ──> weekend.json·race_anchors    （首次全量，排位前/正赛前只更新变化）
WF2/N03 ──追加──> R{xx}_*/过程流.jsonl        （每个决策点一行，seq 连续；event 行可带 anchor；
                                                 kind=media 采访素材 / kind=npc_sv NPC 估值）
WF3/1a extract_flow ──读过程流──> R{xx}_*/过程流摘要.md  （事件弧+seq 范围，只此一次）
WF3/J07 ──读过程流事件弧＋anchors──> weekend.json·race_brief  （赛后要点，发布会主源）
WF1/WF8 N05 ──追加──> 过程流 kind=media 行     （采访素材，不向玩家播报）
WF8/audit_flow ──读过程流──> 阻断/警告清单    （J02 之前；只读，退出码 1 = 阻断）
WF8/J02 ──读事件弧摘要＋按 seq 回查原文＋race_brief＋anchors──> 周末记录.md + weekend.json + npc_sv.json  （玩家确认后写）
WF8/M02 ──> active_threads.md / threads_archive.md
WF8/M03 ──> 车手档案.md 的标签节（属性行由 J02 写）
WF8/M06 ──追加──> round_digest.jsonl          （每站一行，≤400 字）
WF1/M02 ──> active_threads.md
WF4/M01 ──> arc_summary.md                    （只追加/重写末尾两节）
WF6/M05 ──> rules/版本日志.md
WF7/J06 ──> 下一站 weekend.json 骨架 + 车手档案 状态行/槽位收益
WF7 收尾 ──> manifest.json                    （phase=media_day）
WF3 收尾 ──> manifest.json                    （phase.py --to settlement）
流程收尾 ──> manifest.json                    （phase.py：WF1 收尾 / WF2 退出 / WF8 落盘门 / WF7 收尾）
```

| 文件 | 唯一写入者 |
|---|---|
| `R{xx}_*/过程流.jsonl` | N03（只追加，全部 `kind`）/ N05（仅 `kind=media`） |
| `R{xx}_*/过程流摘要.md` | `extract_flow.py`（正赛冲线后按事件弧生成；可重跑覆盖，原文不改写） |
| `R{xx}_*/weekend.json` | J02（race/settlement）/ J03（仅 `event_candidates`）/ J05（仅 `race_anchors`；旧档缺失时补建骨架）/ J06（下一站最小身份字段）/ J07（仅 `race_brief`，并推进 `race_anchors[].status`） |
| `R{xx}_*/周末记录.md` | J02 |
| `seasons/<Y>/npc_sv.json` | J02（结算确认后） |
| `round_digest.jsonl` | M06（只追加） |
| `active_threads.md` + `threads_archive.md` | M02 |
| `arc_summary.md` | M01 |
| `character/车手档案.md` | J02（结算数值）/ J06（休赛周状态行与槽位收益）/ M03（标签节） |
| `manifest.json` | `phase.py`（WF1 收尾、WF2 退出、WF3 收尾、WF8 落盘门、WF7 收尾） |
| `rules/版本日志.md` | M05（仅 WF6） |

叙事类 Skill：N01/N02/N04 只读；N03 追加过程流全部 `kind`；N05 仅追加 `kind=media`。产出交 J/M 落盘。

### 6. 记忆分层与派生顺序

| 层 | 文件 | 用途 |
|---|---|---|
| 短期 | `weekend.json`、`过程流.jsonl` | 本站事实与判定复现 |
| 站级 | `round_digest.jsonl` | 跨站总结的固定成本输入（一行/站） |
| 中期 | `arc_summary.md` | 3–4 站一个 mini-arc 的方向性摘要 |
| 长期 | `active_threads.md` / `threads_archive.md` | 未结清线索；archive 运行期不加载 |
| 角色 | `character/车手档案.md` | 数值与标签的唯一来源 |

**派生不许超前于事实**：`round_digest` 与 `arc_summary` 只能反映已落盘/已结算的站；`doctor.py` 分开比较“落盘日期组”（`last_updated`）与“赛事日期组”（`as_of`），不要混比。

### 7. 冲突裁决（`_contract.md` §六）

`weekend.json` > `arc_summary.md`；`round_digest.jsonl` > `arc_summary.md`；`weekend.json` > `round_digest`（但 digest 要追加 correction 行）；`active_threads.md` > 档案标签；`manifest.phase` > 会话内推断；规则文件之间按《游戏流程增补规则》头部优先级条款。裁决后必须标 `[冲突已裁: A > B｜理由]`，禁止静默取一个。

## 硬约束与常见坑

1. **一次只服务一个存档**：`saves/ACTIVE` 一行一个 save_id；跨档引用或合并数据 = 数据污染。
2. **规则只读**：`rules/` 只由人类元指令修改；改规则走 WF6，并遵守版本控制约定（机制性变更派生新版本文件，细节补全就地修改，同步《版本日志》）。
3. **引用格式必须是可校验的 `《文件名》§节`**：不要写“见前述”“同上”。改过 Skill 锚点后必跑 `check_refs.py`，`MISSING` 必须修。
4. **Skill 里不写绝对路径**：用 `<RULES>` / `<GM>` / `<SAVE>` / `<YEAR>` 占位符，由 `layout.py` 解析。
5. **`drafts/**` 是未执行预演稿**：禁止装配，也不代表已落盘事实。
6. **一次工作流最多 8 个 Skill**；WF1 与 WF4 同轮出现时先落 WF1，WF4 另起一轮。
7. **规则按锚点检索，不整篇加载**；常驻上下文只有 `AGENTS.md`、当前 workflow、当前 Skill。
8. **脚本不调用模型**：单终端里模型自己读 `.out/*.md` 与 Skill 文件；没有 API 配置或 tier 映射。
9. **`arc_summary` 只支持累积式**：解析器找 `## Arc N` 块并重写末尾两节；单弧式（`## 一/二/三`）会抽空。
10. **`weekend.json` 字段名硬编码**：`assemble.py` 认 `race` / `post_race` / `settlement` / `event_candidates` / `race_anchors` / `race_brief`，改字段要同改脚本。
11. **digest 回填只能填 `weekend.json` 里已有的东西**：缺 `weekend.json` 的站只能进 `pending_rounds`。
12. **WF6 注入包最小是正常的**：M05 不需要存档上下文，通常只有 R1 规则节选 + 骨架，不要因为段落少判定装配失败。
13. **WF8 结算前必过 `audit_flow.py`**：第 1a 步在 J02 之前跑；退出码 1（批量掷骰/预掷/seq 跳号）时把阻断交玩家裁定补录或标欠档，不得跳过审计结算。
14. **Git 约定**（见 `test/.agent-notes.md`）：不要自主执行 `git add` / `git commit`；改动留在工作区，由用户核查后提交。
15. **赛前锚点与赛中干预走 §一.9**：J05 写 `weekend.json·race_anchors`；N03 按 §一.9.2 分级；罚则位置化（5s=1 位、10s=2 位），不追踪秒数、不加 SV 修正。

## 延伸阅读

- `AGENTS.md` — 运行期调度与一条命令在什么节点跑
- `gm/tools/README.md` — 工具分工、doctor 六组检查、check_refs 五种状态、装配包结构
- `gm/skills/_contract.md` — 三分区解析、六件套、R0–R5 白名单、禁止注入、冲突裁决
- `gm/skills/_index.md` — Skill 索引、写权限、上下文预算
- `rules/README.md` — 规则文件的入局优先级（P0/P1/P2/P3）
- `templates/save_skeleton/README.md` — 开新档完整步骤（复制骨架 → manifest → 建档 → ACTIVE → 自检）
