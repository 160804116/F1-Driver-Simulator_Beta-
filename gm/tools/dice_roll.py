#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
dice_roll.py — 唯一骰源

依据《游戏流程增补规则》§一.1.1 / §一.1.3，只做两件事：生成骰值、判成功等级。
不做修正计算（修正由 Skill 逐项列出并注明来源），不重掷。

用法:
    python dice_roll.py --sv 72
    python dice_roll.py --sv 72 --n 2 --label "救车/胎耗"
    python dice_roll.py --sv 72 --json
"""
import argparse
import json
import random
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def level(roll, sv):
    """§一.1.1：骰值 1-3 大成功、99-100 大失败，绝对优先；其余按 SV 阈值，除法四舍五入取整。"""
    if roll >= 99:
        return "大失败"
    if roll <= 3:
        return "大成功"
    if roll <= int(sv / 5 + 0.5):
        return "极难成功"
    if roll <= int(sv / 2 + 0.5):
        return "困难成功"
    if roll <= sv:
        return "常规成功"
    return "失败"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sv", type=int, required=True, help="技能值（含已列明的修正）")
    ap.add_argument("--n", type=int, default=1, help="连掷次数，按序返回")
    ap.add_argument("--sides", type=int, default=100)
    ap.add_argument("--label", default="", help="判定方向，写入输出")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    rows = []
    for i in range(max(1, a.n)):
        r = random.randint(1, a.sides)
        rows.append({"seq": i + 1, "label": a.label, "sv": a.sv,
                     "roll": r, "result": level(r, a.sv)})

    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return 0

    print("| 判定方向 | SV | 掷出 | 结果 |")
    print("|---|---:|---:|---|")
    for x in rows:
        print("| %s | %d | %d | %s |" % (x["label"] or "—", x["sv"], x["roll"], x["result"]))
    if len(rows) > 1:
        print("\n[提示] 连掷 %d 次已一次性给出；按 §〇-2 不得预掷未触发的判定。" % len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
