# -*- coding: utf-8 -*-
"""
Wawasan tambahan dan daya ingat untuk otak lokal SELA (tanpa internet, tanpa API).
Hanya memakai pustaka bawaan Python.
"""
from __future__ import annotations

import re

MAX_NOTES = 40
MAX_NOTE_LEN = 200

# (pola kata kunci, jawaban). Hanya pengertian umum yang tidak cepat berubah.
KNOWLEDGE = [
    # Keuangan dan akuntansi
    (r"\bebitda\b", "EBITDA adalah laba sebelum bunga, pajak, depresiasi, dan amortisasi. Dipakai untuk melihat kemampuan usaha inti menghasilkan laba."),
    (r"\broa\b|return on asset", "ROA atau Return on Assets adalah laba bersih dibagi total aset. Semakin tinggi, semakin efisien aset menghasilkan laba."),
    (r"\broe\b|return on equity", "ROE atau Return on Equity adalah laba bersih dibagi ekuitas. Ini menunjukkan hasil yang diperoleh dari modal pemilik."),
    (r"arus kas|cash ?flow", "Arus kas adalah catatan uang masuk dan keluar dalam satu periode, dibagi menjadi kegiatan operasi, investasi, dan pendanaan. Laba besar belum tentu berarti kasnya banyak."),
    (r"\bneraca\b|balance sheet", "Neraca menunjukkan posisi aset, liabilitas, dan ekuitas pada satu tanggal. Aset selalu sama dengan liabilitas ditambah ekuitas."),
    (r"laba rugi|income statement", "Laporan laba rugi merangkum pendapatan dan beban dalam satu periode, hasil akhirnya laba atau rugi."),
    (r"likuiditas|current ratio|rasio lancar", "Likuiditas adalah kemampuan membayar kewajiban jangka pendek. Salah satu ukurannya rasio lancar, yaitu aset lancar dibagi liabilitas lancar."),
    (r"solvabilitas", "Solvabilitas adalah kemampuan perusahaan memenuhi seluruh kewajibannya, termasuk yang jangka panjang."),
    (r"depresiasi|penyusutan", "Depresiasi atau penyusutan adalah pembebanan harga aset tetap secara bertahap selama masa manfaatnya."),
    (r"amortisasi", "Amortisasi adalah pembebanan bertahap untuk aset tak berwujud, misalnya lisensi perangkat lunak."),
    (r"akrual|accrual", "Basis akrual mencatat pendapatan dan beban saat terjadi, bukan saat uangnya diterima atau dibayar."),
    (r"capex|belanja modal", "Capex atau belanja modal adalah pengeluaran untuk memperoleh atau menambah nilai aset jangka panjang, misalnya kapal atau dermaga."),
    (r"opex|biaya operasional", "Opex adalah biaya operasional rutin untuk menjalankan usaha, misalnya gaji, listrik, dan pemeliharaan harian."),
    (r"\bpiutang\b|receivable", "Piutang adalah hak menagih uang kepada pihak lain atas barang atau jasa yang sudah diberikan."),
    (r"\b(hutang|utang) usaha|accounts payable", "Utang usaha adalah kewajiban membayar pemasok atas barang atau jasa yang sudah diterima."),
    (r"rekonsiliasi", "Rekonsiliasi adalah mencocokkan dua catatan, misalnya buku kas dengan rekening koran, lalu menjelaskan selisihnya."),
    (r"jurnal", "Jurnal adalah catatan awal setiap transaksi dalam bentuk debit dan kredit yang jumlahnya harus seimbang."),
    (r"\brkap\b", "RKAP adalah Rencana Kerja dan Anggaran Perusahaan, yaitu rencana tahunan yang menjadi acuan kegiatan dan anggaran."),
    # Pengadaan, tagihan, pajak
    (r"\bbast\b|berita acara serah terima", "BAST adalah Berita Acara Serah Terima, bukti bahwa barang atau pekerjaan sudah diserahkan dan diterima. Biasanya menjadi syarat penagihan."),
    (r"\binvoice\b|faktur tagihan", "Invoice adalah dokumen tagihan dari penjual yang memuat rincian barang atau jasa, nilai, dan syarat pembayaran."),
    (r"faktur pajak", "Faktur pajak adalah bukti pungutan PPN yang dibuat oleh Pengusaha Kena Pajak."),
    (r"\bppn\b", "PPN adalah Pajak Pertambahan Nilai, dikenakan atas penyerahan barang dan jasa kena pajak. Untuk tarif yang berlaku, mohon cek ketentuan terbaru."),
    (r"\bpph\b", "PPh adalah Pajak Penghasilan. Pada pembayaran ke vendor, sebagian jenisnya dipotong langsung, misalnya PPh pasal 23. Tarifnya mohon dicek pada ketentuan terbaru."),
    (r"purchase order|surat pesanan", "Purchase Order adalah pesanan resmi kepada vendor yang memuat barang atau jasa, jumlah, harga, dan syaratnya."),
    (r"three way matching|3 way matching", "Three way matching adalah mencocokkan purchase order, bukti terima barang, dan invoice sebelum membayar."),
    (r"term of payment|termin pembayaran", "Term of payment adalah ketentuan kapan dan bagaimana tagihan dibayar, misalnya 30 hari setelah dokumen lengkap."),
    # Manajemen kinerja
    (r"\bsop\b", "SOP adalah Standar Operasional Prosedur, yaitu langkah baku agar pekerjaan dilakukan secara konsisten."),
    (r"pareto|80/20|80 20", "Prinsip Pareto menyatakan sebagian kecil penyebab sering menghasilkan sebagian besar dampak. Untuk SLA, cari dulu sedikit vendor atau tahap yang paling banyak menyumbang keterlambatan."),
    (r"pdca", "PDCA adalah Plan, Do, Check, Act: siklus merencanakan, menjalankan, memeriksa hasil, lalu memperbaiki."),
    (r"root cause|akar masalah|5 why", "Analisis akar masalah mencari penyebab dasar, salah satunya dengan bertanya mengapa berulang kali sampai penyebabnya ketemu."),
    (r"outlier|pencilan", "Outlier adalah data yang jauh berbeda dari kebanyakan. Satu transaksi yang sangat lama bisa menaikkan rata-rata, jadi lihat juga median."),
    # Perusahaan
    (r"\basdp\b", "ASDP Indonesia Ferry adalah BUMN yang bergerak di jasa penyeberangan dan pelabuhan."),
    (r"\bbumn\b", "BUMN adalah Badan Usaha Milik Negara, yaitu badan usaha yang modalnya seluruh atau sebagian besar dimiliki negara."),
    (r"\bgcg\b|good corporate governance", "GCG atau tata kelola perusahaan yang baik bertumpu pada transparansi, akuntabilitas, pertanggungjawaban, kemandirian, dan kewajaran."),
]

