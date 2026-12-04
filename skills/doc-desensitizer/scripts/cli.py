#!/usr/bin/env python3
"""doc-desensitizer —— 本地脱敏网关（零第三方依赖）

  python3 cli.py sanitize  合同.docx --profile contract -o out/
  python3 cli.py scan      out/合同.masked.docx --profile contract
  python3 cli.py rehydrate 智能体输出.md --session 20260911-120000-ab12cd
  python3 cli.py sessions
"""
from __future__ import annotations

import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import docx_parts
import guard
from common import apply_spans, eprint, output_of, read_text
from mapping import Session, list_sessions
from masker import Masker
from matcher import compile_entities, find_hits, find_protected_spans
from rehydrate import build_transform as build_rehydrate_transform
from rehydrate import find_unresolved
from rules import audit_profile, load_denylist, load_profile

DOCX_EXT = (".docx", ".docm", ".dotx")

EXIT_OK = 0
EXIT_BLOCKED = 2
EXIT_GUARD_FAIL = 3
EXIT_ERROR = 4


def _is_docx(path):
    return path.lower().endswith(DOCX_EXT)


def build_rules(profile, denylist, action):
    rules = compile_entities(profile)
    if action == "mask" and denylist:
        words = sorted(set(denylist), key=len, reverse=True)
        rules.insert(
            0,
            {
                "id": "__denylist__",
                "type": "REDACTED",
                "priority": 999,
                "masking": "placeholder",
                "placeholder": "[[REDACTED_{n:02d}]]",
                "full_mask": "***",
                "bands": None,
                "band_labels": None,
                "dict_re": re.compile("|".join(re.escape(w) for w in words)),
                "dict_map": {w: w for w in words},
                "regex": None,
                "capture": 0,
            },
        )
    return rules


def make_transformer(profile, session, force_mask=False):
    denylist = load_denylist(profile)
    action = (profile.get("denylist") or {}).get("action", "block")
    if force_mask:
        action = "mask"
    rules = build_rules(profile, denylist, action)
    protected = profile.get("whitelist") or []
    masker = Masker(session)

    def transform(text):
        pspans = find_protected_spans(text, protected)
        hits = find_hits(text, rules, pspans)
        if not hits:
            return text, []
        spans = [(h.start, h.end, masker.render(h)) for h in hits]
        return apply_spans(text, spans), spans

    return transform, masker


def transform_text_file(src, dst, transform):
    text = read_text(src)
    new_text, spans = transform(text)
    with open(dst, "w", encoding="utf-8") as f:
        f.write(new_text)
    return {"parts": [(os.path.basename(src), len(spans))], "hits": len(spans)}


