# orchestrator — 状态 / 装配 / 校验 / 迁移

单文件脚本，零第三方依赖，Python 3.9+。目标位置是 `gm/tools/`（与 `skills/`、`workflows/` 同级）。

```bash
export F1_ROOT="F:/Files/f1_md"

python state.py                        # 1. 状态 + [NEXT] 下一步（每轮第一步）
python router.py --input "周四发布会"     # 2. 同上，仅看路由与步骤（含关键词/元指令判定）
python phase.py --to qualifying         # 2.5 阶段切换（manifest.phase 唯一写入入口）
python extract_flow.py --round 15       # 2.8 过程流事件弧提取 → 过程流摘要.md（正赛冲线后）
python extract_flow.py --round 15 --stdout --mode highlights|events  # 预览弧视图（不落盘）
python assemble.py --wf WF1 --step 2    # 3. 装配注入包 → .out/WF1_step2.md
python dice_roll.py --sv 72             # 4. 唯一骰源
python audit_flow.py --round 13         # 5. 过程流审计（T019 门禁；WF8 结算前）
python doctor.py                        # 6. 布局/路由/字段/日期/账本体检
python check_refs.py                    # 7. Skill 锚点校验
```

一次性工具（迁移/回填，跑完就不再用，不属于运行时）：

```bash
python migrate.py --root "$F1_ROOT"           # 旧结构迁移（默认 dry-run）
python backfill_digest.py --root "$F1_ROOT"   # digest / manifest 回填
```

本机托管解释器：`C:/Users/gygd/.workbuddy/binaries/python/versions/3.13.12/python.exe`

---

## 唯一数据源：`routes.json`

`phase→工作流`（`node_routes` / `meta_routes`）、`工作流→步骤→注入源`（`workflows`）与允许的阶段切换（`transitions`）**只有这一份**。

| 消费者 | 读什么 |
|---|---|
| `router.py` | 全表：路由判定 + 步骤 + handoff |
| `state.py` | 经 `router.route()` 生成 `[NEXT]` 行 |
| `assemble.py` | `load_plan()` 摊平成 `{(WF, step): sources/rules/skill}`；正文 4000 + 提取块 5200 |
| `phase.py` | 允许的 `from→to` 切换（`transitions`） |
| `doctor.py` | 校验：步骤文件是否存在、装配是否覆盖全部步骤 |

`AGENTS.md`、`skills/_index.md` **不再保存任何映射表**，只写「照 `[NEXT]` 执行」。要改路由，只改 `routes.json` 一处。

当前 **8 个工作流 / 24 个步骤**。早前 `assemble.py` 内联过 15 条计划，与 `routes.json` 各写一份，已漂移（WF4 少 2 步、WF6 整条缺失）——现在删掉了内联副本，`doctor.py` 的「路由表完整性」负责防止再分叉。

---

## 分工

| 脚本 | 输入 | 输出 | 失败含义 |
|---|---|---|---|
| `layout.py` | 工作区根 | 三分区路径解析（含旧结构兼容） | 被其他脚本 import，不单独跑 |
| `state.py` | 工作区根 | `[STATE]` + `[NEXT]` 两行 | 缺 manifest 告警，不阻断 |
| `router.py` | state + 玩家指令 | WF + Skill 序列 | 文件缺失标 `MISSING` |
| `phase.py` | 目标阶段 + manifest | `manifest.phase` / `settled` / `last_round` | 未定义的切换被拒绝（`--force` 可越过） |
| `extract_flow.py` | 过程流.jsonl | 过程流摘要.md（按事件弧：意图/过程/结果/代价 + seq 范围） | 缺过程流时退出 1 |
| `assemble.py` | WF + 步骤 | `.out/*.md` 注入包 | 正文/提取块超预算、装配不全写首行 |
| `dice_roll.py` | SV、次数 | 判定表（骰值+成功等级） | 不做修正，不重掷 |
| `audit_flow.py` | 过程流.jsonl | 阻断/警告清单 | 退出码 1 = 有阻断（补录或标欠档） |
| `doctor.py` | 工作区根 | 六组体检 + 二值结论 | 退出码 1 = 有阻断 |
| `check_refs.py` | skills/workflows | 锚点状态表 | MISSING/DRAFT/COPY 退出 1 |
| `migrate.py` | 旧结构根 | dry-run 计划 / 实际移动 | 默认不动文件 |
| `backfill_digest.py` | 存档 | digest 行 / manifest | 推断不出的字段写空并标 `backfill` |

---

## doctor 的六组检查

| 组 | 判什么 | 典型阻断 |
|---|---|---|
| 布局 | `rules/` 无数据、`saves/` 无规则、`ACTIVE` 不悬空 | 混装 → 路径解析不可信 |
| 装配包零数值 | `.out/*.md` 不得含属性表/部件账本（R1 规则节选除外：条文会合法引用节名） | 数值副本漂移 |
| 路由表完整性 | 步骤文件存在、空工作流、`node_routes` 指向、装配覆盖 | `routes.json` 与 Skill 脱节 |
| 存在性 | 六件套 | 缺 `weekend.json` |
| 日期 | 落盘组 / 赛事组分开比 | 派生文件超前 |
| 轮次与账本 | rounds == timeline == 目录；digest 覆盖 | 缺站未标 `pending_rounds` |
| 字段 | `phase` / `arc_id` / `save_id` / `archive_spec` | 无法自动路由 |

**只比一组日期会天天误报**：`last_updated` 是落盘日，`as_of` 是赛事日，语义不同。

