# WF5 存档恢复

> 触发：新会话开局 / 玩家「存档」「恢复」「暂停」
> 依据：《存档与数据管理规范》§三、§六、《游戏流程增补规则》§〇-7
> 执行：`python gm/tools/state.py` → `python gm/tools/doctor.py`

## 设计立场

**恢复是装配问题，不是生成问题。** 让模型「读一遍历史重建状态」是漂移最大来源——它会补上不存在的事实。
原则：能查的不推，缺的标注，不修的报。

## 执行步骤

| # | 环节 | 执行者 | 说明 |
|---|---|---|---|
| 1 | 读指针 | `saves/ACTIVE` | 一行，得到 `save_id` |
| 2 | 读身份 | `<SAVE>/manifest.json` | 校验 `save_id` == 目录名；`ruleset` vs `rules/` 版本 |
| 3 | 装配六件套 | `assemble.py` / 直接读 | 机械读取，不做摘要 |
| 4 | 自检 | `doctor.py` | 布局 / 字段 / 日期 / 账本 |
| 5 | 定位首轮工作流 | `state.py` 的 `[NEXT]` | 按 `manifest.phase`，不自行推断 |
| 6 | 开局 | 对应 WF | 首轮附 `[STATE]` 行 |

## 最小集合（§三 六件套）

```text
<SAVE>/manifest.json
<SAVE>/archive_index.json
<SAVE>/character/车手档案.md
<SAVE>/seasons/<YEAR>/arc_summary.md
<SAVE>/seasons/<YEAR>/active_threads.md
<SAVE>/seasons/<YEAR>/R{最近站}_*/weekend.json
```

**为什么不能只恢复「数值 + 上一站」**：恢复后发布会从零开始、活跃线索全部丢失——这是「存档后失忆」的机制性原因。

## 漂移判定（doctor 四组）

| 组 | 通过条件 |
|---|---|
| 布局 | `rules/` 无数据文件；`<SAVE>/` 无规则文件；`ACTIVE` 指向真实目录；`save_id` == 目录名 |
| 字段 | `phase`、`arc_id`、`timeline[*].arc_id`、`archive_spec` 齐全 |
| 日期 | 落盘日期组一组一值；赛事日期组一组一值（不混比） |
| 账本 | digest 的 round 集合 ⊇ timeline round 集合；同 round 无非 correction 重复；最近站 `过程流.jsonl` 非空 |

**任一项失败 → `可恢复：否`**，给处置选项，等玩家裁定。**不得自行修补。**

## 降级路径

| 缺失 | 降级 | 标注 |
|---|---|---|
| `arc_summary.md` | 由 digest 当前 arc 区间重建 | `[重建]` |
| `round_digest.jsonl` | 由各站 `weekend.json` 回填（M06） | `[回填]` |
| `active_threads.md` | 档案跨站轨迹标签兜底 | `账本待重建` |
| 最近站 `weekend.json` | 无替代——短期层唯一事实源 | `可恢复：否`，先补落盘 |
| `manifest.phase` | 关键词降级路由 | `[路由降级: 关键词]` |
| `过程流.jsonl`（最近站） | 允许（旧档没有此文件），但结算需人工确认 | `[无过程流]` |

## 多档并存时的恢复

1. 列出 `saves/` 下所有含 `manifest.json` 的目录。
2. 读各自 `last_round` / `updated` / `label`，给玩家一张表选。
3. 选定后写 `ACTIVE`，再走上面 1–6 步。
4. **禁止合并两个档的数据**。

## 验收标准

1. 自检报告含六件套的 mtime 与内部日期对照（漂移的客观证据）
2. 结论二值，不含「大致」
3. 首轮 `[STATE]` 行与自检一致
4. 恢复后第一次写入前，`manifest.updated` 已刷新
