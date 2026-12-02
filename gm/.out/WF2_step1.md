[WORKFLOW] WF2 步骤 1 ｜ Skill N03
[STATE] save=s2021_main ｜ 2021 R12 比利时大奖赛 ｜ phase=qualifying ｜ settled=True ｜ arc=2021_A4 ｜ ruleset=v2.0
[SOURCES] index:2021-08-29 | arc:2021-08-29 R12 斯帕赛后结算（Arc 4 进行中，未归档） | threads:2021-08-29 R12 斯帕赛后（P12 零分；T15 结清出池、T19 入账）｜R13 媒体日增补（2021-09-02）：T08 结清 | weekend:R12(2021-08-29) | digest:8行
[装配不全] 无
[预算] 300 / 4000 字 OK

## R1 规则锚点（按需读取，勿整篇加载）
- 《赛事流程细则》§二.7.4
- 《赛事流程细则》§二.7.4.1
- 《游戏流程增补规则》§一.1.3
- 《游戏流程增补规则》§一.1.7

## R4 短期 · weekend.json（本站事实一行）
{"season": 2021, "round": 12, "grand_prix": "比利时大奖赛", "circuit": "斯帕-弗朗科尔尚", "date": "2021-08-29", "result": {"grid": 9, "finish": 12, "points_earned": 0}}

## R5 角色 · 数值直读指针（不入包）
（数值不入包。需要属性/技能/部件/关系值时，运行时直读 <SAVE>/character/车手档案.md 对应节，读完即弃，不写入上下文缓存）

## 禁止注入（已确认排除）
上一站周末记录全文 / 任意历史站记录 / threads_archive / 版本日志 / 规则全文 / drafts / digest 全量

## 本步任务
按 N03 的输入/输出契约执行。只读，不改数据。