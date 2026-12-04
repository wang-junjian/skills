#!/usr/bin/env python3
"""分段录像 + 旁白 + 字幕 → 成片（讲解版第三步）。

    python3 build_narrated.py --work .work --out out/demo.mp4

前置：narrate.py 生成了 plan.json；caps.mjs 生成了 caps/；
      capture.mjs 按 plan 的段逐个录出了 segments/<id>.mp4。

做的四件事：
  1. 每段：字幕按 cue 时刻 overlay（enable='between(t,a,b)'）、尾部补帧、按 D 剪齐
  2. 每段音轨：前导静音 + 旁白 + 尾部静音 —— 用 aevalsrc+concat 拼，**不要用 adelay**
     （ffmpeg 4.2 的 adelay 在 -ac 2 下会叠出 450ms 回声，见 references/narration.md）
  3. concat -c copy 拼成整片（各段编码参数必须完全一致，本脚本统一产出）
  4. 整片 loudnorm 到 -16 LUFS

段长的定义：D = lead + 旁白时长 + tail。动作脚本用同一个 deadline 收尾，所以段内
旁白与画面天然对齐，不依赖时间码推算——这是分段录制相对一条长镜头的全部价值。
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

SR = 48000
LEAD_DEFAULT, TAIL_DEFAULT = 0.45, 0.55


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def run(cmd, what):
    r = sh(cmd)
    if r.returncode != 0:
        sys.exit(f"[build] {what} 失败：\n  {' '.join(cmd)}\n{r.stderr.strip()[-1200:]}")
    return r


def dur_of(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", path], "ffprobe")
    return float(r.stdout.strip())


def main():
    ap = argparse.ArgumentParser(description="分段录像 + 旁白 + 字幕 → 成片")
    ap.add_argument("--work", default=".work")
    ap.add_argument("--out", required=True, help="成片路径")
    ap.add_argument("--segments", default=None, help="分段录像目录，默认 <work>/segments")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--caption-bottom", type=int, default=64, help="字幕距底像素")
    ap.add_argument("--lead", type=float, default=None, help="覆盖 plan 的段首静帧秒数")
    ap.add_argument("--tail", type=float, default=None, help="覆盖 plan 的段尾留白秒数")
    ap.add_argument("--no-loudnorm", action="store_true", help="跳过整片响度归一")
    ap.add_argument("--tolerance", type=float, default=0.45,
                    help="段录像与目标时长的容差（秒），超出只警告")
    ap.add_argument("--keep-temp", action="store_true")
    a = ap.parse_args()

    work = os.path.abspath(a.work)
    seg_dir = os.path.abspath(a.segments or os.path.join(work, "segments"))
    parts = os.path.join(work, "parts")
    os.makedirs(parts, exist_ok=True)
    plan_path = os.path.join(work, "plan.json")
    if not os.path.exists(plan_path):
        sys.exit(f"[build] 找不到 {plan_path}，先跑 narrate.py")
    plan = json.load(open(plan_path, encoding="utf-8"))
    segs = plan["segments"]
    meta = plan.get("meta", {})
    lead = a.lead if a.lead is not None else float(meta.get("lead", LEAD_DEFAULT))
    tail = a.tail if a.tail is not None else float(meta.get("tail", TAIL_DEFAULT))

    missing = [s["name"] for s in segs if not os.path.exists(os.path.join(seg_dir, f"{s['name']}.mp4"))]
    if missing:
        sys.exit("[build] 缺分段录像：" + ", ".join(missing) +
                 f"\n  逐段录：SEG=<id> node capture.mjs --url <url> --script <actions.mjs> "
                 f"--out {seg_dir}/<id>.mp4")

    # 字幕 PNG 是 deviceScaleFactor 倍渲染的，缩放系数从 caps 的 manifest 读，不猜
    cap_scale = 0.5
    manifest = os.path.join(work, "caps", "manifest.json")
    if os.path.exists(manifest):
        dsf = json.load(open(manifest, encoding="utf-8")).get("dsf", 2) or 2
        cap_scale = round(1.0 / float(dsf), 4)

    rows, total_expected = [], 0.0
    for s in segs:
        name, cues = s["name"], s.get("cues", [])
        D = round(lead + s["dur"] + tail, 3)
        total_expected += D
        src = os.path.join(seg_dir, f"{name}.mp4")
        wav = s["audio"]
        if not os.path.exists(wav):
            sys.exit(f"[build] 缺旁白 {wav}，先跑 narrate.py")
        caps = [os.path.join(work, "caps", f"{name}-{i + 1}.png") for i in range(len(cues))]
        lost = [c for c in caps if not os.path.exists(c)]
        if lost:
            sys.exit(f"[build] {name} 缺 {len(lost)} 张字幕图，先跑 caps.mjs")

        args = ["ffmpeg", "-y", "-v", "error", "-i", src, "-i", wav]
        for c in caps:
            args += ["-i", c]

        fc = [f"[0:v]tpad=stop_mode=clone:stop_duration={tail + 1.5:.2f}[v0]"]
        last = "v0"
        for i, cue in enumerate(cues):
            st = lead + cue["start"]
            en = min(lead + cue["start"] + cue["dur"], D - 0.15)
            if en <= st:
                continue
            fc.append(f"[{i + 2}:v]scale=iw*{cap_scale}:ih*{cap_scale},format=rgba[c{i}]")
            fc.append(f"[{last}][c{i}]overlay=x=(main_w-overlay_w)/2:"
                      f"y=main_h-overlay_h-{a.caption_bottom}:"
                      f"enable='between(t,{st:.3f},{en:.3f})'[v{i + 1}]")
            last = f"v{i + 1}"
        fc.append(f"[{last}]trim=0:{D},setpts=PTS-STARTPTS[vout]")
        # 前导静音用 aevalsrc 生成再 concat；adelay 在 ffmpeg 4.2 会叠出回声
        fc.append(
            f"aevalsrc=0:d={lead}:s={SR}[sil];"
            f"[1:a]aformat=sample_fmts=s16:sample_rates={SR}:channel_layouts=mono[sp];"
            f"[sil][sp]concat=n=2:v=0:a=1,apad[aout]"
        )

        out = os.path.join(parts, f"{name}.mp4")
        args += ["-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]",
                 "-t", str(D), "-r", str(a.fps),
                 "-c:v", "libx264", "-preset", "medium", "-crf", str(a.crf), "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-b:a", "160k", "-ar", str(SR), "-ac", "2",
                 "-movflags", "+faststart", out]
        run(args, f"合成段 {name}")
        got = dur_of(out)
        # 容差要看**录像**长度，不是成片长度（成片被 -t D 剪齐，永远等于 D）：
        # 录像偏短 → 尾部靠 tpad 补帧，动作可能没演完；偏长 → 超出部分被剪掉
        src_dur = dur_of(src)
        flag = ""
        if src_dur < D - a.tolerance:
            flag = f"  ⚠ 录像只有 {src_dur:.2f}s，尾部靠补帧撑满"
        elif src_dur > D + a.tolerance:
            flag = f"  ⚠ 录像 {src_dur:.2f}s 超出预算，末尾被剪 —— 动作要按 T 的比例缩短"
        print(f"  {name:12s} 旁白 {s['dur']:6.2f}s → 段长 {got:6.2f}s"
              f"（目标 {D:.2f}s，录像 {src_dur:.2f}s）  {len(cues):2d} 条字幕{flag}")
        rows.append({"seg": name, "title": s.get("title", name), "dur": round(got, 3),
                     "start": 0.0, "cues": cues})

    # 拼接：各段编码参数完全一致，可以直接 copy
    lst = os.path.join(parts, "list.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for s in segs:
            f.write(f"file '{os.path.join(parts, s['name'] + '.mp4')}'\n")
    joined = os.path.join(work, "joined.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
         "-c", "copy", joined], "拼接")

    out_path = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    if a.no_loudnorm:
        shutil.move(joined, out_path)
    else:
        run(["ffmpeg", "-y", "-v", "error", "-i", joined, "-c:v", "copy",
             "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
             "-c:a", "aac", "-b:a", "160k", "-ar", str(SR),
             "-movflags", "+faststart", out_path], "响度归一")

    total = dur_of(out_path)
    t = 0.0
    for r in rows:
        r["start"] = round(t, 2)
        r["end"] = round(t + r["dur"], 2)
        r["cues"] = [{"t": round(t + lead + c["start"], 2), "text": c["text"]} for c in r["cues"]]
        t += r["dur"]
    out_meta = {
        "video": out_path,
        "engine": "narrated",
        "fps": a.fps,
        "duration": round(total, 3),
        "audio": {"voice": meta.get("voice"), "rate": meta.get("rate"),
                  "loudnorm": None if a.no_loudnorm else "I=-16:TP=-1.5:LRA=11",
                  "codec": "aac 160k 48k stereo"},
        "timing": {"lead": lead, "tail": tail,
                   "note": "D = lead + 旁白 + tail；旁白从段首 lead 秒起铺，段内天然对齐"},
        "segments": rows,
    }
    with open(os.path.splitext(out_path)[0] + ".meta.json", "w", encoding="utf-8") as f:
        json.dump(out_meta, f, ensure_ascii=False, indent=1)

    size = os.path.getsize(out_path) / 1e6
    print(f"\n成片 {out_path}\n  {total:.2f}s / {a.fps}fps / {size:.1f}MB"
          f"（目标 {total_expected:.2f}s）")
    print(f"  时间码 → {os.path.splitext(out_path)[0]}.meta.json")
    print("  下一步：python3 verify_audio.py <成片> 体检音轨（回声/静音/电平）")
    if not a.keep_temp:
        shutil.rmtree(parts, ignore_errors=True)
        if os.path.exists(joined):
            os.remove(joined)


if __name__ == "__main__":
    main()
