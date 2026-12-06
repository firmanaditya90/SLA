# ✨ SELA v20 — Mode Percakapan AI

Dengan pembaruan ini, SELA bisa diajak ngobrol seperti manusia: menjawab pertanyaan data
secara natural, nyambung dengan pertanyaan sebelumnya ("kalau tahun lalu?"), bercanda,
menanggapi obrolan sehari-hari, dan menjawab pengetahuan umum.

Semua fitur lama tetap ada dan tidak diubah: avatar, suara, mic, grafik, tabel, poster,
Briefing BOD, ekspor, pilihan cakupan data, dan seluruh tab dashboard.

## Cara mengaktifkan (±5 menit)

1. **Buat API key** (rekomendasi: Google Gemini, ada kuota gratis)
   - Buka https://aistudio.google.com/apikey → login akun Google → **Create API key** → salin.
2. **Masukkan ke Streamlit Cloud**
   - Buka https://share.streamlit.io → aplikasi Anda → **⋮ → Settings → Secrets**.
   - Tambahkan baris berikut (biarkan secrets lama seperti `GITHUB_TOKEN` tetap ada):

     ```toml
     GEMINI_API_KEY = "tempel-api-key-anda-di-sini"
     ```
   - Klik **Save**. Aplikasi akan restart otomatis.
3. Buka aplikasi → klik **SELA**. Status di bawah akan berbunyi
   *"Mode percakapan AI aktif (Google Gemini)"*. Di sidebar juga muncul keterangan ✨.

Jangan pernah menaruh API key di file yang di-commit ke GitHub. Simpan hanya di Secrets.

## Pilihan penyedia AI lain (opsional)

Cukup isi salah satu:

```toml
# Anthropic Claude
ANTHROPIC_API_KEY = "..."

# OpenAI
OPENAI_API_KEY = "..."

# Groq (cepat, ada kuota gratis)
GROQ_API_KEY = "..."
```

Atau secara eksplisit:

```toml
SELA_AI_PROVIDER = "gemini"     # gemini | anthropic | openai | groq | openrouter | deepseek
SELA_AI_API_KEY  = "..."
SELA_AI_MODEL    = "gemini-2.5-flash"   # opsional; kosongkan untuk otomatis
```

## Pengaturan lanjutan (semua opsional)

| Secret | Default | Fungsi |
|---|---|---|
| `SELA_AI_ENABLED` | `true` | `false` = matikan AI, SELA kembali ke mode lokal |
| `SELA_AI_MODE` | `all` | `all` = semua jawaban dirangkai AI; `fallback` = AI hanya untuk obrolan & pertanyaan yang tidak dikenali mesin lokal (hemat kuota) |
| `SELA_AI_MAX_CONTEXT_CHARS` | `40000` | Banyaknya ringkasan data yang dikirim ke AI. Turunkan (mis. `15000`) bila memakai Groq/kuota kecil |
| `SELA_AI_TEMPERATURE` | `0.7` | Makin tinggi makin luwes/kreatif |
| `SELA_AI_LIMIT_PER_MINUTE` | `15` | Batas pertanyaan AI per menit per pengguna |
| `SELA_AI_LIMIT_PER_SESSION` | `400` | Batas pertanyaan AI per sesi browser |

## Cara kerjanya

```
Pertanyaan (ketik/suara)
   → mesin SELA lama menghitung angka & menyiapkan grafik/tabel (tetap seperti dulu)
   → jembatan tak terlihat (sela_bridge/) meneruskan ke server Python
   → sela_brain.py menyusun konteks: ringkasan data + data spesifik yang disebut
     (vendor/cabang, nomor permohonan, jenis transaksi, bulan) langsung dari seluruh Excel
   → AI merangkai jawaban natural → SELA menampilkan & membacakannya
```

- **Angka tetap dari aplikasi.** AI diinstruksikan hanya memakai angka hasil hitung aplikasi,
  dan berterus terang bila datanya tidak tersedia.
- **Aman bila gagal.** Kalau API key salah, kuota habis, atau internet bermasalah, SELA otomatis
  memakai jawaban lokal (status di bawah menjelaskan alasannya).
- **Tanpa API key pun ada peningkatan.** Mode lokal kini bisa menanggapi terima kasih, apa kabar,
  lelucon, pantun, jam/tanggal, semangat, dan salam perpisahan.

## Contoh pertanyaan

- "Gimana kinerja GM Cabang Ternate tahun ini?" → lalu "kalau tahun lalu?"
- "Cek nomor permohonan 1000104/110/SPM/ASDP/22"
- "Transaksi bulan Maret 2025 gimana? Vendor mana yang paling lambat?"
- "Berapa persen transaksi 2025 yang SLA-nya lebih dari 14 hari?"
- "Aku lagi capek nih, hibur dong" · "Bikinin pantun buat tim keuangan" · "Apa itu SLA?"

## Catatan privasi

