[WORKFLOW] WF3 步骤 4 ｜ Skill J02
[STATE] save=s2021_main ｜ 2021 R11 匈牙利大奖赛 ｜ phase=post_race ｜ settled=False ｜ arc=2021_A3 ｜ ruleset=v2.0
[SOURCES] index:2021-08-26 | arc:2021-08-26 夏休收官（R11 匈牙利结算 + 夏休归档完成后） | threads:2021-08-26 R12 斯帕媒体日（采访要点与承诺落账） | weekend:R?(?) | digest:7行
[装配不全] 无
[预算] 1512 / 4000 字 OK

## R1 规则锚点（按需读取，勿整篇加载）
- 《交互规范拓展细则》§三.2
- 《游戏流程增补规则》§〇-7

## R4 短期 · 过程流.jsonl（判定链，61 行）
{"seq":1,"phase":"qualifying","lap":null,"kind":"decision","node":"排位指令","skill":null,"target":null,"sv":null,"dv":null,"roll":null,"result":null,"narrative":"Q1黄胎试最高圈速只求晋级；Q2黄+红各做一圈","source":"《赛事流程细则》§二.5.2"}
{"seq":2,"phase":"qualifying","lap":null,"kind":"check","node":"排位Q1（黄胎）","skill":"排位水平","target":null,"sv":71,"dv":null,"roll":55,"result":"常规成功","narrative":"黄胎保底圈，P12晋级Q2","source":"《赛事流程细则》§二.5.2"}
{"seq":3,"phase":"qualifying","lap":null,"kind":"check","node":"排位Q2（黄胎）","skill":"排位水平","target":null,"sv":71,"dv":null,"roll":17,"result":"困难成功","narrative":"黄胎首圈暂列P9","source":"《赛事流程细则》§二.5.2"}
{"seq":4,"phase":"qualifying","lap":null,"kind":"check","node":"排位Q2（红胎）","skill":"排位水平","target":null,"sv":76,"dv":null,"roll":74,"result":"常规成功","narrative":"红胎圈压至P8，两段取最佳","source":"《赛事流程细则》§二.5.2"}
{"seq":5,"phase":"qualifying","lap":null,"kind":"decision","node":"Q3指令","skill":null,"target":null,"sv":null,"dv":null,"roll":null,"result":null,"narrative":"半雨胎先做一圈，进站看天气再定是否换胎","source":"《赛事流程细则》§二.5.2"}
{"seq":6,"phase":"qualifying","lap":null,"kind":"check","node":"排位Q3（半雨胎）","skill":"湿地驾驶","target":null,"sv":70,"dv":null,"roll":90,"result":"失败","narrative":"S2水雾中跑宽，计时圈作废，暂列P10","source":"《赛事流程细则》§二.5.2"}
{"seq":7,"phase":"qualifying","lap":null,"kind":"decision","node":"Q3追加指令","skill":null,"target":null,"sv":null,"dv":null,"roll":null,"result":null,"narrative":"继续用绿胎再出一次","s…[截断]

## R4 短期 · weekend.json（最近站精简）
{}

## R5 角色 · 数值直读指针（不入包）
（数值不入包。需要属性/技能/部件/关系值时，运行时直读 <SAVE>/character/车手档案.md 对应节，读完即弃，不写入上下文缓存）

## 禁止注入（已确认排除）
上一站周末记录全文 / 任意历史站记录 / threads_archive / 版本日志 / 规则全文 / drafts / digest 全量

## 本步任务
按 J02 的输入/输出契约执行。只读，不改数据。