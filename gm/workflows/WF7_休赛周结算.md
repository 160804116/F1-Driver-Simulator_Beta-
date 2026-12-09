# WF7 休赛周结算

> 触发：`manifest.phase = rest_week`（上一站 WF3 落盘门完成后）
> 依据：《赛事流程细则》§二.4、§二.7.6；《交互规范拓展细则》§五
> 执行：`python gm/tools/assemble.py --wf WF7 --step 1`

## 完整时序（含人工检查点）

| # | 环节 | 执行者 | 输出 |
|---|---|---|---|
| 1 | 下一站建档 | J06 | `R{xx+1}_*/weekend.json` 最小身份字段 |
| 2 | 状态行 | J06 | 车手档案「身体与精神状态」 |
| 3 | 槽位换算与逐槽结算 | J06 | 【游戏性｜槽结算】 |
| 4 | 休赛周确认门 | 人工检查点 | 玩家一次确认；异议项二次确认 |
| 5 | 进入比赛周 | `phase.py` | `python gm/tools/phase.py --to media_day`；转 WF1 |

## 硬约束

- WF7 只有 1 个 Skill；J06 不写 manifest，phase 转换由 `phase.py` 写。收尾不要传 `--date`，`manifest.updated` 保持本站结算日期，避免落盘日期组漂移。
- 下一站骨架只写 `season/round/grand_prix/circuit/date`；`race_anchors` 由 J05 写，比赛字段由 J02 写。
- 休赛周内不按关键词跳节点：`router.py` 在 `phase=rest_week` 时固定返回 WF7，J06 收尾后才进比赛周。
- 长休赛期（夏休/冬休）槽位与冻结口径按《赛事流程细则》§二.4.3–4.5，不在本工作流重复定义。
