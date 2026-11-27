---
name: edit-video-ai
description: Edit video dengan bantuan AI. Mengecek isi video lewat lembar frame bertanda waktu, memotong segmen, mengganti orang atau adegan dengan klip buatan AI (image-to-video dari foto), memanjangkan adegan (slow motion, freeze, loop, boomerang, atau klip AI yang lebih panjang), lalu menyambung semuanya dengan audio yang rapi, atau mengirim potongannya ke CapCut sebagai draft yang bisa diedit lagi. Gunakan skill ini setiap kali pengguna minta "ganti orang di video", "ganti cewek/cowok yang makan dengan orang di foto", "panjangin adegan", "potong video", "sambung klip", "bikin klip AI lalu gabungkan", "edit video TikTok/Reels/Shorts pakai AI", "lanjutkan di CapCut", "kirim ke CapCut", atau mengirim file video (.mp4/.mov) bersama foto orang untuk diedit, walaupun tidak menyebut kata "skill" atau "AI".
---

# Edit Video dengan AI

Skill ini mengubah video pendek (TikTok, Reels, Shorts) dengan alur:
**cek video → tentukan segmen → buat klip AI bila perlu → panjangkan → sambung → periksa hasil.**

Semua pemrosesan video memakai `scripts/vtool.py` (pembungkus ffmpeg). Pembuatan klip AI
memakai layanan image-to-video yang tersambung (misalnya ImagineArt atau ElevenLabs Creative),
atau dibuat manual oleh pengguna kalau unggah otomatis gagal.

Balas pengguna dalam bahasa yang mereka pakai (biasanya Bahasa Indonesia), dengan kalimat sederhana.

## 0. Siapkan ffmpeg

Cek `which ffmpeg`. Kalau tidak ada (umum di Mac tanpa Homebrew), pasang lewat pip di folder kerja sementara:

```bash
python3 -m venv .venv && .venv/bin/pip -q install imageio-ffmpeg
.venv/bin/python scripts/vtool.py info video.mov
```

`vtool.py` otomatis memakai ffmpeg dari `imageio-ffmpeg` bila ffmpeg tidak ada di PATH.
Jalankan script dengan Python dari venv itu.

## 1. Pahami videonya dulu

```bash
python scripts/vtool.py info  video.mov
python scripts/vtool.py sheet video.mov sheet.jpg --fps 2 --cols 5
```

Buka `sheet.jpg` (alat Read bisa melihat gambar). Tiap kotak diberi label waktu. Cari detik
persis adegan yang mau diganti. Untuk mempertajam titik potong, buat lembar kedua yang lebih rapat
di sekitar perpindahan adegan: `--start 7 --end 7.8 --fps 10 --cols 8`.
Label waktu pada lembar dengan `--start` dihitung dari titik mulai, jadi tambahkan nilai start
untuk waktu asli.

Sampaikan ringkas ke pengguna: berapa detik videonya, adegan apa di detik berapa, dan rencana edit.

## 2. Izin wajah orang sungguhan

Sebelum mengunggah foto orang ke layanan AI, pastikan foto itu milik pengguna sendiri atau orang
yang sudah memberi izin. Tanyakan sekali bila belum jelas. Jangan memproses foto anak di bawah umur.
Alasannya: foto dikirim ke penyedia AI pihak ketiga, dan membuat video wajah seseorang tanpa izin
bisa merugikan orang itu.

## 3. Buat klip pengganti dengan AI

Siapkan dua gambar acuan:
- foto orang pengganti (wajah dan pakaian),
- satu frame dari adegan asli untuk latar dan gaya: `vtool.py frame video.mov 8.2 adegan.jpg`.

Tulis prompt yang menggambarkan **gerakan**, bukan menggambarkan ulang foto. Pola yang bekerja baik:

```
[jenis shot], [orang dari gambar referensi 1] di [latar dari gambar referensi 2],
[satu aksi yang berkesinambungan, misalnya menyobek roti, mencocol saus, mengunyah, tersenyum ke kamera],
[cahaya / suasana]. Maintain exact facial appearance from reference image 1,
consistent character throughout, no face drift, no distorted hands.
```

Gunakan rasio yang sama dengan video asli (9:16 untuk TikTok). Pilih durasi sepanjang yang
diinginkan pengguna; kalau minta "dipanjangin", buat klip 8–10 detik, bukan 2 detik seperti aslinya.
Beritahu pengguna bahwa pembuatan klip memakai kredit layanan mereka.

### Mengunggah gambar ke layanan AI

Pelajaran dari pemakaian nyata:
- **ImagineArt**: pakai `create_upload_link` dengan `org_id` yang jelas (ambil dari
  `select_organization`), PUT file dengan curl, lalu panggil lagi dengan `upload_id`. Kalau terus
  menjawab "not processed yet" setelah beberapa kali coba, anggap jalur itu sedang rusak.
- **ElevenLabs Creative**: buat flow (`creative_create_flow`), lalu `creative_upload_flow_reference`.
  Sebelum generate, **selalu cek** dengan `creative_get_flow` bahwa node referensi sudah berisi aset.
  Jangan percaya begitu saja ucapan "sudah diunggah".
