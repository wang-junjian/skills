#!/usr/bin/env bash
# 讲解版一键流水线：分镜脚本 → 旁白 → 字幕图 → 分段录像 → 合成 → 音轨体检
#
#   bash narrated.sh --work .work --url http://127.0.0.1:3000 --actions ./actions.mjs --out out/demo.mp4
#   bash narrated.sh --work .work --url ... --actions ... --out ... --project ./app
#   bash narrated.sh --work .work --url ... --actions ... --out ... --only 03-detail   # 只重录某段
#   bash narrated.sh --work .work --out out/demo.mp4 --skip-record                     # 只重合成
#
# 前置：<work>/narration.json 已经写好（模板 templates/narration.example.json）。
# 每段单独录（段与段之间是独立的浏览器实例），所以任意一段失败只重跑那一段即可。
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK=".work"
OUT=""
URL=""
ACTIONS=""
PROJECT=""
ONLY=""
SKIP_RECORD=0
SKIP_NARRATE=0
EXTRA=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --work) WORK="$2"; shift 2 ;;
    --out) OUT="$2"; shift 2 ;;
    --url) URL="$2"; shift 2 ;;
    --actions) ACTIONS="$2"; shift 2 ;;
    --project) PROJECT="$2"; shift 2 ;;
    --only) ONLY="$2"; shift 2 ;;
    --skip-record) SKIP_RECORD=1; shift ;;
    --skip-narrate) SKIP_NARRATE=1; shift ;;
    --) shift; EXTRA=("$@"); break ;;
    -h|--help) sed -n '2,15p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) echo "未知参数 $1" >&2; exit 2 ;;
  esac
done

[[ -n "$OUT" ]] || { echo "缺 --out <成片.mp4>" >&2; exit 2; }
mkdir -p "$WORK/segments"

step() { printf '\n\033[1m== %s ==\033[0m\n' "$1"; }

if [[ $SKIP_NARRATE -eq 0 ]]; then
  step "1/5 合成旁白 + 时间规划"
  if [[ -n "$ONLY" ]]; then
    python3 "$HERE/narrate.py" --work "$WORK" --only "$ONLY"
  else
    python3 "$HERE/narrate.py" --work "$WORK"
  fi
else
  step "1/5 跳过旁白（--skip-narrate）"
fi

step "2/5 渲染字幕图"
ARGS=(--work "$WORK")
[[ -n "$PROJECT" ]] && ARGS+=(--project "$PROJECT")
node "$HERE/caps.mjs" "${ARGS[@]}"

if [[ $SKIP_RECORD -eq 0 ]]; then
  [[ -n "$URL" ]] || { echo "缺 --url（或给出 --skip-record 只重合成）" >&2; exit 2; }
  [[ -n "$ACTIONS" ]] || { echo "缺 --actions <分段动作脚本.mjs>" >&2; exit 2; }
  step "3/5 分段录像"
  IDS=$(python3 - "$WORK/plan.json" <<'PY'
import json, sys
plan = json.load(open(sys.argv[1], encoding="utf-8"))
print(" ".join(s["name"] for s in plan["segments"]))
PY
)
  CAP_ARGS=(--url "$URL" --script "$ACTIONS")
  [[ -n "$PROJECT" ]] && CAP_ARGS+=(--project "$PROJECT")
  for id in $IDS; do
    if [[ -n "$ONLY" && "$ONLY" != "$id" ]]; then
      echo "  跳过 $id（--only $ONLY）"
      continue
    fi
    echo "--- $id"
    SEG="$id" WORK="$WORK" BASE="$URL" \
      node "$HERE/capture.mjs" "${CAP_ARGS[@]}" \
        --out "$WORK/segments/$id.mp4" "${EXTRA[@]+"${EXTRA[@]}"}" \
      || { echo "✗ 段 $id 录制失败；修好后单独重跑：SEG=$id ... 或 --only $id" >&2; exit 1; }
  done
else
  step "3/5 跳过录像（--skip-record）"
fi

step "4/5 合成（字幕烧录 + 拼旁白 + 拼接 + loudnorm）"
python3 "$HERE/build_narrated.py" --work "$WORK" --out "$OUT"

step "5/5 音轨体检"
SEGS=$(python3 - "$WORK/plan.json" <<'PY'
import json, sys
print(len(json.load(open(sys.argv[1], encoding="utf-8"))["segments"]))
PY
)
python3 "$HERE/verify_audio.py" "$OUT" --segments "$SEGS" \
  --dump-m4a "$(basename "${OUT%.*}").asr.m4a"

printf '\n\033[1m完成\033[0m %s\n' "$OUT"
