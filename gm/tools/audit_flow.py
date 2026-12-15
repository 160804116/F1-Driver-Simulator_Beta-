#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
audit_flow.py — 过程流审计（T019 执行层门禁）

用法:
    python audit_flow.py                     # 审计 manifest.last_round 对应站
    python audit_flow.py --round 13          # 指定轮次
    python audit_flow.py --file <path>       # 指定过程流文件
    python audit_flow.py --save cooper_main   # 覆盖 ACTIVE
    python audit_flow.py --json

检查项:
    阻断  seq 跳号/重复（correction 行除外）
    阻断  同一决策下出现第二次进攻或第二次防守判定（疑似批量掷骰/合并攻防）
    阻断  正赛攻防判定前无玩家决策（疑似预掷/代掷）
    警告  race 圈数回退（correction 行除外）
    警告  最后活动圈距完赛圈过远（疑似跳段）
    警告  判定行缺 source

退出码: 0 可结算 / 1 有阻断（需玩家裁定补录或标记欠档）

设计边界:
    - 只读，不写任何文件。
    - "攻防判定"按 node 关键词识别；胎耗/损伤/幸运/排位/起步等 secondary 行不计入。
    - 同一攻防回合允许「一次进攻 + 一次防守」；第二次同类判定才阻断。
    - correction=true 的行不参与分段计数与圈数单调性检查。
