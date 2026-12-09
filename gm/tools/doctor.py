#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
doctor.py — 存档体检（布局 / 存在性 / 日期 / 轮次 / 账本 / 字段）

用法:
    python doctor.py
    python doctor.py --json
    python doctor.py --save s2021_test_r11
    python doctor.py --allow-legacy          # 迁移期：未分区只告警不阻断

退出码: 0 可恢复 / 1 阻断
"""
import argparse
import datetime
import json
import os
import re
import sys

import layout

SPEC_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 与 assemble.py 共用同一份数值黑名单，避免两处维护漂移
try:
    from assemble import NUMERIC_BLOCKLIST
except Exception:  # assemble 不可用时降级为内置副本
    NUMERIC_BLOCKLIST = ["核心属性", "车手专业属性", "技能值速查", "部件账本",
                         "关系数值速查", "2021赛季战绩速查", "属性成长年表",
                         "| 力量", "| 抗压", "| 干地驾驶", "| 湿地驾驶"]

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DATA_MARKERS = ("archive_index.json", "manifest.json", "seasons", "character")


def mtime(p):
    if not p or not os.path.exists(p):
        return "-"
    return datetime.datetime.fromtimestamp(os.path.getmtime(p)).strftime("%Y-%m-%d %H:%M")


def grab(text, key):
    for line in (text or "").splitlines()[:12]:
        m = re.search(re.escape(key) + r"[：:]\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", line)
        if m:
            return m.group(1)
    return None


def numeric_hits(text):
    """装配包数值泄漏扫描。

    R1 是规则节选：条文会合法引用数值节名（「核心属性」「技能值速查」等），
    且 rules/ 不承载任何单档数值，因此整段跳过；其余注入段全文扫描。
    只看行内出现，不解析表格结构，宁可漏报规则正文、不放过存档数值。
    """
    hits = set()
    in_r1 = False
    for line in (text or "").splitlines():
        # 只有装配包自己的段标题（## R1 / ## R2b / ## 禁止注入 / ## 本步任务）
        # 才算边界。R1 节选里保留的原文标题（如 ## 九、周六晚战略会议）不结束 R1。
        m = re.match(r"^##\s+(R\d+[a-z]?|禁止注入|本步任务)", line)
        if m:
            in_r1 = (m.group(1) == "R1")
        if in_r1:
            continue
        hits.update(k for k in NUMERIC_BLOCKLIST if k in line)
    return sorted(hits)


def station_dirs(season_dir):
    if not os.path.isdir(season_dir):
        return []
    return sorted(d for d in os.listdir(season_dir) if re.match(r"R\d{2}_", d))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.environ.get("F1_ROOT", r"F:\Files\f1_md"))
    ap.add_argument("--save", default=None, help="覆盖 ACTIVE 指针")
    ap.add_argument("--allow-legacy", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    root = a.root
    lay = layout.resolve(root)
    if a.save:
        lay["save_id"] = a.save
        lay["save_root"] = os.path.join(root, "saves", a.save)
        lay["legacy"] = False

    rep = {"root": os.path.abspath(root), "layout": "legacy" if lay["legacy"] else "v3.1",
           "save": lay["save_id"], "checks": [], "blocking": [], "warnings": []}

    # ---------- 1. 布局 ----------
    if lay["legacy"]:
        rep["checks"].append({"check": "布局分区", "pass": False,
                              "detail": {"形态": "根目录即存档根（混装）",
                                         "处置": "按《存档规范》§八 迁移"}})
        msg = "未分区：规则与存档同根（迁移期可 --allow-legacy 降级为告警）"
        (rep["warnings"] if a.allow_legacy else rep["blocking"]).append(msg)
        save_root = lay["save_root"]
        rules_root = root
    else:
        save_root = lay["save_root"]
        rules_root = lay["rules_root"]
        d = {}
        if not lay["save_id"]:
            d["ACTIVE"] = "缺失或无法解析"
        elif not os.path.isdir(save_root):
            d["ACTIVE 指向"] = "悬空: " + save_root
        d["save_id==目录名"] = (not lay["save_id"]) or (
            os.path.basename(save_root.rstrip(os.sep)) == lay["save_id"])
        d["rules/ 无数据文件"] = not any(os.path.exists(os.path.join(rules_root, m))
                                        for m in DATA_MARKERS)
        rule_names = set()
        if os.path.isdir(rules_root):
            rule_names = {f for f in os.listdir(rules_root)
                          if f.endswith(".md") and f != "README.md"}
        hit = []
        if os.path.isdir(save_root):
            for dp, _, fns in os.walk(save_root):
                if os.sep + "logs" in dp:
                    continue
                hit += [os.path.join(dp, f) for f in fns if f in rule_names]
        d["saves/ 无规则文件"] = not hit
        if hit:
            d["混入"] = [os.path.relpath(x, save_root) for x in hit][:5]
        d["saves/ 无 tools/skills"] = not any(
            os.path.isdir(os.path.join(save_root, x)) for x in ("tools", "skills", "templates"))
        ok = all(bool(v) for v in d.values() if not isinstance(v, list))
        rep["checks"].append({"check": "布局分区", "pass": ok, "detail": d})
        if not ok:
            rep["blocking"].append("布局混装或指针异常，路径解析不可信")

    # ---------- 1b. 装配包零数值 ----------
    out_dirs = [os.path.join(SPEC_ROOT, ".out")]
    gm_out = os.path.join(lay.get("gm_root") or "", ".out")
    if lay.get("gm_root"):
        out_dirs.append(gm_out)
    leaks = []
    for od in dict.fromkeys(out_dirs):
        if not os.path.isdir(od):
            continue
        for fn in os.listdir(od):
            if not fn.endswith(".md"):
                continue
            p = os.path.join(od, fn)
            try:
                txt = open(p, encoding="utf-8").read()
            except Exception:
                continue
            hit = numeric_hits(txt)
            if hit:
                leaks.append("%s: %s" % (fn, "、".join(hit)))
    rep["checks"].append({"check": "装配包零数值", "pass": not leaks,
                          "detail": {"扫描目录": list(dict.fromkeys(out_dirs)),
                                     "扫描范围": "R1 规则节选除外",
                                     "泄漏": leaks or "无"}})
    if leaks:
        rep["blocking"].append("装配包含角色数值（违反单一数据源）: " + "；".join(leaks[:3]))

    # ---------- 1c. 路由表完整性（routes.json 是步骤序列唯一源）----------
    rt_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "routes.json")
    rt = layout.load_json(rt_path)
    rt_d = {"routes.json": os.path.basename(rt_path)}
    rt_ok = True
    if not rt:
        rt_ok = False
        rt_d["解析"] = "失败或缺失"
    else:
        wfs = rt.get("workflows") or {}
        planned, bad_file, empty_wf = set(), [], []
        for wf, spec in wfs.items():
            steps = spec.get("steps") or []
            if not steps:
                empty_wf.append(wf)
            for s in steps:
                n = int(s.get("n") or 0)
                planned.add((wf, n))
                rel = (s.get("file") or "").replace("/", os.sep)
                cands = [os.path.join(b, rel) for b in (lay.get("gm_root"), SPEC_ROOT) if b]
                if not rel or not any(os.path.exists(c) for c in cands):
                    bad_file.append("%s步骤%d:%s" % (wf, n, rel or "缺 file 字段"))
        try:
            import assemble as _asm
            plan_keys = set(_asm.PLAN)
        except Exception as e:  # assemble 不可用则跳过该子项
            plan_keys, rt_d["assemble"] = set(planned), "不可用: %s" % e
        rt_d.update({
            "工作流数": len(wfs),
            "步骤数": len(planned),
            "空工作流": empty_wf or "无",
            "缺 Skill 文件": bad_file or "无",
            "装配未覆盖": sorted("%s步骤%d" % k for k in planned - plan_keys) or "无",
            "装配多余": sorted("%s步骤%d" % k for k in plan_keys - planned) or "无",
        })
        bad_node = [r.get("workflow") for r in (rt.get("node_routes") or [])
                    if r.get("workflow") and r["workflow"] not in wfs]
        if bad_node:
            rt_d["node_routes 指向不存在的工作流"] = bad_node
        rt_ok = not (bad_file or empty_wf or bad_node
                     or (plan_keys and plan_keys != planned))
    rep["checks"].append({"check": "路由表完整性", "pass": rt_ok, "detail": rt_d})
    if not rt_ok:
        rep["blocking"].append("routes.json 与 Skill 文件 / 装配计划不一致")

    # ---------- 2. 存在性 ----------
    idx_p = os.path.join(save_root, "archive_index.json")
    idx = layout.load_json(idx_p)
    cs = idx.get("current_state") or {}

    # index.character 只允许身份字段 + 指针，不得存数值
    ch = idx.get("character") or {}
    ALLOW = {"name", "nickname", "alias", "car_number", "profile_file", "team", "nationality"}
    bad_keys = [k for k in ch if k not in ALLOW] if isinstance(ch, dict) else ["<结构非对象>"]
    rep["checks"].append({"check": "index.character 无数值", "pass": not bad_keys,
                          "detail": {"字段": sorted(ch) if isinstance(ch, dict) else str(type(ch)),
                                     "越界": bad_keys or "无"}})
    if bad_keys:
        rep["blocking"].append("archive_index.character 含越界字段（数值应只在车手档案）: "
                               + "、".join(map(str, bad_keys)))
    mf = layout.load_json(os.path.join(save_root, "manifest.json"))
    year = mf.get("season") or cs.get("season") or 2021
    season_dir = os.path.join(save_root, "seasons", str(year))
    stations = station_dirs(season_dir)
    last_round = mf.get("last_round") or cs.get("rounds_completed")
    active = stations[-1] if stations else ""
    # 已结算站：last_round 对应目录；J05 可能在赛前创建下一站目录（含 race_anchors），
    # 日期/六件套/过程流仍以已结算站为准，活动站单独参与轮次允许性判断。
    settled = ""
    if last_round:
        hits = [d for d in stations if re.match(r"R%02d_" % last_round, d)]
        settled = hits[-1] if hits else ""
    last = settled or active
    # 空档：尚无任何站目录、也尚未结算任何一站。此时没有“最近站”，
    # 六件套里的 weekend.json 不存在是正常的，不按缺失阻断。
    no_history = not stations and not last_round
    paths = {
        "manifest.json": os.path.join(save_root, "manifest.json"),
        "archive_index.json": idx_p,
        "character/车手档案.md": os.path.join(save_root, "character", "车手档案.md"),
        "seasons/{y}/arc_summary.md": os.path.join(season_dir, "arc_summary.md"),
        "seasons/{y}/active_threads.md": os.path.join(season_dir, "active_threads.md"),
        "最近站 weekend.json": os.path.join(season_dir, last, "weekend.json") if last else "",
    }
    exists = {k: bool(v) and os.path.exists(v) for k, v in paths.items()}
    if no_history:
        exists["最近站 weekend.json"] = True
    if lay["legacy"] and not exists["manifest.json"]:
        exists["manifest.json"] = True  # 旧档无 manifest，降级
        rep["warnings"].append("旧档缺 manifest.json（phase/arc_id 只能从 index 推断）")
    rep["checks"].append({"check": "存在性（六件套）", "pass": all(exists.values()),
                          "detail": exists})
    for k, v in exists.items():
        if not v:
            rep["blocking"].append("缺失: " + k)
    if season_dir and not os.path.exists(os.path.join(season_dir, "npc_sv.json")):
        rep["warnings"].append("npc_sv.json 缺失（J02 首站结算时创建；N03 按《交互规范拓展细则》§1.4 首次估值）")

    arc = layout.read(paths["seasons/{y}/arc_summary.md"]) or ""
    thr = layout.read(paths["seasons/{y}/active_threads.md"]) or ""
    wk = layout.load_json(paths["最近站 weekend.json"]) if paths["最近站 weekend.json"] else {}
    tl = idx.get("timeline") or []

    # ---------- 3. 日期（分组比） ----------
    write_dates = {
        "manifest.updated": mf.get("updated"),
        "index.last_updated": idx.get("last_updated"),
        "threads.更新时点": grab(thr, "更新时点"),
    }
    arc_date = grab(arc, "生成时点")
    race_dates = {
        "current_state.as_of": cs.get("as_of"),
        "timeline[-1].date": (tl[-1].get("date") if tl else None),
        "weekend.date": wk.get("date"),
    }
    wv = {k: v for k, v in write_dates.items() if v}
    rv = {k: v for k, v in race_dates.items() if v}
    w_ok = len(set(wv.values())) <= 1 if wv else False
    r_ok = len(set(rv.values())) <= 1 if rv else False
    # arc_summary 只在 WF4/M01（arc 边界）重写，非边界轮次日期必然更早；
    # 只要求它不超前于落盘日期，不参加同日等值比较。
    arc_ok = (not arc_date) or (not wv) or (arc_date <= max(wv.values()))
    rep["checks"].append({"check": "日期一致性", "pass": w_ok and r_ok and arc_ok,
                          "detail": {"落盘日期": write_dates,
                                     "arc.生成时点": arc_date,
                                     "赛事日期": race_dates}})
    if not w_ok:
        rep["blocking"].append("落盘日期不一致（派生文件超前/滞后）")
    if not arc_ok:
        rep["blocking"].append("arc_summary 生成时点超前于落盘日期（派生超前于事实）")
    if not r_ok:
        rep["blocking"].append("赛事日期不一致（as_of / weekend / timeline）")

    # ---------- 4. 轮次 + 账本 ----------
    rounds = mf.get("last_round") or cs.get("rounds_completed")
    tl_round = tl[-1].get("round") if tl else None
    max_dir = int(re.match(r"R(\d{2})_", active).group(1)) if active else None
    phase = mf.get("phase") or cs.get("phase") or "unknown"
    pre_round = (rounds is not None and max_dir == rounds + 1 and phase in (
        "post_race", "settlement", "rest_week", "media_day",
        "practice", "qualifying", "race"))
    fresh = (rounds == 0 and not tl and max_dir is None)
    r_ok = fresh or ((rounds == tl_round) and (max_dir == rounds or pre_round))
    dg_p = os.path.join(season_dir, "round_digest.jsonl")
    dg_lines = [json.loads(l) for l in (layout.read(dg_p) or "").splitlines() if l.strip()]
    dg_rounds = [x.get("round") for x in dg_lines if not x.get("correction")]
    dup = sorted({r for r in dg_rounds if dg_rounds.count(r) > 1})
    tl_rounds = set(t.get("round") for t in tl if t.get("round"))
    missing_rounds = sorted(tl_rounds - set(dg_rounds))
    pending = set(mf.get("pending_rounds") or [])
    ledger_ok = (not dg_lines) or (not missing_rounds) or set(missing_rounds) <= pending
    pf = os.path.join(season_dir, last, "过程流.jsonl") if last else ""
    pf_n = len([l for l in (layout.read(pf) or "").splitlines() if l.strip()])
    rep["checks"].append({"check": "轮次与账本", "pass": r_ok and ledger_ok and not dup,
                          "detail": {"rounds": rounds, "timeline": tl_round,
                                     "目录": max_dir, "活动站": active or "-",
                                     "已结算站": last or "-", "目录数": len(stations),
                                     "digest 行": len(dg_lines),
                                     "digest 覆盖": "%d/%d" % (len(set(dg_rounds)), len(tl)),
                                     "重复行": dup or "无",
                                     "缺站": missing_rounds or "无",
                                     "pending_rounds": sorted(pending) or "未标",
                                     "过程流": pf_n if pf_n else "缺失/空"}})
    if not r_ok:
        rep["blocking"].append("轮次不一致: manifest=%s / timeline=%s / 目录=%s"
                               % (rounds, tl_round, max_dir))
    if not ledger_ok:
        rep["blocking"].append("digest 缺站且未在 manifest.pending_rounds 声明: %s" % missing_rounds)
    if dup:
        rep["blocking"].append("digest 存在重复 round: %s" % dup)
    if pf_n == 0:
        rep["warnings"].append("最近站过程流为空（旧档可忽略；新档则结算不可复现）")
    if last and pf_n and not os.path.exists(os.path.join(season_dir, last, "过程流摘要.md")):
        rep["warnings"].append("过程流摘要.md 缺失（正赛后先跑 extract_flow.py；J02/J07 会即时投影）")

    # ---------- 5. 字段 ----------
    f = {
        "manifest.save_id": mf.get("save_id"),
        "manifest.archive_spec": mf.get("archive_spec"),
        "phase(manifest|index)": mf.get("phase") or cs.get("phase"),
        "arc_id(manifest|index)": mf.get("arc_id") or cs.get("arc_id"),
        "timeline[*].arc_id": all(bool(t.get("arc_id")) for t in tl),
    }
    f_ok = all(bool(v) for v in f.values())
    rep["checks"].append({"check": "字段完整性", "pass": f_ok, "detail": f})
    if not f_ok:
        rep["blocking"].append("缺字段（phase/arc_id/save_id），路由与归档边界不可自动判定")
    mf_arc, cs_arc = mf.get("arc_id"), cs.get("arc_id")
    if mf_arc and cs_arc and mf_arc != cs_arc:
        rep["warnings"].append("arc_id 漂移: manifest=%s / index.current_state=%s（以 manifest 为准）"
                               % (mf_arc, cs_arc))
    spec = mf.get("archive_spec")
    if spec and spec != "v3.4":
        rep["warnings"].append("archive_spec=%s（当前目标 v3.4；WF3/WF8 收尾由 phase.py 置）" % spec)

    # ---------- 输出 ----------
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
        return 0 if not rep["blocking"] else 1

    print("=" * 78)
    print("DOCTOR  %s  (layout=%s, save=%s)" % (rep["root"], rep["layout"], rep["save"]))
    print("=" * 78)
    for c in rep["checks"]:
        print("%s %s" % ("[PASS]" if c["pass"] else "[FAIL]", c["check"]))
        for k, v in c["detail"].items():
            print("        %-22s %s" % (k, v))
    print("-" * 78)
    if rep["warnings"]:
        for w in rep["warnings"]:
            print("  告警: %s" % w)
    if rep["blocking"]:
        print("可恢复: 否")
        for b in rep["blocking"]:
            print("  阻断: %s" % b)
        return 1
    print("可恢复: 是")
    return 0


if __name__ == "__main__":
    sys.exit(main())
