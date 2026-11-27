# edit-video-ai

Skill Claude untuk mengedit video pendek (TikTok, Reels, Shorts) dengan bantuan AI:

- Mengecek isi video lewat lembar frame bertanda waktu
- Memotong segmen
- Mengganti orang atau adegan dengan klip buatan AI (image-to-video dari foto)
- Memanjangkan adegan: slow motion, freeze, loop, boomerang, atau klip AI yang lebih panjang
- Menyambung semuanya dengan resolusi, fps, dan audio yang disamakan otomatis

## Pasang

**Claude Code:** salin folder ini ke `~/.claude/skills/edit-video-ai/`.

```bash
git clone https://github.com/<akun-kamu>/edit-video-ai ~/.claude/skills/edit-video-ai
```

**Claude.ai / aplikasi desktop:** unggah file `edit-video-ai.skill` di Settings → Capabilities → Skills.

Butuh `ffmpeg`. Kalau belum ada, skill akan memasangnya lewat `pip install imageio-ffmpeg`.

## Contoh pemakaian

> tolong ganti cewek yang makan di video ini dengan cowok di foto, dan panjangin adegan makannya

## Alat baris perintah

```bash
python scripts/vtool.py info    video.mov
python scripts/vtool.py sheet   video.mov sheet.jpg --fps 2
python scripts/vtool.py frame   video.mov 8.2 frame.jpg
python scripts/vtool.py cut     video.mov 2 6 potongan.mp4
python scripts/vtool.py extend  potongan.mp4 lebih_panjang.mp4 --mode slowmo --factor 1.5
python scripts/vtool.py replace video.mov 7.3 9.56 klip_ai.mp4 hasil.mp4 --audio ambient
python scripts/vtool.py concat  gabungan.mp4 a.mp4 b.mp4 c.mp4
python scripts/vtool.py capcut  video.mov 7.3 9.56 klip_ai.mp4 --name "Cowok Makan Roti" --audio ambient
```

## Terhubung ke CapCut

Perintah `capcut` mengirim hasil edit ke CapCut desktop (macOS) sebagai proyek baru yang masih
bisa diedit. Syaratnya, skill `capcut-auto-edit` (di `~/.claude/skills/capcut-auto-edit`) terpasang
dan CapCut ditutup saat draft ditulis. Potongan video disimpan di `~/Movies/edit-video-ai/<nama>/`.
Jangan pindahkan folder itu sebelum ekspor dari CapCut.

## Catatan

Gunakan foto orang hanya dengan izin orang tersebut. Pembuatan klip AI memakai kredit layanan
(ImagineArt, ElevenLabs, dan sebagainya) milik pengguna.
