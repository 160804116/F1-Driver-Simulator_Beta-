#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
extract_flow.py — 过程流事件弧提取（正赛结束后、WF3 之前执行一次）

用法:
    python extract_flow.py                 # 提取 current_round
    python extract_flow.py --round 15
    python extract_flow.py --round 15 --stdout
    python extract_flow.py --round 15 --stdout --mode highlights|events

产物:
    <SAVE>/seasons/<Y>/R{xx}_*/过程流摘要.md
    - 按「事件弧」而非「原始行」压缩：每条弧 = 意图 → 过程 → 结果 → 代价
    - 弧头带 `seq a–b`，判定明细按 seq 回查 过程流.jsonl
    - 摘要不写 SV / dv / roll；判定等级与结果保留
    - 后续 J03 / J07 / J02 注入弧视图，不注入全过程流

设计边界:
    - 只读 过程流.jsonl，只写 过程流摘要.md。
    - 摘要可重跑覆盖；原始过程流永不改写。
    - 不加 `arc` 字段：按 decision 边界、事件类型与 target 变化分组。
"""
import argparse
import json
import os
import re
import sys

import layout

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PHASE_LABEL = {"media_day": "媒体日", "qualifying": "排位",
               "sprint": "冲刺", "race": "正赛"}
PHASE_ORDER = ["media_day", "qualifying", "sprint", "race"]

DEFAULT_BUDGET = 4000
EVENT_BUDGET = 1600
HILITE_BUDGET = 1600

SUCCESS_LEVELS = ("大成功", "极难成功", "困难成功", "常规成功", "失败", "大失败")
HILITE_RESULTS = ("大成功", "极难成功", "大失败")
ATTACK_DEFENSE = ("缠斗", "进攻", "防守", "救车", "超车", "被超", "让车")
TERMINAL_NODES = ("冲线", "完赛", "超车成立", "超越", "被超越", "防守成功",
                  "让车完成", "退赛", "双退", "赛会罚则", "进站", "换胎",
                  "安全车", "VSC", "红旗", "中性化", "赛道事故", "事故",
                  "重启", "差距", "逼近")
SPLIT_EVENT_RE = re.compile(r"(安全车|VSC|红旗|赛道事故|赛会罚则|双退|退赛|中性化|事故)")
APPEND_EVENTS = ("冲线", "完赛", "重启", "进站", "换胎", "超越", "被超越",
                 "差距", "逼近", "进入DRS")
COST_RE = re.compile(
    r"(节奏\s*[-−]\s*\d+|累计\s*[-−]?\s*\d+|损耗|颗粒化|过热|损伤|退赛|"
    r"罚时|位置化|警告档|完整惩罚|故障值|SV\s*\d|轮胎管理SV|下压力|"
    r"惩罚骰|平点|锁死|丢约?\s*\d|损失|受损)")
ROUTINE_RE = re.compile(
    r"(无额外损耗|无追加损耗|无明显损耗|无损耗|正常|无故障|无异常|"
    r"勉强维持|未追加损耗|无时间损失|无性能损失|车体未受损|未暴露故障|"
    r"状态完好|状态良好|无追加|未受损伤|无关结果)")
NEG_RE = re.compile(
    r"(节奏\s*[-−]\s*\d+|累计\s*[-−]?\s*\d+|颗粒化|过热|损伤|退赛|罚时|"
    r"受损|完整惩罚|警告档|失位|锁死|打滑)")
POSITIVE_RE = re.compile(r"(归0|归零|恢复|清零|清除|免除|无故障)")
STATE_RE = re.compile(r"(故障值\s*\d+\s*→|归0|归零|恢复|清零|清除|免除|锁死平点)")
OUTCOME_CHECK_RE = re.compile(r"(退赛|罚时|位置化|完赛|冲线)")
POSITION_RE = re.compile(
    r"(升至P\d|降至P\d|守住P\d|维持P\d|位置维持|超车成立|干净超越|"
    r"退赛|罚时|位置化|完赛|冲线)")
OVERTAKE_RE = re.compile(r"(超车成立|升至P\d|干净超越|超越)")
MAJOR_EVENT_RE = re.compile(r"(冲线|完赛|退赛|双退|安全车|VSC|红旗|赛会罚则|中性化)")
SELF_NAMES = ("库珀",)


def short(text, n):
    t = (text or "").replace("\n", " ").strip()
    return t if len(t) <= n else t[:n] + "…"


SV_RE = re.compile(r"(?:轮胎管理)?SV\s*\d+(?:\s*→\s*\d+)?")
PAREN_ROLL_RE = re.compile(r"(防方|攻方)\s*\d+")


def sanitize_numeric(s):
    """摘要不写 SV/骰值；精确值由 J02 按 seq 回查原文。"""
    s = s or ""
    s = re.sub(r"轮胎管理SV(?:下调)?\s*\d+\s*→\s*\d+", "轮胎管理SV下调", s)
    s = re.sub(r"SV(?:下调)?\s*\d+\s*→\s*\d+", "SV下调", s)
    s = SV_RE.sub("SV", s)
    s = PAREN_ROLL_RE.sub(r"\1", s)
    s = re.sub(r"惩罚骰[:：]\s*\d+\s*/\s*\d+\s*取差", "惩罚骰取差", s)
    s = re.sub(r"1d10\s*=\s*\d+", "1d10", s)
    s = re.sub(r"掷出\s*\d+", "掷出", s)
    s = re.sub(r"\d+\s*/\s*\d+\s*取差", "取差", s)
    s = re.sub(r"门禁\s*\d+\s*>\s*\d+", "门禁通过", s)
    return s


def _text(x):
    return (x or "").replace("\n", " ").strip()


def seq_of(r):
    return r.get("seq") if isinstance(r.get("seq"), int) else None


def lap_of(r):
    return r.get("lap") if isinstance(r.get("lap"), int) else None


def is_media(r):
    return r.get("kind") in ("media", "npc_sv")


def is_contest(r):
    return r.get("kind") in ("check", "passive", "event")


def result_level(r):
    s = _text(r.get("result"))
    for lv in SUCCESS_LEVELS:
        if s.startswith(lv):
            return lv
    return None


def is_routine(r):
    """常规、无状态变化的被动/胎耗判定 → 折叠。"""
    if r.get("correction") or r.get("kind") not in ("check", "passive"):
        return False
    node = _text(r.get("node"))
    res = _text(r.get("result"))
    narr = _text(r.get("narrative"))
    if "无关结果" in narr:
        return True
    if not (ROUTINE_RE.search(narr) or ROUTINE_RE.search(res)):
        return False
    if NEG_RE.search(res + "｜" + narr):
        return False
    # 攻防/起步/排位/进站等主动判定不折叠；只折叠胎耗、故障、NPC 轮胎等常规项
    if r.get("kind") == "check" and not any(k in node for k in
                                            ("胎耗", "轮胎", "故障", "检查")):
        return False
    return True


def is_notable(r):
    if r.get("correction") or r.get("kind") not in ("check", "passive"):
        return False
    if is_routine(r):
        return False
    node = _text(r.get("node"))
    lv = result_level(r)
    if lv in HILITE_RESULTS:
        return True
    if any(k in node for k in ATTACK_DEFENSE):
        return True
    if COST_RE.search(_text(r.get("result")) + _text(r.get("narrative"))):
        return True
    return False


def qual_session(r):
    """排位按 Q1/Q2/Q3 归组；找不到时返回 None。"""
    for field in ("node", "result", "narrative"):
        m = re.search(r"Q([123])", _text(r.get(field)))
        if m:
            return "Q" + m.group(1)
    return None


# ---------------------------------------------------------------------------
# 事件弧分组
# ---------------------------------------------------------------------------

def _covered(rows):
    return {seq_of(r) for r in rows if seq_of(r) is not None}


def _add_target(arc, r):
    t = _text(r.get("target"))
    if t:
        arc.setdefault("targets", [])
        if t not in arc["targets"]:
            arc["targets"].append(t)


def _new_arc(phase, rows=None, session=None):
    return {"phase": phase, "rows": list(rows or []), "session": session,
            "targets": []}


def _append(arc, r):
    arc["rows"].append(r)
    _add_target(arc, r)


def _has_contest(arc):
    return any(is_contest(r) for r in arc["rows"])


def _group_qualifying(rows):
    groups = []
    cur = None
    for r in rows:
        s = qual_session(r) or (cur["session"] if cur else "Q1")
        if cur is None or cur["session"] != s:
            cur = _new_arc("qualifying", session=s)
            groups.append(cur)
        _append(cur, r)
    # 同一 Q 段若被拆开，合并回第一段
    merged = {}
    ordered = []
    for g in groups:
        k = g["session"]
        if k in merged:
            for r in g["rows"]:
                _append(merged[k], r)
        else:
            merged[k] = g
            ordered.append(g)
    return ordered


def _group_phase(rows, phase):
    """按 decision 边界分组；事件事故/中立化/罚则切开；event target 变化切开。"""
    arcs = []
    cur = None
    for r in rows:
        kind = r.get("kind")
        node = _text(r.get("node"))
        target = _text(r.get("target"))
        start_new = False
        if cur is None:
            start_new = True
        elif kind == "decision":
            # 连续 decision 合并成一个意图块；已有对抗内容则开新弧
            if _has_contest(cur):
                start_new = True
        elif kind == "event":
            if SPLIT_EVENT_RE.search(node) and not any(k in node for k in APPEND_EVENTS):
                only_events = all(x.get("kind") == "event" for x in cur["rows"])
                if not only_events:
                    start_new = True
            elif target and target not in SELF_NAMES:
                known = set(cur.get("targets") or [])
                if known and target not in known and not (set(SELF_NAMES) & known):
                    start_new = True
        if start_new:
            cur = _new_arc(phase)
            arcs.append(cur)
        _append(cur, r)
    # 无决策的小弧并入相邻弧（保留为背景/触发）；带终止事件的弧不并
    if len(arcs) > 1:
        out = []
        i = 0
        while i < len(arcs):
            a = arcs[i]
            has_dec = any(r.get("kind") == "decision" for r in a["rows"])
            has_content = any(r.get("kind") in ("check", "passive") for r in a["rows"])
            major = any(r.get("kind") == "event" and MAJOR_EVENT_RE.search(
                _text(r.get("node"))) for r in a["rows"])
            tiny = (not major and len(a["rows"]) <= 2
                    and (not has_dec or not has_content))
            if tiny and i + 1 < len(arcs) and arcs[i + 1]["phase"] == a["phase"]:
                nxt = arcs[i + 1]
                for r in a["rows"]:
                    nxt["rows"].insert(0, r)
                    _add_target(nxt, r)
                i += 1
                continue
            out.append(a)
            i += 1
        arcs = out
    return arcs


def build_arcs(rows):
    """返回 (arcs, media_rows, counts)。

    arcs 覆盖所有非 media 行；media/npc_sv 单独返回。
    """
    rows = sorted([r for r in rows if isinstance(r, dict)],
                  key=lambda r: r.get("seq") or 0)
    counts = {}
    for r in rows:
        counts[r.get("kind")] = counts.get(r.get("kind"), 0) + 1
    media = [r for r in rows if is_media(r)]
    flow = [r for r in rows if not is_media(r)]
    arcs = []
    for ph in PHASE_ORDER:
        sub = [r for r in flow if r.get("phase") == ph]
        if not sub:
            continue
        if ph == "qualifying":
            arcs.extend(_group_qualifying(sub))
        else:
            arcs.extend(_group_phase(sub, ph))
    for a in arcs:
        a["rows"].sort(key=lambda r: r.get("seq") or 0)
    covered = set()
    for a in arcs:
        covered |= _covered(a["rows"])
    assert covered >= _covered(flow), "事件弧未覆盖全部过程流行"
    return arcs, media, counts


# ---------------------------------------------------------------------------
# 弧字段渲染
# ---------------------------------------------------------------------------

def arc_title(a):
    if a.get("session"):
        return "排位 %s" % a["session"]
    decisions = [r for r in a["rows"] if r.get("kind") == "decision"]
    if decisions:
        names = []
        for r in decisions:
            n = _text(r.get("node"))
            if n and n not in names:
                names.append(n)
        title = " → ".join(names)
    else:
        events = [r for r in a["rows"] if r.get("kind") == "event"]
        if events:
            names = [_text(r.get("node")) for r in events if _text(r.get("node"))]
            title = " → ".join(dict.fromkeys(names[:2])) or "事件"
            if any("退赛" in _text(r.get("narrative")) for r in a["rows"]
                   if r.get("kind") in ("check", "passive")) and "退赛" not in title:
                title += " → 退赛"
        else:
            title = "判定段"
    targets = [t for t in a.get("targets", []) if t not in SELF_NAMES]
    if targets:
        title += "（%s）" % "、".join(dict.fromkeys(targets))
    return title


def arc_range(a):
    body = [r for r in a["rows"] if not r.get("correction")]
    seqs = [seq_of(r) for r in body if seq_of(r) is not None]
    laps = [lap_of(r) for r in body if lap_of(r) is not None]
    seq_s = "seq %s" % (("%d–%d" % (min(seqs), max(seqs))) if seqs else "-")
    lap_s = ""
    if laps:
        lo, hi = min(laps), max(laps)
        lap_s = "L%d" % lo if lo == hi else "L%d–L%d" % (lo, hi)
    return lap_s, seq_s


def arc_intent(a):
    parts = []
    for r in a["rows"]:
        if r.get("kind") != "decision":
            continue
        t = _text(r.get("result")) or _text(r.get("narrative"))
        if t and t not in parts:
            parts.append(t)
    return "；".join(parts)


def arc_turns(a):
    parts = []
    folded = []
    for r in a["rows"]:
        if r.get("correction"):
            continue
        if is_routine(r):
            folded.append(_text(r.get("node")) or "常规判定")
            continue
        if r.get("kind") not in ("check", "passive"):
            continue
        node = _text(r.get("node"))
        res = _text(r.get("result"))
        narr = _text(r.get("narrative"))
        if not (node or res):
            continue
        s = node + ("：" + res if res else "")
        if narr and not (res and narr[:6] in res):
            s += "｜" + short(narr, 42)
        parts.append(short(s, 90))
    if folded:
        folds = []
        for f in folded:
            if f not in folds:
                folds.append(f)
        parts.append("常规：%s 均无异常" % "、".join(folds[:6]))
    return "；".join(parts)


def _row_outcome_text(r):
    res = _text(r.get("result"))
    narr = _text(r.get("narrative"))
    if narr and res and narr not in res:
        return short(res + "｜" + narr, 105)
    return short(res or narr, 105)


def arc_outcome(a):
    parts = []
    events = []
    for r in a["rows"]:
        if r.get("correction") or r.get("kind") != "event":
            continue
        node = _text(r.get("node"))
        res = _text(r.get("result"))
        narr = _text(r.get("narrative"))
        s = node
        if res:
            s += " " + res
        if narr and narr not in res:
            s += "｜" + short(narr, 48)
        events.append(short(s, 105))
    event_has_pos = any(POSITION_RE.search(e) for e in events)
    check_pos = None
    if not event_has_pos:
        for r in a["rows"]:
            if (r.get("correction") or r.get("kind") not in ("check", "passive")
                    or is_routine(r)):
                continue
            txt = _text(r.get("result")) + "｜" + _text(r.get("narrative"))
            if "无关结果" in txt:
                continue
            if POSITION_RE.search(txt):
                check_pos = _row_outcome_text(r)
    if check_pos:
        parts.append(check_pos)
    parts.extend(events)
    if not parts:
        # 没有 event 的弧：用最后一个非折叠判定的叙事作为落点
        for r in reversed(a["rows"]):
            if (not r.get("correction") and r.get("kind") in ("check", "passive")
                    and not is_routine(r)):
                parts = [_row_outcome_text(r)]
                break
    # 事件之外的结果性判定（退赛/罚时）补进结尾
    for r in a["rows"]:
        if r.get("correction") or r.get("kind") not in ("check", "passive"):
            continue
        if is_routine(r):
            continue
        txt = _text(r.get("result")) + "｜" + _text(r.get("narrative"))
        if "无关结果" in txt or not OUTCOME_CHECK_RE.search(txt):
            continue
        s = short(_text(r.get("narrative")) or _text(r.get("result")), 80)
        if s and not any(s in p for p in parts):
            parts.append(s)
    return "；".join(parts)


def arc_cost(a):
    parts = []
    for r in a["rows"]:
        if r.get("correction") or r.get("kind") not in ("check", "passive"):
            continue
        if is_routine(r):
            continue
        text = _text(r.get("result")) + "｜" + _text(r.get("narrative"))
        if not COST_RE.search(text):
            continue
        if STATE_RE.search(text) and not re.search(r"节奏\s*[-−]\s*\d+", text):
            continue
        if POSITIVE_RE.search(text) and not re.search(r"节奏\s*[-−]\s*\d+", text):
            continue
        if any(k in text for k in ("无关结果", "无额外损耗", "无追加损耗",
                                   "超车成立", "干净超车", "无事发生",
                                   "无额外条款", "车体未受损", "无性能损失")):
            continue
        s = short(_text(r.get("narrative")) or _text(r.get("result")), 60)
        if s and s not in parts:
            parts.append(s)
    return "；".join(parts)


def arc_state(a):
    parts = []
    for r in a["rows"]:
        if r.get("correction") or r.get("kind") not in ("check", "passive"):
            continue
        if is_routine(r):
            continue
        text = _text(r.get("result")) + "｜" + _text(r.get("narrative"))
        if not STATE_RE.search(text):
            continue
        if "状态完好" in text:
            continue
        s = short(_text(r.get("narrative")) or _text(r.get("result")), 60)
        if s and s not in parts:
            parts.append(s)
    return "；".join(parts)


def arc_anchors(a):
    ids = []
    for r in a["rows"]:
        aid = _text(r.get("anchor"))
        if aid and aid not in ids:
            ids.append(aid)
    return "、".join("#" + x for x in ids)


def arc_priority(a):
    for r in a["rows"]:
        if r.get("correction"):
            continue
        if r.get("kind") == "event":
            node = _text(r.get("node"))
            txt = _text(r.get("result")) + "｜" + _text(r.get("narrative"))
            if MAJOR_EVENT_RE.search(node) or POSITION_RE.search(txt):
                return 0
    has_dec = any(r.get("kind") == "decision" for r in a["rows"])
    has_contest = any(is_contest(r) for r in a["rows"])
    if has_dec and has_contest:
        return 1
    return 2


def arc_is_highlight(a):
    if arc_priority(a) == 0:
        return True
    for r in a["rows"]:
        if r.get("correction"):
            continue
        if is_notable(r):
            return True
        if r.get("kind") in ("check", "passive"):
            txt = _text(r.get("result")) + "｜" + _text(r.get("narrative"))
            if POSITION_RE.search(txt):
                return True
        if r.get("kind") == "event" and any(k in _text(r.get("node")) for k in TERMINAL_NODES):
            return True
    return False


def arc_score(a):
    """高光/超预算排序：结果改变 > 攻防 > 大成功/大失败 > 代价 > 意图。"""
    s = 0
    for r in a["rows"]:
        if r.get("correction"):
            continue
        kind = r.get("kind")
        node = _text(r.get("node"))
        if kind == "event":
            txt = _text(r.get("result")) + "｜" + _text(r.get("narrative"))
            if POSITION_RE.search(txt):
                s += 8
            if MAJOR_EVENT_RE.search(node):
                s += 6
            if any(k in node for k in ("冲线", "完赛")):
                s += 10
        elif kind in ("check", "passive"):
            txt = _text(r.get("result")) + "｜" + _text(r.get("narrative"))
            lv = result_level(r)
            if lv in ("大成功", "极难成功"):
                s += 5
            elif lv == "大失败":
                s += 4
            if any(k in node for k in ATTACK_DEFENSE):
                s += 4
            if POSITION_RE.search(txt):
                s += 8
            if OVERTAKE_RE.search(txt):
                s += 6
            if COST_RE.search(_text(r.get("narrative"))):
                s += 2
    if any(r.get("kind") == "decision" for r in a["rows"]):
        s += 1
    return s


def highlight_turns(a):
    """高光视图只留攻防/位置变化/成败等级/状态代价的关键判定。"""
    parts = []
    for r in a["rows"]:
        if r.get("correction") or r.get("kind") not in ("check", "passive"):
            continue
        if is_routine(r):
            continue
        node = _text(r.get("node"))
        res = _text(r.get("result"))
        narr = _text(r.get("narrative"))
        txt = res + "｜" + narr
        lv = result_level(r)
        if not (any(k in node for k in ATTACK_DEFENSE) or lv in HILITE_RESULTS
                or lv == "大失败" or POSITION_RE.search(txt) or COST_RE.search(narr)):
            continue
        s = node + ("：" + res if res else "")
        if narr and (POSITION_RE.search(txt) or COST_RE.search(narr)):
            s += "｜" + short(narr, 26)
        s = short(s, 80)
        if s and s not in parts:
            parts.append(s)
        if len(parts) >= 3:
            break
    return "；".join(parts)


def render_arc_block(a, mode="full"):
    lap_s, seq_s = arc_range(a)
    head = "◆ %s%s（%s）" % ((lap_s + " ") if lap_s else "", arc_title(a), seq_s)
    lines = [head]
    intent = arc_intent(a)
    turns = arc_turns(a)
    outcome = arc_outcome(a)
    cost = arc_cost(a)
    state = arc_state(a)
    anchors = arc_anchors(a)
    if mode == "highlights":
        key = highlight_turns(a)
        if intent:
            lines.append("- 意图：" + short(intent, 80))
        if key:
            lines.append("- 关键：" + short(key, 140))
        if outcome:
            lines.append("- 结果：" + short(outcome, 120))
        if cost:
            lines.append("- 代价：" + short(cost, 80))
        if state and state not in outcome and state not in key and state not in cost:
            lines.append("- 状态：" + short(state, 60))
        if anchors:
            lines.append("- 锚点：" + anchors)
        return "\n".join(sanitize_numeric(x) for x in lines)
    if intent:
        lines.append("- 意图：" + short(intent, 180))
    if turns:
        lines.append("- 过程：" + short(turns, 420))
    if outcome:
        lines.append("- 结果：" + short(outcome, 240))
    if cost:
        lines.append("- 代价：" + short(cost, 180))
    if state and state not in outcome and state not in turns and state not in cost:
        lines.append("- 状态：" + short(state, 120))
    if anchors:
        lines.append("- 锚点：" + anchors)
    return "\n".join(sanitize_numeric(x) for x in lines)


def render_event_block(a):
    lap_s, seq_s = arc_range(a)
    lines = ["◆ %s%s（%s）" % ((lap_s + " ") if lap_s else "", arc_title(a), seq_s)]
    for r in a["rows"]:
        kind = r.get("kind")
        if kind == "decision":
            t = _text(r.get("result")) or _text(r.get("narrative"))
            if t:
                lines.append("- 决 [%s] %s" % (_text(r.get("node")), short(t, 90)))
        elif kind == "event":
            node = _text(r.get("node"))
            res = _text(r.get("result"))
            narr = _text(r.get("narrative"))
            s = (res + "｜" + narr) if res and narr and narr not in res else (res or narr)
            if s:
                lines.append("- 事 [%s] %s" % (node, short(s, 110)))
        elif kind in ("check", "passive") and not is_routine(r):
            node = _text(r.get("node"))
            res = _text(r.get("result"))
            narr = _text(r.get("narrative"))
            txt = res + "｜" + narr
            if POSITION_RE.search(txt) or OUTCOME_CHECK_RE.search(txt):
                s = (res + "｜" + narr) if res and narr and narr not in res else (res or narr)
                if s:
                    lines.append("- 判 [%s] %s" % (node, short(s, 100)))
    return "\n".join(sanitize_numeric(x) for x in lines) if len(lines) > 1 else ""


def render_media(media):
    if not media:
        return []
    lines = ["## 采访素材 / NPC 估值（不入事件弧）"]
    for r in media:
        if r.get("kind") == "media":
            pts = "、".join(r.get("points") or [])
            tags = "、".join(r.get("tags_suggest") or [])
            lines.append("- 媒 s%s [%s] 问:%s｜答:%s｜要点:%s｜反响:%s｜标签:%s" % (
                r.get("seq"), r.get("session") or "", short(r.get("q"), 30),
                short(r.get("a"), 50), short(pts, 24),
                short(r.get("reaction"), 30), short(tags, 20)))
        elif r.get("kind") == "npc_sv":
            lines.append("- NPC s%s %s/%s(%s)" % (
                r.get("seq"), r.get("driver"), r.get("dim"), r.get("tier") or ""))
    lines.append("")
    return [sanitize_numeric(x) for x in lines]


def render_corrections(rows):
    corr = [r for r in rows if r.get("correction")]
    if not corr:
        return []
    lines = ["## 修正记录（影响此前弧的状态累计）"]
    for r in corr:
        lines.append("- s%s：%s" % (r.get("seq"),
                                   sanitize_numeric(short(_text(r.get("narrative")), 80))))
    lines.append("")
    return lines


def _compress_block(b):
    lines = []
    for line in b.splitlines():
        if line.startswith("- 过程：") or line.startswith("- 关键："):
            lines.append(line[:160] + "…")
        elif line.startswith("- 意图："):
            lines.append(line[:110] + "…")
        elif line.startswith("- 结果："):
            lines.append(line[:160] + "…")
        else:
            lines.append(line)
    return "\n".join(lines)


def _fit_blocks(blocks, header, budget, note_prefix="摘要省略"):
    """按弧优先级裁剪；不按头尾截断整篇。"""
    blocks = [(b[0], b[1], b[2] if len(b) > 2 else 0) for b in blocks]
    indexed = list(enumerate(blocks))

    def joined(sel):
        return header + "\n\n".join(blocks[i][1] for i in sel)

    all_sel = [i for i, _ in indexed]
    if len(joined(all_sel)) <= budget:
        return joined(all_sel).rstrip() + "\n"
    omitted = []
    kept = [i for i, (p, _b, _s) in indexed if p == 0]
    # 优先保留结果/终止事件弧（0），再按得分补 1、2
    for want in (1, 2):
        cand = [i for i, (p, _b, _s) in indexed if p == want and i not in kept]
        cand.sort(key=lambda i: (-blocks[i][2], i))
        for i in cand:
            trial = sorted(kept + [i])
            if len(joined(trial)) + 60 <= budget:
                kept.append(i)
            else:
                omitted.append(blocks[i][1].splitlines()[0] if blocks[i][1] else "")
    kept = sorted(kept) or all_sel
    text = joined(kept)
    if len(text) > budget:
        blocks = [(p, _compress_block(b), s) for p, b, s in blocks]
        text = joined(kept)
    if omitted:
        note = "> [%s：%d 条低优先级弧；原文按 seq 回查 过程流.jsonl]" % (
            note_prefix, len(omitted))
        if len(text) + len(note) + 1 <= budget:
            text = text.rstrip() + "\n" + note
    if len(text) > budget:
        # 最后手段：逐行压到预算内，保证不把中段整段切掉
        out = []
        used = 0
        for line in text.splitlines():
            if used + len(line) + 1 > budget - 20:
                out.append("> …[摘要截断，原文按 seq 回查]")
                break
            out.append(line)
            used += len(line) + 1
        text = "\n".join(out)
    return text.rstrip() + "\n"


def _header(round_no, date, rows, arcs, counts, mode):
    stat = "／".join("%s %d" % (k, counts[k]) for k in
                    ["check", "passive", "event", "decision", "media", "npc_sv"]
                    if counts.get(k))
    label = {"full": "事件弧摘要", "highlights": "高光事件弧",
             "events": "事件/决策弧"}.get(mode, "事件弧摘要")
    return "\n".join([
        "# R%s 过程流%s" % (round_no, label),
        "> 生成时点：%s｜源：过程流.jsonl（%d 行）｜%d 弧｜%s" % (
            date or "", len(rows), len(arcs), stat),
        "> 每弧带 seq 范围；判定明细按 seq 回查 过程流.jsonl（摘要不含 SV/骰值）。",
        "",
    ])


def render_arcs(arcs, media, round_no, date, rows=None, mode="full", budget=None):
    budget = budget or (DEFAULT_BUDGET if mode == "full" else EVENT_BUDGET)
    rows = rows or [r for a in arcs for r in a["rows"]] + list(media)
    header = _header(round_no, date, rows, arcs, {
        k: sum(1 for r in rows if r.get("kind") == k) for k in
        ("check", "passive", "event", "decision", "media", "npc_sv")
    }, mode)
    blocks = []
    if mode == "events":
        for a in arcs:
            b = render_event_block(a)
            if b:
                blocks.append((arc_priority(a), b, arc_score(a)))
    elif mode == "highlights":
        for a in arcs:
            if arc_is_highlight(a):
                blocks.append((arc_priority(a), render_arc_block(a, mode="highlights"),
                               arc_score(a)))
    else:
        for a in arcs:
            blocks.append((arc_priority(a), render_arc_block(a), arc_score(a)))
    # 全量视图补采访/NPC 与修正；高光/事件视图不带媒体
    tail = []
    if mode == "full":
        tail = render_corrections(rows) + render_media(media)
    tail_text = "\n".join(tail).rstrip()
    reserve = (len(tail_text) + 2) if tail_text else 0
    body = _fit_blocks(blocks, header, max(200, budget - reserve))
    return (body.rstrip() + "\n\n" + tail_text + "\n") if tail_text else body


def build_summary(rows, round_no, date):
    """兼容 assemble.py 旧调用：返回 (全文, counts)。"""
    arcs, media, counts = build_arcs(rows)
    text = render_arcs(arcs, media, round_no, date, rows=rows, mode="full",
                       budget=DEFAULT_BUDGET)
    return text, counts


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------

def resolve_round(root, round_no=None):
    st = layout.state(root)
    if round_no is None:
        round_no = st.get("current_round") or st.get("round")
    season = st.get("season") or 2021
    lay = layout.resolve(root)
    season_dir = os.path.join(lay["save_root"], "seasons", str(season))
    if not os.path.isdir(season_dir):
        return None, None, season, round_no
    hits = sorted(d for d in os.listdir(season_dir)
                  if re.match(r"R%02d_" % int(round_no), d))
    if not hits:
        return None, None, season, round_no
    return os.path.join(season_dir, hits[0]), season_dir, season, round_no


def main():
    ap = argparse.ArgumentParser(description="过程流事件弧提取（正赛结束后执行一次）")
    ap.add_argument("--root", default=os.environ.get("F1_ROOT", r"F:\Files\f1_md"))
    ap.add_argument("--round", default=None)
    ap.add_argument("--stdout", action="store_true", help="只打印，不写文件")
    ap.add_argument("--mode", default="full", choices=["full", "highlights", "events"],
                    help="预览视图；写文件时始终写 full")
    a = ap.parse_args()

    rn = None
    if a.round:
        m = re.search(r"\d+", str(a.round))
        rn = int(m.group(0)) if m else None
    rdir, season_dir, season, round_no = resolve_round(a.root, rn)
    if not rdir:
        print("[FATAL] 找不到 R%s 目录" % round_no)
        return 1
    path = os.path.join(rdir, "过程流.jsonl")
    if not os.path.exists(path):
        print("[FATAL] 缺过程流: %s" % path)
        return 1
    rows = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    rows.sort(key=lambda r: r.get("seq") or 0)
    date = layout.load_json(os.path.join(layout.resolve(a.root)["save_root"],
                                         "manifest.json")).get("updated") or ""
    arcs, media, counts = build_arcs(rows)
    preview_mode = a.mode if a.stdout else "full"
    text = render_arcs(arcs, media, round_no, date, rows=rows,
                       mode=preview_mode,
                       budget=(DEFAULT_BUDGET if preview_mode == "full"
                               else (EVENT_BUDGET if preview_mode == "events"
                                     else HILITE_BUDGET)))
    if a.stdout:
        print(text)
        return 0
    out = os.path.join(rdir, "过程流摘要.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    print("[EXTRACT] R%s -> %s（%d 行 → %d 弧，%d 字）"
          % (round_no, out, len(rows), len(arcs), len(text)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
