#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
router.py — 单终端路由（节点轨优先，元指令次之）

用法:
    python router.py
    python router.py --input "总结最近三站"
    python router.py --state media_day --json

说明:
    单终端里不存在"分类模型调用"，路由 = 读 manifest.phase + 一张表。
    本脚本只负责把这张表算出来，避免模型每轮自行推断。
"""
import argparse
import json
import os
import sys

import layout

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC_ROOT = os.path.dirname(HERE)


def load_routes():
    with open(os.path.join(HERE, "routes.json"), encoding="utf-8") as f:
        return json.load(f)


def skill_path(rel, st):
    for base in (st["gm_root"], SPEC_ROOT):
        p = os.path.join(base, rel.replace("/", os.sep))
        if os.path.exists(p):
            return p
    return ""


def route(root, text="", state_override=None):
    routes = load_routes()
    st = layout.state(root)
    notes = []
    phase = state_override or st["phase"]
    src = "人工指定 --state" if state_override else (
        "manifest.phase" if st["manifest_ok"] else "archive_index(推断)")

    meta = None
    for rule in routes["meta_routes"]:
        for kw in rule["any"]:
            if text and kw in text:
                meta = (rule["workflow"], kw)
                break
        if meta:
            break

    kw_phase = ""
    for kw, ph in routes["keywords_for_phase"].items():
        if text and kw in text:
            kw_phase = ph
            break

    # --- 1. 比赛锁定期 ---
    if phase in ("race", "qualifying"):
        if meta and any(k in text for k in routes["phase_locked_meta"]):
            wf, reason = meta[0], "比赛锁定态，元指令穿透（%s）" % meta[1]
        else:
            wf, reason = "WF2", "节点轨: phase=%s（单节点，不中途结算）" % phase
            if kw_phase and kw_phase not in ("qualifying", "race"):
                notes.append("忽略关键词『%s』：比赛进行中不重路由" % kw_phase)

    # --- 2. 赛后 ---
    elif phase == "post_race":
        if st.get("settled"):
            wf, reason = "WF4", "赛后可归档（arc 边界由 M01 判定）"
            notes.append("若未到 arc 边界，可直接进入下一比赛周（WF1 待命）")
        else:
            wf, reason = "WF3", "节点轨: phase=post_race 且 settled=false"

    # --- 2b. 比赛周结算（WF3 赛后要点已落 race_brief）---
    elif phase == "settlement":
        wf, reason = "WF8", "节点轨: phase=settlement（发布会＋结算）"

    elif phase in ("media_day", "practice"):
        wf, reason = ("WF1", "节点轨: phase=media_day") if phase == "media_day" \
            else ("", "练习赛快报，不加载 Skill")

    elif phase == "closed":
        wf, reason = "WF4", "赛季结束强制归档"

    # --- 3. 休赛周 / 未知 ---
    else:
        if meta:
            wf, reason = meta[0], "元指令轨（%s）" % meta[1]
        elif kw_phase == "summary":
            wf, reason = "WF4", "玩家显式要求多站总结（临时总结，不写 arc_id）"
        elif phase == "rest_week":
            wf, reason = "WF7", "节点轨: phase=rest_week（J06 收尾转 media_day）"
            if kw_phase in ("media_day", "qualifying", "race"):
                notes.append("休赛周内不跳节点：先由 J06 完成休赛周并置 manifest.phase=media_day，再按 WF1/WF2 走")
        elif kw_phase in ("media_day", "qualifying", "race"):
            wf = "WF1" if kw_phase == "media_day" else "WF2"
            reason = "玩家信号指向 %s" % kw_phase
        elif st["manifest_ok"]:
            wf, reason = "", "按 phase=%s 无对应工作流" % phase
        else:
            wf, reason = "WF5", "缺 manifest且无法判定阶段，按恢复处理"
            notes.append("建议先跑 doctor.py / 迁移布局")

    steps = []
    if wf:
        base = st["gm_root"]
        for s in routes["workflows"][wf]["steps"]:
            p = skill_path(s["file"], st)
            steps.append({"n": s["n"], "skill": s["skill"],
                          "file": s["file"], "path": p,
                          "ok": bool(p), "handoff": s["handoff"]})

    return {
        "root": os.path.abspath(root),
        "layout": st["layout"],
        "save": st["save_id"],
        "phase": phase,
        "phase_source": src,
        "input": text,
        "workflow": wf,
        "workflow_name": routes["workflows"][wf]["name"] if wf else "—",
        "reason": reason,
        "steps": steps,
        "notes": notes,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.environ.get("F1_ROOT", r"F:\Files\f1_md"))
    ap.add_argument("--input", default="")
    ap.add_argument("--state", default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    r = route(a.root, a.input, a.state)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0

    print("=" * 72)
    print("ROUTER  %s  (layout=%s, save=%s)" % (r["root"], r["layout"], r["save"]))
    print("=" * 72)
    print("phase    : %s  (%s)" % (r["phase"], r["phase_source"]))
    if r["input"]:
        print("input    : %s" % r["input"])
    print("workflow : %s %s" % (r["workflow"] or "—", r["workflow_name"]))
    print("reason   : %s" % r["reason"])
    if r["steps"]:
        print("-" * 72)
        for s in r["steps"]:
            print("%-2d %-4s %-8s %s" % (s["n"], s["skill"],
                                          "ok" if s["ok"] else "MISSING", s["handoff"]))
    for n in r["notes"]:
        print("[note] %s" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
