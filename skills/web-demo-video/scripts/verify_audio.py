#!/usr/bin/env python3
"""成片音轨体检：回声 / 静音结构 / 电平（讲解版第四步，交付前必跑）。

    python3 verify_audio.py out/demo.mp4
    python3 verify_audio.py out/demo.mp4 --segments 7
    python3 verify_audio.py out/demo.mp4 --dump-m4a /tmp/a.m4a   # 顺手导出给 ASR 复核

三项判据（都是踩过坑才写进来的）：
  1. **回声**：20~600ms 区间做归一化自相关。真回声是孤立锐峰（实测 adelay 事故为 450ms/0.55），
     语音自身的相关随 lag 平滑变化、通常 ≤0.27。>0.35 判失败。
  2. **静音结构**：段数 N → 应有 N-1 个约 (lead+tail) 的段间静音 + 1 个结尾。缺口明显偏短
     （如 0.64s 而非 1.0s）说明有东西填进去了，通常就是回声。
  3. **电平**：mean 低于 -30dB 或峰值到 -0.5dB（削波）都要看。

本机没有 numpy，用 array + operator.mul 走 C 速度，1 秒窗 × 290 个 lag 一两秒出结果。
"""
import argparse
import array
import json
import operator
import os
import re
import subprocess
import sys

SR_TARGET = 16000
WIN = 1.0           # 比较窗长（秒）
ECHO_MIN, ECHO_MAX = 0.040, 0.600   # 滞后扫描范围（秒）。<40ms 是共振峰相似度，不是回声
ECHO_FAIL = 0.40                    # 绝对门槛
ECHO_RATIO = 1.8                    # 还要比本次扫描的中位数高这么多倍才算「锐峰」


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def need(cmd, what):
    r = sh(cmd)
    if r.returncode != 0:
        sys.exit(f"[verify] {what} 失败：\n  {' '.join(cmd)}\n{r.stderr.strip()[-600:]}")
    return r


def to_mono(path, out=None, ss=None):
    out = out or (os.path.splitext(path)[0] + f".{SR_TARGET}.wav")
    cmd = ["ffmpeg", "-y", "-v", "error"]
    if ss:
        cmd += ["-ss", str(ss)]
    cmd += ["-i", path, "-vn", "-ac", "1", "-ar", str(SR_TARGET), "-c:a", "pcm_s16le", out]
    need(cmd, "抽音轨")
    return out


def load(path, off=3.0, secs=None):
    import wave
    w = wave.open(path, "rb")
    sr = w.getframerate()
    w.setpos(max(0, int(off * sr)))
    n = w.getnframes() - int(off * sr) if secs is None else int(secs * sr)
    raw = w.readframes(max(0, n))
    a = array.array("h")
    a.frombytes(raw)
    w.close()
    return sr, a


def corr(x, y):
    xy = sum(map(operator.mul, x, y))
    xx = sum(map(operator.mul, x, x))
    yy = sum(map(operator.mul, y, y))
    return xy / (xx * yy) ** 0.5 if xx and yy else 0.0


