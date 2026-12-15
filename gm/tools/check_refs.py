#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
check_refs.py — 锚点校验

扫描 skills/、workflows/ 与 modes/ 中的 《文件名》§章节 引用，验证：
  1. 被引用的文件存在
  2. 章节锚点在该文件中能找到
  3. 若锚点只在「修订草案」中存在，报 DRAFT（= 引用了尚未生效的条款）

用法:
    python check_refs.py
    python check_refs.py --root "F:/Files/f1_md"

退出码: 0 全绿 / 1 存在 MISSING 或 DRAFT / 2 仅 WEAK
"""
import argparse
import os
import re
import sys

import layout

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC_ROOT = os.path.dirname(HERE)

ALIAS = {
    "存档规范": "存档与数据管理规范",
    "交互规范": "交互规范拓展细则",
    "游戏流程": "游戏流程增补规则",
    "赛事流程": "赛事流程细则",
    "角色与叙事": "角色与叙事规范",
    "天赋库": "天赋机制库",
}

CN_DIGIT = {"〇": 0, "零": 0, "一": 1, "二": 2, "三": 3, "四": 4,
            "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
CN_ALL = "".join(CN_DIGIT) + "〇零"


def norm(s):
    s = re.sub(r"v\d+[_\.\-]\d+", "", s)
    s = re.sub(r"（.*?）|\(.*?\)", "", s)
    return re.sub(r"[\s_\-—·、，,。.《》\"'`]", "", s)


def collect_md(roots):
    """同名文件的多个副本全部保留；按 roots 顺序决定优先级。"""
    out = {}
    for pri, r in enumerate(roots):
        for dp, _, fns in os.walk(r):
            if ".git" in dp or "__pycache__" in dp or ".out" in dp:
                continue
            for fn in fns:
                if fn.endswith(".md"):
                    stem = os.path.splitext(fn)[0]
                    out.setdefault(norm(stem), []).append(
                        (pri, os.path.join(dp, fn)))
    return out


def candidates(name, index):
    n = ALIAS.get(name, name)
    nn = norm(n)
    hits = []
    for k, lst in index.items():
        if nn and (nn in k or k in nn):
            hits.extend(lst)
    # 去重 + 按 root 优先级、键长度排序
    seen, out = set(), []
    for pri, p in sorted(hits, key=lambda x: (x[0], len(x[1]))):
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out


def heading_titles(md):
    out = []
    for line in md.splitlines():
        m = re.match(r"^#{1,6}\s+(.*)$", line)
        if m:
            out.append(m.group(1).strip())
    return out


def starts_with_any(titles, prefix):
    for t in titles:
        if t.startswith(prefix):
            return True
    return False


def anchor_ok(md, anchor):
    """anchor: 二.7.6 / 8.1 / 5.4 / 四 / 〇-2"""
    if "-" in anchor or "−" in anchor:          # §〇-2 这类连字符锚点按字面查
        return "OK" if ("§" + anchor) in md or anchor in md else "MISSING"

    parts = [p for p in re.split(r"[.．]", anchor) if p]
    titles = heading_titles(md)

    if not parts:
        return "MISSING"

    head = parts[0]
    rest = parts[1:]

    # 1) 全阿拉伯：5.4 / 7.2 —— 直接找同名标题
    if head.isdigit():
        if starts_with_any(titles, anchor):
            return "OK"
        if re.search(r"(?<![0-9.])" + re.escape(anchor) + r"(?![0-9])", md):
            return "WEAK"
        return "MISSING"

    # 2) 中文顶层：二.7.6 / 三.1 / 八.1
    if head not in CN_DIGIT:
        return "MISSING"
    top = CN_DIGIT[head]
    if not starts_with_any(titles, head + "、") and not starts_with_any(titles, head + "."):
        return "MISSING"
    if not rest:
        return "OK"

    # 2a) 层级式：二.7.6 → 8.1 式（顶层编号 + 子号）
    joined = ".".join(rest)
    if starts_with_any(titles, joined):
        return "OK"
    # 2b) 全展开式：八.1 → 8.1
    if starts_with_any(titles, "%d.%s" % (top, joined)):
        return "OK"
    # 2c) 正文命中
    for cand in (joined, "%d.%s" % (top, joined)):
        if re.search(r"(?<![0-9.])" + re.escape(cand) + r"(?![0-9])", md):
            return "WEAK"
    return "MISSING"


PAT = re.compile(r"《([^》]{2,30})》\s*§([%s0-9][0-9%s.\-−]*)" % (CN_ALL, CN_ALL))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.environ.get("F1_ROOT", r"F:\Files\f1_md"))
    ap.add_argument("--allow-draft", action="store_true",
                    help="草案待审期：DRAFT 只告警不阻断")
    a = ap.parse_args()

    lay = layout.resolve(a.root)
    roots = [lay["rules_root"], os.path.join(SPEC_ROOT, "source_rules"), SPEC_ROOT]
    index = collect_md(roots)
    cache = {}

    files, seen_dirs = [], set()
    for base in (lay["gm_root"], SPEC_ROOT):
        for sub in ("skills", "workflows", "modes"):
            d = os.path.join(base, sub)
            if not os.path.isdir(d) or d in seen_dirs:
                continue
            seen_dirs.add(d)
            for dp, _, fns in os.walk(d):
                for fn in fns:
                    if fn.endswith(".md"):
                        files.append(os.path.join(dp, fn))

    ok = weak = miss = draft = copy_ = 0
    rows = []
    for f in sorted(files):
        text = open(f, encoding="utf-8").read()
        seen = set()
        for m in PAT.finditer(text):
            name, anchor = m.group(1), m.group(2).rstrip(".")
            if (name, anchor) in seen:
                continue
            seen.add((name, anchor))
            paths = candidates(name, index)
            if not paths:
                rows.append(("MISSING", os.path.basename(f), name, anchor, "文件未找到"))
                miss += 1
                continue
            st = "MISSING"
            for i, p in enumerate(paths):
                if p not in cache:
                    cache[p] = open(p, encoding="utf-8").read()
                s = anchor_ok(cache[p], anchor)
                if s == "OK":
                    if i == 0:
                        st = "OK"
                    else:
                        fn = os.path.basename(p)
                        st = "DRAFT" if ("草案" in fn or "draft" in fn.lower()) else "COPY"
                        st_note = fn
                    break
                if s == "WEAK":
                    st = "WEAK"
                    st_note = os.path.basename(p)
            if st == "OK":
                ok += 1
            elif st == "DRAFT":
                draft += 1
                rows.append((st, os.path.basename(f), name, anchor,
                             "仅存于 " + st_note + "（未生效）"))
            elif st == "COPY":
                copy_ += 1
                rows.append((st, os.path.basename(f), name, anchor,
                             "仅存于另一副本 " + st_note))
            elif st == "WEAK":
                weak += 1
                rows.append((st, os.path.basename(f), name, anchor, st_note))
            else:
                miss += 1
                rows.append((st, os.path.basename(f), name, anchor,
                             os.path.basename(paths[0])))

    print("=" * 84)
    print("ANCHOR CHECK  files=%d  OK=%d  DRAFT=%d  COPY=%d  WEAK=%d  MISSING=%d"
          % (len(files), ok, draft, copy_, weak, miss))
    print("=" * 84)
    if rows:
        for st, src, name, anchor, note in rows:
            print("%-8s %-32s 《%s》§%-8s %s" % (st, src[:32], name[:16], anchor, note))
    else:
        print("全部锚点可解析。")
    if rows:
        print("-" * 84)
        print("DRAFT   = 引用了草案条款，正本生效前不可运行该 Skill")
        print("COPY    = 正本缺该章节，仅另一副本有（副本不一致）")
        print("WEAK    = 章节存在但层级不完全匹配，建议改写锚点")
        print("MISSING = 章节不存在，锚点已失效，必须修")

    if a.allow_draft and draft and not (miss or copy_):
        print("[allow-draft] %d 条 DRAFT 已放行（正本转正前仅限演练）" % draft)
        return 0
    if miss or draft or copy_:
        return 1
    if weak:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
