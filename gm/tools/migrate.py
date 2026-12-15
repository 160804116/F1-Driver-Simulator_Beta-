#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
migrate.py — 旧结构 → 三分区（rules / gm / saves）

默认 dry-run，只打印计划；--apply 才动文件。

用法:
    python migrate.py --root "F:/Files/f1_md"
    python migrate.py --root "F:/Files/f1_md" --apply
    python migrate.py --root "F:/Files/f1_md" --apply --save-id cooper_main

迁移内容:
    rules/    全部规则 md（含版本日志、建档手册、DLC）
    gm/tools/ 根目录 tools/*.py
    saves/{id}/  archive_index.json + character/ + seasons/ + 交互学习log/→logs/
    templates/save_skeleton/  原「存档模板」，并剔除其中的规则文件副本
    saves/ACTIVE
"""
import argparse
import os
import shutil
import sys

RULE_NAMES = [
    "Formula1：世界一级方程式赛车锦标赛.md", "总则.md",
    "游戏流程增补规则 v2_0.md", "赛事流程细则 v2_0.md",
    "角色与叙事规范 v2_0.md", "交互规范拓展细则.md",
    "天赋机制库.md", "赛道特性标签表.md", "赛道记录.md",
    "建档手册.md", "存档与数据管理规范.md",
    "DLC_职业拓展接口（预留）.md", "版本日志.md",
]
SAVE_ITEMS = ["archive_index.json", "character", "seasons"]
LOG_DIRS = ["交互学习log", "logs"]


def plan(root, save_id):
    acts = []  # (src, dst, kind)
    rules = os.path.join(root, "rules")
    gm = os.path.join(root, "gm", "tools")
    saves = os.path.join(root, "saves")
    tpl = os.path.join(root, "templates", "save_skeleton")
    save_root = os.path.join(saves, save_id)

    for n in RULE_NAMES:
        p = os.path.join(root, n)
        if os.path.exists(p):
            acts.append((p, os.path.join(rules, n), "rule"))
    for n in os.listdir(root):
        if n.endswith(".md") and n in ("README.md",):
            acts.append((os.path.join(root, n), os.path.join(rules, n), "rule"))

    tools = os.path.join(root, "tools")
    if os.path.isdir(tools):
        for f in os.listdir(tools):
            if f.endswith(".py"):
                acts.append((os.path.join(tools, f), os.path.join(gm, f), "tool"))

    for n in SAVE_ITEMS:
        p = os.path.join(root, n)
        if os.path.exists(p):
            acts.append((p, os.path.join(save_root, n), "save"))
    for n in LOG_DIRS:
        p = os.path.join(root, n)
        if os.path.isdir(p):
            acts.append((p, os.path.join(save_root, "logs"), "save"))
            break

    for n in ("存档模板", "templates"):
        p = os.path.join(root, n)
        if os.path.isdir(p) and n == "存档模板":
            acts.append((p, tpl, "template"))
            break
    return acts, save_root, rules, tpl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--save-id", default=None)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    root = a.root

    if os.path.isdir(os.path.join(root, "saves")):
        print("[SKIP] 已是三分区结构")
        return 0

    save_id = a.save_id or "s%d_main" % _guess_year(root)
    acts, save_root, rules, tpl = plan(root, save_id)

    print("=" * 72)
    print("MIGRATE  %s  →  save_id=%s  (%s)" % (root, save_id, "APPLY" if a.apply else "DRY-RUN"))
    print("=" * 72)
    for src, dst, kind in acts:
        print("%-9s %-52s → %s" % (kind, os.path.relpath(src, root), os.path.relpath(dst, root)))
    print("-" * 72)
    print("将创建: rules/  gm/tools/  saves/%s/  templates/save_skeleton/  saves/ACTIVE" % save_id)

    if not a.apply:
        print("\n[dry-run] 加 --apply 执行。建议先 git tag pre-layout-v3.1。")
        return 0

    for d in (rules, os.path.join(root, "gm"), save_root, os.path.dirname(tpl)):
        os.makedirs(d, exist_ok=True)
    for src, dst, kind in acts:
        if not os.path.exists(src):
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.exists(dst):
            print("[WARN] 目标已存在，跳过: %s" % dst)
            continue
        shutil.move(src, dst)

    # 模板里的规则副本必须剔除
    removed = []
    if os.path.isdir(tpl):
        for f in os.listdir(tpl):
            if f in RULE_NAMES or (f.endswith(".md") and f not in ("README.md",)):
                p = os.path.join(tpl, f)
                os.remove(p)
                removed.append(f)

    with open(os.path.join(root, "saves", "ACTIVE"), "w", encoding="utf-8") as f:
        f.write(save_id + "\n")

    print("-" * 72)
    print("完成。模板剔除规则副本: %s" % ("、".join(removed) if removed else "无"))
    print("下一步:")
    print("  1) 写 saves/%s/manifest.json（可用 backfill_digest.py --manifest）" % save_id)
    print("  2) python backfill_digest.py --root %s" % root)
    print("  3) python doctor.py --root %s" % root)
    return 0


def _guess_year(root):
    import json
    p = os.path.join(root, "archive_index.json")
    if os.path.exists(p):
        try:
            d = json.load(open(p, encoding="utf-8"))
            return (d.get("current_state") or {}).get("season") or 2021
        except Exception:
            pass
    return 2021


if __name__ == "__main__":
    sys.exit(main())
