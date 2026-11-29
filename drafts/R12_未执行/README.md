# R12 预演稿（未执行）

**状态：不得参与装配，不得作为任何工作流的输入。**

## 为什么在这

这三份文件写的是「R12 斯帕结算后」的状态（P7 / 109 分 / 4 条 R12 来源线索），但当前正式档
`saves/s2021_main` 的执行进度停在 **R11 匈牙利大奖赛**（`last_round=11`），`R12_比利时大奖赛/`
目录不存在。

即：R12 从未执行，这三份是**预演/推演稿**，不是存档事实。

## 与正本的关系

| 本目录文件 | 对应正本（R11 口径） |
|---|---|
| `arc_summary.md` | `saves/s2021_main/seasons/2021/arc_summary.md` |
| `active_threads.md` | `saves/s2021_main/seasons/2021/active_threads.md` |
| `threads_archive.md` | `saves/s2021_main/seasons/2021/threads_archive.md` |

正本格式为**累积式**（`## Arc N：Rxx—Ryy` ＋ 末尾「下一阶段媒体故事线」＋「相关角色轨迹标签」），
本目录为**单弧式**（`## 一/二/三` ＋「附」段）。两种结构不兼容，`assemble.py` 混用会抽空。

## 允许的用法

- 作为 `arc_summary.md` / `active_threads.md` 的**写法参考**（尤其单弧式转累积式的改写样例）。
- 作为 R12 真正执行前的剧本参考。

## 禁止的用法

- 注入任何 Skill 的上下文包。
- 复制进 `saves/`。
- 在 `manifest.json` 写 `pending_rounds`——R12 不是「欠档」，是「未发生」，两者语义不同。

## 若 R12 真的执行

按 WF2 → WF3 正常跑完，产出落在
`saves/s2021_main/seasons/2021/R12_比利时大奖赛/`，并追加 `round_digest.jsonl` 一行。
届时本目录内容即为过期推演，直接删除或移入 `drafts/_superseded/`。
