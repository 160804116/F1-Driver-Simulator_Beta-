# 空存档骨架 · 开新档指引

> 本目录只含**存档数据**骨架，不含任何规则文件。规则正本在 `rules/`，工具在 `gm/`，开新档时**不要**把它们复制进存档（《存档与数据管理规范》§1.1、§1.4）。
> 骨架对应 `archive_spec = v3.4`、`ruleset = v2.0`。规则升级不改存档，只更新 `manifest.ruleset`。

## 一、一分钟版

在仓库根执行：

```bash
export F1_ROOT="F:/Files/f1_md"

# 1. 复制骨架，目录名就是 save_id
cp -r templates/save_skeleton saves/<save_id>          # 例：saves/cooper_main

# 2. 模板说明不随存档；示例分站可删（也可留作格式参考）
rm -f  "saves/<save_id>/README.md"
rm -rf "saves/<save_id>/seasons/{year}/_示例分站"

# 3. 赛季目录改成实际年份
mv "saves/<save_id>/seasons/{year}" "saves/<save_id>/seasons/2024"

# 4. 填 manifest.json / archive_index.json / character/车手档案.md（见 §三）

# 5. 切换活动档（一行一个 save_id；旧档目录保留不动）
printf '<save_id>\n' > saves/ACTIVE

# 6. 自检
python gm/tools/state.py
python gm/tools/doctor.py
```

**分站目录不用预建**：J06 休赛周节点会在上一站落盘后创建 `seasons/<year>/R{xx}_<大奖赛名>/`，并写入含 `season/round/grand_prix/circuit/date` 的最小 `weekend.json`；J05 首次赛前盘点只在缺失时补建（兼容旧档），并追加 `race_anchors`。

## 二、骨架包含什么

```text
saves/<save_id>/
├── manifest.json                    ← 存档身份 + 当前节点（必填）
├── archive_index.json               ← 时间线索引（必填）
├── character/
│   └── 车手档案.md                  ← 角色数值唯一来源（必填）
└── seasons/<year>/
    ├── arc_summary.md               ← 中期记忆（M01 写；开局只留表头）
    ├── active_threads.md            ← 活跃线索（M02 写；开局可空表）
    ├── threads_archive.md           ← 已结清线索（M02 写；开局可空表）
    ├── round_digest.jsonl           ← 站级摘要账本（M06 只追加；开局为空文件）
    ├── npc_sv.json                  ← NPC 速查表（J02 写；开局空表）
    └── _示例分站/                    ← 仅格式样本，可删
        ├── 周末记录.md
        └── weekend.json
```

`logs/`（该档交互日志）和 `番外/` 不是运行必需，可按需自建。**不要**在存档内放 `rules/`、`skills/`、`tools/`、`templates/`，`doctor.py` 会判混装阻断。

## 三、开档步骤

### 1. 复制与命名

```bash
cp -r templates/save_skeleton saves/<save_id>
```

- `<save_id>` 格式为 `<角色标识>_<档序号>`，例：`cooper_main`（主档）、`cooper_2`（同角色重开）。
- 角色标识取小写 ASCII 拼音，**不含赛季、不含中文**；中文显示名写 `manifest.label`。
- `<save_id>` 必须与 `manifest.save_id` 完全一致（`doctor.py` 按此校验）。
- 同一角色重开不覆盖旧档，档序号递增即可；旧档目录保留，随时换回。
- `README.md` 是本说明，复制后删掉；`.agent-notes.md`（如存在）是工作约定，可保留。

### 2. 赛季目录

```bash
mv "saves/<save_id>/seasons/{year}" "saves/<save_id>/seasons/2024"
```

跨赛季继续游戏时，再新建 `seasons/<新年份>/` 和五个赛季级文件（含 `npc_sv.json`）。**不需要**按赛历预建所有分站目录。

### 3. `manifest.json`

```json
{
  "save_id": "cooper_main",
  "label": "库珀 2024 正式档",
  "season": 2024,
  "ruleset": "v2.0",
  "archive_spec": "v3.4",
  "created": "2024-03-01",
  "last_round": 0,
  "phase": "media_day",
  "arc_id": "2024_A1",
  "settled": true,
  "pending_rounds": [],
  "updated": "2024-03-01"
}
```

| 字段 | 开档口径 |
|---|---|
| `save_id` | 必须等于目录名；格式 `<角色标识>_<档序号>`，不含赛季与中文 |
| `label` | 显示名，可写中文，如「库珀 2024 正式档」 |
| `season` | 实际年份；决定 `seasons/<YEAR>/` 解析 |
| `ruleset` | 当前规则主版本，现为 `v2.0` |
| `archive_spec` | 当前存档规范版本，现为 `v3.4` |
| `created` | 游戏内开局日，不是现实日期 |
| `last_round` | 开局填 `0`（尚未结算任何一站） |
| `phase` | 从比赛周开始填 `media_day`；从休赛期开始填 `rest_week` |
| `arc_id` | 开局填 `<年份>_A1`，如 `2024_A1` |
| `settled` | 开局 `true`（没有待结算的上一站） |
| `pending_rounds` | 开局 `[]`；补录站才登记 |
| `updated` | 与 `archive_index.last_updated` 同一天 |

### 4. `archive_index.json`

- `character` 只保留身份字段：`name` / `nickname` / `alias` / `car_number` / `profile_file`（可加 `team` / `nationality`）。**任何属性、技能、部件、关系数值都不写这里**，否则 `doctor.py` 阻断。
- `timeline` 清空为 `[]`。只登记**已落盘**的分站，不预写未发生的比赛。
- `current_state` 填初始值：`as_of`、`season`、`rounds_completed: 0`、车队、声望、争议度、幸运 50、身心状态、部件账本、属性表、技能值速查、`growth_log`、`pending` 等。
- `last_updated` 与 `manifest.updated` 保持一致。
- `conventions` 段保留，说明时间线与本地记忆文件的对应关系。