TIPS = [
    (r"(percepat|mempercepat|turunkan|menurunkan|perbaiki|memperbaiki|kurangi|mengurangi).*(sla|proses|pembayaran|verifikasi|keterlambatan)",
     "Beberapa cara mempercepat proses: pertama, cari tahap yang paling lama lalu fokus di sana. Kedua, buat daftar periksa kelengkapan dokumen untuk vendor agar tidak bolak-balik. "
     "Ketiga, pantau permohonan yang mendekati batas waktu setiap hari. Keempat, bahas penyebab yang berulang secara rutin. Mau saya cek tahap mana yang paling lama?"),
    (r"(tips|cara).*(presentasi|lapor).*(direksi|bod|atasan|pimpinan)",
     "Untuk melapor ke pimpinan: mulai dari kesimpulan, tunjukkan dua atau tiga angka utama, jelaskan penyebabnya, lalu tutup dengan keputusan yang Anda minta."),
    (r"(tips|cara).*(fokus|produktif|atur waktu|mengatur waktu)",
     "Coba pilih tiga pekerjaan terpenting hari ini, kerjakan yang tersulit saat tenaga masih penuh, dan beri jeda sebentar setiap selesai satu blok kerja."),
]

_ASK = re.compile(r"\b(apa (itu|arti|maksud|yang dimaksud|kepanjangan|singkatan)|apa sih|artinya|maksudnya|jelaskan|jelasin|definisi|pengertian|kepanjangan|singkatan)\b")
_DATA_HINT = re.compile(r"\b(berapa|tampilkan|daftar|grafik|tabel|paling|terlama|tercepat|terbanyak|20\d\d)\b")


