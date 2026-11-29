[WORKFLOW] WF3 步骤 4 ｜ Skill J02
[STATE] save=s2021_main ｜ 2021 R11 匈牙利大奖赛 ｜ phase=rest_week ｜ settled=True ｜ arc=2021_A3 ｜ ruleset=v2.0
[SOURCES] index:2021-08-26 | arc:2021-08-26 夏休收官（R11 匈牙利结算 + 夏休归档完成后） | threads:2021-08-26 夏休收官（R11 结算 + 夏休归档后） | weekend:R11(2021-08-01) | digest:7行
[装配不全] 过程流.jsonl（本站）
[预算] 710 / 4000 字 OK

## R1 规则锚点（按需读取，勿整篇加载）
- 《交互规范拓展细则》§三.2
- 《游戏流程增补规则》§〇-7

## R4 短期 · 过程流.jsonl
缺失/为空 → 结算不可复现，须玩家裁定补录或标欠档

## R4 短期 · weekend.json（最近站精简）
{
 "season": 2021,
 "round": 11,
 "grand_prix": "匈牙利大奖赛",
 "circuit": "亨格罗宁",
 "date": "2021-08-01",
 "format": "常规周末（夏休前最后一站）",
 "race": {
  "laps": 70,
  "grid": 15,
  "finish": 5,
  "official": 4,
  "official_note": "瓦特尔燃油样本不足DSQ递补P4",
  "points_earned": 12,
  "strategy": "湿地半雨胎起步（B计划）→T1方针③→重启编队圈末段换C3→第22圈undercut换C2跑到底→末段95分方案（保胎巡航+额度防守两次+守到底保守版）",
  "pre_race_checks": {
   "inspection": {
    "sv": 72,
    "roll": 94,
    "result": "失败，故障值6维持"
   },
   "mechanical": {
    "roll": 26,
    "result": "无故障"
   }
  },
  "start": {
   "sv": 72,
   "roll": 20,
   "result": "困难成功"
  },
  "t1": {…[截断]

## R5 角色 · 数值直读指针（不入包）
（数值不入包。需要属性/技能/部件/关系值时，运行时直读 <SAVE>/character/车手档案.md 对应节，读完即弃，不写入上下文缓存）

## 禁止注入（已确认排除）
上一站周末记录全文 / 任意历史站记录 / threads_archive / 版本日志 / 规则全文 / drafts / digest 全量

## 本步任务
按 J02 的输入/输出契约执行。只读，不改数据。