def cmd_sanitize(args):
    profile = load_profile(args.profile)
    denylist = load_denylist(profile)
    action = (profile.get("denylist") or {}).get("action", "block")

    session = Session.load(args.session) if args.session else Session.create()
    transform, masker = make_transformer(profile, session, force_mask=args.force)

    print("─" * 62)
    print("脱敏会话 : %s" % session.id)
    print("规则档位 : %s  (%s)" % (profile.get("profile"), profile.get("description", "")))
    print("红线处置 : %s   (红线词 %d 个)" % (action, len(denylist)))
    for w in audit_profile(profile):
        print("⚠ 配置提示：%s" % w)
    print("─" * 62)

    blocked = []
    guard_failed = []
    done = []

    for src in args.inputs:
        if not os.path.exists(src):
            eprint("✗ 文件不存在：%s" % src)
            continue

        name = os.path.basename(src)

        pre_hits = []
        if denylist and action == "block":
            pre_hits = guard.scan(src, denylist, include_filename=not args.allow_filename_hit)
            if pre_hits and not args.force:
                blocked.append((src, pre_hits))
                print("\n✗ %s  已阻断（原文命中红线词）" % name)
                for h in pre_hits[:6]:
                    print("    [%s] %r  … %s" % (h["part"], h["word"], h["context"]))
                print("    → 未生成可上传副本。若确认可替代放行，加 --force 重跑。")
                continue

        dst = output_of(src, args.out)

        if args.dry_run:
            print("\n· %s  （dry-run，不写文件）" % name)
            print("    预计输出：%s" % dst)
            continue

        before = dict(masker.by_type)
        try:
            if _is_docx(src):
                stats = docx_parts.process_docx(src, dst, transform)
            else:
                stats = transform_text_file(src, dst, transform)
        except Exception as exc:
            eprint("✗ %s 处理失败：%s" % (name, exc))
            continue

        delta = {}
        for k, v in masker.by_type.items():
            d = v - before.get(k, 0)
            if d:
                delta[k] = d

        print("\n✓ %s" % name)
        print("    → %s" % dst)
        print("    命中 %d 处" % stats["hits"])
        if delta:
            print("    类型分布：" + "  ".join("%s=%d" % (k, v) for k, v in sorted(delta.items())))
        if stats["parts"]:
            for part, cnt in stats["parts"]:
                print("      · %-34s %3d" % (part, cnt))

        post_hits = []
        if denylist and not args.skip_guard:
            post_hits = guard.scan(dst, denylist, include_filename=not args.allow_filename_hit)
            if post_hits:
                guard_failed.append((dst, post_hits))
                print("    ✗ 出口校验未通过：产物中仍存在红线词")
                for h in post_hits[:6]:
                    print("        [%s] %r  … %s" % (h["part"], h["word"], h["context"]))
            else:
                print("    ✓ 出口校验通过")

        session.note_file(src, stats["hits"], dst)
        done.append((src, dst, stats))

    if not args.dry_run:
        path = session.save()
        print("\n" + "─" * 62)
        print("映射表已保存（本地，权限 600）：%s" % path)
        print("会话 ID  ：%s" % session.id)
        counts = session.stats()
        if counts:
            print("实体统计 ：" + "  ".join("%s=%d" % (k, v) for k, v in counts.items()))
        print("下一步   ：上传 *.masked.* 给智能体；拿回结果后用 rehydrate 还原")
        print("─" * 62)

    if blocked:
        print("\n⚠ %d 个文件因红线词被阻断，未生成可上传副本。" % len(blocked))
        return EXIT_BLOCKED
    if guard_failed:
        print("\n⚠ %d 个产物未通过出口校验，请勿上传。" % len(guard_failed))
        return EXIT_GUARD_FAIL
    return EXIT_OK


def cmd_scan(args):
    if args.words:
        words = args.words
    else:
        profile = load_profile(args.profile)
        words = load_denylist(profile)

    if not words:
        print("没有可用的红线词表，无需扫描。")
        return EXIT_OK

    print("─" * 62)
    print("出口校验：%d 个红线词" % len(words))
    print("─" * 62)

    total = 0
    for path in args.inputs:
        if not os.path.exists(path):
            eprint("✗ 文件不存在：%s" % path)
            continue
        hits = guard.scan(path, words)
        total += len(hits)
        if hits:
            print("\n✗ %s   命中 %d 处" % (os.path.basename(path), len(hits)))
            for h in hits[:20]:
                print("    [%s] %r  … %s" % (h["part"], h["word"], h["context"]))
            if len(hits) > 20:
                print("    … 其余 %d 处省略" % (len(hits) - 20))
        else:
            print("\n✓ %s   通过" % os.path.basename(path))

    print("")
    print("─" * 62)
    print("结论：%s" % ("不可上传，存在 %d 处红线词命中" % total if total else "全部通过，可以上传"))
    return EXIT_GUARD_FAIL if total else EXIT_OK


