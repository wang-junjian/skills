#!/usr/bin/env python3
"""OKF v0.2 bundle 一致性校验（producer lint）。

用法: python3 validate_okf.py <bundle-root>

定位说明：SPEC §11 规定消费者 MUST NOT 因断链拒绝 bundle（断链是合法状态）。
本脚本是**生成方 lint**——在产出 bundle 的工作流里把问题拦在发布前，
因此断链按硬失败处理；这不与 §11 冲突。

检查项（对应 SPEC.md）:
1. 每个非保留文件名的 .md 都有可解析 frontmatter 且含非空 type（§11.1/11.2）
2. 正文 markdown 内部链接（bundle 绝对 /xxx.md 与相对形式，含 #锚点）全部指向存在的文件（§6.1）
3. 脚注双向一致：定义 ↔ sources[].id（§5.1），正文引用 ↔ 脚注定义
4. root index.md 若带 frontmatter 则含 okf_version（§12）
5. frontmatter YAML 可解析性（环境装有 pyyaml 则深度校验，否则跳过，保持零依赖可用）

退出码: 0 = 全部通过；1 = 存在错误或目录无效；2 = 用法错误。
"""
import os
import re
import sys

RESERVED = {"index.md", "log.md"}
_LINK_RE = re.compile(r"\]\(([^)\s]+?\.md)(#[^)\s]*)?\)")


def strip_code_blocks(text: str) -> str:
    return re.sub(r"```.*?```", "", text, flags=re.S)


def parse_frontmatter(text: str):
    if not text.startswith("---"):
        return None, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None, text
    return parts[1], parts[2]


def main(root: str) -> int:
    root = os.path.abspath(root)
    if not os.path.isdir(root):
        print(f"✗ 目录不存在：{root}")
        return 1
    if not os.path.exists(os.path.join(root, "index.md")):
        print(f"✗ 不是有效的 OKF bundle：{root} 下没有 index.md")
        return 1

    # 环境装有 pyyaml 时深度校验 YAML 可解析性，否则跳过
    try:
        import yaml  # type: ignore

        def yaml_ok(fm_text: str) -> bool:
            try:
                return isinstance(yaml.safe_load(fm_text), dict)
            except Exception:
                return False
    except ImportError:
        def yaml_ok(_fm_text: str) -> bool:
            return True

    errors = []
    concept_files, link_count = 0, 0

    for dirpath, _, names in sorted(os.walk(root)):
        for n in sorted(names):
            if not n.endswith(".md"):
                continue
            rel = os.path.relpath(os.path.join(dirpath, n), root)
            full = os.path.join(dirpath, n)
            text = open(full, encoding="utf-8").read()

            # —— 去码块文本：链接与脚注都在其上扫，避免代码块示例误报 ——
            body = strip_code_blocks(text)

            # —— 内部链接（校验 2，含 #锚点；锚点本身不校验存在性）——
            for m in _LINK_RE.finditer(body):
                link_count += 1
                t = m.group(1)
                if t.startswith("/"):
                    # 兼容两种根基准：bundle 根（旧约定）与仓库根（bundle 父目录，
                    # 编辑器/查看器常以仓库根解析绝对路径链接），任一存在即可。
                    p = os.path.join(root, t.lstrip("/"))
                    if not os.path.exists(p):
                        p = os.path.normpath(os.path.join(root, "..", t.lstrip("/")))
                else:
                    p = os.path.normpath(os.path.join(os.path.dirname(full), t))
                if not os.path.exists(p):
                    errors.append(f"[断链] {rel}: ({t})")

            if n in RESERVED:
                # root index.md 可带 okf_version frontmatter（校验 4，SPEC §12）
                if rel == "index.md" and text.startswith("---"):
                    fm, _ = parse_frontmatter(text)
                    if fm is None:
                        errors.append(f"[{rel}] frontmatter 不可解析")
                    elif "okf_version" not in fm:
                        errors.append(f"[{rel}] 带 frontmatter 但缺少 okf_version")
                continue

            # —— 概念文档：frontmatter + type（校验 1）——
            concept_files += 1
            fm, _rest = parse_frontmatter(text)
            if fm is None:
                errors.append(f"[缺 frontmatter] {rel}")
                continue
            if not yaml_ok(fm):
                errors.append(f"[frontmatter YAML 不可解析] {rel}")
                continue
            mtype = re.search(r"^type:\s*(\S.*)$", fm, flags=re.M)
            if not mtype or not mtype.group(1).strip():
                errors.append(f"[缺 type] {rel}")

            # —— 脚注 ↔ sources id（校验 3，双向）——
            ids = set(re.findall(r"^\s*-\s*id:\s*(\S+)", fm, flags=re.M))
            defined = set(re.findall(r"\[\^(\S+?)\]:", body))
            for d in defined:
                if d not in ids:
                    errors.append(f"[脚注无对应 sources id] {rel}: ^{d}")
            # 正文引用 [^id]（非定义处）必须有脚注定义，否则渲染不出脚注
            for m in re.finditer(r"\[\^(\S+?)\](?!:)", body):
                if m.group(1) not in defined:
                    errors.append(f"[脚注引用无定义] {rel}: ^{m.group(1)}")

    print(f"bundle: {root}")
    print(f"概念文档 {concept_files} 篇，内部链接 {link_count} 条")
    if errors:
        print(f"\n✗ {len(errors)} 个问题:")
        for e in errors:
            print("  -", e)
        return 1
    print("✓ 校验通过：frontmatter type / 链接完整性（含锚点）/ 脚注归因 全部一致")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
