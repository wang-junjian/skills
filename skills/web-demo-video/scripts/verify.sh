#!/usr/bin/env bash
# 校验一个视频文件「声明帧率」与「真实信息量」是否一致。
#
#   ./verify.sh out/demo.mp4
#
# 为什么需要这一步：容器里的 r_frame_rate 只是配额。recordVideo 会把不足的帧
# 复制补齐，于是文件写着 90fps、画面里只有 58.8 个不同的帧。判断「能不能做 2× 慢放」
# 只能看去重后的唯一帧率。
#
# 两个判据
#   填充比 = 唯一帧 / 声明帧   —— 衡量有多少帧是复制出来的
#   唯一帧率 ≥ 48             —— 才够支撑 2× 慢放（慢放后仍 ≥ 24）
set -euo pipefail

f="${1:-}"
[ -z "$f" ] && { echo "用法: $0 <video>"; exit 1; }
[ -f "$f" ] || { echo "找不到文件: $f"; exit 1; }
command -v ffprobe >/dev/null || { echo "需要 ffprobe"; exit 1; }

echo "== 容器声明 =="
wh=$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 "$f")
rate=$(ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate -of csv=p=0 "$f" | head -1)
frames=$(ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames -of csv=p=0 "$f" | head -1)
dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$f" | head -1)
echo "  ${wh} · ${rate} · ${frames} 帧 · $(awk -v d="$dur" 'BEGIN{printf "%.2f", d}')s"

echo "== 去重后 =="
uniq=$(ffmpeg -v info -i "$f" -vf "mpdecimate=hi=768:lo=320:frac=0.33" \
  -vsync 0 -f null - 2>&1 | grep -o 'frame=[ ]*[0-9]*' | tail -1 | tr -dc '0-9')
[ -z "$uniq" ] && { echo "  mpdecimate 未返回帧数（ffmpeg 版本差异？）"; exit 2; }

awk -v u="$uniq" -v d="$dur" -v f="$frames" -v r="$rate" 'BEGIN{
  split(r, p, "/");
  fps = p[2] ? p[1]/p[2] : p[1];
  printf "  唯一帧 %d → %.1f fps；声明 %.1f fps，其中 %d 帧是重复填充（填充比 %.0f%%）\n", u, u/d, fps, f-u, (f-u)/f*100;
  printf "  2× 慢放后 ≈ %.1f fps\n", u/d/2;
}'

ufps=$(awk -v u="$uniq" -v d="$dur" 'BEGIN{printf "%.2f", u/d}')
fill=$(awk -v u="$uniq" -v f="$frames" 'BEGIN{printf "%.1f", u/f*100}')
echo
if awk -v x="$fill" 'BEGIN{exit !(x>=90)}'; then
  echo "填充比：满帧，采集没有丢帧。"
elif awk -v x="$fill" 'BEGIN{exit !(x>=70)}'; then
  echo "填充比：少量重复帧，1× 播放看不出。"
else
  echo "填充比：大量重复帧 —— 声明帧率超过了实际产能（recordVideo 提高 fps 的典型症状）。"
fi

if awk -v x="$ufps" 'BEGIN{exit !(x>=48)}'; then
  echo "慢放：可做 2×。"
elif awk -v x="$ufps" 'BEGIN{exit !(x>=24)}'; then
  echo "慢放：只够 1×，不要做 2× 慢放。"
else
  echo "慢放：不合格。先确认没踩 SwiftShader（headless 缺 channel:'chromium'，只剩 5–7fps），再确认页面本身帧率。"
fi