def cmd_rehydrate(args):
    session = Session.load(args.session)
    transform = build_rehydrate_transform(session)

    print("─" * 62)
    print("反脱敏（本地执行）")
    print("会话     : %s" % session.id)
    print("原值条目 : %d" % len(session.mapping.get("reverse", {})))
    print("─" * 62)

    changed = 0
    for src in args.inputs:
        if not os.path.exists(src):
            eprint("✗ 文件不存在：%s" % src)
            continue

        base = os.path.basename(src)
        if ".masked" in base:
            name = base.replace(".masked", ".restored")
        else:
            root, ext = os.path.splitext(base)
            name = root + ".restored" + ext
        if args.out:
            os.makedirs(args.out, exist_ok=True)
            dst = os.path.join(args.out, name)
        else:
            dst = os.path.join(os.path.dirname(os.path.abspath(src)), name)

        if _is_docx(src):
            stats = docx_parts.process_docx(src, dst, transform)
            count = stats["hits"]
            sample_text = ""
        else:
            text = read_text(src)
            new_text, spans = transform(text)
            with open(dst, "w", encoding="utf-8") as f:
                f.write(new_text)
            count = len(spans)
            sample_text = new_text

        changed += count
        print("\n✓ %s  →  %s" % (os.path.basename(src), dst))
        print("    还原 %d 处" % count)

        if sample_text:
            left = find_unresolved(sample_text, session)
            if left:
                uniq = sorted(set(left))[:5]
                print("    ⚠ 仍有 %d 处占位符未还原：%s" % (len(left), ", ".join(uniq)))
                print("      （可能是写法未被识别，或该编号不属于本会话，请人工核对）")

    print("\n" + "─" * 62)
    print("合计还原 %d 处。" % changed)
    print("请人工抽查一遍再交付 —— 自动还原无法保证语义完全正确。")
    print("─" * 62)
    return EXIT_OK


def cmd_sessions(args):
    items = list_sessions()
    if not items:
        print("暂无脱敏会话。")
        return EXIT_OK

    if args.show:
        s = Session.load(args.show)
        print("会话 %s" % s.id)
        print("  创建 %s   更新 %s" % (s.mapping.get("created_at"), s.mapping.get("updated_at")))
        print("  映射：")
        print(s.describe() or "  （空）")
        return EXIT_OK

    print("%-28s %-19s %-8s %-6s" % ("会话 ID", "创建时间", "实体数", "文件"))
    print("-" * 66)
    for it in items:
        print("%-28s %-19s %-8d %-6d" % (
            it["id"], it["created_at"] or "-", it["entities"], it["files"]))
    print("-" * 66)
    print("查看详情：python3 cli.py sessions --show <会话ID>")
    return EXIT_OK


def build_parser():
    p = argparse.ArgumentParser(
        prog="doc-desensitizer",
        description="本地脱敏网关：脱敏 / 出口校验 / 反脱敏",
    )
    sub = p.add_subparsers(dest="cmd")

    s1 = sub.add_parser("sanitize", help="生成脱敏副本（本地）")
    s1.add_argument("inputs", nargs="+", help="待脱敏文件（.docx / .txt / .md）")
    s1.add_argument("--profile", default="default", help="规则档位：default/contract/meeting/requirement")
    s1.add_argument("--session", default=None, help="复用已有会话（跨文档编号一致）")
    s1.add_argument("-o", "--out", default=None, help="输出目录，默认与源文件同目录")
    s1.add_argument("--force", action="store_true", help="红线词命中时改为强制替换并继续")
    s1.add_argument("--skip-guard", action="store_true", help="跳过出口校验（不推荐）")
    s1.add_argument("--allow-filename-hit", action="store_true", help="文件名中的红线词不算命中")
    s1.add_argument("--dry-run", action="store_true", help="只预演，不写任何文件")
    s1.set_defaults(func=cmd_sanitize)

    s2 = sub.add_parser("scan", help="出口校验：扫描产物是否残留红线词")
    s2.add_argument("inputs", nargs="+")
    s2.add_argument("--profile", default="default")
    s2.add_argument("--words", nargs="*", help="临时指定红线词，覆盖 profile 配置")
    s2.set_defaults(func=cmd_scan)

    s3 = sub.add_parser("rehydrate", help="反脱敏：把占位符还原为原值（仅本地）")
    s3.add_argument("inputs", nargs="+")
    s3.add_argument("--session", required=True)
    s3.add_argument("-o", "--out", default=None)
    s3.set_defaults(func=cmd_rehydrate)

    s4 = sub.add_parser("sessions", help="查看脱敏会话")
    s4.add_argument("--show", default=None, help="显示某会话的完整映射")
    s4.set_defaults(func=cmd_sessions)

    return p


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return EXIT_OK
    try:
        return args.func(args)
    except FileNotFoundError as exc:
        eprint("✗ %s" % exc)
        return EXIT_ERROR
    except KeyboardInterrupt:
        eprint("\n已中断。")
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