**活动站例外**：J05 可能在赛前创建下一站目录（只写 `race_anchors` 与最小身份字段）。doctor 的轮次检查允许 `活动站 = last_round + 1`（phase=media_day/practice/qualifying/race）；日期、六件套与过程流仍取已结算站，不拿赛前占位文件与历史时间线硬比。

**空档例外**：新档 `last_round=0` 且尚无站目录时，没有“最近站”，六件套里的 `weekend.json` 缺失与空 timeline 的轮次比较不阻断；`assemble.py` 对 0 行 `round_digest.jsonl` 也不标 `[装配不全]`。开档步骤见 `templates/save_skeleton/README.md`。

---

## check_refs 的五种状态

| 状态 | 含义 | 处理 |
|---|---|---|
| `OK` | 文件与章节都找得到 | — |
| `DRAFT` | 正本无该章节，只在草案里有 | 转正前只能用 `--allow-draft` 演练 |
| `COPY` | 正本缺，仅另一副本有 | 先统一副本 |
| `WEAK` | 章节在，层级不完全匹配 | 改写锚点 |
| `MISSING` | 章节不存在 | 锚点失效，必须修 |

当前 `DRAFT=0`（v2.1续50 已把《存档与数据管理规范》v3.1 转正，`§5.x` / `§2.2` 均可在正本解析）。

---

## audit_flow 的检查项

`audit_flow.py` 是 T019（连续攻防批量掷骰/跳完赛）的执行层门禁。只读过程流，不写任何文件。WF8 第 1a 步在 J02 之前跑；退出码 1 时把阻断交给玩家裁定「补录」或「标欠档」。

| 级别 | 检查 |
|---|---|
| 阻断 | `seq` 跳号或非 correction 行重复 |
| 阻断 | 同一决策下出现第二次进攻或第二次防守判定（疑似批量掷骰/合并攻防） |
| 阻断 | 正赛攻防判定前没有玩家决策（疑似预掷/代掷） |
| 警告 | `race` 圈数回退（correction 行与 lap=0 赛前补记除外） |
| 警告 | 最后活动圈距完赛圈 >10（疑似跳段） |
| 警告 | 判定行缺 `source` |

**识别口径**：只把 `check`/`passive` 中 node 含进攻/攻击/超车/缠斗或防守/被超的行算作「攻防主判定」；胎耗、轮胎、损伤、幸运、排位、起步、进站、让车等算 secondary，不参与分段计数。同一攻防回合允许「一次进攻 + 一次防守」，第二次同类判定才阻断。

---

## assemble 的注入包结构

固定骨架，顺序不可变（详见 `skills/_contract.md` §五）：

```
[WORKFLOW] [STATE] [SOURCES] [装配不全] [替代] [预算]
## R1  规则节选（按 § 锚点截取，≤1500 字）
## R2  中期（故事线 + 标签）
## R2b 站级（round_digest 近 N 站，压缩成一行/站）
## R3  长期（active_threads）
## R4  短期（weekend.json / event_candidates / 过程流）
## R5  角色（仅定性标签；数值只给直读指针，不入包）
## 禁止注入（已确认排除）
## 本步任务
```

正文预算 4000 字；提取块（过程流事件弧 ≤4000、`active_threads` 提取 ≤1200）另计 ≤5200。正文超出按 R1 > R2 > R2b > R4 > R3 > R5 裁剪；**原始过程流不整段注入**，正赛冲线后先跑 `extract_flow.py`。事件弧摘要不含 SV/骰值，判定明细按弧头 `seq a–b` 回查原文。

**`[装配不全]` 不为空时不要开工。** 空段落会让模型脑补，而脑补没有账本支撑，下一站就断线。

实测（WF1 步骤 3 / N01）：**正文 1890 / 4000**，其中 digest 三站压到 208 字、R5 段 644 字全为定性标签。

---

## 迁移三步

```bash
python migrate.py --root "F:/Files/f1_md"                    # 先看计划
git -C "F:/Files/f1_md" tag pre-layout-v3.1                  # 留回滚点
python migrate.py --root "F:/Files/f1_md" --apply
python backfill_digest.py --root "F:/Files/f1_md" --manifest --write --index-arc
python doctor.py --root "F:/Files/f1_md"
```

`migrate.py` 会把 `存档模板/` 里混入的规则副本一并剔除——模板只留空骨架。

---

## 已知限制

1. **arc_summary 只解析累积式**（`## Arc N` + 末尾两节）。单弧式（`## 一/二/三`）会抽空；`drafts/R12_未执行/` 就是单弧式，别直接跑。
2. **weekend.json 字段名硬编码**（`race` / `post_race` / `settlement` / `event_candidates`）。改字段要同改 `assemble.py`。
3. **digest 回填只能填 weekend.json 里有的东西**。缺 `weekend.json` 的站（当前 R02–R05）回填不出来，只能进 `pending_rounds`。
4. **脚本不调模型**。单终端里模型自己读 `.out/*.md` 与 Skill 文件即可，没有 tier 映射，也没有 API 配置。
5. **WF6 的注入包最小**（通常只有 R1 规则节选 + 骨架）。M05 不需要存档上下文，装配它只是为保持包头一致；包小不是装配失败。
6. **`routes.json` 是唯一源**。要给某步加注入源，改这一个文件；`assemble.py` 内已无 steps 副本，`doctor.py` 会在步骤文件缺失或装配未覆盖时报阻断。