def clean_notes(notes) -> list:
    """Rapikan catatan kiriman browser (data dari luar, jadi dibatasi)."""
    if not isinstance(notes, list):
        return []
    out = []
    for item in notes:
        if isinstance(item, str):
            text = " ".join(item.split())[:MAX_NOTE_LEN]
            if text and text not in out:
                out.append(text)
    return out[-MAX_NOTES:]


def memory_reply(raw: str, notes: list):
    """
    Perintah daya ingat. Mengembalikan (teks, catatan_baru) atau None.
    catatan_baru = None bila catatan tidak berubah.
    """
    text = " ".join(str(raw or "").split())
    low = text.lower().rstrip(" ?.!")
    low = re.sub(r"^(sela[, ]+)?(tolong |coba |mohon )?", "", low)

    if re.fullmatch(r"(apa (saja )?(yang )?(kamu|anda|sela) (ingat|catat)( tentang (saya|aku))?|(lihat|tampilkan|bacakan|sebutkan) (catatan|ingatan)( saya| kamu)?|catatan saya( apa( saja)?)?)", low):
        if not notes:
            return ("Belum ada yang saya catat. Coba katakan: \"ingat bahwa rapat verifikasi setiap Senin\".", None)
        lines = "\n".join(f"{i}. {n}" for i, n in enumerate(notes, 1))
        return ("Ini yang saya ingat:\n" + lines, None)

    if re.fullmatch(r"(lupakan|hapus) (semua( catatan| ingatan)?|(semua )?(catatan|ingatan)( saya| kamu)?)", low):
        return ("Baik, semua catatan sudah saya hapus.", [])

    m = re.fullmatch(r"(lupakan|hapus) (catatan|ingatan) (nomor |ke )?(\d+)", low)
    if m:
        n = int(m.group(4))
        if 1 <= n <= len(notes):
            return (f"Catatan nomor {n} sudah saya hapus.", notes[:n - 1] + notes[n:])
        return (f"Catatan nomor {n} tidak ada.", None)

    m = re.match(r"^(?:sela[, ]+)?(?:tolong |coba |mohon )?(?:ingat(?:kan)?|catat)(?: ya)?(?: bahwa| kalau|:|,)\s*(.+)$", text, re.I)
    if m:
        note = m.group(1).strip().rstrip(".!")[:MAX_NOTE_LEN]
        if note:
            return (f"Siap, saya ingat: {note}.", clean_notes([n for n in notes if n != note] + [note]))

    # Mencari di catatan: "kapan ... yang kamu ingat", "ingat soal rapat?"
    m = re.fullmatch(r"(?:(?:kamu|anda) )?(?:masih )?ingat (?:soal|tentang) (.+)", low)
    if m:
        words = [w for w in re.findall(r"[a-z0-9]+", m.group(1)) if len(w) > 2]
        hits = [n for n in notes if any(w in n.lower() for w in words)]
        if hits:
            return ("Saya ingat ini:\n" + "\n".join("- " + h for h in hits), None)
        return ("Belum ada catatan tentang itu.", None)
    return None


def knowledge_reply(q: str):
    """q = pertanyaan yang sudah dinormalkan (huruf kecil)."""
    for pattern, answer in TIPS:
        if re.search(pattern, q):
            return answer
    if _DATA_HINT.search(q) or not _ASK.search(q):
        return None
    for pattern, answer in KNOWLEDGE:
        if re.search(pattern, q):
            return answer
    return None


