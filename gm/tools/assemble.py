#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
assemble.py — 按 skills/_contract.md 装配注入包

用法:
    python assemble.py --wf WF1 --step 2                 # 装配 N01 的输入包
    python assemble.py --wf WF3 --step 1 --out x.md      # 指定输出
    python assemble.py --wf WF1 --step 2 --print         # 直接打印

装配纪律（见 _contract.md）:
  R1 规则节选 / R2 中期 / R3 长期 / R4 短期 / R5 角色
  预算 <= 4000 字；黑名单硬排除上一站周末记录全文
"""
import argparse
import json
import os
import re
import sys

import layout

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC_ROOT = os.path.dirname(HERE)
BUDGET = 4000

# ---- 每步装配计划：来源唯一 ---------------------------------------------
# 步骤序列与注入源全部来自 routes.json（与 router.py 同一份），本文件不再持有副本。
# sources 可选值见 build() 中各分支；rules 在装配时解析为章节正文节选（R1 ≤1500 字）。
ROUTES_PATH = os.path.join(HERE, "routes.json")


def load_plan(path=None):
    """把 routes.json 摊平成 {(WF, step): {skill, sources, rules, handoff}}。"""
    p = path or ROUTES_PATH
    if not os.path.exists(p):
        raise SystemExit("[FATAL] 缺少 routes.json：%s（步骤序列表的唯一来源）" % p)
    with open(p, encoding="utf-8") as f:
        data = json.load(f)
    plan, dup = {}, []
    for wf, spec in (data.get("workflows") or {}).items():
        for s in spec.get("steps") or []:
            key = (wf, int(s["n"]))
            if key in plan:
                dup.append(key)
            plan[key] = {
                "skill": s.get("skill", ""),
                "sources": s.get("sources") or [],
                "rules": s.get("rules") or [],
                "handoff": s.get("handoff", ""),
            }
    if dup:
        raise SystemExit("[FATAL] routes.json 步骤号重复：%s" % dup)
    return plan


def plan_entries(wf=None):
    """供 --list / 错误提示使用。"""
    return sorted(k for k in PLAN if not wf or k[0] == wf)


PLAN = load_plan()

# R5 只注入「定性标签」。数值节（核心属性/专业属性/技能值/部件账本/关系数值/战绩速查）
# 一律不入包——它们是正本的副本，会随轮次陈旧而漂移。需要数值的 Skill 运行时直读源文件。
PROFILE_SECTIONS = ["媒体标签", "商业标签", "跨站轨迹标签", "层级轨迹"]

# 回归护栏：一旦有人把数值节加回白名单，装配即报错而不是静默注入
NUMERIC_BLOCKLIST = ["核心属性", "车手专业属性", "技能值速查", "部件账本",
                     "关系数值速查", "2021赛季战绩速查", "属性成长年表",
                     "| 力量", "| 抗压", "| 干地驾驶", "| 湿地驾驶"]

NUMERIC_POINTER = ("（数值不入包。需要属性/技能/部件/关系值时，"
                   "运行时直读 <SAVE>/character/车手档案.md 对应节，读完即弃，不写入上下文缓存）")

# 属性名 + 两位/三位数字：arc_summary 标签表里的数值副本（如「防守 86 触顶」）
ATTR_NUM_RE = re.compile(
    r"(力量|耐力|反应|协调|抗压|专注|风险判断|情绪控制|学习|分析|记忆力|创造力|沟通|领导力|谈判|人际洞察"
    r"|干地驾驶|湿地驾驶|轮胎管理|燃油管理|缠斗|超车|防守|起步|雨战)\s*\*{0,2}\s*(\d{2,3})\b")


# ---- 基础工具 -----------------------------------------------------------
def read(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return f.read()


def sections(md):
    """返回 [(level, title, body)]，按文档顺序。"""
    out, cur = [], None
    for line in md.splitlines():
        m = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m:
            if cur:
                out.append(cur)
            cur = [len(m.group(1)), m.group(2).strip(), []]
        elif cur:
            cur[2].append(line)
    if cur:
        out.append(cur)
    return [(lv, t, "\n".join(b).strip()) for lv, t, b in out]


def guard_numeric(md):
    """R5 段的数值泄漏检查。返回命中的黑名单词（空表示干净）。"""
    return [k for k in NUMERIC_BLOCKLIST if k in (md or "")]


def pick_sections(md, names):
    got = []
    for lv, t, b in sections(md or ""):
        for n in names:
            if n in t:
                got.append((t, b))
                break
    return got


def find_section(md, pattern):
    for lv, t, b in sections(md or ""):
        if re.match(pattern, t):
            return t, b
    return None, None


def find_by_title(md, *keys, last=True):
    """按标题关键字找节；last=True 取最后一个（arc_summary 是累积文档）。"""
    hits = [(t, b) for lv, t, b in sections(md or "")
            if any(k in t for k in keys)]
    if not hits:
        return None, None
    return hits[-1] if last else hits[0]


def get_block(md, pred):
    """取一个标题及其全部子节（直到下一个同级或更高级标题）。"""
    lines = (md or "").splitlines()
    start = lvl = None
    for i, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if not m:
            continue
        if start is None:
            if pred(m.group(2).strip()):
                start, lvl = i, len(m.group(1))
        elif len(m.group(1)) <= lvl:
            return lines[start].lstrip("# ").strip(), "\n".join(lines[start + 1:i]).strip()
    if start is not None:
        return lines[start].lstrip("# ").strip(), "\n".join(lines[start + 1:]).strip()
    return None, None


def last_arc_section(md):
    """取最后一个 '## Arc N：…' 块（含其子节，即方向性变化 + 线索）。"""
    hits = []
    for lv, t in [(0, x) for x in re.findall(r"^#{1,6}\s+(Arc\s*\d+.*)$", md or "", re.M)]:
        hits.append(t)
    if not hits:
        return None, None
    target = hits[-1]
    # 从后往前找最后一个同名标题，取块
    blocks = []
    lines = (md or "").splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^#{1,6}\s+(.*)$", line)
        if m and m.group(1).strip() == target:
            blocks.append(i)
    if not blocks:
        return None, None
    start = blocks[-1]
    return get_block("\n".join(lines[start:]), lambda t: t == target)


def clip(s, n):
    s = (s or "").strip()
    return s if len(s) <= n else s[:n] + "…[截断]"


def parse_threads(md):
    """返回 (header_lines, rows)"""
    header, rows = [], []
    for line in (md or "").splitlines():
        if line.strip().startswith("| ID"):
            header = [line]
        elif line.strip().startswith("|---"):
            if header:
                header.append(line)
        elif line.strip().startswith("| T") and header:
            rows.append(line)
    return header, rows


def filter_rows(rows, chars):
    return [r for r in rows if any(c in r for c in chars)]


def find_station_dirs(root, year):
    p = os.path.join(root, "seasons", str(year))
    if not os.path.isdir(p):
        return []
    ds = [d for d in os.listdir(p) if re.match(r"R\d{2}_", d)]
    return [os.path.join(p, d) for d in sorted(ds)]


def project_digest(line, limit=220):
    """把 digest 一行压成可读短行：只留模型真正要用的字段。"""
    try:
        d = json.loads(line)
    except Exception:
        return clip(line, limit)
    bits = ["R%s %s %s" % (d.get("round"), d.get("gp"), d.get("date"))]
    res = "P%s→P%s" % (d.get("grid") if d.get("grid") is not None else "-",
                       d.get("finish") if d.get("finish") is not None else "-")
    if d.get("official") is not None and d.get("official") != d.get("finish"):
        res += "(判P%s)" % d["official"]
    if d.get("points") is not None:
        res += " %s分" % d["points"]
    if d.get("status") and d["status"] != "finished":
        res += " " + d["status"]
    bits.append(res)
    if d.get("notable"):
        bits.append("事:" + "；".join(str(x) for x in d["notable"]))
    if d.get("angles"):
        bits.append("角度:" + " / ".join(str(x) for x in d["angles"]))
    td = d.get("tags_delta") or {}
    if td:
        bits.append("标签:" + "、".join("%s%s" % (k, ",".join(map(str, v)))
                                        for k, v in td.items()))
    return clip(" | ".join(bits), limit)


def essence_of(record_path, limit=200):
    """豁免检索：只取『要点/原话』行，<=200 字。无则按 §7.1 降级。"""
    md = read(record_path) or ""
    hits = []
    for line in md.splitlines():
        if ("要点" in line or "原话" in line) and len(line.strip()) > 4:
            hits.append(line.strip())
    txt = "\n".join(hits)
    if not txt:
        return ("(上站记录无「要点/原话」节)\n"
                "→ 按《交互规范拓展细则》§7.1 降级：仅避免本场已问角度，"
                "不引用更早采访。本场结束后须由 N05 补写要点行。")
    return clip(txt, limit)


# ---- R1 规则节选 ---------------------------------------------------------
# 预算按注入正文计；外层 "## R1 …" 标题另留约 40 字，使整段 ≤1500。
R1_BUDGET = 1460
CN_DIGITS = {"零": "0", "〇": "0", "一": "1", "二": "2", "三": "3", "四": "4",
             "五": "5", "六": "6", "七": "7", "八": "8", "九": "9", "十": "10"}
ANCHOR_RE = re.compile(r"^《([^》]+)》§(.+)$")


def norm_name(name):
    s = os.path.splitext(os.path.basename(name))[0]
    s = s.replace("《", "").replace("》", "").strip()
    s = re.sub(r"\s+v?\d+[._]\d+.*$", "", s)
    return re.sub(r"\s+", "", s)


def rule_files(rules_root):
    out = []
    if not rules_root or not os.path.isdir(rules_root):
        return out
    for fn in os.listdir(rules_root):
        if not fn.endswith(".md") or fn in ("README.md", "版本日志.md") or "修订草案" in fn:
            continue
        out.append((norm_name(fn), os.path.join(rules_root, fn)))
    return out


def resolve_rule_file(rules_root, name):
    want = norm_name(name)
    cands = rule_files(rules_root)
    exact = [p for n, p in cands if n == want]
    if exact:
        return exact[0]
    hits = [p for n, p in cands if n.startswith(want) or want.startswith(n)]
    return hits[0] if len(hits) == 1 else None


def heading_number(title):
    t = (title or "").strip()
    m = re.match(r"^([零〇一二三四五六七八九十]+)([、.．])\s*(.*)$", t)
    if m:
        cn = "".join(CN_DIGITS.get(c, c) for c in m.group(1))
        if m.group(2) in ".．":
            m2 = re.match(r"^(\d+(?:\.\d+)*)", m.group(3))
            if m2:
                return cn + "." + m2.group(1)
        return cn
    m = re.match(r"^(\d+(?:\.\d+)*)(\s*)(.*)$", t)
    if m:
        tail = m.group(3)
        if m.group(2) or not tail or tail[0] in "、.．":
            return m.group(1)
    return None


def parse_headings(md):
    hs = []
    for i, line in enumerate(md.splitlines()):
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if not m:
            continue
        title = m.group(2).strip()
        raw = re.match(r"^([零〇一二三四五六七八九十]+)", title)
        hs.append({"i": i, "level": len(m.group(1)), "title": title,
                   "num": heading_number(title),
                   "raw_cn": raw.group(1) if raw else None})
    return hs


def block_end(lines, hs, pos):
    end = len(lines)
    for j in range(pos + 1, len(hs)):
        if hs[j]["level"] <= hs[pos]["level"]:
            end = hs[j]["i"]
            break
    return end


def block_text(lines, hs, pos):
    text = "\n".join(lines[hs[pos]["i"]:block_end(lines, hs, pos)]).strip()
    # 文末脚注与分隔线不是本节正文
    body = text.splitlines()
    while body:
        s = body[-1].strip()
        if not s or s == "---" or (s.startswith("*") and s.endswith("*")):
            body.pop()
        else:
            break
    return "\n".join(body).strip()


def list_item(lines, hs, pos, n):
    end = block_end(lines, hs, pos)
    cur, buf = 0, []
    for i in range(hs[pos]["i"] + 1, end):
        m = re.match(r"^(\d+)\.\s+(.*)$", lines[i])
        if m:
            if cur == n:
                break
            cur = int(m.group(1))
            buf = [lines[i]] if cur == n else []
        elif cur == n and buf:
            buf.append(lines[i])
    return "\n".join(buf).strip() if cur == n and buf else None


def extract_section(md, section):
    sec = (section or "").strip()
    lines = md.splitlines()
    hs = parse_headings(md)

    # §〇-2 / §零-7：章节内有序列表项
    m = re.match(r"^([零〇一二三四五六七八九十]+)-(\d+)$", sec)
    if m:
        raw, n = m.group(1), int(m.group(2))
        for pos, h in enumerate(hs):
            if h["level"] == 2 and h["raw_cn"] == raw:
                return list_item(lines, hs, pos, n)
        return None

    segs = [x for x in re.split(r"[.．]", sec) if x]
    if not segs:
        return None
    norm = []
    for s in segs:
        if all(c in CN_DIGITS for c in s):
            norm.append("".join(CN_DIGITS[c] for c in s))
        else:
            norm.append(s)

    chapter = None
    for pos, h in enumerate(hs):
        if h["level"] == 2 and h["num"] == norm[0]:
            chapter = pos
            break

    if chapter is not None:
        if len(norm) == 1:
            return block_text(lines, hs, chapter)
        rest = ".".join(norm[1:])
        end = block_end(lines, hs, chapter)
        # 章节内两种编号惯例：短号（7.4）或章内全号（2.1）
        for target in (rest, norm[0] + "." + rest):
            for pos in range(chapter + 1, len(hs)):
                if hs[pos]["i"] >= end:
                    break
                if hs[pos]["num"] == target:
                    return block_text(lines, hs, pos)
        return None

    target = ".".join(norm)
    cands = [pos for pos, h in enumerate(hs) if h["num"] == target]
    if not cands:
        return None
    return block_text(lines, hs, min(cands, key=lambda p: hs[p]["level"]))


def clip_r1(text, limit):
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    mark = "…[R1截断，完整见锚点]"
    if limit <= len(mark) + 20:
        return text[:max(0, limit - 1)] + "…"
    cut = text.rfind("\n", 0, limit - len(mark))
    if cut < limit * 0.5:
        cut = limit - len(mark)
    return text[:cut].rstrip() + mark


def render_r1(anchors, rules_root):
    blocks, unresolved = [], []
    for a in anchors:
        m = ANCHOR_RE.match((a or "").strip())
        if not m:
            unresolved.append(a)
            continue
        path = resolve_rule_file(rules_root, m.group(1))
        if not path:
            unresolved.append(a)
            continue
        text = extract_section(read(path) or "", m.group(2))
        if not text:
            unresolved.append(a)
            continue
        blocks.append((a, text))

    # 只去掉完全重复的块；父子锚点各自保留，避免短锚点被长父块吞掉
    seen, kept = set(), []
    for a, t in blocks:
        if t in seen:
            continue
        seen.add(t)
        kept.append((a, t))

    anchor_txt = "\n".join("- " + a for a in anchors)
    label_len = sum(len("### " + a + "\n") + 2 for a, _ in kept)
    budget = max(200, R1_BUDGET - len(anchor_txt) - label_len - 20)
    n = len(kept)
    excerpt, left = [], budget
    for i, (a, t) in enumerate(kept):
        share = max(1, left // (n - i))
        piece = clip_r1(t, share)
        excerpt.append("### %s\n%s" % (a, piece))
        left -= len(piece)

    out = "> 硬约束：只执行与当前决策点相关的条款，不逐条复述；完整正文按锚点回查。\n\n" + "\n\n".join(excerpt)
    if anchor_txt:
        if out:
            out += "\n\n"
        out += "### 完整锚点（按需读取）\n" + anchor_txt
    notes = []
    if unresolved:
        notes.append("R1 未解析锚点（仅列锚点）: " + "、".join(unresolved))
    return out, notes


# ---- 装配 ---------------------------------------------------------------
def build(root, wf, step, chars):
    lay = layout.resolve(root)
    st = layout.state(root)
    root = lay["save_root"]

    # 硬护栏：数值节不得进入 R5 白名单
    leaked = [n for n in PROFILE_SECTIONS if any(b in n for b in NUMERIC_BLOCKLIST)]
    if leaked:
        raise SystemExit("[FATAL] PROFILE_SECTIONS 含数值节：%s。数值不注入，见规范 §5.4。" % leaked)

    key = (wf, step)
    if key not in PLAN:
        same = ["%s步骤%d(%s)" % (k[0], k[1], PLAN[k]["skill"]) for k in plan_entries(wf)]
        raise SystemExit("未定义装配计划: %s 步骤 %d。routes.json 中 %s 现有步骤：%s"
                         % (wf, step, wf, "、".join(same) or "无此工作流"))
    plan = PLAN[key]
    src = plan["sources"]

    idx = json.loads(read(os.path.join(root, "archive_index.json")) or "{}")
    year = st["season"]
    season_dir = os.path.join(root, "seasons", str(year))
    digest_path = os.path.join(season_dir, "round_digest.jsonl")

    arc = read(os.path.join(season_dir, "arc_summary.md"))
    thr = read(os.path.join(season_dir, "active_threads.md"))
    prof = read(os.path.join(root, "character", "车手档案.md"))

    stations = find_station_dirs(root, year)
    last_station = stations[-1] if stations else None
    wk = None
    if last_station:
        wk = json.loads(read(os.path.join(last_station, "weekend.json")) or "{}")

    parts, missing, notes, sizes = [], [], [], {}

    # R1 规则：按锚点解析章节正文节选；完整锚点附后供按需回查
    r1, r1_notes = render_r1(plan["rules"], lay["rules_root"])
    if r1:
        parts.append(("R1 规则（本步必读节选，完整正本按需读取）", r1))
    sizes["R1"] = len(r1)
    notes.extend(r1_notes)

    # ---- R2b 站级账本 ---------------------------------------------------
    digest_lines = [l for l in (read(digest_path) or "").splitlines() if l.strip()]
    want = 0
    if "digest3" in src:
        want = 3
    elif "digest1" in src:
        want = 1
    elif "digest_arc" in src:
        # 取当前 arc_id 的行
        want = 4
    elif "digest_tail" in src:
        want = 1

    if want:
        if not digest_lines:
            if not st.get("round"):
                # 新档开局：尚无结算站，digest 为空是正常状态，不按缺失阻断
                parts.append(("R2b 站级 · round_digest",
                              "开局无历史摘要（0 行）；本步只用故事线/线索，不做跨站对比"))
            else:
                missing.append("round_digest.jsonl")
                parts.append(("R2b 站级 · round_digest",
                              "缺失 → 按《存档规范》§5.7 回填（M06 回填模式），"
                              "回填前本步降级为只用故事线/线索"))
            sizes["R2b"] = 0
        else:
            arc_id = st.get("arc_id")
            if "digest_arc" in src and arc_id:
                pick = [l for l in digest_lines if '"arc_id":"%s"' % arc_id in l.replace(" ", "")]
                pick = pick or digest_lines[-4:]
            else:
                pick = digest_lines[-want:]
            body = clip("\n".join(project_digest(l) for l in pick), 900)
            label = "R2b 站级 · round_digest %s" % (
                "当前 arc 区间" if "digest_arc" in src else "最近 %d 站" % len(pick))
            parts.append((label, body))
            sizes["R2b"] = len(body)

    # ---- 过程流（结算用）------------------------------------------------
    if "process_flow" in src and last_station:
        pf = os.path.join(last_station, "过程流.jsonl")
        txt = read(pf) or ""
        lines = [l for l in txt.splitlines() if l.strip()]
        if lines:
            body = clip("\n".join(lines), 1400)
            parts.append(("R4 短期 · 过程流.jsonl（判定链，%d 行）" % len(lines), body))
            sizes["R4pf"] = len(body)
        else:
            missing.append("过程流.jsonl（本站）")
            parts.append(("R4 短期 · 过程流.jsonl",
                          "缺失/为空 → 结算不可复现，须玩家裁定补录或标欠档"))
            sizes["R4pf"] = 0

    if "arc3" in src or "arc3_prev" in src:
        t, b = find_by_title(arc, "媒体故事线")
        if b:
            b = clip(b, 800)
            parts.append(("R2 中期 · arc_summary『下一阶段媒体故事线』（唯一题材母本）", b))
            sizes["R2"] = len(b)
        else:
            missing.append("arc_summary 媒体故事线节")
            sizes["R2"] = 0

    if "arc_tags" in src:
        t, b = find_by_title(arc, "相关角色轨迹标签")
        if b:
            lines = b.splitlines()
            keep = [l for l in lines if l.strip().startswith("|")
                    and (any(c in l for c in chars) or l.strip().startswith("|---")
                         or l.strip().startswith("| 角色"))]
            b = clip("\n".join(keep) if keep else b, 500)
            parts.append(("R2 中期 · arc_summary『相关角色轨迹标签』（按角色检索）", b))
            sizes["R2t"] = len(b)
            dirty = sorted(set(m.group(0) for m in ATTR_NUM_RE.finditer(b)))
            if dirty:
                notes.append("arc_summary 标签表含角色属性数值（%s），应在 M01 时改写为定性词"
                             % "、".join(dirty[:4]))

    if "arc1" in src:
        t, b = last_arc_section(arc)
        if b:
            b = clip(b, 700)
            parts.append(("R2 中期 · 当前 %s 方向性变化" % (t or "Arc"), b))
            sizes["R2b"] = len(b)

    if "threads" in src or "threads_all" in src:
        header, rows = parse_threads(thr)
        if not header:
            missing.append("active_threads 表")
            sizes["R3"] = 0
        else:
            sel = rows if "threads_all" in src else filter_rows(rows, chars)
            body = "\n".join(header + sel)
            body = clip(body, 400 if "threads_all" not in src else 900)
            label = "R3 长期 · active_threads（全量，扫描用）" if "threads_all" in src \
                else "R3 长期 · active_threads（本站相关行）"
            parts.append((label, body))
            sizes["R3"] = len(body)

    if "weekend_candidates" in src:
        cands = (wk or {}).get("event_candidates")
        if cands:
            body = clip(json.dumps(cands, ensure_ascii=False, indent=1), 900)
            parts.append(("R4 短期 · weekend.json·event_candidates", body))
            sizes["R4"] = len(body)
        else:
            parts.append(("R4 短期 · event_candidates", "缺失：本场未扫描或未落盘 → N02 应输出「本场无派生事件候选」"))
            sizes["R4"] = 0

    if "weekend_brief" in src:
        # 叙事类只需要「本站事实一行」，不注入判据与骰值
        keep = {}
        for k in ("season", "round", "grand_prix", "circuit", "date"):
            if k in (wk or {}):
                keep[k] = wk[k]
        race = (wk or {}).get("race") or {}
        brief = {k: race.get(k) for k in ("grid", "finish", "official",
                                          "points_earned") if race.get(k) is not None}
        if brief:
            keep["result"] = brief
        body = clip(json.dumps(keep, ensure_ascii=False), 300)
        parts.append(("R4 短期 · weekend.json（本站事实一行）", body))
        sizes["R4"] = len(body)

    if "weekend" in src:
        keep = {}
        for k in ("season", "round", "grand_prix", "circuit", "date", "format"):
            if k in (wk or {}):
                keep[k] = wk[k]
        for k in ("race", "post_race", "settlement"):
            v = (wk or {}).get(k)
            if v:
                keep[k] = v
        body = clip(json.dumps(keep, ensure_ascii=False, indent=1), 600)
        parts.append(("R4 短期 · weekend.json（最近站精简）", body))
        sizes["R4"] = sizes.get("R4", 0) + len(body)

    if "profile_pointer" in src:
        parts.append(("R5 角色 · 数值直读指针（不入包）", NUMERIC_POINTER))
        sizes["R5"] = len(NUMERIC_POINTER)

    if "profile_sections" in src:
        got = pick_sections(prof, PROFILE_SECTIONS)
        if got:
            body = "\n\n".join("### " + t + "\n" + clip(b, 500) for t, b in got)
            body = clip(body, 800)
            parts.append(("R5 角色 · 车手档案（仅定性标签）\n" + NUMERIC_POINTER, body))
            sizes["R5"] = len(body)
            hit = guard_numeric(body)
            if hit:
                missing.append("R5 数值泄漏: " + "、".join(hit))
            absent = [n for n in ["跨站轨迹标签", "层级轨迹"]
                      if not any(n in t for t, _ in got)]
            if absent:
                if "arc_tags" in src:
                    notes.append("车手档案缺「%s」节，已由 arc_summary『相关角色轨迹标签』替代"
                                 % "、".join(absent))
                else:
                    missing.append("车手档案缺失节: " + "、".join(absent))
        else:
            missing.append("车手档案节选")
            sizes["R5"] = 0

    if "essence" in src and last_station:
        rec = os.path.join(last_station, "周末记录.md")
        parts.append(("R5+ 上站要点行（§7.1 豁免检索 ≤200 字）", essence_of(rec)))
        sizes["R5+"] = 200

    total = sum(sizes.values())

    # ---- 组装 ----
    cs = idx.get("current_state") or {}
    head = []
    head.append("[WORKFLOW] %s 步骤 %d ｜ Skill %s" % (wf, step, plan["skill"]))
    cur = st.get("current_round")
    cur = " ｜ current=R%s" % cur if cur not in (None, st.get("round")) else ""
    head.append("[STATE] save=%s ｜ %s R%s %s ｜ phase=%s ｜ settled=%s ｜ arc=%s ｜ ruleset=%s%s" % (
        st["save_id"], st["season"], st["round"], st["gp"],
        st["phase"], st["settled"], st["arc_id"], st["ruleset"], cur))
    wk_round = (wk or {}).get("round")
    head.append("[SOURCES] index:%s | arc:%s | threads:%s | weekend:%s(%s) | digest:%d行" % (
        idx.get("last_updated", "?"),
        first_line_marker(arc, "生成时点"),
        first_line_marker(thr, "更新时点"),
        ("R%s" % wk_round) if wk_round is not None else "—",
        (wk or {}).get("date") or "开局",
        len(digest_lines)))
    head.append("[装配不全] " + ("、".join(missing) if missing else "无"))
    if notes:
        head.append("[替代] " + "；".join(notes))
    head.append("[预算] %d / %d 字 %s" % (total, BUDGET, "OK" if total <= BUDGET else "超预算"))

    tail = ["## 禁止注入（已确认排除）",
            "上一站周末记录全文 / 任意历史站记录 / threads_archive / 版本日志 / 规则全文 / drafts / digest 全量",
            "",
            "## 本步任务",
            "按 %s 的输入/输出契约执行。只读，不改数据。" % plan["skill"]]

    body = "\n\n".join("## %s\n%s" % (t, b) for t, b in parts)
    return "\n".join(head) + "\n\n" + body + "\n\n" + "\n".join(tail), sizes, missing


def first_line_marker(md, key):
    """在前置元信息区（首个二级标题之前）找 key 的值。

    不限定行数：头部元信息块变长不会丢值；遇 `## ` 正文起点即停，
    避免正文里同名关键字被误取。兼容三种写法：
        > 生成时点：2021-08-26 …
        - 生成时点: 2021-08-26 …
        | 生成时点 | 2021-08-26 … |
    """
    for line in (md or "").splitlines():
        s = line.strip()
        if s.startswith("## "):
            break
        if key not in s:
            continue
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if len(cells) >= 2 and key in cells[0] and cells[1]:
                return cells[1]
        m = re.search(re.escape(key) + r"[：:]\s*(.+)", s)
        if m:
            return m.group(1).strip()
    return "?"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.environ.get("F1_ROOT", r"F:\Files\f1_md"))
    ap.add_argument("--wf", required=True)
    ap.add_argument("--step", type=int, required=True)
    ap.add_argument("--chars", default="弗里茨,库珀,法拉利,诺里斯,博塔斯,维斯塔潘,汉密尔顿")
    ap.add_argument("--out", default=None)
    ap.add_argument("--print", dest="do_print", action="store_true")
    a = ap.parse_args()

    bundle, sizes, missing = build(a.root, a.wf, a.step, a.chars.split(","))
    out = a.out or os.path.join(SPEC_ROOT, ".out",
                                "%s_step%d.md" % (a.wf, a.step))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(bundle)

    print("=" * 60)
    print("装配完成 -> %s" % out)
    print("-" * 60)
    for k, v in sizes.items():
        print("  %-6s %5d 字" % (k, v))
    print("  合计   %5d / %d" % (sum(sizes.values()), BUDGET))
    if missing:
        print("-" * 60)
        print("装配不全: " + "、".join(missing))
    if a.do_print:
        print("=" * 60)
        print(bundle)
    return 0


if __name__ == "__main__":
    sys.exit(main())
