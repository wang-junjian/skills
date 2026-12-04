#!/usr/bin/env python3
"""Render an OKF bundle into a self-contained interactive knowledge-graph HTML.

Usage:
    python3 render_viz.py <bundle-dir> [--out viz.html] [--name "图谱名"]

Defaults:
    --out      <bundle-dir>/viz.html
    --name     bundle 目录名

Notes:
- 完全自包含：渲染代码是内置的 `okf_viewer` 包（vendor 自
  github.com/GoogleCloudPlatform/open-knowledge-format 的 viewer，Apache 2.0，
  含链接规范化补丁），唯一外部依赖是 pyyaml（`pip install pyyaml`）。
  生成知识库 + 渲染图谱全程离线。
- 不要用上游的 `python -m reference_agent visualize`：其 CLI 顶层 import 会
  拉起 google.adk / google-cloud-bigquery 重依赖，而渲染链路只需要 pyyaml。
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def fail(msg: str, code: int = 1) -> None:
    print(f"✗ {msg}", file=sys.stderr)
    sys.exit(code)


def main() -> None:
    ap = argparse.ArgumentParser(description="Render OKF bundle to interactive knowledge graph")
    ap.add_argument("bundle", type=Path, help="OKF bundle 目录（含 index.md）")
    ap.add_argument("--out", type=Path, default=None, help="输出 HTML 路径（默认 <bundle>/viz.html）")
    ap.add_argument("--name", default=None, help="图谱标题（默认 bundle 目录名）")
    args = ap.parse_args()

    bundle = args.bundle.resolve()
    if not (bundle / "index.md").exists():
        fail(f"不是有效的 OKF bundle：{bundle} 下没有 index.md")

    try:
        import yaml  # noqa: F401
    except ImportError:
        fail("当前解释器缺少 pyyaml，请先 `pip install pyyaml`")

    try:
        from okf_viewer import generate_visualization
    except Exception as e:  # noqa: BLE001
        fail(f"导入 okf_viewer 失败：{e}")

    out = (args.out or bundle / "viz.html").resolve()
    name = args.name or bundle.name
    stats = generate_visualization(bundle, out, bundle_name=name)
    print(f"✓ {stats['concepts']} concepts / {stats['edges']} edges / "
          f"{stats['bytes']} bytes -> {out}")


if __name__ == "__main__":
    main()
