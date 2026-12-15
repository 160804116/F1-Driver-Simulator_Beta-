# 模式可读范围（唯一正本）

> 本表是 A / B 两模式可读范围的唯一正本，两张模式卡不复制本表。
> 解析根：`<RULES>` = `rules/`，`<GM>` = `gm/`，`<SAVE>` = `saves/{ACTIVE}`，`<YEAR>` = `<SAVE>/manifest.json.season`。
> **可读 ≠ 可写。** 可写范围只由 `AGENTS.md` §三 的写入权限表决定，本表不授权任何写入。

---

## 一、共同可读，读法不同

| 文件 | A 游戏主持人 | B 编辑·维护 |
|---|---|---|
| `AGENTS.md` | 常驻；重 §零 / 一 / 二 / 三 / 四 | 常驻；重 §一 / 二 / 三 |
| `gm/modes/_scope.md` | 必读 | 必读 |
| `gm/modes/A_游戏主持人.md` / `B_编辑维护.md` | 读自己那张 | 读自己那张 |
| `gm/tools/routes.json` | 只读当前 WF 段（由 `state.py` 输出，不手读全表） | 可读全表：路由、步骤、handoff、transitions |
| `gm/skills/_contract.md` | 按需：注入裁剪、冲突裁决 | 必读：R0–R5、黑名单、预算 |
| `gm/skills/_index.md` | 按需：确认 Skill 写权限与预算 | 必读：索引与依赖 |
| `rules/` 各份正本 | 按 `《文件》§节` 锚点检索，读到节为止 | 可全量，逐条核对 |
| `<SAVE>/` 运行数据 | 按 Skill 声明直读所需节 | 仅只读核对结构，不作治理依据 |
| `templates/save_skeleton/**` | **仅新建分支**：照骨架建档，完成即退出 | 维护骨架本身时读 |

---

## 二、仅 A 游戏主持人可读

| 类别 | 具体文件 |
|---|---|
| 当前执行上下文 | 当前 `gm/workflows/WF{1-8}_*.md` 一个；当前 `gm/skills/<域>/<编号>_*.md` 一个；`gm/.out/WFx_stepN.md` **仅当前步** |
| 存档运行数据 | `manifest.json`、`archive_index.json`、`character/车手档案.md`、`seasons/<Y>/weekend.json`、`过程流.jsonl`、`过程流摘要.md`、`active_threads.md`、`arc_summary.md`、`round_digest.jsonl`、`npc_sv.json` |
| 例外检索 | `R{xx}/周末记录.md` 仅单条片段（≤200 字），须先声明 `豁免:` 并标 `[检索: R{xx}#关键词]` |
| 只跑不读 | `state.py`、`router.py`、`phase.py`、`assemble.py`、`extract_flow.py`、`audit_flow.py`、`dice_roll.py`、`doctor.py` |
| 条件加载 | `rules/建档手册.md` + `templates/save_skeleton/`，仅新建分支，完成即退 |

---

## 三、仅 B 编辑·维护可读

| 类别 | 具体文件 |
|---|---|
| 架构与运维 | `CLAUDE.md`、`gm/tools/README.md`、`gm/tools/*.py`（含 `migrate.py`、`backfill_digest.py`、`temp_dice.py`） |
| 规则治理 | `rules/版本日志.md`、`rules/历史文件/**`、`rules/README.md` |
| 反馈归档 | 根目录 `体验记录.txt` —— 只做归类与状态更新，不改规则、不动存档 |
| 预演与历史 | `drafts/**`（可读可评审，**禁止注入**）；`<SAVE>/logs/**` |
| 骨架与测试 | `templates/save_skeleton/README.md`、`.agent-notes.md`、`test/.agent-notes.md`、`test.log/链路测试记录.md` |
| 入口配置 | `start-claude.ps1`、`f1_md.code-workspace` |

---

## 四、两侧禁止

### 4.1 A 游戏主持人禁读

- `rules/版本日志.md`、`rules/历史文件/**`
- 根目录 `体验记录.txt`
- `drafts/**`
- `rules/README.md`（入局优先级表属文档治理内容）
- `threads_archive.md`、任意历史站 `周末记录.md` 全文
- `round_digest.jsonl` 全量、`arc_summary.md` 的「附：前一阶段摘要」
- `CLAUDE.md`、`gm/tools/*.py` 源码（工具只跑不读）
- `test/`、`test.log/`
- 非当前步的 `.out` 装配包

### 4.2 B 编辑·维护禁写

- 不产游戏事实：不写 `<SAVE>/` 运行数据（`weekend.json`、`过程流.jsonl`、`周末记录.md`、`npc_sv.json`、`round_digest.jsonl`、`arc_summary.md`、`active_threads.md`、`车手档案.md`）
- 不写 `rules/`，除非 WF6 + 元指令
- `drafts/` 可写，但写进去的内容不得被任何模式当作已落盘事实

---

## 五、检索锚定

1. 运行期任何关键词检索，路径必须是 `<SAVE>/...`；**禁止**对 `saves/`、`saves/**`、仓库根发起检索。
2. 跨档操作（归档 / 迁移 / 比对）属 B 模式，须显式写全 `<save_id>`，输出首行标 `[跨档: <save_id>]`。
3. 装配层天然隔离（`assemble.py` 只装 `<SAVE>` 下的源），风险只在模型自由检索这一层。
4. 状态探测（读 `saves/ACTIVE`、`manifest.json`）不属于检索，不受第 1 条限制。
