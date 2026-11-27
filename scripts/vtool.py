#!/usr/bin/env python3
"""vtool.py - alat bantu edit video untuk skill edit-video-ai.

Semua perintah memakai ffmpeg. Jika ffmpeg tidak ada di PATH, script mencoba
paket Python `imageio-ffmpeg` (pip install imageio-ffmpeg).

Perintah:
  info     <video>                                   Durasi, resolusi, fps, audio
  sheet    <video> <out.jpg> [--fps 2] [--cols 5] [--start S --end E]
  frame    <video> <detik> <out.jpg>                 Ambil 1 frame
  cut      <video> <mulai> <selesai> <out.mp4>       Potong segmen
  extend   <video> <out.mp4> --mode slowmo|freeze|loop|boomerang [--factor F] [--seconds S] [--times N]
  replace  <video> <mulai> <selesai> <klip> <out.mp4> [--audio clip|ambient|mute] [--extend-mode ... ]
  concat   <out.mp4> <video1> <video2> ...           Sambung (dinormalisasi otomatis)
  capcut   <video> <mulai> <selesai> <klip> --name "Judul" [opsi replace] [--bgm f --title t --fill]
           Simpan potongan ke ~/Movies/edit-video-ai/<Judul>/ lalu buat draft CapCut
           (butuh skill capcut-auto-edit; CapCut harus ditutup)
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile


def ffmpeg_bin():
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg  # type: ignore
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit(
            "ffmpeg tidak ditemukan. Pasang salah satu:\n"
            "  python3 -m venv .venv && .venv/bin/pip install imageio-ffmpeg\n"
            "  (lalu jalankan script ini dengan .venv/bin/python)\n"
            "  atau: brew install ffmpeg"
        )


FF = None


def run(args, quiet=True):
    cmd = [FF, "-hide_banner", "-y"] + args
    if quiet:
        cmd[1:1] = ["-v", "error"]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        sys.exit("ffmpeg gagal:\n" + " ".join(cmd) + "\n" + res.stderr[-2000:])
    return res


def probe(path):
    res = subprocess.run([FF, "-hide_banner", "-i", path], capture_output=True, text=True)
    err = res.stderr
    info = {"duration": None, "width": None, "height": None, "fps": None, "audio": False}
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    if m:
        h, mi, s = m.groups()
        info["duration"] = int(h) * 3600 + int(mi) * 60 + float(s)
    for line in err.splitlines():
        if "Video:" in line and info["width"] is None:
            m = re.search(r", (\d{2,5})x(\d{2,5})", line)
            if m:
                info["width"], info["height"] = int(m.group(1)), int(m.group(2))
            m = re.search(r"([\d.]+) fps", line)
            if m:
                info["fps"] = float(m.group(1))
            elif re.search(r"([\d.]+) tbr", line):
                info["fps"] = float(re.search(r"([\d.]+) tbr", line).group(1))
        if "Audio:" in line:
            info["audio"] = True
    if info["duration"] is None:
        sys.exit(f"Tidak bisa membaca video: {path}")
    return info


def even(n):
    return int(n) // 2 * 2


ENC = ["-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "160k"]


def normalize(src, out, w, h, fps, audio_src=None, mute=False):
    """Samakan resolusi (scale + pad), fps, dan format audio supaya bisa disambung."""
    info = probe(src)
    vf = (f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
          f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps}")
    args = ["-i", src]
    if audio_src:
        args += ["-stream_loop", "-1", "-i", audio_src]
        amap = "1:a:0"
    elif mute or not info["audio"]:
        args += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
        amap = "1:a:0"
    else:
        amap = "0:a:0"
    args += ["-map", "0:v:0", "-map", amap, "-vf", vf, "-t", f"{info['duration']:.3f}"] + ENC + [out]
    run(args)


def atempo_chain(speed):
    """atempo hanya menerima 0.5-2.0, jadi dirantai."""
    parts = []
    while speed < 0.5:
        parts.append("atempo=0.5")
        speed /= 0.5
    while speed > 2.0:
        parts.append("atempo=2.0")
        speed /= 2.0
    parts.append(f"atempo={speed:.4f}")
    return ",".join(parts)


# ---------------- perintah ----------------

def cmd_info(a):
    i = probe(a.video)
    print(f"Durasi : {i['duration']:.2f} detik")
    print(f"Ukuran : {i['width']}x{i['height']}")
    print(f"FPS    : {i['fps']}")
    print(f"Audio  : {'ada' if i['audio'] else 'tidak ada'}")


def cmd_sheet(a):
    i = probe(a.video)
    start = a.start or 0
    end = a.end or i["duration"]
    n = max(1, int((end - start) * a.fps + 0.999))
    rows = (n + a.cols - 1) // a.cols
    base = f"fps={a.fps},scale=200:-2"
    label = ("drawtext=text='%{pts\\:hms}':x=4:y=4:fontsize=16:"
             "fontcolor=yellow:box=1:boxcolor=black@0.7")
    tile = f"tile={a.cols}x{rows}"
    common = ["-ss", str(start), "-to", str(end), "-i", a.video, "-frames:v", "1"]
    # Timestamp memakai waktu relatif terhadap --start; tambahkan start untuk waktu asli.
    res = subprocess.run([FF, "-v", "error", "-y", *common, "-vf", f"{base},{label},{tile}", a.out],
                         capture_output=True, text=True)
    if res.returncode != 0 or not os.path.exists(a.out):
        run(common + ["-vf", f"{base},{tile}", a.out])
        print("(drawtext tidak tersedia: lembar dibuat tanpa label waktu; "
              f"tiap kotak = {1 / a.fps:.2f} detik, urut kiri-kanan, atas-bawah)")
    print(f"Lembar frame: {a.out}  ({n} frame, {a.cols}x{rows}, mulai {start:.2f}s)")


def cmd_frame(a):
    run(["-ss", str(a.time), "-i", a.video, "-frames:v", "1", "-q:v", "2", a.out])
    print(a.out)


def cmd_cut(a):
    run(["-ss", str(a.start), "-to", str(a.end), "-i", a.video] + ENC + [a.out])
    print(f"{a.out}  ({probe(a.out)['duration']:.2f} detik)")


def extend(src, out, mode, factor=2.0, seconds=3.0, times=2):
    i = probe(src)
    has_a = i["audio"]
    if mode == "slowmo":
        vf = f"setpts={factor}*PTS"
        if i["fps"]:
            vf += f",minterpolate=fps={min(i['fps'], 30)}:mi_mode=blend"
        args = ["-i", src, "-vf", vf]
        args += ["-af", atempo_chain(1 / factor)] if has_a else ["-an"]
    elif mode == "freeze":
        args = ["-i", src, "-vf", f"tpad=stop_mode=clone:stop_duration={seconds}"]
        args += ["-af", f"apad=pad_dur={seconds}"] if has_a else ["-an"]
    elif mode == "loop":
        args = ["-stream_loop", str(times - 1), "-i", src]
    elif mode == "boomerang":
        if has_a:
            fc = ("[0:v]split[v1][v2];[v2]reverse[vr];[v1][vr]concat=n=2:v=1:a=0[v];"
                  "[0:a]asplit[a1][a2];[a2]areverse[ar];[a1][ar]concat=n=2:v=0:a=1[a]")
            args = ["-i", src, "-filter_complex", fc, "-map", "[v]", "-map", "[a]"]
        else:
            fc = "[0:v]split[v1][v2];[v2]reverse[vr];[v1][vr]concat=n=2:v=1:a=0[v]"
            args = ["-i", src, "-filter_complex", fc, "-map", "[v]"]
    else:
        sys.exit("mode harus slowmo, freeze, loop, atau boomerang")
    run(args + ENC + [out])


def cmd_extend(a):
    extend(a.video, a.out, a.mode, a.factor, a.seconds, a.times)
    print(f"{a.out}  ({probe(a.out)['duration']:.2f} detik)")


def concat_files(files, out, w=None, h=None, fps=None):
    first = probe(files[0])
    w = w or even(first["width"])
    h = h or even(first["height"])
    fps = fps or round(first["fps"] or 30)
    tmp = tempfile.mkdtemp(prefix="vtool_")
    parts = []
    for n, f in enumerate(files):
        p = os.path.join(tmp, f"part{n}.mp4")
        normalize(f, p, w, h, fps)
        parts.append(p)
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as fh:
        for p in parts:
            fh.write(f"file '{p}'\n")
    run(["-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out])
    shutil.rmtree(tmp, ignore_errors=True)


def cmd_concat(a):
    concat_files(a.videos, a.out)
    print(f"{a.out}  ({probe(a.out)['duration']:.2f} detik)")


def cmd_replace(a):
    src = probe(a.video)
    w, h = even(src["width"]), even(src["height"])
    fps = round(src["fps"] or 30)
    end = min(a.end, src["duration"])
    tmp = tempfile.mkdtemp(prefix="vtool_")
    pieces = []
    if a.start > 0.05:
        pa = os.path.join(tmp, "a.mp4")
        run(["-i", a.video, "-t", str(a.start)] + ENC + [pa])
        pieces.append(pa)

    clip = a.clip
    if a.extend_mode:
        ext = os.path.join(tmp, "clip_ext.mp4")
        extend(clip, ext, a.extend_mode, a.factor, a.seconds, a.times)
        clip = ext

    pb = os.path.join(tmp, "b.mp4")
    if a.audio == "ambient" and src["audio"]:
        amb = os.path.join(tmp, "ambient.m4a")
        run(["-ss", str(a.start), "-to", str(end), "-i", a.video, "-vn",
             "-c:a", "aac", "-ar", "44100", "-ac", "2", amb])
        normalize(clip, pb, w, h, fps, audio_src=amb)
    else:
        normalize(clip, pb, w, h, fps, mute=(a.audio == "mute"))
    pieces.append(pb)

    if end < src["duration"] - 0.05:
        pc = os.path.join(tmp, "c.mp4")
        run(["-ss", str(end), "-i", a.video] + ENC + [pc])
        pieces.append(pc)

    concat_files(pieces, a.out, w, h, fps)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"{a.out}  ({probe(a.out)['duration']:.2f} detik; asli {src['duration']:.2f} detik)")


CAPCUT_SCRIPT = os.path.expanduser("~/.claude/skills/capcut-auto-edit/autoedit.py")


def capcut_running():
    return subprocess.run(["pgrep", "-x", "CapCut"], capture_output=True).returncode == 0


def cmd_capcut(a):
    """Simpan potongan (awal, klip AI, akhir) ke folder tetap lalu buat draft CapCut.

    CapCut membaca media dari lokasi aslinya, jadi potongan disimpan di
    ~/Movies/edit-video-ai/<nama>/ (bukan folder sementara) dan tidak boleh dipindah
    sebelum ekspor.
    """
    if not os.path.exists(CAPCUT_SCRIPT):
        sys.exit("Skill capcut-auto-edit tidak ditemukan di " + CAPCUT_SCRIPT)
    src = probe(a.video)
    w, h = even(src["width"]), even(src["height"])
    fps = round(src["fps"] or 30)
    end = min(a.end, src["duration"])
    outdir = os.path.expanduser(os.path.join(a.dir, re.sub(r"[^\w\- ]", "_", a.name)))
    os.makedirs(outdir, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="vtool_")
    parts = []

    if a.start > 0.05:
        p = os.path.join(outdir, "01_awal.mp4")
        run(["-i", a.video, "-t", str(a.start)] + ENC + [p])
        parts.append(p)

    clip = a.clip
    if a.extend_mode:
        clip = os.path.join(tmp, "clip_ext.mp4")
        extend(a.clip, clip, a.extend_mode, a.factor, a.seconds, a.times)
    p = os.path.join(outdir, "02_klip_ai.mp4")
    if a.audio == "ambient" and src["audio"]:
        amb = os.path.join(tmp, "ambient.m4a")
        run(["-ss", str(a.start), "-to", str(end), "-i", a.video, "-vn",
             "-c:a", "aac", "-ar", "44100", "-ac", "2", amb])
        normalize(clip, p, w, h, fps, audio_src=amb)
    else:
        normalize(clip, p, w, h, fps, mute=(a.audio == "mute"))
    parts.append(p)

    if end < src["duration"] - 0.05:
        p = os.path.join(outdir, "03_akhir.mp4")
        run(["-ss", str(end), "-i", a.video] + ENC + [p])
        parts.append(p)
    shutil.rmtree(tmp, ignore_errors=True)

    for p in parts:
        print(f"  {os.path.basename(p)}  {probe(p)['duration']:.2f} detik")

    ratio = a.ratio
    if not ratio:
        r = w / h
        ratio = "9:16" if r < 0.7 else "16:9" if r > 1.4 else "1:1"
    cmd = [sys.executable if a.python is None else a.python, CAPCUT_SCRIPT,
           "--name", a.name, "--ratio", ratio]
    if a.fill:
        cmd.append("--fill")
    for flag in ("bgm", "bgm_volume", "title", "srt"):
        val = getattr(a, flag)
        if val is not None:
            cmd += ["--" + flag.replace("_", "-"), str(val)]
    if a.dry_run:
        cmd.append("--dry-run")
    elif capcut_running():
        sys.exit("CapCut sedang terbuka. Tutup dulu (Cmd+Q) lalu jalankan lagi; "
                 f"potongan sudah tersimpan di {outdir}")
    cmd += parts
    res = subprocess.run(cmd, text=True)
    if res.returncode != 0:
        sys.exit("autoedit.py gagal")
    print(f"Potongan tersimpan di: {outdir}  (jangan dipindah sebelum ekspor dari CapCut)")


def main():
    global FF
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)

    s = sp.add_parser("info"); s.add_argument("video"); s.set_defaults(f=cmd_info)

    s = sp.add_parser("sheet"); s.add_argument("video"); s.add_argument("out")
    s.add_argument("--fps", type=float, default=2); s.add_argument("--cols", type=int, default=5)
    s.add_argument("--start", type=float); s.add_argument("--end", type=float)
    s.set_defaults(f=cmd_sheet)

    s = sp.add_parser("frame"); s.add_argument("video"); s.add_argument("time", type=float)
    s.add_argument("out"); s.set_defaults(f=cmd_frame)

    s = sp.add_parser("cut"); s.add_argument("video"); s.add_argument("start", type=float)
    s.add_argument("end", type=float); s.add_argument("out"); s.set_defaults(f=cmd_cut)

    def ext_opts(s, required):
        s.add_argument("--mode" if required else "--extend-mode", dest="mode" if required else "extend_mode",
                       choices=["slowmo", "freeze", "loop", "boomerang"], required=required)
        s.add_argument("--factor", type=float, default=2.0, help="slowmo: 2 = 2x lebih lambat")
        s.add_argument("--seconds", type=float, default=3.0, help="freeze: lama frame terakhir ditahan")
        s.add_argument("--times", type=int, default=2, help="loop: diputar berapa kali")

    s = sp.add_parser("extend"); s.add_argument("video"); s.add_argument("out")
    ext_opts(s, True); s.set_defaults(f=cmd_extend)

    s = sp.add_parser("replace"); s.add_argument("video"); s.add_argument("start", type=float)
    s.add_argument("end", type=float); s.add_argument("clip"); s.add_argument("out")
    s.add_argument("--audio", choices=["clip", "ambient", "mute"], default="clip",
                   help="clip: suara klip baru; ambient: suara asli segmen diulang; mute: hening")
    ext_opts(s, False); s.set_defaults(f=cmd_replace)

    s = sp.add_parser("concat"); s.add_argument("out"); s.add_argument("videos", nargs="+")
    s.set_defaults(f=cmd_concat)

    s = sp.add_parser("capcut", help="ganti adegan lalu kirim potongannya ke CapCut sebagai draft")
    s.add_argument("video"); s.add_argument("start", type=float); s.add_argument("end", type=float)
    s.add_argument("clip"); s.add_argument("--name", required=True, help="nama proyek CapCut")
    s.add_argument("--audio", choices=["clip", "ambient", "mute"], default="clip")
    ext_opts(s, False)
    s.add_argument("--dir", default="~/Movies/edit-video-ai", help="folder tetap untuk potongan")
    s.add_argument("--ratio", choices=["9:16", "16:9", "1:1", "4:5", "3:4"])
    s.add_argument("--fill", action="store_true")
    s.add_argument("--bgm"); s.add_argument("--bgm-volume", type=float)
    s.add_argument("--title"); s.add_argument("--srt")
    s.add_argument("--python", help="python untuk autoedit.py (default: python yang sama)")
    s.add_argument("--dry-run", action="store_true")
    s.set_defaults(f=cmd_capcut)

    a = p.parse_args()
    sys.stdout.reconfigure(line_buffering=True)
    FF = ffmpeg_bin()
    a.f(a)


if __name__ == "__main__":
    main()
