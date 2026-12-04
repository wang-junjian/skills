#!/usr/bin/env python3
"""分镜脚本 → 旁白音频 + 时间规划 + 可读分镜表（讲解版第一步）。

    python3 narrate.py --work .work                  # 读 .work/narration.json
    python3 narrate.py --work .work --only 03-detail # 只重做某一段
    python3 narrate.py --work .work --rate 200       # 换语速（会影响所有段）

产出（都在 <work> 下）：
    audio/<id>.wav    48kHz 单声道旁白
    plan.json         段级时长 + 逐句 cues —— caps.mjs / 动作脚本 / build 都读它
    storyboard.md     给人复核的分镜表（时间码对齐、逐句字幕）

为什么先做这一步：画面怎么动、旁白说什么、每句话占几秒，必须在一张纸上定下来。
段落时长决定动作脚本的 deadline，字幕时刻决定烧录区间——两者都以 plan.json 为准，
所以改旁白只需重跑本脚本 + build，不必重录画面（除非动作节奏跟着变）。
"""
import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime

MAXLEN_DEFAULT = 34  # 单条字幕的软上限（字）。37px 字在 1080p 下 34 字仍是一行


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def run(cmd, what):
    r = sh(cmd)
    if r.returncode != 0:
        sys.exit(f"[narrate] {what} 失败：\n  {' '.join(cmd)}\n{r.stderr.strip()[-800:]}")
    return r