# ---------------------------------------------------------------------------
# Wawasan umum (fakta yang stabil) dan obrolan ala teman
# ---------------------------------------------------------------------------
GENERAL = [
    (r"proklamasi|indonesia merdeka|kemerdekaan indonesia", "Indonesia memproklamasikan kemerdekaan pada 17 Agustus 1945, dibacakan oleh Soekarno didampingi Mohammad Hatta."),
    (r"presiden pertama (republik )?indonesia", "Presiden pertama Indonesia adalah Ir. Soekarno."),
    (r"pancasila", "Pancasila berisi: Ketuhanan Yang Maha Esa; Kemanusiaan yang adil dan beradab; Persatuan Indonesia; Kerakyatan yang dipimpin oleh hikmat kebijaksanaan dalam permusyawaratan/perwakilan; serta Keadilan sosial bagi seluruh rakyat Indonesia."),
    (r"selat sunda|bakauheni", "Selat Sunda memisahkan Pulau Jawa dan Sumatra. Lintasan penyeberangan utamanya Merak dan Bakauheni."),
    (r"selat bali|gilimanuk", "Selat Bali memisahkan Jawa dan Bali, dengan lintasan penyeberangan Ketapang dan Gilimanuk."),
    (r"gunung tertinggi (di )?indonesia", "Gunung tertinggi di Indonesia adalah Puncak Jaya di Papua, sekitar 4.884 meter."),
    (r"gunung tertinggi (di )?dunia", "Gunung tertinggi di dunia dari permukaan laut adalah Everest, sekitar 8.849 meter."),
    (r"danau terbesar (di )?indonesia", "Danau terbesar di Indonesia adalah Danau Toba di Sumatra Utara."),
    (r"samudra (ter|paling )(luas|besar)", "Samudra terluas adalah Samudra Pasifik."),
    (r"planet terbesar", "Planet terbesar di tata surya adalah Jupiter."),
    (r"fotosintesis", "Fotosintesis adalah proses tumbuhan membuat makanan dari air dan karbon dioksida dengan bantuan cahaya matahari, sambil melepaskan oksigen."),
    (r"\binflasi\b", "Inflasi adalah kenaikan harga barang dan jasa secara umum dan terus-menerus, sehingga daya beli uang menurun."),
    (r"suku bunga", "Suku bunga adalah biaya meminjam uang atau imbalan menyimpan uang, biasanya dinyatakan dalam persen per tahun."),
    (r"kecerdasan buatan|artificial intelligence", "Kecerdasan buatan adalah teknologi yang membuat komputer mengerjakan hal yang biasanya butuh kecerdasan manusia, misalnya mengenali suara atau menyusun teks."),
]

CHAT = [
    (r"\b(capek|cape|lelah|penat)\b", ["Wah, kedengarannya hari yang panjang. Istirahat sebentar dulu ya, minum air. Kalau mau, bagian datanya biar saya bantu.",
                                       "Pasti melelahkan ya. Tarik napas dulu pelan-pelan. Mau cerita, atau mau saya bantu bereskan kerjaannya?"]),
    (r"\b(stres|stress|pusing|mumet|overwhelm\w*|kewalahan)\b", ["Saya ngerti, kalau semua datang bersamaan memang bikin mumet. Yuk pecah satu-satu: mana yang paling mendesak?",
                                                              "Pelan-pelan saja ya. Coba sebutkan satu hal yang paling mengganggu, kita mulai dari situ."]),
    (r"\b(sedih|kecewa|galau)\b", ["Ikut prihatin ya. Kalau mau cerita, saya dengarkan. Berbagi dengan orang terdekat juga biasanya membantu.",
                                   "Wajar kok merasa begitu. Mau cerita apa yang terjadi?"]),
    (r"\b(senang|bahagia|berhasil|lolos|tercapai)\b", ["Wah, ikut senang! Selamat ya. Ceritakan dong, apa yang berhasil?",
                                                       "Keren! Itu patut dirayakan. Gimana ceritanya?"]),
    (r"\b(bosan|gabut)\b", ["Lagi bosan ya? Mau pantun, tebak-tebakan, atau kita iseng cek tahap mana yang paling lama?"]),
    (r"\b(semangati|butuh semangat|kasih semangat)\b", ["Anda sudah sampai sejauh ini, dan itu bukan hal kecil. Satu langkah lagi hari ini, saya temani."]),
]