"""
import argparse
import json
import os
import re
import sys

import layout

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# 这些行不是攻防主判定：胎耗、损伤、幸运、排位、起步、进站等
SECONDARY_WORDS = (
    "胎耗", "轮胎", "阶段", "损伤", "幸运", "故障", "赛前检查", "排位",
    "起步", "发车", "冲线", "完赛", "进站", "激进度", "湿区", "可靠性",
    "车检", "罚", "让车", "车队指令",
)
DEFENSE_WORDS = ("防守", "被超", "被攻", "挡")
ATTACK_WORDS = ("进攻", "攻击", "超车", "缠斗", "追近", "攻防")
FINISH_WORDS = ("完赛", "冲线")

FINISH_GAP_WARN = 10  # 最后活动圈 → 完赛圈的警告阈值


def read_rows(path):
    """返回 (rows, errors)。rows 保持文件顺序。"""
    rows, errors = [], []
    if not os.path.exists(path):
        return rows, ["文件不存在: %s" % path]
    with open(path, encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except Exception as e:
                errors.append("第 %d 行 JSON 解析失败: %s" % (lineno, e))
                continue
            if not isinstance(row, dict):
                errors.append("第 %d 行不是 JSON 对象" % lineno)
                continue
            rows.append(row)
    return rows, errors


def primary_role(row):
    """把一条判定行分类为 attack / defense / None。

    只认 check/passive；胎耗、损伤、幸运、排位、起步、进站等返回 None。
    防守优先于进攻（「缠斗防守」算防守）。
    """
    if row.get("kind") not in ("check", "passive"):
        return None
    node = str(row.get("node") or "") + " " + str(row.get("skill") or "")
    if any(w in node for w in SECONDARY_WORDS):
        return None
    if any(w in node for w in DEFENSE_WORDS):
        return "defense"
    if any(w in node for w in ATTACK_WORDS):
        return "attack"
    return None


def seq_check(rows):
    """检查 seq 连续与重复。返回 (blocking, warnings, seqs)。

    correction 行可以复用 seq，也可以占用主序列中的号；两种情况都算覆盖。
    只有非 correction 行之间的重复才是真重复。
    """
    blocking, warnings = [], []
    main_seqs, all_seqs = [], []
    for r in rows:
        s = r.get("seq")
        if not isinstance(s, int):
            blocking.append("seq 缺失或非整数: %r（node=%s）" % (s, r.get("node")))
            continue
        all_seqs.append(s)
        if not r.get("correction"):
            main_seqs.append(s)
    if not main_seqs:
        blocking.append("没有任何带 seq 的非 correction 行")
        return blocking, warnings, all_seqs
    main_max = max(main_seqs)
    dup = sorted({s for s in main_seqs if main_seqs.count(s) > 1})
    if dup:
        blocking.append("seq 重复: %s" % ", ".join(str(x) for x in dup))
    expected = set(range(1, main_max + 1))
    covered = {s for s in all_seqs if 1 <= s <= main_max}
    missing = sorted(expected - covered)
    if missing:
        blocking.append("seq 跳号，缺: %s" % ", ".join(str(x) for x in missing))
    # correction 行可以顺延到 main_max+1；更远的号只提示，不制造假缺口
    for r in rows:
        if r.get("correction") and isinstance(r.get("seq"), int):
            if r["seq"] < 1 or r["seq"] > main_max + 1:
                warnings.append("correction 行 seq=%s 超出主序列范围" % r["seq"])
    return blocking, warnings, all_seqs


def span_check(rows):
    """按「decision → 下一次 decision」分段，检查预掷与批量攻防。

    返回 (blocking, warnings, stats)。
    """
    blocking, warnings = [], []
    stats = {"decisions": 0, "attacks": 0, "defenses": 0,
             "checks": 0, "passives": 0, "events": 0, "corrections": 0}
    span_decision = None
    attacks, defenses = [], []
    reported = set()
    current_phase = None

    for r in rows:
        kind = r.get("kind")
        phase = r.get("phase")
        if r.get("correction"):
            stats["corrections"] += 1
            continue
        if kind == "check":
            stats["checks"] += 1
        elif kind == "passive":
            stats["passives"] += 1
        elif kind == "event":
            stats["events"] += 1

        # 阶段切换时清空分段，避免把排位决策算进正赛
        if phase != current_phase:
            current_phase = phase
            span_decision = None
            attacks, defenses = [], []
            reported = set()

        if kind == "decision":
            stats["decisions"] += 1
            span_decision = r.get("seq")
            attacks, defenses = [], []
            reported = set()
            continue

        if phase != "race":
            continue

        role = primary_role(r)
        if role is None:
            continue

        if role == "attack":
            stats["attacks"] += 1
        else:
            stats["defenses"] += 1

        if span_decision is None:
            key = ("pre", role)
            if key not in reported:
                reported.add(key)
                blocking.append(
                    "预掷/代掷: seq=%s %s判定（%s）前没有玩家决策"
                    % (r.get("seq"), "进攻" if role == "attack" else "防守",
                       r.get("node")))
            continue

        if role == "attack":
            attacks.append(r.get("seq"))
            if len(attacks) >= 2:
                key = ("batch", span_decision, role)
                if key not in reported:
                    reported.add(key)
                    blocking.append(
                        "疑似批量掷骰: 决策 seq=%s 下出现 %d 次进攻判定（seq=%s），"
                        "两次攻防之间没有新的玩家决策"
                        % (span_decision, len(attacks),
                           ",".join(str(x) for x in attacks)))
        else:
            defenses.append(r.get("seq"))
            if len(defenses) >= 2:
                key = ("batch", span_decision, role)
                if key not in reported:
                    reported.add(key)
                    blocking.append(
                        "疑似批量掷骰: 决策 seq=%s 下出现 %d 次防守判定（seq=%s），"
                        "两次攻防之间没有新的玩家决策"
                        % (span_decision, len(defenses),
                           ",".join(str(x) for x in defenses)))
    return blocking, warnings, stats


def lap_check(rows):
    """圈数单调性与完赛跳段。correction 行跳过。"""
    warnings = []
    prev = None
    last_activity_lap = None
    pre_finish_lap = None
    finish = None

    for r in rows:
        if r.get("correction") or r.get("phase") != "race":
            continue
        lap = r.get("lap")
        if r.get("kind") == "event":
            text = "%s %s %s" % (r.get("node") or "", r.get("result") or "",
                                 r.get("narrative") or "")
            if any(w in text for w in FINISH_WORDS):
                finish = r
                pre_finish_lap = last_activity_lap
        if isinstance(lap, int) and lap > 0:  # lap=0 是赛前/发车格，允许补记在后
            if prev is not None and lap < prev:
                warnings.append(
                    "圈数回退: seq=%s lap=%s（前一条 lap=%s）"
                    % (r.get("seq"), lap, prev))
            if lap >= (prev if prev is not None else -1):
                prev = lap
            if r.get("kind") in ("check", "passive", "decision", "event"):
                last_activity_lap = max(last_activity_lap or 0, lap)

    if finish and isinstance(finish.get("lap"), int) and pre_finish_lap is not None:
        gap = finish["lap"] - pre_finish_lap
        if gap > FINISH_GAP_WARN:
            warnings.append(
                "疑似跳段: 最后活动圈 L%s → 完赛 L%s（间隔 %d 圈）"
                % (pre_finish_lap, finish["lap"], gap))
    return warnings


def source_check(rows):
    warnings = []
    for r in rows:
        if r.get("kind") in ("check", "passive") and not r.get("source"):
            warnings.append("判定行缺 source: seq=%s node=%s"
                            % (r.get("seq"), r.get("node")))
    return warnings


def resolve_file(root, round_no=None, file_path=None, save=None):
    """返回 (path, save_root, season, round_no, errors)。"""
    explicit_round = round_no
    lay = layout.resolve(root)
    save_root = lay["save_root"]
    if save:
        save_root = os.path.join(root, "saves", save)
        mf = layout.load_json(os.path.join(save_root, "manifest.json"))
        season = mf.get("season") or 2021
        if round_no is None:
            round_no = mf.get("last_round")
    else:
        st = layout.state(root)
        season = st.get("season") or 2021
        if round_no is None:
            round_no = st.get("round")
    if file_path:
        # --file 是独立文件：只有显式 --round 才回填轮次，避免把当前档轮次贴到测试文件上
        return os.path.abspath(file_path), save_root, season, explicit_round, []
    if round_no is None:
        return "", save_root, season, None, ["无法确定轮次：manifest 无 last_round，请用 --round"]
    season_dir = os.path.join(save_root, "seasons", str(season))
    if not os.path.isdir(season_dir):
        return "", save_root, season, round_no, ["赛季目录不存在: %s" % season_dir]
    hits = sorted(d for d in os.listdir(season_dir)
                  if re.match(r"R%02d_" % round_no, d))
    if not hits:
        return "", save_root, season, round_no, [
            "找不到 R%02d_* 目录于 %s" % (round_no, season_dir)]
    return os.path.join(season_dir, hits[0], "过程流.jsonl"), save_root, season, round_no, []


def audit(root, round_no=None, file_path=None, save=None):
    path, save_root, season, round_no, errors = resolve_file(
        root, round_no, file_path, save)
    blocking = list(errors)
    warnings = []
    rows = []
    stats = {}
    seqs = []

    if not blocking:
        rows, errors = read_rows(path)
        blocking.extend(errors)
        if not rows and not errors:
            blocking.append("过程流为空: %s" % path)
    if not blocking and rows:
        b, w, seqs = seq_check(rows)
        blocking.extend(b)
        warnings.extend(w)
        b, w, stats = span_check(rows)
        blocking.extend(b)
        warnings.extend(w)
        warnings.extend(lap_check(rows))
        warnings.extend(source_check(rows))

    return {
        "root": os.path.abspath(root),
        "save": os.path.basename(save_root.rstrip(os.sep)),
        "season": season,
        "round": round_no,
        "file": path or "(未找到)",
        "rows": len(rows),
        "seq": {"min": min(seqs) if seqs else None,
                "max": max(seqs) if seqs else None},
        "stats": stats,
        "blocking": blocking,
        "warnings": warnings,
    }


def main():
    ap = argparse.ArgumentParser(description="过程流审计（T019 执行层门禁）")
    ap.add_argument("--root", default=os.environ.get("F1_ROOT", r"F:\Files\f1_md"))
    ap.add_argument("--round", default=None,
                    help="轮次（如 13 / R13）；默认 manifest.last_round")
    ap.add_argument("--file", default=None, help="直接指定过程流.jsonl")
    ap.add_argument("--save", default=None, help="覆盖 saves/ACTIVE")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    rn = None
    if a.round:
        m = re.search(r"\d+", str(a.round))
        if not m:
            print("[FATAL] --round 需要数字: %s" % a.round)
            return 2
        rn = int(m.group(0))

    rep = audit(a.root, rn, a.file, a.save)
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
        return 1 if rep["blocking"] else 0

    print("=" * 78)
    print("FLOW AUDIT  %s" % rep["file"])
    print("=" * 78)
    print("save=%s season=%s round=%s rows=%d seq=%s..%s"
          % (rep["save"], rep["season"], rep["round"], rep["rows"],
             rep["seq"]["min"], rep["seq"]["max"]))
    st = rep["stats"]
    if st:
        print("decisions=%d attacks=%d defenses=%d checks=%d passives=%d events=%d corrections=%d"
              % (st.get("decisions", 0), st.get("attacks", 0), st.get("defenses", 0),
                 st.get("checks", 0), st.get("passives", 0), st.get("events", 0),
                 st.get("corrections", 0)))
    print("-" * 78)
    if rep["blocking"]:
        for x in rep["blocking"]:
            print("[BLOCK] %s" % x)
    if rep["warnings"]:
        for x in rep["warnings"]:
            print("[WARN ] %s" % x)
    if not rep["blocking"] and not rep["warnings"]:
        print("[PASS ] 无阻断、无警告")
    elif not rep["blocking"]:
        print("[PASS ] 无阻断（有 %d 条警告）" % len(rep["warnings"]))
    print("-" * 78)
    print("结论: %s" % ("阻断，先补录或标记欠档" if rep["blocking"] else "可结算"))
    return 1 if rep["blocking"] else 0


if __name__ == "__main__":
    sys.exit(main())
