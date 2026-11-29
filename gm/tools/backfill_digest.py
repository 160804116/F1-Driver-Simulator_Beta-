#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
backfill_digest.py — 站级账本回填 / manifest 初始化

用法:
    python backfill_digest.py --root "F:/Files/f1_md"                 # 只打印
    python backfill_digest.py --root "F:/Files/f1_md" --write          # 写 round_digest.jsonl
    python backfill_digest.py --root "F:/Files/f1_md" --manifest       # 生成/更新 manifest.json

回填只取 weekend.json 能直接读出的字段；推断不出的写空，并标 "backfill": true。
"""
import argparse
import json
import os
import re
import sys

import layout

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def clip(s, n=20):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[:n]


def arc_ranges(season_dir):
    """从 arc_summary 的 ## Arc N：Rxx—Ryy 标题解析区间，返回 [(n, a, b)]"""
    md = layout.read(os.path.join(season_dir, "arc_summary.md")) or ""
    out = []
    for m in re.finditer(r"^##\s*Arc\s*(\d+)\s*[：:]\s*R(\d+)\s*[—\-–]\s*R(\d+)", md, re.M):
        out.append((int(m.group(1)), int(m.group(2)), int(m.group(3))))
    return out


def arc_of(round_no, ranges):
    for n, a, b in ranges:
        if a <= round_no <= b:
            return "2021_A%d" % n
    return None


def build_line(wk):
    race = wk.get("race") or {}
    settle = wk.get("settlement") or {}
    post = wk.get("post_race") or {}

    notable = []
    if race.get("start", {}).get("result"):
        notable.append("起步" + clip(race["start"]["result"], 14))
    t1 = (race.get("t1") or {}).get("outcome")
    if t1:
        notable.append(clip(t1, 20))
    if race.get("strategy"):
        notable.append(clip(race["strategy"], 20))
    for p in (post.get("penalties") or [])[:1]:
        notable.append(clip(p, 20))

    finish = race.get("finish")
    status = "finished"
    if not finish:
        status = "dnf"
    if any("DSQ" in str(x) for x in (post.get("penalties") or [])):
        status = "dsq"

    return {
        "round": wk.get("round"),
        "gp": wk.get("grand_prix"),
        "date": wk.get("date"),
        "arc_id": None,
        "grid": race.get("grid"),
        "finish": finish,
        "official": race.get("official"),
        "points": race.get("points_earned", settle.get("points_earned", 0)),
        "status": status,
        "notable": notable[:3],
        "threads_opened": [],
        "threads_closed": [],
        "tags_delta": {},
        "tier": {"from": None, "to": None, "changed": None},
        "angles": [],
        "source": "weekend.json",
        "backfill": True,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.environ.get("F1_ROOT", r"F:\Files\f1_md"))
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--manifest", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--index-arc", action="store_true",
                    help="把 arc_id 写入 archive_index.timeline 与 current_state（需显式开启）")
    a = ap.parse_args()

    lay = layout.resolve(a.root)
    save_root = lay["save_root"]
    idx = layout.load_json(os.path.join(save_root, "archive_index.json"))
    cs = idx.get("current_state") or {}
    year = cs.get("season") or 2021
    season_dir = os.path.join(save_root, "seasons", str(year))
    dirs = sorted(d for d in os.listdir(season_dir) if re.match(r"R\d{2}_", d)) \
        if os.path.isdir(season_dir) else []

    ranges = arc_ranges(season_dir)
    cur_arc = "2021_A%d" % ranges[-1][0] if ranges else ""
    lines = []
    for d in dirs:
        wk = layout.load_json(os.path.join(season_dir, d, "weekend.json"))
        if wk:
            ln = build_line(wk)
            ln["arc_id"] = arc_of(ln["round"], ranges) or cur_arc or None
            lines.append(ln)

    if a.manifest:
        last = lines[-1] if lines else {}
        tl_rounds = [t.get("round") for t in (idx.get("timeline") or []) if t.get("round")]
        got = {l["round"] for l in lines}
        mf = {
            "save_id": lay["save_id"],
            "label": "%s 正式档" % year,
            "season": year,
            "ruleset": "v2.0",
            "archive_spec": "v3.1",
            "created": (idx.get("timeline") or [{}])[0].get("date") or "",
            "last_round": cs.get("rounds_completed") or last.get("round"),
            "phase": cs.get("phase") or "rest_week",
            "arc_id": cs.get("arc_id") or cur_arc,
            "settled": cs.get("settled", True),
            "pending_rounds": sorted(set(tl_rounds) - got),
            "updated": idx.get("last_updated") or "",
        }
        p = os.path.join(save_root, "manifest.json")
        if os.path.exists(p) and not a.force:
            print("[SKIP] manifest.json 已存在（--force 覆盖）: %s" % p)
        else:
            if a.write:
                with open(p, "w", encoding="utf-8") as f:
                    json.dump(mf, f, ensure_ascii=False, indent=1)
                print("[OK] manifest.json → %s" % p)
            print(json.dumps(mf, ensure_ascii=False, indent=1))

    print("=" * 72)
    print("BACKFILL  %s  站数=%d" % (season_dir, len(lines)))
    print("=" * 72)
    for l in lines:
        print(json.dumps(l, ensure_ascii=False))
    if a.index_arc and ranges:
        idx.setdefault("current_state", {})["arc_id"] = cur_arc
        for t in idx.get("timeline") or []:
            t["arc_id"] = arc_of(t.get("round"), ranges) or cur_arc
        p = os.path.join(save_root, "archive_index.json")
        if a.write:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(idx, f, ensure_ascii=False, indent=1)
            print("[OK] arc_id 写入 archive_index.json（current_state + timeline）")
        else:
            print("[dry] 将写入 arc_id:", cur_arc)

    if a.write and lines:
        p = os.path.join(season_dir, "round_digest.jsonl")
        if os.path.exists(p) and not a.force:
            print("[SKIP] 已存在，--force 覆盖: %s" % p)
        else:
            with open(p, "w", encoding="utf-8") as f:
                f.write("\n".join(json.dumps(l, ensure_ascii=False) for l in lines) + "\n")
            print("[OK] 写入 %s（%d 行）" % (p, len(lines)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