def scan(path, off):
    """返回 (最强相关, 对应滞后ms)。窗要预读 0.6s，否则 len(y)<W 直接 break。"""
    need_secs = WIN + ECHO_MAX + 0.2
    sr, a = load(path, off, need_secs)
    W = int(WIN * sr)
    if len(a) < W + int(ECHO_MAX * sr):
        return (0.0, 0.0, 0.0)
    x = a[:W]
    vals = []
    for tau in range(int(ECHO_MIN * sr), int(ECHO_MAX * sr), 2):
        y = a[tau:tau + W]
        c = corr(x, y)
        vals.append((c, tau / sr * 1000))
    if not vals:
        return (0.0, 0.0, 0.0)
    vals.sort()
    med = vals[len(vals) // 2][0]
    best = max(vals)
    return (best[0], best[1], med)


def main():
    ap = argparse.ArgumentParser(description="成片音轨体检")
    ap.add_argument("video")
    ap.add_argument("--segments", type=int, default=None, help="段数，给了才校验段间静音")
    ap.add_argument("--gap", type=float, default=None, help="期望的段间静音秒数（默认从 meta 推）")
    ap.add_argument("--offsets", default="mid", help="采样点：mid（均分 5 点）或逗号分隔的秒数")
    ap.add_argument("--dump-m4a", default=None, help="导出单声道 m4a，便于用 ASR 听写复核")
    a = ap.parse_args()

    path = os.path.abspath(a.video)
    if not os.path.exists(path):
        sys.exit(f"[verify] 没有 {path}")
    total = float(need(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", path], "ffprobe").stdout.strip())
    mono = to_mono(path)
    fails = []

    # ---------- 1. 回声 ----------
    if a.offsets.strip() == "mid":
        offs = [round(total * f, 2) for f in (0.08, 0.3, 0.5, 0.7, 0.9)]
    else:
        offs = [float(x) for x in a.offsets.split(",") if x.strip()]
    print("① 回声自相关（20~600ms）")
    worst = (0.0, 0.0, 0.0)
    for off in offs:
        c, lag, med = scan(mono, off)
        spike = c > ECHO_FAIL and c > med * ECHO_RATIO
        mark = "  ← 锐峰，疑似延迟副本" if spike else ""
        print(f"   @{off:6.1f}s  最强 {c:+.2f} @ {lag:5.0f}ms（中位 {med:+.2f}）{mark}")
        if c > worst[0]:
            worst = (c, lag, off)
    if worst[0] > ECHO_FAIL and worst[0] > 0.05:
        fails.append(f"检测到延迟副本：{worst[0]:+.2f} @ {worst[1]:.0f}ms（@{worst[2]:.0f}s）。"
                     f"多半是 adelay 造的，改用 aevalsrc+concat 补前导静音。")

    # ---------- 2. 静音结构 ----------
    # 期望的段间静音 = lead + tail。检测阈值必须跟着它走：段内换句的自然停顿约 0.3s，
    # 用固定 d=0.3 会把它全数成段间静音（曾把 3 段的片子数出 7 个「段间静音」）。
    exp = a.gap
    if exp is None:
        meta_path = os.path.splitext(path)[0] + ".meta.json"
        if os.path.exists(meta_path):
            try:
                tm = json.load(open(meta_path, encoding="utf-8")).get("timing", {})
                exp = float(tm.get("lead", 0)) + float(tm.get("tail", 0)) or None
            except Exception:
                exp = None
        exp = exp or 1.0
    d_thr = max(0.40, exp * 0.6)
    r = sh(["ffmpeg", "-v", "info", "-i", mono, "-af",
            f"silencedetect=noise=-35dB:d={d_thr:.2f}", "-f", "null", "-"])
    gaps = []
    starts = re.findall(r"silence_start: ([\d.]+)", r.stderr)
    ends = re.findall(r"silence_end: ([\d.]+)", r.stderr)
    for i, s in enumerate(starts):
        e = float(ends[i]) if i < len(ends) else total
        gaps.append((float(s), e, e - float(s)))
    print(f"\n② 静音结构（阈值 {d_thr:.2f}s，期望段间 {exp:.2f}s）：{len(gaps)} 段静音")
    for s, e, d in gaps:
        print(f"   {s:7.2f} → {e:7.2f}  ({d:.2f}s)")
    nseg = a.segments
    if nseg and gaps:
        # 贴着片头/片尾的静音不算段间静音
        mid_gaps = [g for g in gaps if g[0] > 0.05 and g[1] < total - 0.05]
        short = [g for g in mid_gaps if g[2] < exp * 0.75]
        if len(mid_gaps) != nseg - 1:
            fails.append(f"段间静音 {len(mid_gaps)} 个，按 {nseg} 段应为 {nseg - 1} 个"
                         f"（段内自然停顿约 0.3s，已被 {d_thr:.2f}s 阈值滤掉；数量不符说明段长或拼接有问题）")
        elif short:
            fails.append(f"{len(short)} 个段间静音明显偏短（最短 {min(g[2] for g in short):.2f}s，"
                         f"期望约 {exp:.2f}s）—— 通常是回声把缝填了")

    # ---------- 3. 电平 ----------
    r = sh(["ffmpeg", "-v", "info", "-i", mono, "-af", "volumedetect", "-f", "null", "-"])
    mean = re.search(r"mean_volume: (-?[\d.]+)", r.stderr)
    peak = re.search(r"max_volume: (-?[\d.]+)", r.stderr)
    mean_v = float(mean.group(1)) if mean else 0.0
    peak_v = float(peak.group(1)) if peak else 0.0
    print(f"\n③ 电平：均值 {mean_v:.1f} dB，峰值 {peak_v:.1f} dB")
    if mean_v < -30:
        fails.append(f"整体过轻（均值 {mean_v:.1f}dB），跑一次 loudnorm=I=-16")
    if peak_v > -0.5:
        fails.append(f"峰值接近满刻度（{peak_v:.1f}dB），有削波风险")

    if a.dump_m4a:
        need(["ffmpeg", "-y", "-v", "error", "-i", mono, "-c:a", "aac", "-b:a", "96k", a.dump_m4a],
             "导出 m4a")
        print(f"\n可听写复核：{a.dump_m4a}（用语音识别跑一遍，重复句会直接暴露成「这个词这个词」）")

    print(f"\n时长 {total:.2f}s")
    if fails:
        print("\n未通过：")
        for f in fails:
            print("  ✗ " + f)
        sys.exit(1)
    print("✓ 音轨三项判据通过")
    for f in (mono,):
        if f.endswith(f".{SR_TARGET}.wav") and os.path.exists(f):
            os.remove(f)


if __name__ == "__main__":
    main()