def probe_dur(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", path], "ffprobe")
    return round(float(r.stdout.strip()), 3)


def available_voices():
    r = sh(["say", "-v", "?"])
    if r.returncode != 0:
        return []
    return [ln.split()[0] for ln in r.stdout.splitlines() if ln.strip()]


def split_cues(text, maxlen):
    """按句 → 按逗号 → 硬切，逐级降级。返回去掉尾部标点的字幕串。"""
    out = []
    for sent in re.split(r"(?<=[。；！？])", text):
        p = sent.strip()
        if not p:
            continue
        if len(p) <= maxlen:
            out.append(p)
            continue
        sub = [q.strip() for q in re.split(r"(?<=[，、：])", p) if q.strip()]
        buf = ""
        for q in sub:
            while len(q) > maxlen:           # 单块仍然超长：硬切
                out.append(q[:maxlen])
                q = q[maxlen:]
            if len(buf) + len(q) <= maxlen:
                buf += q
            else:
                if buf:
                    out.append(buf)
                buf = q
        if buf:
            out.append(buf)
    # 字幕不显示尾标点：拆分后以「，」结尾很怪
    return [re.sub(r"[，、；：,.;:\s]+$", "", c) for c in out if re.sub(
        r"[，、；：,.;:\s]+$", "", c).strip()]


def fmt_t(sec):
    m, s = divmod(sec, 60)
    return f"{int(m):02d}:{s:05.2f}"


def main():
    ap = argparse.ArgumentParser(description="分镜脚本 → 旁白 + 时间规划")
    ap.add_argument("--work", default=".work", help="工作目录，需含 narration.json")
    ap.add_argument("--voice", default=None, help="say 语音名，默认读 narration.json 或 Tingting")
    ap.add_argument("--rate", type=int, default=None, help="语速 wpm，默认 190")
    ap.add_argument("--maxlen", type=int, default=MAXLEN_DEFAULT, help="单条字幕字数上限")
    ap.add_argument("--only", action="append", default=None, help="只重做指定段（可多次）")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    work = os.path.abspath(a.work)
    src_path = os.path.join(work, "narration.json")
    if not os.path.exists(src_path):
        sys.exit(f"[narrate] 找不到分镜脚本 {src_path}\n"
                 f"  先写一份（模板见 templates/narration.example.json）再跑本脚本。")

    spec = json.load(open(src_path, encoding="utf-8"))
    voice = a.voice or spec.get("voice", "Tingting")
    rate = a.rate or spec.get("rate", 190)
    lead = float(spec.get("lead", 0.45))
    tail = float(spec.get("tail", 0.55))
    segs = spec.get("segments") or []
    if not segs:
        sys.exit("[narrate] narration.json 里没有 segments")

    if not sh(["which", "say"]).stdout.strip():
        sys.exit("[narrate] 本机没有 say（仅 macOS）。要么在 mac 上做旁白，要么把合成好的 "
                 "audio/<id>.wav 放进工作目录后加 --only 跳过合成。")
    voices = available_voices()
    if voices and voice not in voices:
        zh = [v for v in voices if re.match(r"(Tingting|Meijia|Sinji|Yu-shu|Li-mu|Eddy|Flo|Shelley|Grandma|Grandpa|Reed|Rocko|Sandy)", v)]
        sys.exit(f"[narrate] 没有语音 {voice}。可用中文语音（本机已下载的）：\n  "
                 + ", ".join(zh or voices[:12]))
    os.makedirs(os.path.join(work, "audio"), exist_ok=True)
    only = set(a.only or [])

    plan, total = [], 0.0
    for s in segs:
        sid, text = s.get("id"), (s.get("text") or "").strip()
        if not sid or not text:
            sys.exit(f"[narrate] 段 {sid!r} 缺 text")
        aiff = os.path.join(work, "audio", f"{sid}.aiff")
        wav = os.path.join(work, "audio", f"{sid}.wav")
        if not only or sid in only:
            run(["say", "-v", voice, "-r", str(rate), "-o", aiff, text], f"合成旁白 {sid}")
            run(["ffmpeg", "-y", "-v", "error", "-i", aiff, "-ac", "1", "-ar", "48000",
                 "-c:a", "pcm_s16le", wav], f"转码 {sid}")
        elif not os.path.exists(wav):
            sys.exit(f"[narrate] --only 指定了 {sid}，但 {wav} 不存在且被跳过")
        dur = probe_dur(wav)

        cues = split_cues(text, a.maxlen)
        chars = sum(len(c) for c in cues) or 1
        t = 0.0
        cue_rows = []
        for c in cues:
            d = dur * len(c) / chars
            cue_rows.append({"text": c, "start": round(t, 3), "dur": round(d, 3)})
            t += d

        plan.append({
            "name": sid,
            "title": s.get("title", sid),
            "shot": s.get("shot", ""),
            "audio": wav,
            "dur": dur,
            "text": text,
            "cues": cue_rows,
        })
        total += lead + dur + tail
        if not a.quiet:
            print(f"  {sid:12s} 旁白 {dur:6.2f}s  {len(cues):2d} 条字幕  段长 {lead+dur+tail:6.2f}s")

    out = {
        "meta": {
            "voice": voice, "rate": rate, "lead": lead, "tail": tail,
            "total": round(total, 3), "cue_maxlen": a.maxlen,
            "generated": datetime.now().isoformat(timespec="seconds"),
        },
        "segments": plan,
    }
    json.dump(out, open(os.path.join(work, "plan.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    md = [f"# 分镜脚本 · {spec.get('title', '讲解视频')}", "",
          f"- 片长 **{fmt_t(total)}**（旁白 {sum(p['dur'] for p in plan):.1f}s + "
          f"段首 {lead}s / 段尾 {tail}s × {len(plan)}）",
          f"- 语音：`{voice}` @ {rate} wpm；字幕 {sum(len(p['cues']) for p in plan)} 条，"
          f"单条 ≤ {a.maxlen} 字", "",
          "| # | 时间码 | 段 | 画面 |", "|---|---|---|---|"]
    t = 0.0
    for i, p in enumerate(plan, 1):
        md.append(f"| {i} | {fmt_t(t)}–{fmt_t(t + lead + p['dur'] + tail)} | "
                  f"{p['title']} | {p['shot'] or '—'} |")
        t += lead + p["dur"] + tail
    for p in plan:
        md += ["", f"## {p['name']} · {p['title']}",
               "", f"画面：{p['shot'] or '—'}", "", "旁白：", "", f"> {p['text']}", "",
               "字幕："]
        for c in p["cues"]:
            md.append(f"- `+{c['start']:5.2f}s` {c['text']}")
    open(os.path.join(work, "storyboard.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")

    print(f"\n总长 {total:.2f}s，{len(plan)} 段，"
          f"{sum(len(p['cues']) for p in plan)} 条字幕")
    print(f"  {os.path.join(work, 'plan.json')}")
    print(f"  {os.path.join(work, 'storyboard.md')}  ← 先复核这一份再开录")


if __name__ == "__main__":
    main()