### 5. `character/车手档案.md`

按 `rules/建档手册.md` 完成角色创建后填写：

1. 身份、外貌、教育与职业履历、车队归属、经济状况、人际关系、性格与驾驶风格。
2. 初始核心属性与车手专业属性；技能值速查按《游戏流程增补规则》§一.1.6 的构成公式计算（公式正本在规则，档案只存数值）。
3. **天赋分配是必经步骤**：依背景推定 0–2 个；普通稀有度可直接授予，稀有需要背景直接支撑。
4. **总天赋档位**（平庸 50／优秀 55／异禀 60）在建档时一次性裁定，全档案共用。
5. 赛季战绩、关系数值、部件账本、身心状态等表先填初始值。

角色数值的唯一来源就是这份档案；其他文件只能引用标签或指针。

### 6. 赛季级记忆文件

复制骨架后，确认五个赛季级文件的开局状态（两个表头日期改成开局日）：

- `arc_summary.md`：只留表头；M01 在首个 mini-arc 边界才追加 `## Arc N`。
- `active_threads.md`：空表即可；M02 每站结算时新增/关闭。
- `threads_archive.md`：空表即可；M02 只追加结清项。
- `round_digest.jsonl`：空文件；M06 每站结算后追加一行。
- `npc_sv.json`：空表 `{"season": 0, "updated": "", "drivers": {}}`；J02 首次写入时按 `manifest.season` 填充，不需要手动预填。

**不要预写未发生的事实**：digest / arc / threads / npc_sv 只能反映已落盘或已结算的站。

### 7. 切换 `saves/ACTIVE`

```bash
printf '<save_id>\n' > saves/ACTIVE
```

- 一行只能有一个 `save_id`；工具只读写 ACTIVE 指向的存档。
- 旧档目录保留不动即可换回；不要跨档复制 `arc_summary.md` / `active_threads.md`。

### 8. 自检

```bash
python gm/tools/state.py
python gm/tools/doctor.py
```

- `state.py` 应显示新 `save_id`；`phase=media_day`、`last_round=0` 时会给出 `current=R1` 与 `[NEXT] WF1`。
- 空档应 **0 阻断**，只保留一条「最近站过程流为空」告警（尚未开赛，正常）。
- 若还有阻断，优先查：`save_id` 是否等于目录名、写入日期组是否一致、`archive_index.character` 是否混入数值、赛季目录是否改成了实际年份。

## 四、日期口径

`doctor.py` 分两组比较，不要混用：

| 组 | 字段 | 开档时 |
|---|---|---|
| 落盘日期组 | `manifest.updated`、`archive_index.last_updated`、`arc_summary` 生成时点、`active_threads` 更新时点 | 全部等于开局日 |
| 赛事日期组 | `current_state.as_of`、`timeline[-1].date`、最近站 `weekend.date` | 开局只有 `as_of`，填开局日；首站落盘后再对齐 |

所有日期用**游戏内日期**，不是现实日期。

## 五、非 2021 赛季

规则正本以 2021 混合动力时代为示例。选其他时代时，先核对以下条款，再开局：

- 《游戏流程增补规则》§一.2.1 基础故障值与车队倍率（示例为 2021；法拉利 ×2 为车队示例）
- 《游戏流程增补规则》§一.4 轮胎与物理规则（C1–C5 配方体系为 2019 起）
- 《赛事流程细则》§一.5 部件池与罚退（配额示例为 2021：ICE/TC/MGU-H/MGU-K 各 3，ES/CE 各 2，EX 8）
- 《赛事流程细则》§二.5.3 起步胎规则（2014–2021 有效，2022 起废除）
- 《赛事流程细则》§二.6 冲刺赛周末赛制（2021 版；其他时代替换或删除）
- 《赛事流程细则》§二.7.4.2 红旗中断规则（2021 版）
- 《赛道特性标签表》赛历与分站标签

规则修改是元指令，走 WF6 并同步 `rules/版本日志.md`；**不要在存档内改规则或复制规则副本**。

按角色与车队还需校订：《角色与叙事规范》术语表中的主角称呼规范；《赛事流程细则》§二.2 周六晚战略会议的车队风格注记（“法拉利以开会时间长著称”为车队示例）。

## 六、开档纪律

1. **三分区**：`rules/` 只放规则，`gm/` 只放运行时，`saves/` 只放这一局的状态。
2. **数值单源**：角色数值只在 `character/车手档案.md`；`archive_index.character` 只放身份字段。
3. **一次一档**：`saves/ACTIVE` 一行一个 `save_id`，不跨档读写。
4. **派生不超前**：`round_digest`、`arc_summary`、`active_threads` 只写已发生的事。
5. **不写绝对路径**：文档与 Skill 里用 `<RULES>` / `<GM>` / `<SAVE>` / `<YEAR>` 占位符。
6. **落盘后跑体检**：有写入就 `python gm/tools/doctor.py`，退出码 1 先处理阻断。

## 七、未纳入模板的内容

- `logs/`（该档交互日志）——可选。
- `番外/`（番外篇）——可选。
- 角色专属的赛季总结 `赛季总结_<year>.md`——赛季结束后生成。
- 游戏总指令原件、规则副本、工具脚本——分别属于 `rules/` 与 `gm/`，不随存档分发。
