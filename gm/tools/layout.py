#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
layout.py — 三分区布局解析（rules / gm / saves）

兼容两种形态：
  v3.1  saves/ACTIVE + saves/{save_id}/ + rules/
  旧版  根目录即存档根（无 saves/ 目录）

所有工具都从这里取路径，禁止各自拼。
"""
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def read(p):
    if not p or not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return f.read()


def load_json(p):
    import json
    t = read(p)
    return json.loads(t) if t else {}


def resolve(root):
    """返回 dict(save_id, save_root, rules_root, legacy, active_file)"""
    root = os.path.normpath(os.path.abspath(root))  # 统一分隔符，避免同一目录被当两份扫
    saves = os.path.join(root, "saves")
    if os.path.isdir(saves):
        active = (read(os.path.join(saves, "ACTIVE")) or "").strip().splitlines()
        save_id = active[0].strip() if active else ""
        if not save_id:
            cands = [d for d in os.listdir(saves)
                     if os.path.isfile(os.path.join(saves, d, "manifest.json"))]
            save_id = cands[0] if len(cands) == 1 else ""
        return {
            "save_id": save_id,
            "save_root": os.path.join(saves, save_id) if save_id else "",
            "rules_root": os.path.join(root, "rules"),
            "gm_root": os.path.join(root, "gm"),
            "legacy": False,
            "active_file": os.path.join(saves, "ACTIVE"),
        }
    return {
        "save_id": "legacy",
        "save_root": root,
        "rules_root": root,
        "gm_root": root,
        "legacy": True,
        "active_file": "",
    }


def manifest(root):
    lay = resolve(root)
    return load_json(os.path.join(lay["save_root"], "manifest.json")) if lay["save_root"] else {}


def state(root):
    """归一化状态：优先 manifest，其次 archive_index.current_state。"""
    lay = resolve(root)
    mf = load_json(os.path.join(lay["save_root"], "manifest.json"))
    idx = load_json(os.path.join(lay["save_root"], "archive_index.json"))
    cs = idx.get("current_state") or {}
    tl = idx.get("timeline") or []

    year = mf.get("season") or cs.get("season") or 2021
    # last_round=0 是合法值（新档尚未结算任何一站），不能用 or 链吞掉
    last_round = mf.get("last_round")
    if last_round is None:
        last_round = cs.get("rounds_completed")
    if last_round is None and tl:
        last_round = tl[-1].get("round")
    phase = mf.get("phase") or cs.get("phase") or "unknown"
    arc = mf.get("arc_id") or cs.get("arc_id") or (
        tl[-1].get("arc_id") if tl else None)
    settled = mf.get("settled")
    if settled is None:
        settled = cs.get("settled")
    # 上一站已结算、当前处于休赛周或新比赛周时，当前站 = last_round + 1。
    # 例如：last_round=13 / settled=true / phase=qualifying → 当前站 R14；
    # 休赛周 J06 已建下一站骨架，current 同样指向 R14。
    # post_race / settlement 时 last_round 尚未推进，当前站同样是 last_round+1。
    current_round = last_round
    if last_round is not None and last_round != "" and (
            (settled and phase in ("rest_week", "media_day", "practice",
                                   "qualifying", "race"))
            or phase in ("post_race", "settlement")):
        try:
            current_round = int(last_round) + 1
        except (TypeError, ValueError):
            current_round = last_round

    season_dir = os.path.join(lay["save_root"], "seasons", str(year))
    gp, date = "", ""
    if last_round:
        import re
        dirs = sorted(os.listdir(season_dir)) if os.path.isdir(season_dir) else []
        for d in dirs:
            if re.match(r"R%02d_" % int(last_round), d):
                gp = d.split("_", 1)[1] if "_" in d else d
                wk = load_json(os.path.join(season_dir, d, "weekend.json"))
                date = wk.get("date") or ""
                break
    # digest 行数
    dg = os.path.join(season_dir, "round_digest.jsonl")
    dg_n = sum(1 for l in (read(dg) or "").splitlines() if l.strip()) if os.path.exists(dg) else 0

    return {
        "layout": "legacy" if lay["legacy"] else "v3.1",
        "save_id": lay["save_id"],
        "save_root": lay["save_root"],
        "rules_root": lay["rules_root"],
        "gm_root": lay["gm_root"],
        "season": year,
        "round": last_round,
        "current_round": current_round,
        "gp": gp,
        "date": date,
        "phase": phase,
        "settled": settled,
        "arc_id": arc,
        "ruleset": mf.get("ruleset") or "?",
        "archive_spec": mf.get("archive_spec") or "?",
        "digest_lines": dg_n,
        "manifest_ok": bool(mf),
    }


def state_line(st):
    cur = st.get("current_round")
    cur = " current=R%s" % cur if cur not in (None, st.get("round")) else ""
    return ("[STATE] layout=%s save=%s season=%s R%s %s %s phase=%s settled=%s arc=%s "
            "ruleset=%s digest=%d/%s%s" % (
                st["layout"], st["save_id"], st["season"], st["round"], st["gp"], st["date"],
                st["phase"], st["settled"], st["arc_id"], st["ruleset"],
                st["digest_lines"], st["round"], cur))
