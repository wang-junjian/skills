#!/usr/bin/env python3
"""检查视频「开头抓不抓人」——首帧能不能当封面，前几秒有没有内容。

为什么需要这个：视频在平台列表里**未播放时显示的就是第 0 帧**，它就是封面。
而「按用户实际操作顺序讲」的分镜，第 0 帧往往是启动页 / 加载页 / 黑底标题卡：
亮度低、画面静止，扫一眼就划走。数字看不出来的问题，这里用两条曲线量化。

指标（全部取自 ffmpeg signalstats，零额外依赖）：
  YAVG  每帧平均亮度 0–255
  YDIF  相邻帧平均差，也就是"这一帧动了多少"

判据用的是**相对基准**，不设绝对阈值（深色页面和浅色页面没法共用一条线）：

  1) 首帧亮度 ≥ 全片中位数 × 0.80，且高于全片 P10   首帧不能是暗场
  2) 首帧 1 秒内 YDIF ≥ 全片均值 × 0.30   开头不能是一张静止图
  3) 前 5 秒内出现「亮度 ≥ 全片 P60 且 YDIF ≥ 全片均值」的帧   很快要有高潮

三条全过才算 PASS。

用法:
    python3 check_hook.py out/demo.mp4
    python3 check_hook.py out/demo.mp4 --window 5 --json
"""

import argparse
import json
import re
import statistics
import subprocess
import sys


def sample(path):
    """逐帧取 (t, YAVG, YDIF)。一次 ffmpeg 跑完全片。"""
    cmd = [
        "ffmpeg", "-v", "error", "-i", path,
        "-vf", "signalstats,metadata=print:file=-",
        "-f", "null", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(f"ffmpeg 失败：{proc.stderr.strip()[:400]}")

    frames, cur = [], None
    for line in proc.stdout.splitlines():
        m = re.search(r"pts_time:([\d.]+)", line)
        if m:
            cur = {"t": float(m.group(1)), "y": None, "d": None}
            frames.append(cur)
            continue
        if cur is None:
            continue
        m = re.search(r"YAVG=([\d.]+)", line)
        if m:
            cur["y"] = float(m.group(1))
        m = re.search(r"YDIF=([\d.]+)", line)
        if m:
            cur["d"] = float(m.group(1))

    return [f for f in frames if f["y"] is not None]


def pct_rank(values, v):
    """v 在 values 里的百分位（有多少比例的值比它小）。"""
    if not values:
        return 0.0
    return 100.0 * sum(1 for x in values if x < v) / len(values)


def first_at_or_above(frames, y_thr, d_thr):
    """第一个同时满足「够亮」和「在动」的帧时刻，没有就返回 None。"""
    for f in frames:
        if f["y"] is not None and f["y"] >= y_thr and (f["d"] or 0) >= d_thr:
            return f["t"]
    return None


def main():
    ap = argparse.ArgumentParser(description="检查视频开头能不能当封面")
    ap.add_argument("video")
    ap.add_argument("--window", type=float, default=5.0,
                    help="找「第一个高潮」的时间窗（秒），默认 5")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    frames = sample(args.video)
    if not frames:
        raise SystemExit("没读到任何帧，检查文件是否可解码")

    ys = [f["y"] for f in frames]
    ds = [f["d"] for f in frames if f["d"] is not None]
    dur = frames[-1]["t"]

    first_y = frames[0]["y"]
    med_y = statistics.median(ys)
    p60_y = statistics.quantiles(ys, n=10)[5] if len(ys) >= 10 else med_y
    # 判「不是暗场」用绝对下限 + 相对比值，不用百分位：
    # 画面亮度集中时（比如全片都在 40–45）首帧只低 1 个灰阶，百分位却会掉到 15%，
    # 这是判据的假阳性，不是画面有问题。
    p10_y = statistics.quantiles(ys, n=10)[0] if len(ys) >= 10 else min(ys)
    avg_d = statistics.fmean(ds) if ds else 0.0

    head = [f for f in frames if f["t"] <= 1.0]
    head_d = statistics.fmean([f["d"] for f in head if f["d"] is not None] or [0.0])
    first_live = first_at_or_above(frames, p60_y, avg_d)

    c1 = first_y >= med_y * 0.80 and first_y > p10_y
    c2 = head_d >= avg_d * 0.30
    c3 = first_live is not None and first_live <= args.window
    ok = c1 and c2 and c3

    if args.json:
        print(json.dumps({
            "pass": ok,
            "duration": round(dur, 2),
            "first_frame_yavg": round(first_y, 1),
            "median_yavg": round(med_y, 1),
            "first_frame_vs_median": round(first_y / med_y, 2) if med_y else None,
            "first_frame_percentile_reference": round(pct_rank(ys, first_y), 1),
            "head_1s_ydif": round(head_d, 3),
            "whole_ydif": round(avg_d, 3),
            "first_live_at": None if first_live is None else round(first_live, 2),
            "checks": {"min_brightness": c1, "head_is_moving": c2, "early_peak": c3},
        }, ensure_ascii=False, indent=2))
        return

    def mark(ok_):
        return "✓" if ok_ else "✗"

    print(f"\n材料 {args.video}")
    print(f"时长 {dur:.1f}s · {len(frames)} 帧\n")

    print("亮度曲线（每 1s，YAVG 0–255）")
    buckets = {}
    for f in frames:
        buckets.setdefault(int(f["t"]), []).append(f["y"])
    for k in sorted(buckets):
        v = statistics.fmean(buckets[k])
        bar = "#" * int(v / 2)
        flag = " ← 首帧" if k == 0 else ""
        print(f"  {k:4d}s {v:6.1f} {bar}{flag}")

    print(f"\n{mark(c1)} 首帧亮度   YAVG {first_y:.1f}"
          f"   全片中位 {med_y:.1f}   比值 {first_y / med_y:.2f}"
          f"   （要 ≥ 0.80 且高于全片 P10={p10_y:.1f}）")
    print(f"{mark(c2)} 开头有动   YDIF {head_d:.3f}   全片均值 {avg_d:.3f}"
          f"   （要 ≥ {avg_d * 0.3:.3f}）")
    print(f"{mark(c3)} 早出现高潮 {'—' if first_live is None else f'{first_live:.1f}s'}"
          f"   要求 ≤ {args.window}s")

    if not ok:
        print("\n不合格。开头这段别人不会等，改法：")
        if not c1:
            print("  · 第 0 帧太暗。别用启动页/加载页/黑底标题卡当第一镜——")
            print("    给页面挂一个 ?hook=1 桩，加载完就是核心画面（示例见 references/hook.md）")
        if not c2:
            print("  · 开头是静止图。第一镜就要有动作，静止页只适合做第二个镜头")
        if not c3:
            print(f"  · {args.window:.0f} 秒内没有亮点。把全片最炸的一段（命中/结算/结果页）提到前面")
    else:
        print("\n通过：首帧可当封面，开头有画面也有动作。")

    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
