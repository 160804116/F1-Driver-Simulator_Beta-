#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
phase.py — 阶段切换（manifest.phase 的唯一运行时写入入口）

用法:
    python phase.py --show
    python phase.py --to qualifying
    python phase.py --to post_race --settled false --date 2021-09-26
    python phase.py --to settlement --archive-spec v3.4
    python phase.py --to rest_week --last-round 15 --settled true
    python phase.py --to media_day

说明:
    phase → 工作流的映射在 routes.json；本工具只负责把工作流收尾写回 manifest。
    允许的切换来自 routes.json 的 transitions 表；不在表内的切换直接拒绝（--force 可越过）。
    只写 manifest.json，不碰存档里的其他文件。
"""
import argparse
import json
import os
import sys

import layout

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
ROUTES_PATH = os.path.join(HERE, "routes.json")


def load_routes():
    with open(ROUTES_PATH, encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser(description="阶段切换（写 manifest.phase）")
    ap.add_argument("--root", default=os.environ.get("F1_ROOT", r"F:\Files\f1_md"))
    ap.add_argument("--to", default=None, help="目标阶段")
    ap.add_argument("--settled", choices=["true", "false"], default=None)
    ap.add_argument("--last-round", type=int, default=None)
    ap.add_argument("--arc-id", default=None)
    ap.add_argument("--archive-spec", default=None)
    ap.add_argument("--date", default=None, help="manifest.updated（默认保持原值）")
    ap.add_argument("--force", action="store_true", help="越过 routes.json.transitions 校验")
    ap.add_argument("--show", action="store_true", help="只显示当前阶段与允许的切换")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    lay = layout.resolve(a.root)
    if not lay["save_root"]:
        print("[FATAL] 找不到活动存档（saves/ACTIVE）")
        return 1
    mpath = os.path.join(lay["save_root"], "manifest.json")
    if not os.path.exists(mpath):
        print("[FATAL] 缺 manifest.json: %s" % mpath)
        return 1
    mf = layout.load_json(mpath)
    routes = load_routes()
    transitions = routes.get("transitions") or []
    cur = mf.get("phase") or "unknown"

    if a.show or not a.to:
        rows = [t for t in transitions if t.get("from") == cur]
        if a.json:
            print(json.dumps({"save": lay["save_id"], "phase": cur,
                              "transitions": rows}, ensure_ascii=False, indent=1))
            return 0
        print("[PHASE] save=%s current=%s settled=%s last_round=%s updated=%s"
              % (lay["save_id"], cur, mf.get("settled"), mf.get("last_round"),
                 mf.get("updated")))
        print("允许的切换:")
        for t in rows:
            print("  %-12s -> %-12s %s" % (t["from"], t["to"], t.get("by", "")))
        if not rows:
            print("  （routes.json.transitions 中没有 from=%s 的条目）" % cur)
        return 0

    target = a.to
    same = (cur == target)
    allowed = [t for t in transitions if t.get("from") == cur and t.get("to") == target]
    has_meta = any(x is not None for x in
                   (a.settled, a.last_round, a.arc_id, a.archive_spec, a.date))
    if not same and not a.force and not allowed:
        rows = [t for t in transitions if t.get("from") == cur]
        opts = "、".join("%s→%s" % (t["from"], t["to"]) for t in rows) or "无"
        print("[拒绝] %s → %s 不在 routes.json.transitions 中。当前可用：%s（--force 可越过）"
              % (cur, target, opts))
        return 2
    if same and not has_meta:
        print("[跳过] 已经是 phase=%s（未给其他字段）" % target)
        return 0

    mf["phase"] = target
    if a.settled is not None:
        mf["settled"] = (a.settled == "true")
    if a.last_round is not None:
        mf["last_round"] = a.last_round
    if a.arc_id:
        mf["arc_id"] = a.arc_id
    if a.archive_spec:
        mf["archive_spec"] = a.archive_spec
    if a.date:
        mf["updated"] = a.date

    tmp = mpath + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(mf, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, mpath)

    print("[PHASE] %s -> %s ｜ settled=%s ｜ last_round=%s ｜ archive_spec=%s ｜ updated=%s"
          % (cur, target, mf.get("settled"), mf.get("last_round"),
             mf.get("archive_spec"), mf.get("updated")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