- Widget unggah di beberapa aplikasi tidak meneruskan file. Foto yang ditempel di chat juga tidak
  otomatis sampai ke layanan AI. Verifikasi lewat daftar aset (`list_assets` /
  `creative_get_available_assets`), jangan menebak.
- Jangan mengulang panggilan generate untuk "mencoba lagi". Setiap panggilan menagih kredit baru.

### Jalur cadangan: pengguna membuat klip sendiri

Kalau unggah otomatis gagal dua kali, jangan berputar-putar. Simpan kedua gambar acuan dan
`prompt_video.txt` (model, rasio, durasi, prompt) di folder kerja. Minta pengguna membuat klip di
situs layanannya lalu mengunduh **.mp4** ke folder Downloads. Setelah itu cari file video terbaru:

```bash
find ~/Downloads ~/Desktop ~/Movies -maxdepth 2 -type f \( -iname '*.mp4' -o -iname '*.mov' \) -newer video.mov
```

Kalau tidak ketemu, sebutkan apa yang sebenarnya ada di Downloads dan minta pengguna menyeret file
ke chat.

## 4. Ganti adegan dan panjangkan

```bash
python scripts/vtool.py replace video.mov 7.3 9.56 klip_ai.mp4 hasil.mp4 --audio ambient
```

- `start`/`end` = segmen asli yang dibuang. Bagian sebelum dan sesudahnya tetap utuh.
- Klip AI otomatis disamakan resolusi, fps, dan format audionya dengan video asli
  (diberi bingkai hitam bila rasionya beda), jadi sambungannya tidak rusak.
- `--audio clip` memakai suara klip AI, `ambient` mengulang suara asli segmen itu (cocok bila klip
  AI tidak bersuara), `mute` membuatnya hening.
- Butuh lebih panjang lagi? Tambahkan `--extend-mode slowmo --factor 1.5`, `freeze --seconds 2`,
  `loop --times 2`, atau `boomerang`. Slow motion ringan (1.3–1.6x) terlihat paling alami;
  loop dan boomerang mudah ketahuan pada adegan makan.

Alat lain: `cut` (potong), `extend` (panjangkan satu klip), `concat` (sambung banyak klip,
dinormalisasi otomatis).

## 4b. Kirim ke CapCut (bila pengguna memakai CapCut)

Kalau pengguna ingin menyelesaikan editan di CapCut (atau skill `capcut-auto-edit` terpasang
dan pengguna menyebut CapCut), jangan merender satu file. Kirim potongannya sebagai **draft
CapCut** supaya tiap bagian masih bisa digeser, dipotong, dan diberi efek di CapCut:

```bash
python scripts/vtool.py capcut video.mov 7.3 9.56 klip_ai.mp4 --name "Cowok Makan Roti" \
  --audio ambient [--extend-mode slowmo --factor 1.5] [--bgm musik.mp3 --title "teks"] --dry-run
```

- Perintah ini menyimpan `01_awal.mp4`, `02_klip_ai.mp4`, dan `03_akhir.mp4` di
  `~/Movies/edit-video-ai/<nama>/`, lalu memanggil `~/.claude/skills/capcut-auto-edit/autoedit.py`.
  Folder itu harus tetap ada karena CapCut membaca media dari lokasi aslinya, bukan menyalinnya.
  Ingatkan pengguna agar tidak memindah atau menghapus folder itu sebelum ekspor.
- Jalankan `--dry-run` dulu. Setelah itu minta pengguna **menutup CapCut (Cmd+Q)**, karena CapCut
  menimpa daftar proyeknya saat keluar. Jangan menutup paksa CapCut, karena bisa ada editan yang
  belum tersimpan. Script menolak jalan kalau CapCut masih terbuka.
- Jalankan lagi tanpa `--dry-run`. Proyeknya muncul paling atas di halaman depan CapCut.
  Sarankan **Teks > Teks otomatis** untuk subtitle, dan transisi atau efek ditambah manual di CapCut.
- Klip apa pun (hasil `cut`, `extend`, `concat`) juga bisa dikirim langsung:
  `python3 ~/.claude/skills/capcut-auto-edit/autoedit.py --name "Judul" a.mp4 b.mp4`.
  Simpan dulu file-file itu di folder tetap, jangan di folder sementara.

## 5. Periksa sebelum menyerahkan

Jalankan `info` dan `sheet` pada hasil. Lihat lembar frame-nya: apakah transisinya di detik yang
benar, wajah konsisten, tidak ada frame hitam atau gepeng? Laporkan durasi lama → baru. Simpan hasil
di folder kerja pengguna (atau Downloads bila diminta) dengan nama yang jelas, misalnya
`video_cowok_makan.mp4`.

Laporkan dengan jujur bila ada langkah yang tidak berhasil, misalnya klip AI belum dibuat. Jangan
menyebut hasil "selesai" sebelum file akhirnya benar-benar ada dan sudah diperiksa.