# Obrolan seperti dengan teman. SELA tidak mengaku pernah makan/menonton, dan tidak mengarang berita.
TALK = [
    (r"^(kalau |kalo )?(bagaimana|gimana) (dengan )?(kamu|anda|sela)$|^(kalau |kalo )?(kamu|anda|sela) (sendiri )?(bagaimana|gimana)$|^(kalau |kalo )?kamu sendiri$",
     ["Aku baik, terima kasih sudah tanya! Siap nemenin ngobrol atau bantu cek data. Kamu sendiri gimana hari ini?",
      "Alhamdulillah lancar, tidak ada angka yang bikin pusing sejauh ini. Kalau kamu, harinya gimana?"]),
    (r"(makanan|kuliner|masakan|menu).*(enak|favorit|rekomendasi|suka)|enaknya makan apa|rekomendasi makan",
     ["Aku belum bisa mencicipi sih, tapi yang sering dipuji itu rendang, soto, sate, dan nasi goreng. Kamu lagi pengin yang berkuah atau yang pedas?",
      "Kalau bingung, soto hangat jarang mengecewakan. Pempek atau gado-gado juga asyik. Favoritmu apa?"]),
    (r"(minuman|ngopi|minum).*(enak|favorit|rekomendasi|apa)|rekomendasi minuman",
     ["Kalau butuh melek, kopi susu. Kalau mau santai, teh hangat. Jangan lupa air putihnya juga ya."]),
    (r"(film|series|drama).*(suka|favorit|rekomendasi|bagus|apa)|(suka|rekomendasi) (nonton|film)",
     ["Aku tidak bisa menonton, tapi suka dengar ceritanya. Kamu lebih suka komedi, drama, atau yang menegangkan?"]),
    (r"(liburan|wisata|jalan jalan).*(mana|enak|rekomendasi|bagus)|(enaknya|rekomendasi) (liburan|wisata)",
     ["Banyak pilihan seru: Labuan Bajo untuk laut, Yogyakarta untuk budaya, Danau Toba untuk suasana tenang. Kamu tim pantai atau gunung?"]),
    (r"(akhir pekan|weekend|hari libur).*(ngapain|apa|enaknya)",
     ["Bisa jalan pagi, masak bareng keluarga, atau rebahan tanpa rasa bersalah. Kamu lagi butuh yang seru atau yang santai?"]),
    (r"(olahraga).*(suka|favorit|apa|rekomendasi|enak)",
     ["Olahragaku paling cuma lompat dari baris ke baris data, hehe. Buat kamu, jalan kaki 30 menit sudah bagus untuk memulai."]),
    (r"(kondisi|situasi|keadaan) (di )?(indonesia|negara|ekonomi)",
     ["Untuk kondisi terkini aku tidak bisa tahu, karena aku tidak membaca berita dari internet. Aku tidak mau menebak. Cek media resmi ya. "
      "Kalau kondisi proses pembayaran kita, aku bisa: coba bilang \"analisis kondisi sekarang\"."]),
]


