#!/usr/bin/env bash
# 初始化一个「高保真原型转源码」目标工程
# 用法: scripts/init-project.sh <target-dir> [--framework vue3-ts-element-plus]
# 说明:
#   - vue3-ts-element-plus：内置的 Vue 3 + TS + Element Plus 预设脚手架（已实测，可直接 npm run dev/build）
#   - react-ts-antd 等其它框架：请按 references/framework-presets.md 用官方脚手架创建后，再把本技能的
#     scripts/ 复制进工程使用（本脚本仅自动拷贝内置预设）
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET="${1:-}"
FRAMEWORK="vue3-ts-element-plus"
shift || true
while [ $# -gt 0 ]; do
  case "$1" in
    --framework) FRAMEWORK="${2:-vue3-ts-element-plus}"; shift 2 ;;
    *) shift ;;
  esac
done

if [ -z "$TARGET" ]; then
  echo "用法: scripts/init-project.sh <target-dir> [--framework vue3-ts-element-plus]" >&2
  exit 1
fi

PRESET="$SKILL_DIR/presets/$FRAMEWORK"
if [ ! -d "$PRESET" ]; then
  echo "未找到预设 '$FRAMEWORK'。可用预设：" >&2
  ls "$SKILL_DIR/presets" >&2
  echo "其它框架请参考 $SKILL_DIR/references/framework-presets.md 手动创建工程。" >&2
  exit 1
fi

mkdir -p "$TARGET"
cp -R "$PRESET/." "$TARGET/"
mkdir -p "$TARGET/public/images"

cat <<EOF

已用预设 [$FRAMEWORK] 初始化: $TARGET

下一步：
  1. cd "$TARGET" && npm install
  2. 把原型产物拷入工作区，例如：原型的 assets/index-*.js 作为 bundle.js、assets/index-*.css 拷入 src/styles/prototype.css
  3. 提取图标字典：
       node "$SKILL_DIR/scripts/extract-icons.cjs" --in <bundle.js> --out "$TARGET/src/assets/icons.ts"
  4. 启动原型静态服务 + 源码工程，开始「基线采集 → 逐组件还原 → 像素比对」循环：
       node "$SKILL_DIR/scripts/static-server.mjs" <原型目录> 4174
       npm run dev
  依赖（playwright-core / pngjs / pixelmatch）在技能根目录安装一次即可：
       cd "$SKILL_DIR" && npm install
EOF