Saat mode AI aktif, ringkasan data SLA serta data yang cocok dengan pertanyaan (mis. nama vendor
dan nomor permohonan) dikirim ke penyedia AI yang Anda pilih. Data mentah Excel secara utuh tidak
dikirim. Sebelum dipakai untuk data perusahaan, pastikan sesuai kebijakan TI/keamanan informasi
kantor dan periksa ketentuan penyedia AI. Layanan gratis umumnya boleh memakai data untuk
pengembangan produk, sedangkan layanan berbayar umumnya tidak.

## Berkas yang ditambahkan / diubah

- `sela_brain.py` *(baru)* — otak AI: konfigurasi, konteks data, pencarian data, persona, pemanggilan AI.
- `sela_bridge/index.html` *(baru)* — jembatan komponen Streamlit tak terlihat.
- `sla_app.py` *(hanya ditambah, tidak ada baris yang dihapus)* — status AI di sidebar, obrolan ringan
  offline, lapisan AI di SELA, dan pemuatan jembatan.
- `PANDUAN_SELA_AI.md` *(baru)* — dokumen ini.

---

## v21 — Otak Lokal Cerdas (tanpa API) dan 3D lebih natural

### 1. Otak lokal (`sela_local.py`) — aktif otomatis, tanpa API key
Tidak ada yang perlu diatur. SELA bisa:
- **Ngobrol & persona**: memperkenalkan diri, menyapa sesuai jam, "sudah makan belum?", curhat ringan, lelucon, pantun, tebak-tebakan, fakta unik, motivasi, mengingat nama Anda, ikut santai bila Anda memakai "aku/kamu".
- **Utilitas**: hitungan ("15% dari 2.500.000"), tanggal/hari ("17 Agustus 2027 hari apa"), arti istilah (SLA, median, KPI, Pettyfund, dll).
- **Data dari seluruh Excel**: vendor, cabang, jenis transaksi, nomor permohonan, bulan/tahun; peringkat paling lambat/tercepat/terbanyak; persentase di atas ambang ("lebih dari 14 hari"); median; tren; perbandingan; capaian KPI. Pertanyaan lanjutan ("kalau 2024?") nyambung.
- Bila tidak tahu, SELA **berterus terang** dan memberi contoh pertanyaan — tidak mengarang.

Batas yang jujur: tanpa AI, SELA tidak punya pengetahuan umum luas (berita, tokoh, cuaca, harga). Bila API key AI ditambahkan di Secrets (lihat bagian di atas), AI dipakai lebih dulu dan otak lokal menjadi cadangan.

### 2. Animasi 3D lebih natural (opsional, tombol "3D Beta")
- Bibir kini mengikuti **huruf per huruf** (viseme bahasa Indonesia) dengan transisi halus, bukan sekadar buka-tutup.
- Alis ikut bergerak pada penekanan kata; mata kontak ke kamera saat bicara/mendengar, melirik ke atas-samping saat "berpikir".
- Suasana hati (senang/sedih) dan gerak tangan (angkat tangan, menunjuk, jempol, salam) dipilih otak SELA sesuai isi jawaban.
- Tetap **perkiraan dari teks**: suara browser tidak memberi data audio, jadi sinkron bibir tidak setajam film.

### 3. Tampilan "wanita perkantoran"
Pakaian/rupa ditentukan oleh **file model 3D (.glb)**, bukan kode. Model bawaan hanya contoh. Untuk tampilan karyawati kantor:
1. Buat/ambil avatar berformat GLB yang punya blendshape ARKit + Oculus viseme (mis. dari Ready Player Me atau Avaturn; periksa lisensinya).
2. Unggah ke repo GitHub Anda (mis. `sela_avatar.glb`).
3. Di Streamlit **Secrets** tambahkan:
   `SELA_AVATAR_URL = "https://raw.githubusercontent.com/<akun>/<repo>/main/sela_avatar.glb"`
4. Muat ulang aplikasi, tekan "3D Beta".
Bila model gagal dimuat, SELA otomatis kembali ke avatar 2D.

Catatan: berkas `Sela.glb` di repo tidak dipakai aplikasi dan menyerupai wajah orang sungguhan (lisensi CC-BY). Disarankan dihapus bila tidak diperlukan.

---

## v22 — Perbaikan kecepatan, pantun, dan gerak
- **Lebih cepat**: obrolan, hitungan, tanggal, dan istilah kini dijawab lewat jalur cepat tanpa menyiapkan data berat. Bila server tidak merespons dalam 20 detik, SELA memakai jawaban bawaan agar tidak menggantung.
- **Pantun & lelucon**: 18 pantun jenaka bertopik (kopi, lembur, gajian, mantan, SLA, revisi, hujan, kucing, rapat, wifi, dll) plus 25 lelucon, tidak mengulang sebelum habis. Ketik "pantun tentang kopi" atau cukup "lagi".
- **Gerak avatar 2D**: kepala bergerak organik (napas, ayun, anggukan saat menekankan kata, miring saat mendengar, melirik saat berpikir) dan bibir mengikuti huruf per huruf.
- Catatan jujur: foto 2D tidak punya tulang 3D, jadi gerakannya "2,5D". Gerak tubuh 3D sungguhan membutuhkan model 3D (.glb) dan tombol "3D Beta".