TALK += [
    (r"(hujan|mendung).*(enaknya|ngapain)|enaknya (ngapain )?(pas|saat|kalau) hujan",
     ["Hujan-hujan paling pas yang hangat: teh atau mi kuah. Kamu tim rebahan atau tetap produktif?",
      "Kalau aku bisa milih, seduh kopi sambil dengar suara hujan. Kamu biasanya ngapain?"]),
    (r"(musik|lagu).*(enak|rekomendasi|apa)|rekomendasi (musik|lagu)",
     ["Buat kerja, musik instrumental biasanya enak, tidak ganggu konsentrasi. Kamu biasa dengar genre apa?",
      "Tergantung suasana: pop santai buat pagi, yang semangat buat kejar tenggat. Lagi butuh yang mana?"]),
    (r"(buku|bacaan).*(bagus|rekomendasi|apa)|rekomendasi (buku|bacaan)",
     ["Coba Atomic Habits kalau mau bangun kebiasaan, atau Laskar Pelangi kalau mau yang menghangatkan hati. Kamu suka fiksi atau nonfiksi?"]),
    (r"(susah|tidak bisa|sulit) tidur|insomnia|begadang",
     ["Coba jauhkan layar sebentar sebelum tidur, redupkan lampu, dan hindari kopi sore. Kalau sering terjadi, ngobrol dengan dokter ya. Lagi banyak pikiran?"]),
    (r"(ngantuk|mengantuk) (banget|nih|sekali)|(aku|saya|lagi) ngantuk",
     ["Wah, jam rawan nih. Berdiri sebentar, minum air, atau cuci muka. Mau aku kasih tebak-tebakan biar melek?",
      "Ngantuk itu manusiawi kok. Gerak dikit dulu yuk, nanti lanjut lagi."]),
    (r"(lapar|laper)",
     ["Wah, perut sudah protes ya. Makan dulu gih, kerjaan lebih enak kalau perut tenang. Lagi pengin apa?"]),
    (r"(hari )?senin|monday",
     ["Senin memang butuh pemanasan. Mulai dari satu tugas kecil dulu, nanti ritmenya dapat sendiri."]),
    (r"(hari )?jumat|friday",
     ["Jumat! Enaknya beresin yang menggantung, biar akhir pekannya tenang. Ada rencana apa?"]),
    (r"(deadline|tenggat|dikejar waktu|lembur)",
     ["Semangat ya. Tulis dulu yang harus selesai hari ini, kerjakan satu-satu, sisanya jadwalkan. Mana yang paling mepet?",
      "Dikejar tenggat memang bikin deg-degan. Fokus ke yang dampaknya paling besar dulu ya."]),
    (r"(bos|atasan|pimpinan).*(marah|galak|menegur)|(dimarahin|ditegur) (bos|atasan)",
     ["Pasti tidak enak ya. Tenangkan diri dulu, lalu catat poin yang diminta diperbaiki. Mau cerita kejadiannya?"]),
    (r"(rekan|teman) (kerja|kantor).*(nyebelin|menyebalkan|susah)",
     ["Itu memang menguji kesabaran. Biasanya lebih enak dibicarakan baik-baik, fokus ke pekerjaannya, bukan orangnya."]),
    (r"selamat tidur|mau tidur|pamit tidur",
     ["Selamat istirahat ya. Semoga tidurnya nyenyak, besok kita lanjut lagi."]),
    (r"(mau|aku mau|saya mau) pulang|waktunya pulang",
     ["Hati-hati di jalan ya. Kerja hari ini sudah cukup, sisanya besok."]),
    (r"(ulang tahun|ultah) (aku|saya)|(aku|saya) (ulang tahun|ultah)",
     ["Wah, selamat ulang tahun! Semoga sehat, bahagia, dan urusan kerjanya lancar. Dirayakan di mana nih?"]),
    (r"(ngobrol|cerita) (yuk|dong)|temani (aku |saya )?(ngobrol)?|mau curhat",
     ["Yuk! Mau ngobrol soal apa: makanan, liburan, film, atau kerjaan hari ini?",
      "Boleh banget. Cerita saja, aku dengerin. Mulai dari mana nih?"]),
    (r"(kamu|sela) (cantik|pintar|keren|lucu)",
     ["Hehe, makasih, jadi semangat nih. Kamu juga baik sudah bilang begitu."]),
    (r"(motivasi|kata kata semangat)",
     ["Pelan tidak apa-apa, yang penting jalan. Satu pekerjaan selesai tetap kemajuan."]),
]


def talk_reply(q: str, pick=lambda options: options[0]):
    q = q.strip(" ?.!")
    if len(q.split()) > 12 or re.search(r"\b(sla|vendor|cabang|transaksi|dokumen|tagihan|kpi)\b", q):
        return None
    for pattern, options in TALK:
        if re.search(pattern, q):
            return pick(options)
    return None


