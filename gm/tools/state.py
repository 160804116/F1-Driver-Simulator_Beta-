#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
state.py — 一行状态（单终端每轮第一步）

用法:
    python state.py
    python state.py --root "F:/Files/f1_md" --json

输出:
    [STATE] layout=v3.1 save=cooper_main season=2021 R11 匈牙利 2021-08-01 phase=rest_week ...
"""
import argparse
import json
import os
import sys

import layout

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def next_hint(root, state_override=None):
    """用 router 算下一步，避免 md 文档各自维护一份 phase→工作流 映射。"""
    try:
        import router
        r = router.route(root, "", state_override)
    except Exception as e:
        return {"workflow": "", "text": "[NEXT] 路由不可用：%s" % e}
    wf, steps = r["workflow"], r["steps"]
    if not wf:
        return {"workflow": "", "text": "[NEXT] 无工作流 ｜ %s" % r["reason"]}
    seq = "→".join(s["skill"] for s in steps)
    cmd = ("python gm/tools/assemble.py --wf %s --step %d" % (wf, steps[0]["n"])
           if steps else "")
    text = ("[NEXT] %s %s ｜ 第1步 %s ｜ 共 %d 步 %s ｜ %s"
            % (wf, r["workflow_name"], steps[0]["skill"] if steps else "—",
               len(steps), seq, r["reason"]))
    if cmd:
        text += "\n[CMD] " + cmd
    return {"workflow": wf,
            "skill": steps[0]["skill"] if steps else "",
            "steps": len(steps),
            "cmd": cmd,
            "text": text}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.environ.get("F1_ROOT", r"F:\Files\f1_md"))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--state", default=None,
                    help="人工指定阶段（如 media_day），仅在 manifest 未就绪时使用")
    a = ap.parse_args()

    st = layout.state(a.root)
    nx = next_hint(a.root, a.state)
    if a.json:
        out = dict(st)
        out["next"] = nx
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0
    print(layout.state_line(st))
    print(nx["text"])
    if not st["manifest_ok"]:
        print("[WARN] 缺 manifest.json → 阶段/轮次为推断值，建议先迁移布局（《存档规范》§八）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