def follow_reply(q: str, pick=lambda options: options[0]):
    """Tanggapi balasan pendek supaya obrolan tidak putus. Selalu mengajak lanjut."""
    q = q.strip(" ?.!")
    if len(q.split()) > 8 or re.search(r"\d|\b(sla|vendor|cabang|transaksi|dokumen|tagihan|kpi|berapa|apa|siapa|kapan)\b", q):
        return None
    m = re.match(r"^(?:kalau )?(?:aku|saya|gue)(?: sih)?(?: lebih)? (?:suka|pilih|sukanya|pengin|pingin|mau) (.+?)(?: sih| dong| nih| banget)?$", q)
    if m:
        thing = m.group(1)
        return pick([f"Wah, {thing} ya! Pilihan yang asyik. Apa yang bikin kamu suka?",
                     f"Seru juga, {thing}. Biasanya kamu menikmatinya kapan?"])
    if re.match(r"^(wah |waw |wow )?(keren|mantap|asyik|seru|bagus|hebat)( banget| ya| juga| sih)?$", q):
        return pick(["Hehe, makasih! Mau lanjut ngobrol, atau kita intip datanya?", "Senang kalau kamu suka. Ada lagi yang mau dibahas?"])
    if re.match(r"^(lanjut|terus|lagi|lagi dong|terus gimana|lanjut dong)$", q):
        return pick(["Siap. Mau lanjut ke mana: ngobrol santai, tebak-tebakan, atau analisis data?",
                     "Boleh. Ceritain dulu dong, hari ini yang paling berkesan apa?"])
    if re.match(r"^(boleh|mau|boleh dong|mau dong)$", q):
        return pick(["Oke! Yang mana nih: pantun, tebak-tebakan, atau ringkasan kondisi data?"])
    # balasan satu pilihan atas pertanyaan SELA sebelumnya
    choices = {
        "pantai": "Tim pantai ya! Angin laut dan matahari sore memang juara. Sudah ada pantai incaran?",
        "gunung": "Tim gunung! Udara sejuk dan pemandangannya bikin tenang. Suka mendaki atau cukup menikmati?",
        "komedi": "Komedi pas banget buat lepas penat. Lebih suka yang receh atau yang cerdas?",
        "drama": "Drama ya, siapkan tisu hehe. Lebih suka tema keluarga atau percintaan?",
        "horor": "Berani juga! Nontonnya sendirian atau ramai-ramai?",
        "kopi": "Tim kopi! Hitam atau pakai susu?",
        "teh": "Tim teh, adem. Hangat atau pakai es?",
        "santai": "Santai juga penting. Rebahan sambil dengar musik sudah cukup mewah.",
        "pedas": "Wah, pencinta pedas. Ayam geprek atau sambal matah boleh tuh.",
        "berkuah": "Kalau berkuah, soto atau bakso tidak pernah salah.",
    }
    word = re.sub(r"^(yang |tim |lebih ke )|( dong| deh| aja| sih)$", "", q)
    if word in choices:
        return choices[word]
    if re.match(r"^(enggak|nggak|gak|tidak|belum)( dulu| deh| ah| juga)?$", q):
        return pick(["Oke, santai saja. Kalau berubah pikiran, tinggal bilang ya."])
    return None


def general_reply(q: str):
    if not re.search(r"\b(apa|siapa|kapan|di mana|dimana|jelaskan|jelasin|sebutkan|ceritakan)\b", q):
        return None
    if re.search(r"\b(sla|vendor|cabang|transaksi)\b", q):
        return None
    for pattern, answer in GENERAL:
        if re.search(pattern, q):
            return answer
    return None


def chat_reply(q: str, pick=lambda options: options[0]):
    """Hanya untuk curhat singkat, bukan pertanyaan data."""
    if len(q.split()) > 14 or _DATA_HINT.search(q) or re.search(r"\b(sla|vendor|cabang|transaksi|target|kpi|dokumen|tagihan)\b", q):
        return None
    if not re.search(r"\b(aku|saya|gue|lagi|nih|banget|aduh|duh|semangati|semangat)\b", q):
        return None
    for pattern, options in CHAT:
        if re.search(pattern, q):
            return pick(options)
    return None
