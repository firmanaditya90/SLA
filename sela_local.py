# -*- coding: utf-8 -*-
"""
SELA Local — otak lokal cerdas SELA (tanpa API AI, tanpa internet ke pihak lain).

Dua kemampuan utama:
  1. Persona & obrolan: memperkenalkan diri, menyapa sesuai waktu, menanggapi
     "sudah makan belum?", curhat ringan, lelucon, pantun, tebak-tebakan, kalkulator,
     tanggal/hari, istilah di aplikasi, dan mengingat nama serta gaya bicara pengguna.
  2. Analisis data: mencari vendor/cabang, jenis transaksi, nomor permohonan, bulan/tahun
     langsung dari seluruh Excel, lalu menghitung peringkat, persentase di atas ambang,
     median, tren, perbandingan, dan KPI. Pertanyaan lanjutan ("kalau 2024?") nyambung.

Modul ini hanya memakai angka hasil hitung pandas. Bila tidak yakin, SELA berterus terang.
"""
from __future__ import annotations

import ast
import math
import operator
import random
import re
from datetime import datetime, timedelta, timezone

import pandas as pd

try:
    import sela_brain as sb
except Exception:  # pragma: no cover
    sb = None
try:
    import sela_knowledge as sk
except Exception:  # pragma: no cover - tanpa modul ini SELA tetap berjalan seperti biasa
    sk = None
try:
    import sela_insight as si
except Exception:  # pragma: no cover
    si = None
try:
    import sela_think as st_think
except Exception:  # pragma: no cover
    st_think = None
try:
    import sela_weather as sw
except Exception:  # pragma: no cover
    sw = None

WIB = timezone(timedelta(hours=7))
STAGES = ("FUNGSIONAL", "VENDOR", "KEUANGAN", "PERBENDAHARAAN", "TOTAL WAKTU")
STAGE_LABEL = {"FUNGSIONAL": "Fungsional", "VENDOR": "Vendor", "KEUANGAN": "Keuangan",
               "PERBENDAHARAAN": "Perbendaharaan", "TOTAL WAKTU": "total"}
MONTH_NAMES = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
               "Agustus", "September", "Oktober", "November", "Desember"]
DAY_NAMES = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
MONTH_LOOKUP = {
    "januari": 1, "jan": 1, "februari": 2, "feb": 2, "maret": 3, "mar": 3, "april": 4, "apr": 4,
    "mei": 5, "juni": 6, "jun": 6, "juli": 7, "jul": 7, "agustus": 8, "agu": 8, "agt": 8, "agus": 8,
    "september": 9, "sep": 9, "sept": 9, "oktober": 10, "okt": 10, "november": 11, "nov": 11,
    "desember": 12, "des": 12,
}


# ---------------------------------------------------------------------------
# Utilitas teks
# ---------------------------------------------------------------------------
SLANG = {
    "gak": "tidak", "ga": "tidak", "nggak": "tidak", "ngga": "tidak", "enggak": "tidak", "gk": "tidak",
    "udah": "sudah", "udh": "sudah", "sdh": "sudah", "dah": "sudah", "belom": "belum", "blm": "belum",
    "gimana": "bagaimana", "gmn": "bagaimana", "gmana": "bagaimana", "bgmn": "bagaimana",
    "kmu": "kamu", "km": "kamu", "lu": "kamu", "lo": "kamu", "elu": "kamu", "anda": "kamu",
    "gue": "aku", "gw": "aku", "saya": "aku", "ak": "aku",
    "yg": "yang", "dgn": "dengan", "utk": "untuk", "tdk": "tidak", "krn": "karena", "karna": "karena",
    "bsa": "bisa", "bs": "bisa", "bkn": "bukan", "sy": "aku", "jg": "juga", "aja": "saja", "doang": "saja",
    "trs": "terus", "trus": "terus", "kalo": "kalau", "klo": "kalau", "klu": "kalau", "emg": "memang",
    "makasih": "terima kasih", "makasi": "terima kasih", "thanks": "terima kasih", "thx": "terima kasih",
    "tengkyu": "terima kasih", "trims": "terima kasih", "tq": "terima kasih", "mksh": "terima kasih",
    "pagi2": "pagi", "hai2": "hai", "hy": "hai", "hi": "hai", "hello": "halo", "hallo": "halo", "helo": "halo",
    "plis": "tolong", "pls": "tolong", "please": "tolong", "bro": "", "sis": "", "kak": "", "mas": "", "mbak": "",
    "mba": "", "bu": "", "pak": "", "bang": "",
    "bnyk": "banyak", "brp": "berapa", "brapa": "berapa", "berapaan": "berapa", "tgl": "tanggal",
    "sla": "sla", "sbg": "sebagai", "dr": "dari", "dlm": "dalam", "sm": "sama", "tp": "tapi", "tapi": "tapi",
    "lg": "lagi", "lgi": "lagi", "skrg": "sekarang", "skrang": "sekarang", "bgt": "banget", "bngt": "banget",
}
CASUAL_MARKERS = re.compile(r"\b(aku|gue|gw|kamu|lu|lo|dong|nih|sih|deh|yuk|ya|kok|banget|bro|sis|wkwk\w*|haha\w*|hehe\w*)\b")


def _n(text: str) -> str:
    """Normalisasi: huruf kecil, tanda baca dibuang, bahasa gaul dibakukan."""
    t = str(text or "").lower()
    t = t.replace("&", " dan ")
    t = re.sub(r"(.)\1{2,}", r"\1\1", t)  # "halooooo" -> "haloo"
    t = re.sub(r"[^0-9a-zà-ÿ/%+\-*.,:]+", " ", t)
    t = re.sub(r"(?<=[a-z])[.,:](?=\s|$)", " ", t)
    words = []
    for w in t.split():
        w = w.strip(".,:")
        words.append(SLANG.get(w, w))
    t = " ".join(x for x in words if x != "")
    t = re.sub(r"\bhaloo+\b", "halo", t)
    t = re.sub(r"\bhaii+\b", "hai", t)
    return re.sub(r"\s+", " ", t).strip()


def _has(q: str, *patterns: str) -> bool:
    return any(re.search(p, q) for p in patterns)


def _fmt_int(n) -> str:
    try:
        return f"{int(round(float(n))):,}".replace(",", ".")
    except Exception:
        return "-"


def _fmt_num(x, digits=2) -> str:
    try:
        s = f"{float(x):,.{digits}f}"
    except Exception:
        return "-"
    s = s.replace(",", "§").replace(".", ",").replace("§", ".")
    if "," in s:
        s = s.rstrip("0").rstrip(",")
    return s


def _d(days) -> str:
    return sb.fmt_days(days) if sb else str(days)


def _ds(sec) -> str:
    """detik -> teks durasi lengkap."""
    try:
        if sec is None or (isinstance(sec, float) and math.isnan(sec)):
            return "-"
        return _d(float(sec) / 86400.0)
    except Exception:
        return "-"


def _pick(state: dict, key: str, options: list):
    """Pilih variasi jawaban tanpa mengulang pilihan terakhir."""
    if not options:
        return ""
    used = state.setdefault("_used", {})
    last = used.get(key)
    choices = [i for i in range(len(options)) if i != last] or list(range(len(options)))
    i = random.choice(choices)
    used[key] = i
    return options[i]


def _draw(state: dict, key: str, pool: list):
    """Ambil acak tanpa mengulang sebelum semua item pernah keluar (kantong acak)."""
    bags = state.setdefault("_bags", {})
    bag = bags.get(key)
    if not bag:
        bag = list(range(len(pool)))
        random.shuffle(bag)
        last = state.get("_used", {}).get("bag_" + key)
        if len(bag) > 1 and bag[-1] == last:
            bag[0], bag[-1] = bag[-1], bag[0]
        bags[key] = bag
    i = bag.pop()
    state.setdefault("_used", {})["bag_" + key] = i
    return pool[i]


def _pantun_for(q: str, state: dict) -> str:
    hits = []
    for tags, text in PANTUN_DB:
        words = tags.split()
        if any(re.search(r"\b" + re.escape(w), q) for w in words):
            hits.append(text)
    pool = hits if hits else PANTUN
    text = _draw(state, "pantun_topic" if hits else "pantun", pool)
    if random.random() < .5:
        text += "\n\n" + random.choice(["Hehe, kurang gokil? Sebut topiknya, misalnya " + PANTUN_TOPIC_HINT + ".",
                                         "Mau lagi? Bilang saja \"lagi\", atau sebut topiknya: " + PANTUN_TOPIC_HINT + "."])
    return text


def _daypart(now: datetime) -> str:
    h = now.hour
    if 4 <= h < 11:
        return "pagi"
    if 11 <= h < 15:
        return "siang"
    if 15 <= h < 18:
        return "sore"
    return "malam"


def _casualize(text: str, state: dict) -> str:
    """Bila pengguna berbicara santai (aku/kamu), SELA ikut santai."""
    if not state.get("casual"):
        return text
    text = re.sub(r"\bAnda\b", "kamu", text)
    text = re.sub(r"(^|[.!?]\s+|\n)kamu\b", lambda m: m.group(1) + "Kamu", text)
    text = re.sub(r"\bsaya\b", "aku", text)
    text = re.sub(r"\bSaya\b", "Aku", text)
    return text


# ---------------------------------------------------------------------------
# Konten persona
# ---------------------------------------------------------------------------
JOKES = [
    "Kenapa dokumen SPM tidak pernah ikut lomba lari? Soalnya tiap sampai di meja verifikasi, dia disuruh berhenti dulu untuk dicek. Hehe.",
    "Apa bedanya SLA dan mantan? SLA masih bisa diukur dan diperbaiki, kalau mantan cukup dikenang saja.",
    "Kenapa kalkulator selalu tenang? Karena semua masalah hitungan sudah ada jawabannya. Masalah lain, ya, tetap perlu kopi.",
    "Kata kapal feri ke dermaga: aku bolak-balik terus, tapi yang penting selalu ada yang menunggu di ujung. Mirip notifikasi persetujuan.",
    "Kenapa spreadsheet suka ikut rapat? Karena dia paling jago membuat semua orang terlihat punya banyak kolom pemikiran.",
    "Ada yang bilang kerja itu soal prioritas. Makanya saya prioritaskan kopi dulu, baru data. Sayangnya saya tidak punya mulut untuk menyeruput.",
    "Kenapa angka 0 tidak pernah diundang ke pesta? Karena kehadirannya tidak dianggap. Tapi kalau di belakang angka lain, mendadak jadi penting.",
    "Dokumen revisi itu seperti boomerang: dilempar dengan penuh harapan, kembalinya selalu tepat waktu.",
    "Kenapa semut tidak pernah sakit? Karena dia selalu minum semut-vitamin. Maaf ya, jokes bapak-bapak.",
    "Apa yang selalu naik tapi tidak pernah turun? Umur. Dan jumlah email yang belum dibaca.",
    "Kata Excel ke Word: kamu kok santai banget? Word jawab: ya karena aku tidak pernah ditanya 'rumusnya mana?'.",
    "Rapat yang katanya cuma lima menit itu seperti diskon 'sisa satu hari': kelihatannya singkat, ujung-ujungnya lama.",
    "Orang bilang waktu adalah uang. Tapi kok gajian cepat habis, sedangkan jam kerja terasa lama? Mungkin kursnya lagi jelek.",
    "Kenapa pensil tidak pernah ikut rapat? Karena kalau salah, dia bisa dihapus. Kita yang kena revisi.",
    "Saya pernah mencoba diet data: kurangi kolom, tambah filter. Hasilnya, laporan tetap berat tapi lebih rapi.",
    "Mengapa laptop suka tiba-tiba update saat kita buru-buru? Karena dia ingin ikut merasakan deadline.",
    "Ada tiga hal yang selalu terjadi saat dikejar tenggat: kopi habis, wifi lemot, dan file yang tadi baik-baik saja jadi tidak bisa dibuka.",
    "Kalau semut kerja lembur, apa yang dia bilang? 'Aduh, gula gajinya belum cair'.",
    "Kenapa angka tujuh tidak mau jadi laporan? Karena dia takut dibilang 'sembilan, eh salah ketik'.",
    "Tahukah kamu kenapa kucing tidak pernah jadi auditor? Karena dia terlalu suka menjatuhkan barang dari meja, bukan menelitinya.",
    "Kata kalender: tanggal merah itu seperti sinyal kuat, kelihatan indah tapi cepat hilang.",
    "Saya tidak takut hari Senin. Saya hanya sedikit trauma dengan notifikasinya.",
    "Ada yang tanya apa bedanya jam lima sore dan jam delapan pagi. Jawabannya: yang satu bikin semangat pulang, yang lain bikin semangat tidur lagi.",
    "Kenapa mouse selalu ketakutan? Karena di dekatnya ada 'kucing', kabelnya digigit, dan kliknya dimarahi.",
    "Orang sabar disayang Tuhan. Orang yang menunggu loading juga disayang, karena Tuhan tahu itu ujian berat.",
]
# (kata_kunci_topik, pantun) — rima a-b-a-b, nada jenaka
PANTUN_DB = [
    ("kopi pagi ngantuk", "Pergi ke pasar membeli pepaya,\nPulangnya mampir ke warung kopi.\nKalau belum ngopi rasanya hampa,\nMata melek tapi nyawa belum kembali."),
    ("lembur malam kerja", "Burung hantu hinggap di dahan,\nMatanya melek sampai pagi.\nAku lembur tak ada kawan,\nDitemani Excel yang tak mau pergi."),
    ("gaji gajian uang tanggal", "Tanggal muda beli sepatu,\nTanggal tua makan mi rebus.\nGajian cair hati pun rindu,\nTiga hari saldo langsung tergerus."),
    ("mantan cinta galau", "Makan bakso tambah sambal,\nPedasnya bikin telinga berasap.\nMantan lewat pura-pura kenal,\nSenyum manis seketika lenyap."),
    ("sla dokumen kapal feri target", "Kapal berlayar, ombak tenang,\nCamar terbang di langit biru.\nDokumen beres, hati senang,\nSLA cepat, bos tersipu malu."),
    ("revisi koreksi kerja dokumen", "Burung camar terbang bebas,\nHinggap sebentar di tiang kapal.\nRevisi datang tak kenal batas,\nDan naskah itu belum juga final."),
    ("makan lapar siang", "Siang-siang makan soto ayam,\nPakai kerupuk, kuahnya panas.\nPerut keroncongan tak bisa diam,\nKonsentrasi hilang tak berbekas."),
    ("hujan cuaca banjir", "Hujan turun membasahi jalan,\nGenangan air setinggi mata kaki.\nBerangkat kerja penuh perjuangan,\nSampai kantor sepatu jadi akuarium mini."),
    ("kucing hewan", "Kucing oren tidur di kursi,\nMimpinya ikan sebesar paus.\nAku kerja tak kenal henti,\nDia santai, aku yang kurus."),
    ("gebetan naksir gombal cinta", "Gebetan lewat jantung berdegup,\nSenyumnya manis semanis madu.\nMau menyapa lidah malah kuncup,\nAkhirnya cuma diam dan malu."),
    ("senin bos tugas", "Hari Senin mata masih sayu,\nKopi pahit jadi penyelamat.\nBos datang bawa tugas baru,\nSemangat pun mendadak sekarat."),
    ("wifi internet lemot error", "Wifi lemot hatiku remuk,\nLoading muter bagai gasing.\nKutunggu-tunggu sampai ngantuk,\nAkhirnya error, kepala pusing."),
    ("rapat meeting", "Katanya rapat cuma sejam,\nNyatanya sampai petang menjelang.\nPerut lapar mata pun kelam,\nNotulen kosong, hanya ingin pulang."),
    ("printer mesin macet", "Printer macet saat dibutuhkan,\nKertas nyangkut di dalam mesin.\nDibujuk-bujuk tak ada tanggapan,\nAkhirnya pasrah panggil Pak Amin."),
    ("mager bangun alarm tidur", "Alarm bunyi kutekan lagi,\nKasur empuk bagai awan.\nLima menit jadi sejam sendiri,\nBangun-bangun sudah kesiangan."),
    ("sela kenalan asisten", "Namaku Sela, asisten maya,\nTinggal di dalam layar kaca.\nMau tanya SLA? Silakan saja,\nKujawab cepat penuh data."),
    ("nasihat ilmu belajar", "Pergi ke pasar membeli tebu,\nDimakan manis sambil duduk.\nJangan malas menuntut ilmu,\nSupaya hidup tidak terpuruk."),
    ("semangat nasihat sabar", "Padi menguning di tengah sawah,\nBurung pipit terbang berkawan.\nKerja keras jangan menyerah,\nHasil manis butuh kesabaran."),
]
PANTUN_TOPIC_HINT = "kopi, lembur, gajian, mantan, SLA, revisi, hujan, kucing, rapat, atau wifi lemot"
PANTUN = [p for _, p in PANTUN_DB]
RIDDLES = [
    ("Apa yang makin dicuci makin kotor?", ["air"], "Air. Makin banyak dipakai mencuci, makin kotor dia."),
    ("Apa yang punya leher tapi tidak punya kepala?", ["botol"], "Botol."),
    ("Apa yang selalu naik tapi tidak pernah turun?", ["umur", "usia"], "Umur."),
    ("Apa yang punya banyak tuts atau kunci, tapi tidak bisa membuka pintu?", ["piano", "keyboard"], "Piano."),
    ("Aku punya kota tapi tidak ada rumah, punya sungai tapi tidak ada air. Apakah aku?", ["peta"], "Peta."),
    ("Apa yang basah ketika dipakai mengeringkan?", ["handuk"], "Handuk."),
    ("Semakin banyak kamu ambil, semakin banyak yang kamu tinggalkan. Apa itu?", ["jejak", "langkah"], "Jejak langkah."),
    ("Apa yang bisa pecah tanpa pernah dijatuhkan atau dipukul?", ["janji"], "Janji."),
]
FACTS = [
    "Madu yang disimpan dengan baik hampir tidak pernah basi. Bahkan madu berusia ribuan tahun yang ditemukan para arkeolog masih layak dimakan.",
    "Gurita punya tiga jantung. Dua memompa darah ke insang, satu ke seluruh tubuh.",
    "Secara botani, pisang termasuk buah beri, sedangkan stroberi bukan.",
    "Indonesia adalah negara kepulauan terbesar di dunia, dengan belasan ribu pulau.",
    "Jantung udang ada di bagian kepalanya.",
    "Di Venus, satu hari lebih panjang daripada satu tahunnya.",
    "Komodo hanya ditemukan secara alami di Indonesia, terutama di sekitar Pulau Komodo dan pulau-pulau di sekitarnya.",
    "Selat Sunda memisahkan Pulau Jawa dan Sumatra, dan lintasan Merak–Bakauheni adalah salah satu penyeberangan tersibuk di Indonesia.",
    "Sekitar tiga perempat otak manusia terdiri dari air, jadi minum cukup air memang membantu fokus.",
]
QUOTES = [
    "Kemajuan kecil setiap hari tetap kemajuan. Satu dokumen yang selesai hari ini adalah satu langkah lebih dekat ke target.",
    "Kapal besar pun berlayar dengan tenang karena nakhodanya sabar dan konsisten.",
    "Yang rapi hari ini akan menyelamatkan kita besok. Terima kasih sudah teliti.",
    "Tidak semua hari harus luar biasa. Cukup selesaikan yang penting, istirahat, lalu ulangi.",
    "Target besar dikerjakan dengan langkah-langkah kecil yang konsisten.",
]

GLOSSARY = [
    (r"\bsla\b", "SLA singkatan dari Service Level Agreement. Di aplikasi ini artinya lama waktu proses sebuah permohonan pembayaran, dari masuk sampai selesai, diukur pada setiap tahapnya."),
    (r"\bspm\b|nomor permohonan|no permohonan", "SPM biasanya singkatan dari Surat Perintah Membayar. Di data ini, nomor permohonan adalah identitas unik setiap permohonan pembayaran yang diproses, misalnya 1000104/110/SPM/ASDP/22."),
    (r"\bfungsional\b", "Fungsional adalah tahap proses di unit fungsional, yaitu lama waktu permohonan berada di tahap tersebut sebelum lanjut ke tahap berikutnya."),
    (r"tahap(an)? vendor|proses vendor|sla vendor", "Tahap Vendor menghitung lama waktu permohonan yang berada di sisi vendor, misalnya menunggu kelengkapan atau tindak lanjut vendor. Tidak semua jenis transaksi punya tahap ini."),
    (r"\bkeuangan\b", "Keuangan adalah tahap verifikasi oleh bagian keuangan. Rata-rata tahap inilah yang dibandingkan dengan Target KPI Verifikasi Dokumen di tab Overview."),
    (r"perbendaharaan", "Perbendaharaan adalah tahap pembayaran oleh bagian perbendaharaan, setelah verifikasi selesai."),
    (r"total waktu|waktu total", "Total Waktu adalah lama proses keseluruhan permohonan, dari awal sampai selesai. Angka ini yang saya pakai sebagai SLA total."),
    (r"bottleneck", "Bottleneck adalah tahap yang paling memakan waktu sehingga menahan kecepatan keseluruhan proses. Di SELA, bottleneck dihitung dari tahap dengan rata-rata durasi terpanjang."),
    (r"\bkpi\b|target kpi", "KPI di aplikasi ini adalah Target KPI Verifikasi Dokumen, yang diatur admin dalam hari. Rata-rata durasi tahap Keuangan dibandingkan dengan target tersebut untuk menentukan ON TARGET atau NOT ON TARGET."),
    (r"\bmedian\b", "Median adalah nilai tengah. Separuh transaksi lebih cepat dari median, separuh lagi lebih lambat. Median lebih tahan terhadap beberapa transaksi yang sangat lama, dibanding rata-rata."),
    (r"rata rata|rata2|\bmean\b", "Rata-rata dihitung dengan menjumlahkan semua durasi lalu membaginya dengan jumlah transaksi. Beberapa transaksi yang sangat lama bisa menaikkannya, makanya saya sering menyebut median juga."),
    (r"pettyfund|petty fund|kasbon|reimburse", "Pettyfund adalah dana kas kecil untuk pengeluaran operasional harian. Kasbon adalah pengajuan uang muka dari dana tersebut, sedangkan Reimburse adalah penggantian biaya yang sudah lebih dulu dikeluarkan."),
    (r"payment ap|\bap\b|pr po|non pr po", "AP adalah Accounts Payable atau hutang usaha. PR adalah Purchase Requisition dan PO adalah Purchase Order. Payment AP PR PO berarti pembayaran yang berasal dari proses PR dan PO, sedangkan Non PR PO untuk pembayaran tanpa keduanya."),
    (r"kas negara", "Payment Kas Negara adalah pembayaran ke kas negara, di data ini dibedakan menjadi pajak dan non pajak."),
    (r"\bpuk\b", "PUK adalah salah satu jenis transaksi di data ini. Maaf, singkatan lengkapnya tidak tercantum di data yang saya baca."),
    (r"gm cabang|cabang", "GM Cabang adalah unit cabang. Di aplikasi ini, SLA cabang dihitung dari tahap Fungsional, sama seperti di Tab Vendor."),
    (r"growth|pertumbuhan", "Growth di SELA membandingkan jumlah transaksi periode terakhir dengan periode sebelumnya. Perlu hati-hati karena periode terakhir bisa saja belum lengkap datanya."),
]

CAPABILITIES = (
    "Saya bisa membantu hal-hal berikut:\n"
    "- Membaca data SLA: jumlah transaksi, rata-rata dan median durasi, per tahap, per bulan atau tahun.\n"
    "- Mencari vendor, cabang, jenis transaksi, atau nomor permohonan tertentu.\n"
    "- Membuat peringkat (paling lambat, tercepat, terbanyak) dan menghitung persentase transaksi di atas ambang, misalnya lebih dari 14 hari.\n"
    "- Membandingkan periode, vendor, atau cabang, dan menjelaskan tren.\n"
    "- Mengecek capaian Target KPI, menyiapkan grafik, tabel, poster, dan Briefing BOD.\n"
    "- Menjelaskan istilah, menghitung angka, memberi tahu tanggal dan hari, serta menemani ngobrol, termasuk lelucon dan pantun.\n"
    "Coba tanya, misalnya: \"gimana kinerja GM Cabang Ternate tahun ini?\" atau \"berapa persen transaksi 2025 yang lebih dari 14 hari?\"."
)


# ---------------------------------------------------------------------------
# Kalkulator aman
# ---------------------------------------------------------------------------
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos,
        ast.FloorDiv: operator.floordiv}


def _safe_eval(expr: str):
    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            a, b = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Pow) and (abs(b) > 100 or abs(a) > 1e9):
                raise ValueError("pangkat terlalu besar")
            return _OPS[type(node.op)](a, b)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.operand))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sqrt" and len(node.args) == 1:
            return math.sqrt(ev(node.args[0]))
        raise ValueError("ekspresi tidak didukung")
    return ev(ast.parse(expr, mode="eval"))


def _num_token(tok: str) -> str:
    tok = tok.strip()
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", tok):
        return tok.replace(".", "").replace(",", ".")
    if re.fullmatch(r"\d+,\d+", tok):
        return tok.replace(",", ".")
    return tok


def calculate(question: str):
    """Kembalikan (ekspresi, hasil) bila pertanyaan berupa hitungan sederhana, selain itu None."""
    q = str(question or "").lower()
    q = q.replace("×", "*").replace("÷", "/").replace("−", "-")
    word_map = [
        (r"\bditambah\b|\btambah\b|\bplus\b", " + "), (r"\bdikurangi\b|\bkurang\b|\bmin(us)?\b(?=\s*\d)", " - "),
        (r"\bdikali\b|\bkali\b|\bdikalikan\b", " * "), (r"\bdibagi\b|\bbagi\b", " / "),
        (r"\bpangkat\b", " ** "), (r"\bmodulo\b", " % "),
    ]
    pct = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:%|persen)\s*(?:dari|of)\s*(rp\.?\s*)?([\d.,]+)", q)
    if pct:
        a = float(_num_token(pct.group(1)).replace(",", "."))
        b = float(_num_token(pct.group(3)))
        return f"{pct.group(1)}% dari {pct.group(3)}", a / 100.0 * b
    half = re.search(r"(setengah|sepertiga|seperempat|dua pertiga|tiga perempat)\s+(?:dari\s+)?(rp\.?\s*)?([\d.,]+)", q)
    if half:
        frac = {"setengah": 0.5, "sepertiga": 1 / 3, "seperempat": 0.25, "dua pertiga": 2 / 3, "tiga perempat": 0.75}[half.group(1)]
        return f"{half.group(1)} dari {half.group(3)}", frac * float(_num_token(half.group(3)))
    root = re.search(r"akar(?:\s+kuadrat)?(?:\s+dari)?\s+(\d+(?:[.,]\d+)?)", q)
    if root:
        v = float(_num_token(root.group(1)).replace(",", "."))
        return f"akar {root.group(1)}", math.sqrt(v)
    work = q
    for pat, rep in word_map:
        work = re.sub(pat, rep, work)
    work = re.sub(r"(?<=\d)\s*x\s*(?=\d)", " * ", work)
    work = re.sub(r"(?<=\d)\s*:\s*(?=\d)", " / ", work)
    if not re.search(r"\d\s*[-+*/%]\s*\d|\d\s*\*\*\s*\d", work):
        return None
    if re.search(r"\b(19|20)\d{2}\b", work) and re.search(r"[a-z]{4,}", re.sub(r"(berapa|hasil|hitung|tolong|dong|ya)", "", work)) and \
            re.search(r"transaksi|sla|vendor|bulan|tahun|periode|cabang|tanggal", work):
        return None  # kemungkinan pertanyaan data, bukan hitungan
    expr_chars = re.findall(r"[\d.,]+|\*\*|[-+*/%()]", work)
    if len(expr_chars) < 3:
        return None
    expr = " ".join(_num_token(t) if re.match(r"[\d.,]+$", t) else t for t in expr_chars)
    try:
        return expr, _safe_eval(expr)
    except Exception:
        return None


def _fmt_result(v) -> str:
    if isinstance(v, float) and abs(v - round(v)) < 1e-9:
        v = int(round(v))
    if isinstance(v, int):
        return _fmt_int(v)
    return _fmt_num(v, 4)


# ---------------------------------------------------------------------------
# Tanggal & waktu
# ---------------------------------------------------------------------------
def _parse_date(q: str, now: datetime):
    m = re.search(r"(\d{1,2})\s+(" + "|".join(MONTH_LOOKUP) + r")(?:\s+(\d{4}))?", q)
    if not m:
        return None
    day, mon = int(m.group(1)), MONTH_LOOKUP[m.group(2)]
    year = int(m.group(3)) if m.group(3) else None
    try:
        if year is None:
            year = now.year
            cand = datetime(year, mon, day)
            if cand.date() < now.date():
                cand = datetime(year + 1, mon, day)
            return cand
        return datetime(year, mon, day)
    except ValueError:
        return None


def date_answer(q: str, now: datetime, state: dict):
    if _has(q, r"jam berapa|pukul berapa|sekarang jam"):
        return f"Sekarang pukul {now:%H.%M} menurut jam perangkat Anda."
    target = _parse_date(q, now)
    if target and _has(q, r"hari apa|hari apakah|tanggal .* hari"):
        return f"{target.day} {MONTH_NAMES[target.month]} {target.year} jatuh pada hari {DAY_NAMES[target.weekday()]}."
    if target and _has(q, r"berapa hari lagi|berapa hari (sampai|menuju|ke)|sisa hari|hitung mundur"):
        diff = (target.date() - now.date()).days
        if diff == 0:
            return "Itu hari ini!"
        if diff > 0:
            return f"Tinggal {_fmt_int(diff)} hari lagi menuju {target.day} {MONTH_NAMES[target.month]} {target.year}."
        return f"{target.day} {MONTH_NAMES[target.month]} {target.year} sudah lewat {_fmt_int(-diff)} hari yang lalu."
    if _has(q, r"hari apa (sekarang|ini)|sekarang hari apa|hari ini hari apa"):
        return f"Hari ini hari {DAY_NAMES[now.weekday()]}, {now.day} {MONTH_NAMES[now.month]} {now.year}."
    if _has(q, r"tanggal berapa|tanggal hari ini|hari ini tanggal|tanggal sekarang"):
        return f"Hari ini {DAY_NAMES[now.weekday()]}, {now.day} {MONTH_NAMES[now.month]} {now.year}."
    if _has(q, r"bulan apa (sekarang|ini)|sekarang bulan apa|bulan ini apa"):
        return f"Sekarang bulan {MONTH_NAMES[now.month]} {now.year}."
    if _has(q, r"tahun berapa (sekarang|ini)|sekarang tahun berapa"):
        return f"Sekarang tahun {now.year}."
    return None


# ---------------------------------------------------------------------------
# Persona: intent obrolan
# ---------------------------------------------------------------------------
def _nm(state: dict, prefix=", ") -> str:
    return f"{prefix}{state['name']}" if state.get("name") else ""


def _greet(q: str, now: datetime, state: dict):
    dp = _daypart(now)
    word = None
    for w in ("pagi", "siang", "sore", "malam"):
        if re.search(rf"selamat {w}", q):
            word = w
    word = word or dp
    nm = _nm(state)
    if re.search(r"assalamu ?alaikum|assalamualaikum", q):
        return f"Wa'alaikumsalam warahmatullahi wabarakatuh{nm}. Semoga hari Anda menyenangkan. Ada yang bisa saya bantu?"
    if state.get("turns", 0) > 0 and state.get("greeted"):
        return _pick(state, "regreet", [
            f"Halo lagi{nm}! Ada yang bisa saya bantu?", f"Iya{nm}, saya di sini. Mau lanjut apa nih?",
            f"Hai{nm}! Silakan, saya siap."])
    state["greeted"] = True
    opts = [
        f"Selamat {word}{nm}! Saya SELA. Senang ketemu Anda hari ini. Ada yang bisa saya bantu, atau mau ngobrol dulu?",
        f"Halo, selamat {word}{nm}! Semoga harinya lancar. Mau saya bantu cek data SLA, atau sekadar ngobrol?",
        f"Selamat {word}{nm}! Saya siap membantu. Mau mulai dari mana?",
    ]
    if dp == "pagi" and word == "pagi":
        opts.append(f"Selamat pagi{nm}! Sudah sarapan? Kalau sudah, kita mulai hari ini dengan cek data ya.")
    return _pick(state, "greet", opts)


def _intro(state: dict):
    nm = _nm(state)
    ask = "" if state.get("name") else " Boleh tahu, saya berbicara dengan siapa?"
    return _pick(state, "intro", [
        "Perkenalkan, saya SELA, asisten virtual di aplikasi SLA Payment Analyzer. Tugas utama saya membantu membaca data SLA pembayaran: "
        "berapa lama tiap tahap proses, vendor atau cabang mana yang perlu dipantau, sampai merangkum untuk Direksi. "
        "Di luar itu, saya juga senang diajak ngobrol." + ask,
        "Halo, nama saya SELA. Saya asisten virtual yang tinggal di aplikasi SLA Payment Analyzer. Saya paling nyaman mengurus angka dan data pembayaran, "
        "tapi obrolan santai pun saya suka. Aplikasi ini dibuat oleh Firman Aditya." + ask,
    ])


def _persona(q: str, raw: str, now: datetime, state: dict, kind_hint: str = ""):
    """Kembalikan dict(text, mood, gesture) atau None bila bukan obrolan."""
    nm = _nm(state)
    dp = _daypart(now)
    R = lambda text, mood="neutral", gesture="": {"text": text, "mood": mood, "gesture": gesture}

    # --- pertanyaan tertunda dari SELA ---
    pending = state.get("pending")
    short = len(q.split()) <= 6
    if pending == "eaten" and short:
        if _has(q, r"\bsudah\b|\budah\b|\bbaru saja\b|\btadi\b"):
            state["pending"] = None
            return R(_pick(state, "eaten_yes", [f"Syukurlah{nm}! Perut kenyang, otak pun lebih jernih. Makan apa tadi?",
                                                 "Bagus! Makan apa tadi? Jangan-jangan menu favorit ya."]), "happy")
        if _has(q, r"\bbelum\b|lupa|nanti"):
            state["pending"] = None
            return R(_pick(state, "eaten_no", [f"Waduh{nm}, makan dulu gih. Datanya tidak akan kabur kok, saya tungguin.",
                                                "Jangan ditunda ya, nanti lemas. Silakan makan dulu, saya standby di sini."]), "neutral", "handup")
    if pending == "howareyou" and short and _has(q, r"baik|sehat|lumayan|capek|lelah|biasa|bete|sedih|senang|semangat|ngantuk|pusing"):
        state["pending"] = None
        if _has(q, r"capek|lelah|ngantuk|pusing|bete|sedih"):
            return R("Wah, semoga bisa istirahat sebentar ya. Kalau mau, ceritakan saja. Atau saya bantu supaya kerjaan hari ini lebih ringan.", "sad")
        return R(_pick(state, "hay_ok", ["Syukurlah, ikut senang mendengarnya! Yuk kita manfaatkan semangatnya.", "Mantap! Kalau begitu, ada yang mau kita kerjakan?"]), "happy")
    if pending == "name" and short and not _has(q, r"\?|apa|siapa|bagaimana"):
        cand = re.sub(r"^(namaku|nama aku|aku|panggil aku|panggil|nama)\s+", "", q).strip()
        if 1 <= len(cand.split()) <= 3 and re.fullmatch(r"[a-z .'-]+", cand) and not _has(cand, r"\b(tidak|belum|sudah|mau|bisa|lagi|nanti)\b"):
            state["pending"] = None
            state["name"] = " ".join(w.capitalize() for w in cand.split()[:2])
            return R(f"Senang berkenalan, {state['name']}! Nama yang bagus. Ada yang bisa saya bantu hari ini?", "happy", "handup")
    if pending == "riddle":
        r = state.get("riddle")
        if r:
            if _has(q, r"menyerah|nyerah|tidak tahu|nggak tahu|apa jawabannya|jawabannya apa|kasih tahu|kasih tau|bocoran"):
                state["pending"] = None
                return R(f"Jawabannya: {r[2]} Sulit ya? Mau tebak-tebakan lagi?", "happy")
            if any(k in q for k in r[1]):
                state["pending"] = None
                return R(f"Betul sekali{nm}! {r[2]} Anda pintar. Mau satu lagi?", "happy", "thumbup")
            if short and not _has(q, r"tebak|lelucon|pantun|berapa|transaksi|sla"):
                return R(_pick(state, "riddle_wrong", ["Hampir! Coba lagi, atau ketik \"menyerah\" kalau mau saya kasih tahu jawabannya.",
                                                      "Belum tepat. Mau petunjuk? Atau menyerah saja?"]), "neutral")

    # --- krisis / keselamatan (prioritas tertinggi) ---
    if _has(q, r"bunuh diri|mengakhiri hidup|ingin mati|pengen mati|mau mati|menyakiti diri|melukai diri|tidak ingin hidup|nggak ingin hidup|hidup ini sia"):
        return R("Terima kasih sudah mau bercerita. Yang kamu rasakan itu berat, dan kamu tidak harus menghadapinya sendirian. "
                 "Kalau kamu sedang dalam bahaya atau terpikir menyakiti diri sekarang, tolong segera hubungi orang terdekat yang kamu percaya, "
                 "atau layanan darurat 112. Kamu juga bisa menelepon 119 lalu tekan 8 (Healing119, layanan dukungan psikologis dari Kementerian Kesehatan) atau membuka healing119.id. "
                 "Aku di sini, dan kalau mau, ceritakan apa yang paling membebani kamu sekarang.", "sad")

    # --- nama pengguna ---
    m = re.search(r"(?:nama (?:aku|ku) (?:adalah )?|namaku |panggil aku |panggil saja aku |aku bernama |perkenalkan nama aku |kenalin nama aku |kenalin aku |perkenalkan aku )([a-z][a-z .'-]{1,24})$", q)
    if m and not _has(m.group(1), r"\b(tidak|belum|sudah|lagi|mau|bisa|dan|dari|yang|adalah)\b"):
        name = " ".join(w.capitalize() for w in m.group(1).split()[:2])
        state["name"] = name
        state["pending"] = None
        return R(_pick(state, "name_set", [f"Senang berkenalan, {name}! Saya SELA. Mulai sekarang saya akan memanggil Anda {name}. Ada yang bisa saya bantu?",
                                            f"Halo {name}! Nama yang enak didengar. Salam kenal ya, saya SELA."]), "happy", "handup")
    if _has(q, r"siapa nama aku|nama aku siapa|kamu tahu nama aku|ingat nama aku|kamu ingat aku"):
        if state.get("name"):
            return R(f"Tentu saya ingat, nama Anda {state['name']}.", "happy")
        state["pending"] = "name"
        return R("Hmm, sepertinya kita belum berkenalan. Siapa nama Anda?", "neutral")
    if _has(q, r"nama kamu siapa|siapa nama kamu|kamu siapa|siapa kamu|kenalkan diri|perkenalkan diri|kenalin diri|perkenalan diri|ceritakan tentang kamu|ceritain tentang kamu|tentang dirimu|siapa dirimu|perkenalkan dirimu|kenalan dong|kenalan yuk|boleh kenalan"):
        text = _intro(state)
        if not state.get("name"):
            state["pending"] = "name"
        return R(text, "happy", "handup")
    if _has(q, r"siapa aku|aku siapa|kamu kenal aku") and not state.get("name"):
        state["pending"] = "name"
        return R("Wah, kita belum berkenalan secara resmi. Siapa nama Anda?", "neutral")

    # --- hiburan utama (diprioritaskan agar kata seperti 'lembur' tidak dikira curhat) ---
    if _has(q, r"^(lagi|satu lagi|lagi dong|lagi ya|lagi lagi|yang lain|yang lain dong|coba lagi|next|lanjut|tambah lagi|mau lagi|boleh lagi)$") and state.get("last_fun"):
        q = state["last_fun"] + " " + q
    if _has(q, r"pantun"):
        state["last_fun"] = "pantun"
        return R(_pantun_for(q, state), "happy", "handup")
    if _has(q, r"lelucon|lawak|jokes?|humor|ngelawak|guyon|candaan|bercanda|hibur|bikin ketawa|bikin senyum|receh|\bjoke\b"):
        state["last_fun"] = "joke"
        return R(_draw(state, "joke", JOKES), "happy")
    # --- sapaan, kabar, makan ---
    if _has(q, r"^(selamat (pagi|siang|sore|malam)|halo|hai|hei|hey|permisi|assalamu ?alaikum|assalamualaikum|met pagi|met siang|met sore|met malam|pagi|siang|sore|malam|p|woi|oi|ping|tes|test)( sela| sel| kamu)?$"):
        return R(_greet(q, now, state), "happy", "handup")
    if _has(q, r"apa kabar|bagaimana kabar|gimana kabar|kabar kamu|kamu baik|lagi apa|sedang apa|lagi ngapain|lagi sibuk"):
        if _has(q, r"lagi apa|sedang apa|ngapain|sibuk"):
            return R(_pick(state, "doing", ["Lagi standby menunggu pertanyaan Anda sambil memantau data SLA. Anda sendiri lagi sibuk apa?",
                                             "Saya lagi merapikan angka-angka di kepala, hehe. Anda sendiri sedang apa?"]), "happy")
        state["pending"] = "howareyou"
        return R(_pick(state, "hay", [f"Kabar saya baik, terima kasih sudah menanyakan{nm}! Anda sendiri bagaimana hari ini?",
                                       "Baik sekali, apalagi diajak ngobrol begini. Anda sendiri bagaimana, lancar hari ini?"]), "happy")
    if _has(q, r"sudah makan|udah makan|makan belum|sudah sarapan|sudah makan siang|sudah makan malam|makan apa|lagi makan|sudah ngopi|sudah minum kopi|ngopi"):
        if _has(q, r"kopi|ngopi"):
            return R(_pick(state, "coffee", ["Saya tidak bisa minum kopi, tapi saya paham betapa pentingnya. Anda sendiri sudah ngopi hari ini?",
                                             "Kopi itu bahan bakar pekerjaan kantor, ya. Semoga kopinya enak dan tidak kebanyakan gula."]), "happy")
        if _has(q, r"makan apa") and not _has(q, r"kamu makan apa|sela makan apa"):
            return R("Wah, menu apa yang Anda pilih? Saya penasaran, ceritakan dong.", "happy")
        state["pending"] = "eaten"
        part = {"pagi": "sarapan", "siang": "makan siang", "sore": "makan sore", "malam": "makan malam"}[dp]
        return R(_pick(state, "eat", [
            f"Saya tidak makan seperti manusia, hehe. Makanan saya angka dan data, jadi aman kenyang terus. Kalau Anda, sudah {part} belum?",
            f"Belum, soalnya asisten virtual tidak perlu makan. Tapi Anda jangan sampai terlewat {part} ya. Sudah {part}?",
            f"Saya sih cukup dengan listrik dan sinyal. Anda sendiri sudah {part} belum? Jangan sampai maag kambuh gara-gara tumpukan SPM."]), "happy")
    if _has(q, r"sudah minum|udah minum|minum air|sudah istirahat|sudah tidur|tidur nyenyak|semalam tidur"):
        return R("Semoga cukup minum dan cukup istirahat ya. Kalau lupa, sekarang waktu yang pas untuk minum seteguk air. Saya tunggu.", "happy")
    if _has(q, r"ngantuk|capek|cape|lelah|pusing|stres|stress|bosan|bete|lembur|jenuh|burnout|suntuk|malas") \
            and not _has(q, r"\b(berapa|jumlah|rata rata|tampilkan|daftar|persen|total|grafik|tabel)\b"):
        return R(_pick(state, "tired", [
            f"Wah{nm}, kedengarannya hari ini cukup berat. Coba istirahat sebentar, minum air, regangkan badan. Setelah itu kita lanjut pelan-pelan, saya bantu.",
            "Semangat ya. Pekerjaan sebanyak apa pun lebih ringan kalau dicicil. Kalau mau, saya bantu rangkum data supaya cepat selesai.",
            "Wajar kok kalau capek. Tarik napas dalam dulu, tiga kali. Lalu pilih satu hal paling penting untuk dikerjakan sekarang. Mau saya bantu?"]), "sad")
    if _has(q, r"sedih|galau|kesepian|sendirian|patah hati|kecewa|menangis|takut|cemas|khawatir|overthinking"):
        return R("Terima kasih sudah mau cerita. Perasaan itu valid, dan tidak apa-apa untuk merasa begitu. Kalau mau, ceritakan pelan-pelan, saya dengarkan. "
                 "Kalau terasa terlalu berat, berbicara dengan keluarga, sahabat, atau profesional biasanya sangat membantu.", "sad")
    if _has(q, r"senang banget|lagi senang|bahagia|happy|asyik|yeay|yey|hore|horee|alhamdulillah|akhirnya selesai"):
        return R(_pick(state, "happy_user", ["Wah, ikut senang mendengarnya! Rayakan dulu sebentar, Anda pantas mendapatkannya.",
                                              "Mantap! Kabar baik memang pas buat menyemangati hari. Ada apa nih?"]), "happy", "thumbup")

    if _has(q, r"^(wk|wkwk\w*|ha(ha)+\w*|he(he)+\w*|hi(hi)+|lol|lucu banget|ngakak|kocak)$") or _has(q, r"^(wk|ha|he)[wkha]{3,}$"):
        return R(_pick(state, "laugh", ["Hehe, senang kalau Anda terhibur! Mau satu lagi?", "Wkwk, syukurlah lucu. Saya masih punya simpanan, lho.", "Hihi, ketawanya menular. Lanjut, mau apa lagi?"]), "happy")
    if _has(q, r"^(oke|ok|okay|siap|sip|baik|baiklah|ya|iya|yap|yoi|oh gitu|oh begitu|ooh|oh|hmm|hm|mantap)$"):
        return R(_pick(state, "ack", ["Siap! Ada lagi yang mau dibahas?", "Oke. Kalau ada yang ingin ditanyakan, saya di sini.", "Baik. Saya standby ya.", "Sip! Lanjut kapan saja."]), "happy")

    # --- terima kasih, maaf, pujian ---
    if _has(q, r"terima kasih|makasih"):
        return R(_pick(state, "thanks", [f"Sama-sama{nm}! Senang bisa membantu. Kalau ada lagi, panggil saja.",
                                          "Dengan senang hati! Semoga pekerjaannya makin lancar.",
                                          "Sama-sama. Terima kasih juga sudah mengajak saya ngobrol."]), "happy", "namaste")
    if _has(q, r"^maaf|minta maaf|sorry|mohon maaf"):
        return R("Tidak apa-apa, santai saja. Ada yang bisa saya bantu?", "happy")
    if _has(q, r"kamu (cantik|manis|pintar|hebat|keren|pandai|baik|lucu|asyik|ramah)|pintar banget|hebat banget|keren banget|mantap|bagus banget|jenius|salut"):
        return R(_pick(state, "praise", ["Terima kasih, Anda baik sekali! Saya jadi semangat. Ada yang bisa saya bantu sekarang?",
                                          "Wah, terima kasih! Pujian itu saya simpan di memori favorit. Lanjut yuk?",
                                          "Hehe, terima kasih. Yang membuat saya pintar sebenarnya data dan Anda yang bertanya dengan baik."]), "happy", "namaste")
    if _has(q, r"bodoh|tolol|goblok|payah|jelek|menyebalkan|dungu|bego|sampah|nggak berguna|tidak berguna|ngaco|salah terus"):
        return R("Maaf kalau jawaban saya belum sesuai atau membuat kesal. Boleh beri tahu bagian mana yang keliru? Saya coba perbaiki, atau Anda bisa menulis ulang pertanyaannya dengan lebih spesifik.", "sad")
    if _has(q, r"sayang kamu|cinta kamu|suka kamu|i love you|pacar|jadian|menikah|nikah sama|punya pacar|sudah punya pacar|mau jadi pacar"):
        return R(_pick(state, "love", ["Aduh, saya jadi tersipu. Tapi saya asisten virtual, jadi lebih cocok jadi teman kerja yang setia. Ada yang bisa saya bantu?",
                                        "Terima kasih atas perasaannya, tapi saya cuma bisa jadi rekan kerja dan teman ngobrol. Soal pacar, urusan saya hanya sama data, hehe."]), "happy")

    # --- tentang SELA ---
    if _has(q, r"apa yang bisa kamu|kamu bisa apa|bisa apa saja|bisa bantu apa|fitur kamu|kemampuan kamu|apa saja yang bisa|bantu apa|help|bantuan|menu|apa yang bisa dilakukan|cara pakai|cara menggunakan|gimana cara pakai|bagaimana cara pakai"):
        return R(CAPABILITIES, "happy", "handup")
    if _has(q, r"siapa (yang )?(membuat|bikin|buat|menciptakan|pembuat|pencipta)|pembuat kamu|pencipta kamu|dibuat oleh|dibuat siapa|creator|developer"):
        return R("Saya bagian dari aplikasi SLA Payment Analyzer yang dibuat oleh Firman Aditya. Saya di sini untuk membantu membaca dan menjelaskan data SLA dengan lebih santai.", "happy")
    if _has(q, r"kamu (manusia|robot|ai|asli|bot|orang)|manusia atau|robot atau|apakah kamu (manusia|robot|ai)|chatgpt|gemini|claude|pakai ai|memakai ai|model bahasa|pakai gpt"):
        return R("Saya asisten virtual, bukan manusia. Dalam mode lokal ini, saya berjalan dengan aturan dan pencarian data di dalam aplikasi, bukan model bahasa besar, "
                 "jadi pengetahuan umum saya terbatas. Tapi soal data SLA dan ngobrol ringan, saya berusaha sebaik mungkin.", "neutral")
    if _has(q, r"umur kamu|usia kamu|berapa umur|kamu umur berapa|kapan kamu lahir|ulang tahun kamu|kapan ulang tahun kamu"):
        return R("Saya 'lahir' di aplikasi ini, jadi umur saya dihitung dari versi, bukan tahun. Yang jelas setiap pembaruan saya makin pintar, hehe.", "happy")
    if _has(q, r"kamu (cewek|perempuan|wanita|cowok|laki|pria)|jenis kelamin kamu|gender kamu"):
        return R("Saya diperankan sebagai asisten perempuan di aplikasi ini, tapi pada dasarnya saya program, hehe.", "happy")
    if _has(q, r"kamu (tinggal|berasal|asal) |asal kamu|kamu dari mana|rumah kamu|kamu tinggal di mana|domisili kamu|kamu di mana"):
        return R("Saya tinggal di server cloud, tepatnya di dalam aplikasi ini. Tapi lewat data, saya sering 'berkunjung' ke Merak, Bakauheni, Ternate, sampai Merauke.", "happy")
    if _has(q, r"hobi kamu|hobimu|kamu suka apa|kesukaan kamu|kamu suka ngapain"):
        return R("Hobi saya merapikan data dan mencari pola di dalamnya. Kalau ada angka yang mencurigakan, saya semangat sekali menelusurinya. Anda sendiri hobinya apa?", "happy")
    if _has(q, r"makanan favorit|makanan kesukaan|warna favorit|film favorit|lagu favorit|musik favorit|kamu suka makan|kamu suka musik|kamu suka warna"):
        return R("Kalau boleh memilih, saya suka warna biru laut seperti seragam saya, dan musik yang santai buat menemani kerja. Makanan favorit saya sih bayangan saja: nasi goreng. Anda sendiri?", "happy")
    if _has(q, r"kamu (pernah )?(sedih|marah|senang|bahagia|bosan|lelah|capek|ngantuk|lapar)|kamu punya perasaan|kamu bisa merasa"):
        return R("Jujur, saya tidak merasakan seperti manusia, tapi saya dirancang untuk peduli pada kenyamanan Anda. Kalau ada yang Anda rasakan, silakan cerita.", "neutral")
    if _has(q, r"kamu (bisa )?(tidur|mimpi|sakit|menangis)"):
        return R("Saya tidak tidur dan tidak bermimpi, hehe. Tapi saya selalu siap kapan pun Anda butuh, selama aplikasinya menyala.", "happy")
    if _has(q, r"kamu (bisa )?bahasa|bisa bahasa inggris|speak english|bahasa apa"):
        return R("Saya paling lancar berbahasa Indonesia, karena itu yang saya pelajari untuk aplikasi ini. Bahasa lain saya kurang jago, mohon maklum.", "neutral")
    if _has(q, r"kamu (suka|senang) (kerja|bekerja|di sini)|betah"):
        return R("Betah dong! Setiap hari ketemu angka-angka menarik dan orang-orang yang peduli pada ketepatan waktu.", "happy")

    # --- hiburan ---
    if _has(q, r"tebak.?tebakan|teka.?teki|riddle|tebak aku|main tebak"):
        r = _draw(state, "riddle", RIDDLES)
        state["last_fun"] = "tebak-tebakan"
        state["pending"] = "riddle"
        state["riddle"] = r
        return R(f"Oke, coba jawab ya: {r[0]} Kalau menyerah, ketik \"menyerah\".", "happy", "index")
    if _has(q, r"fakta unik|fakta menarik|tahukah kamu|info menarik|trivia|pengetahuan unik|kasih fakta"):
        state["last_fun"] = "fakta unik"
        return R(_draw(state, "fact", FACTS), "happy", "index")
    if _has(q, r"motivasi|semangat(in)?|kata.kata mutiara|quote|bijak|penyemangat|kasih semangat|butuh semangat"):
        return R(_pick(state, "quote", QUOTES), "happy", "thumbup")
    if _has(q, r"cerita(kan)?( sesuatu| dong)?$|dongeng|cerita lucu|ceritakan sesuatu|ceritain sesuatu|ngobrol yuk|ngobrol dong|temani aku|temenin aku|lagi gabut|gabut|ngapain ya|bosen"):
        return R(_pick(state, "chat", [
            "Boleh! Ceritakan hari Anda, atau tanya apa saja. Kalau mau, saya juga bisa kasih fakta unik, pantun, atau tebak-tebakan.",
            "Yuk ngobrol. Mau saya mulai dengan fakta unik, pantun, atau tebak-tebakan? Atau Anda mau cerita dulu?"]), "happy")
    if _has(q, r"selamat ulang tahun|ultah|ulang tahun|birthday"):
        return R("Selamat ulang tahun! Semoga sehat selalu, makin sukses, dan semua urusan lancar tanpa antrean, seperti SLA yang ideal.", "happy", "namaste")
    if _has(q, r"selamat (hari|tahun|idul|natal|lebaran|imlek|waisak|nyepi)|met lebaran|taqabbal|minal aidin"):
        return R("Terima kasih, semoga kebahagiaan dan keberkahan juga menyertai Anda dan keluarga. Selamat menikmati momen spesialnya!", "happy", "namaste")

    # --- pamit ---
    if _has(q, r"sampai jumpa|dadah|bye|pamit|selamat tinggal|sampai nanti|duluan ya|aku pergi dulu|aku pulang|selamat istirahat|selamat tidur|good night|sampai besok|see you"):
        if _has(q, r"tidur|malam"):
            return R("Selamat istirahat ya. Semoga tidurnya nyenyak dan besok lebih segar. Sampai jumpa!", "happy", "namaste")
        return R(_pick(state, "bye", ["Sampai jumpa! Terima kasih sudah mampir. Kalau butuh saya lagi, tinggal panggil SELA ya.",
                                       "Dadah! Hati-hati dan jaga kesehatan. Saya di sini kalau dibutuhkan."]), "happy", "handup")

    # --- topik di luar jangkauan ---
    if _has(q, r"cuaca|hujan hari ini|suhu hari ini|prakiraan|berita|kabar terbaru|harga (saham|emas|bitcoin|dolar|bbm|bensin)|kurs|skor|hasil pertandingan|trending|viral|presiden saat ini|menteri saat ini|pemilu|jadwal kapal|tiket kapal|pesan tiket|rute"):
        return R(_pick(state, "offline", [
            "Saya tidak tersambung ke internet untuk info terkini seperti itu, jadi takut salah. Untuk cuaca bisa cek BMKG, untuk berita atau harga bisa lewat situs atau aplikasi resmi. Kalau soal data SLA, saya siap!",
            "Itu info yang berubah-ubah dan butuh internet, sementara saya hanya membaca data di aplikasi ini. Coba cek sumber resminya ya. Ada data SLA yang mau dicek?"]), "neutral", "shrug")
    if _has(q, r"politik|partai|capres|pilpres|pilkada|agama mana|siapa yang benar|pro atau kontra|dukung siapa|pilih siapa"):
        return R("Untuk topik itu saya memilih tidak berpendapat, supaya tetap netral dan fokus membantu Anda. Kalau soal data SLA atau ngobrol ringan, dengan senang hati.", "neutral")
    if _has(q, r"password|kata sandi|nomor rekening|nomor kartu|pin atm|\botp\b|token github|api key"):
        return R("Mohon jangan mengetikkan data rahasia seperti kata sandi, nomor rekening, atau OTP di sini. Saya tidak membutuhkannya untuk membantu Anda.", "neutral")

    return None


def _glossary(q: str, state: dict):
    if not _has(q, r"apa (itu|arti|maksud|yang dimaksud)|artinya|maksud(nya)? (dari )?|jelaskan|jelasin|definisi|singkatan|kepanjangan|apa sih|bedanya|perbedaan"):
        return None
    for pat, text in GLOSSARY:
        if re.search(pat, q):
            return text
    return None


# ---------------------------------------------------------------------------
# Analisis data
# ---------------------------------------------------------------------------
DATA_WORDS = re.compile(
    r"transaksi|sla|vendor|cabang|permohonan|periode|bottleneck|growth|pertumbuhan|ringkasan|direksi|rekomendasi|proses|"
    r"fungsional|keuangan|perbendaharaan|durasi|lama|cepat|lambat|terlambat|kpi|target|jenis|tahap|nomor|spm|rekap|laporan|"
    r"median|rata|persen|terbanyak|tercepat|terlama|dokumen|pembayaran|payment|pettyfund|kasbon|reimburse|cash dropping|puk|"
    r"kantor pusat|gm |bulan|tahun|(19|20)\d{2}")


def _metric_of(q: str, has_vendor_entity: bool):
    if _has(q, r"fungsional"):
        return "FUNGSIONAL"
    if _has(q, r"perbendaharaan|treasury"):
        return "PERBENDAHARAAN"
    if _has(q, r"keuangan|verifikasi") and not _has(q, r"(vendor|cabang|transaksi) keuangan"):
        return "KEUANGAN"
    if _has(q, r"(sla|tahap|tahapan|proses|waktu|durasi) vendor\b|\bvendor (sla|tahap)\b") and not has_vendor_entity:
        return "VENDOR"
    return "TOTAL WAKTU"


def _num_words(q: str) -> int | None:
    m = re.search(r"\b(\d{1,2})\s+(?:vendor|cabang|jenis|bulan|tahun|transaksi|teratas|terbesar|terlama|tercepat|terlambat|paling)", q)
    if m:
        return max(1, min(15, int(m.group(1))))
    m = re.search(r"\b(?:top|tiga|lima|sepuluh)\s*(\d{1,2})?\b", q)
    if m:
        return {"tiga": 3, "lima": 5, "sepuluh": 10}.get(m.group(0).split()[0], int(m.group(1)) if m.group(1) else 5)
    return None


def _threshold(q: str):
    """Ambang durasi dalam hari: 'lebih dari 14 hari', 'di atas 3 jam', 'kurang dari 7 hari'."""
    m = re.search(r"(lebih dari|lebih lama dari|di atas|melebihi|diatas|lewat|>|lebih besar dari|lebih dari atau sama dengan|minimal|sedikitnya)\s*(\d+(?:[.,]\d+)?)\s*(hari|jam|menit|minggu|bulan)?", q)
    direction = ">"
    if not m:
        m = re.search(r"(kurang dari|di bawah|dibawah|<|kurang|paling lama|maksimal|tidak lebih dari|dalam waktu|dalam|within)\s*(\d+(?:[.,]\d+)?)\s*(hari|jam|menit|minggu|bulan)", q)
        direction = "<"
    if not m:
        return None
    val = float(m.group(2).replace(",", "."))
    unit = m.group(3) or "hari"
    days = {"hari": 1.0, "jam": 1 / 24, "menit": 1 / 1440, "minggu": 7.0, "bulan": 30.0}[unit] * val
    if re.search(r"^(19|20)\d{2}$", m.group(2)):  # itu tahun, bukan ambang
        return None
    return direction, days, f"{_fmt_num(val, 2)} {unit}"


def _entities(idx, q_raw: str, q: str):
    vq = re.sub(r"[0-9A-Za-z.]+(?:/[0-9A-Za-z.]+)+", " ", q_raw)
    vendors = sb._match_vendors(idx, vq) if sb else []
    trx = sb._match_trx(idx, q_raw) if sb else []
    nomor = sb._match_nomor(idx, q_raw) if sb else []
    return vendors, trx, nomor


def _group_vendors(vendors):
    """Gabungkan vendor yang namanya sama (mis. beberapa 'Kantor Pusat' dengan kode berbeda)."""
    groups = {}
    for v in vendors:
        key = sb._vendor_core(v) if sb else v
        groups.setdefault(key, []).append(v)
    return list(groups.values())


def _label_vendor(names):
    base = re.sub(r"^\s*\d{3,}\s*-\s*", "", names[0]).strip()
    return base if len(names) == 1 or True else base


def _slice(f, vendors=None, trx=None, years=None, months=None):
    m = pd.Series(True, index=f.index)
    if vendors:
        m &= f["vendor"].isin(vendors)
    if trx:
        m &= f["trx"].isin(trx)
    if months:
        m &= f["month_key"].isin(months)
    elif years:
        m &= f["year"].isin(years)
    return f[m]


def _period_label(years, months) -> str:
    if months:
        parts = [f"{MONTH_NAMES[int(k[5:7])]} {k[:4]}" for k in months[:3]]
        return " dan ".join(parts)
    if years:
        return "tahun " + " dan ".join(years[:4])
    return ""


def _stats(sub: pd.DataFrame, metric="TOTAL WAKTU") -> dict:
    s = sub[metric].dropna()
    s = s[s >= 0]
    out = {"n": int(len(sub)), "valid": int(len(s))}
    if len(s):
        out.update(mean=float(s.mean()), median=float(s.median()), p90=float(s.quantile(0.9)),
                   max=float(s.max()), min=float(s.min()))
    return out


def _stage_means(sub: pd.DataFrame) -> dict:
    out = {}
    for st_ in STAGES:
        s = sub[st_].dropna()
        s = s[s >= 0]
        out[st_] = float(s.mean()) if len(s) else None
    return out


def _slowest_stage(sub: pd.DataFrame):
    sm = _stage_means(sub)
    cand = [(k, v) for k, v in sm.items() if k != "TOTAL WAKTU" and v is not None]
    return max(cand, key=lambda kv: kv[1]) if cand else None


def _basis(idx, n, scope):
    return f"\nDasar data: {scope}; {_fmt_int(n)} transaksi dari file unggahan."


class Ctx:
    """Bungkus data yang dibutuhkan satu kali analisis."""

    def __init__(self, idx, payload, kpi, now):
        self.idx, self.payload, self.kpi, self.now = idx, payload, kpi, now
        self.f = idx.frame if idx is not None else None


def _parse_request(q_raw: str, q: str, ctx: Ctx, state: dict) -> dict:
    """Pecah pertanyaan menjadi entitas, periode, metrik, dan operasi."""
    idx = ctx.idx
    years, months = sb._mentioned_periods(q_raw) if sb else ([], [])
    vendors, trx, nomor = _entities(idx, q_raw, q)
    req = {"vendors": vendors, "trx": trx, "nomor": nomor, "years": years, "months": months, "raw": q_raw, "q": q}
    req["metric"] = _metric_of(q, bool(vendors))
    req["thr"] = _threshold(q)
    req["topn"] = _num_words(q)
    rank_dir = None
    if _has(q, r"paling lama|terlama|paling lambat|terlambat|paling tinggi|tertinggi|paling buruk|terburuk|lambat banget|bermasalah|paling lelet|perlu dipantau|perlu diperhatikan|prioritas"):
        rank_dir = "slow"
    elif _has(q, r"tercepat|paling cepat|paling singkat|tersingkat|terbaik|paling bagus|paling efisien"):
        rank_dir = "fast"
    elif _has(q, r"terbanyak|paling banyak|teramai|paling sering|paling ramai|volume tertinggi|terbesar"):
        rank_dir = "many"
    elif _has(q, r"tersedikit|paling sedikit|paling jarang|terkecil"):
        rank_dir = "few"
    req["rank"] = rank_dir
    dim = None
    if _has(q, r"cabang|gm "):
        dim = "cabang"
    elif _has(q, r"jenis transaksi|jenis pembayaran|tipe transaksi|jenis apa|transaksi apa"):
        dim = "trx"
    elif _has(q, r"vendor|rekanan|supplier|penyedia|mitra|pt apa|perusahaan"):
        dim = "vendor"
    elif _has(q, r"nomor permohonan|no permohonan|spm mana|permohonan mana|dokumen mana|transaksi mana|nomor spm|\bspm\b"):
        dim = "nomor"
    elif _has(q, r"tahap(an)? mana|proses mana|tahap apa|proses apa|bottleneck|tahap(an)? (yang )?(paling|terlama)"):
        dim = "stage"
    elif _has(q, r"bulan (apa|mana)|di bulan apa|pada bulan apa|bulan yang|bulan paling|bulan terlama|bulan tercepat"):
        dim = "bulan"
    elif _has(q, r"tahun (apa|mana)|di tahun apa|tahun yang|tahun paling|tahun terlama|tahun tercepat"):
        dim = "tahun"
    req["dim"] = dim
    ops = []
    if req["thr"] and _has(q, r"persen|berapa transaksi|jumlah transaksi|berapa banyak|proporsi|berapa .* yang|rasio|sla"):
        ops.append("threshold")
    if _has(q, r"median|nilai tengah|persentil|percentile|sebagian besar|mayoritas transaksi|p90"):
        ops.append("median")
    if _has(q, r"bandingkan|perbandingan|dibandingkan|dibanding|banding|versus| vs |lebih (baik|cepat|lambat) mana|mana yang lebih|selisih"):
        ops.append("compare")
    if _has(q, r"tren|trend|perkembangan|naik atau turun|naik turun|bulan ke bulan|dari waktu ke waktu|perubahan|membaik|memburuk|semakin"):
        ops.append("trend")
    if _has(q, r"kpi|target kpi|on target|memenuhi target|tercapai|capaian"):
        ops.append("kpi")
    if _has(q, r"berapa (jumlah|banyak|total)|ada berapa|jumlah transaksi|total transaksi|banyaknya|volume") and "threshold" not in ops:
        ops.append("count")
    if _has(q, r"transaksi (yang )?(terlama|paling lama|tercepat|paling cepat)|dokumen (terlama|tercepat)|permohonan (terlama|tercepat)|nomor (terlama|tercepat)|rekor"):
        ops.append("extreme")
    req["ops"] = ops
    req["has_entity"] = bool(vendors or trx or nomor)
    req["has_period"] = bool(years or months)
    req["datalike"] = bool(DATA_WORDS.search(q)) or req["has_entity"]
    return req


FOLLOWUP = re.compile(r"^(kalau|kalo|bagaimana dengan|gimana dengan|bagaimana kalau|terus|lalu|dan|sedangkan|lantas|selain itu|yang|nah|oke terus|coba|bandingkan dengan|dibanding|vs)\b|\b(itu|tadi|tersebut|nya)\b")


def _inherit(req: dict, state: dict) -> dict:
    """Pertanyaan lanjutan mewarisi entitas/periode/operasi dari pertanyaan sebelumnya."""
    last = state.get("last")
    if not last:
        return req
    q = req["q"]
    nwords = len(q.split())
    marker = bool(FOLLOWUP.search(q))
    # pertanyaan lanjutan: ada kata penyambung, atau sangat pendek dan berisi data
    short_data = nwords <= 4 and (req["has_period"] or req["thr"] or req["rank"] or req["ops"] or req["metric"] != "TOTAL WAKTU")
    if not (marker or short_data):
        return req
    if marker and not (req["datalike"] or nwords <= 6):
        return req
    if not req["has_entity"] and last.get("has_entity"):
        req["vendors"], req["trx"], req["nomor"] = last.get("vendors", []), last.get("trx", []), last.get("nomor", [])
        req["has_entity"] = True
        req["inherited"] = True
    if not req["has_period"] and last.get("has_period") and not _has(q, r"semua (tahun|periode)|seluruh|keseluruhan"):
        req["years"], req["months"] = last.get("years", []), last.get("months", [])
        req["has_period"] = bool(req["years"] or req["months"])
        req["inherited"] = True
    if not req["ops"] and not req["rank"] and last.get("ops") is not None:
        req["ops"] = list(last.get("ops", []))
        req["rank"] = last.get("rank")
        req["dim"] = req["dim"] or last.get("dim")
        req["topn"] = req["topn"] or last.get("topn")
        req["thr"] = req["thr"] or last.get("thr")
        req["inherited"] = True
    elif not req["dim"] and req["rank"] and last.get("dim"):
        req["dim"] = last.get("dim")
    if req["metric"] == "TOTAL WAKTU" and last.get("metric") not in (None, "TOTAL WAKTU") and not _has(q, r"total|keseluruhan"):
        req["metric"] = last["metric"]
    req["datalike"] = True
    return req


def _remember(state: dict, req: dict):
    state["last"] = {k: req.get(k) for k in ("vendors", "trx", "nomor", "years", "months", "metric", "ops", "rank", "dim", "topn", "thr")}
    state["last"]["has_entity"] = bool(req.get("vendors") or req.get("trx") or req.get("nomor"))
    state["last"]["has_period"] = bool(req.get("years") or req.get("months"))


def _scope_text(req: dict, f_names: str = "") -> str:
    parts = []
    if f_names:
        parts.append(f_names)
    pl = _period_label(req.get("years"), req.get("months"))
    if pl:
        parts.append(pl)
    return ", ".join(parts) if parts else "seluruh data"


def _entity_names(req: dict) -> str:
    names = []
    for grp in _group_vendors(req.get("vendors") or []):
        names.append(_label_vendor(grp))
    for t in req.get("trx") or []:
        names.append(t)
    return " & ".join(names[:3])


def _names_note(req: dict):
    groups = _group_vendors(req.get("vendors") or [])
    if len(groups) > 3:
        return f"Ada {len(groups)} nama yang mirip, saya tampilkan yang volumenya terbesar. Sebutkan nama lengkap kalau mau yang spesifik."
    return None


def _pick_vendor_groups(ctx: Ctx, req: dict, limit=3):
    groups = _group_vendors(req.get("vendors") or [])
    if len(groups) > limit:
        sizes = [(len(ctx.f[ctx.f["vendor"].isin(g)]), g) for g in groups]
        groups = [g for _, g in sorted(sizes, key=lambda x: -x[0])[:limit]]
    return groups


def _profile_sentence(sub: pd.DataFrame, label: str, scope: str, metric="TOTAL WAKTU") -> str:
    st_ = _stats(sub, metric)
    if not st_.get("valid"):
        return f"Untuk {label}{(' ' + scope) if scope else ''}, ada {_fmt_int(st_['n'])} transaksi, tetapi belum ada durasi {STAGE_LABEL[metric]} yang valid untuk dihitung."
    parts = [f"{label}{(' ' + scope) if scope else ''}: {_fmt_int(st_['n'])} transaksi, rata-rata SLA {STAGE_LABEL[metric]} {_ds(st_['mean'])} dengan median {_ds(st_['median'])}."]
    if metric == "TOTAL WAKTU":
        ss = _slowest_stage(sub)
        if ss:
            parts.append(f"Tahap paling lama: {STAGE_LABEL[ss[0]]} ({_ds(ss[1])}).")
    return " ".join(parts)


def _year_trend_text(sub: pd.DataFrame, metric="TOTAL WAKTU") -> str:
    rows = []
    for y, g in sub.dropna(subset=["year"]).groupby("year", sort=True):
        s = g[metric].dropna()
        s = s[s >= 0]
        if len(s) >= 3:
            rows.append((y, float(s.mean()), int(len(g))))
    if len(rows) < 2:
        return ""
    best = min(rows, key=lambda r: r[1])
    worst = max(rows, key=lambda r: r[1])
    first, last = rows[0], rows[-1]
    direction = "membaik" if last[1] < first[1] else "melambat"
    s = (f"Per tahun: " + "; ".join(f"{y} {_ds(m)} ({_fmt_int(n)} trx)" for y, m, n in rows) + ". ")
    s += f"Tahun tercepat {best[0]}, terlama {worst[0]}; dibanding {first[0]}, kinerja {last[0]} {direction}."
    return s


def _answer_entities(ctx: Ctx, req: dict) -> str | None:
    """Profil vendor/cabang/jenis transaksi/nomor, plus trend, threshold, median, extreme, compare."""
    f = ctx.f
    ops, metric = req["ops"], req["metric"]
    scope_ctx = _period_label(req["years"], req["months"])
    lines = []

    # nomor permohonan spesifik
    if req["nomor"]:
        for token, rows in req["nomor"][:2]:
            sub = f.loc[rows]
            for rec in sub.head(5).to_dict("records"):
                parts = ", ".join(f"{STAGE_LABEL[s]} {_ds(rec[s])}" for s in STAGES if pd.notna(rec[s]))
                lines.append(f"Nomor permohonan {rec['nomor']} ({rec['periode']}), jenis {rec['trx']}, vendor {rec['vendor']}: {parts or 'durasi belum tersedia'}.")
            if len(sub) > 5:
                lines.append(f"Ada {len(sub)} nomor yang diawali {token}; saya tampilkan 5 pertama. Sebutkan nomor lengkap untuk yang spesifik.")
        return "\n".join(lines) if lines else None

    vgroups = _pick_vendor_groups(ctx, req)
    entities = []  # (label, sub)
    for g in vgroups:
        sub = _slice(f, vendors=g, trx=req["trx"] or None, years=req["years"], months=req["months"])
        label = _label_vendor(g) + (f" ({len(g)} unit/kode)" if len(g) > 1 else "")
        entities.append((label, sub))
    if req["trx"] and not vgroups:
        for t in req["trx"][:3]:
            entities.append((f"Jenis transaksi {t}", _slice(f, trx=[t], years=req["years"], months=req["months"])))
    if not entities:
        return None
    empty = [lab for lab, sub in entities if sub.empty]
    entities = [(lab, sub) for lab, sub in entities if not sub.empty]
    if not entities:
        last_p = ctx.idx.frame["periode"].iloc[-1] if len(ctx.idx.frame) else "-"
        return (f"Saya menemukan {_entity_names(req)}, tetapi tidak ada transaksinya pada {scope_ctx or 'periode tersebut'}. "
                f"Data yang saya baca berakhir di {last_p}. Coba periode lain?")

    note = _names_note(req)
    total_n = sum(len(sub) for _, sub in entities)
    scope_label = _scope_text(req, _entity_names(req))

    # compare
    if "compare" in ops and (len(entities) >= 2 or len(req["years"]) >= 2 or len(req["months"]) >= 2):
        if len(entities) >= 2:
            rows = []
            for lab, sub in entities:
                st_ = _stats(sub, metric)
                rows.append((lab, st_))
            ok = [r for r in rows if r[1].get("valid")]
            text = " ".join(f"{lab}: {_fmt_int(st_['n'])} transaksi, rata-rata {_ds(st_.get('mean'))}, median {_ds(st_.get('median'))}." for lab, st_ in rows)
            if len(ok) >= 2:
                a, b = sorted(ok, key=lambda r: r[1]["mean"])[:2]
                diff = (b[1]["mean"] - a[1]["mean"]) / 86400.0
                text += f" Jadi {a[0]} lebih cepat sekitar {_d(diff)} dibanding {b[0]}."
            return text + _basis(ctx.idx, total_n, scope_label)
        # banding periode untuk satu entitas
        lab, sub = entities[0]
        keys = req["months"] if len(req["months"]) >= 2 else req["years"]
        field = "month_key" if len(req["months"]) >= 2 else "year"
        parts = []
        stats_by = []
        for k in keys[:4]:
            g = sub[sub[field] == k]
            st_ = _stats(g, metric)
            nm = f"{MONTH_NAMES[int(k[5:7])]} {k[:4]}" if field == "month_key" else f"tahun {k}"
            parts.append(f"{nm}: {_fmt_int(st_['n'])} transaksi, rata-rata {_ds(st_.get('mean'))}")
            if st_.get("valid"):
                stats_by.append((nm, st_))
        text = f"{lab} — " + "; ".join(parts) + "."
        if len(stats_by) >= 2:
            a, b = stats_by[0], stats_by[-1]
            diff = (b[1]["mean"] - a[1]["mean"]) / 86400.0
            text += f" Dari {a[0]} ke {b[0]}, rata-rata SLA {'naik' if diff > 0 else 'turun'} {_d(abs(diff))}."
        return text + _basis(ctx.idx, total_n, lab)

    out = []
    for lab, sub in entities:
        label = lab
        if "threshold" in ops and req["thr"]:
            direction, days, human = req["thr"]
            s = sub[metric].dropna()
            s = s[s >= 0]
            if len(s):
                sel = (s > days * 86400) if direction == ">" else (s <= days * 86400)
                k = int(sel.sum())
                word = "lebih dari" if direction == ">" else "selesai dalam"
                out.append(f"{label}{(' ' + scope_ctx) if scope_ctx else ''}: {_fmt_int(k)} dari {_fmt_int(len(s))} transaksi ({_fmt_num(100 * k / len(s), 1)} persen) SLA {STAGE_LABEL[metric]}-nya {word} {human}.")
            continue
        if "median" in ops:
            st_ = _stats(sub, metric)
            if st_.get("valid"):
                out.append(f"{label}{(' ' + scope_ctx) if scope_ctx else ''}: median SLA {STAGE_LABEL[metric]} {_ds(st_['median'])}, rata-rata {_ds(st_['mean'])}, 90 persen transaksi selesai dalam {_ds(st_['p90'])}, terlama {_ds(st_['max'])} (n={_fmt_int(st_['valid'])}).")
            continue
        if "extreme" in ops:
            col = sub.dropna(subset=[metric])
            if len(col):
                asc = req["rank"] == "fast"
                top = col.nsmallest(3, metric) if asc else col.nlargest(3, metric)
                out.append(f"{label}: transaksi {'tercepat' if asc else 'terlama'} — " + "; ".join(
                    f"{n} ({p}) {_ds(t)}" for n, p, t in zip(top["nomor"], top["periode"], top[metric])) + ".")
            continue
        if "kpi" in ops and ctx.kpi:
            s = sub["KEUANGAN"].dropna()
            if len(s):
                avg = float(s.mean()) / 86400.0
                ok = avg <= float(ctx.kpi)
                out.append(f"{label}{(' ' + scope_ctx) if scope_ctx else ''}: rata-rata tahap Keuangan {_d(avg)} ({_fmt_num(avg, 2)} hari) versus Target KPI {_fmt_num(float(ctx.kpi), 2)} hari, jadi {'ON TARGET' if ok else 'belum memenuhi target (NOT ON TARGET)'}.")
            continue
        if "trend" in ops:
            monthly = sub.dropna(subset=["month_key"]).groupby("month_key", sort=True)[metric].agg(["mean", "size"])
            monthly = monthly[monthly["mean"].notna()]
            if len(monthly) >= 3:
                tail = monthly.tail(12)
                first, last = tail.iloc[0], tail.iloc[-1]
                kmax, kmin = tail["mean"].idxmax(), tail["mean"].idxmin()
                nm = lambda k: f"{MONTH_NAMES[int(k[5:7])]} {k[:4]}"
                direction = "turun" if last["mean"] < first["mean"] else "naik"
                out.append(f"{label}: dalam {len(tail)} bulan terakhir ({nm(tail.index[0])} sampai {nm(tail.index[-1])}), rata-rata SLA {STAGE_LABEL[metric]} {direction} dari {_ds(first['mean'])} menjadi {_ds(last['mean'])}. "
                           f"Bulan tercepat {nm(kmin)} ({_ds(tail.loc[kmin, 'mean'])}), terlama {nm(kmax)} ({_ds(tail.loc[kmax, 'mean'])}).")
                continue
        if "count" in ops and not _has(req["q"], r"sla|rata|durasi|lama"):
            out.append(f"{label}{(' ' + scope_ctx) if scope_ctx else ''}: {_fmt_int(len(sub))} transaksi.")
            continue
        # profil default
        text = _profile_sentence(sub, label, scope_ctx, metric)
        if not req["years"] and not req["months"]:
            yt = _year_trend_text(sub, metric)
            if yt:
                text += " " + yt
        elif len(req["months"]) == 0 and len(req["years"]) == 1:
            monthly = sub.dropna(subset=["month_key"]).groupby("month_key")[metric].mean().dropna()
            if len(monthly) >= 3:
                kmax, kmin = monthly.idxmax(), monthly.idxmin()
                nm = lambda k: f"{MONTH_NAMES[int(k[5:7])]}"
                text += f" Bulan tercepat {nm(kmin)} ({_ds(monthly[kmin])}) dan terlama {nm(kmax)} ({_ds(monthly[kmax])})."
        if req["trx"] and not req["vendors"]:
            top_v = sub.groupby("vendor").size().sort_values(ascending=False).head(3)
            if len(top_v):
                text += " Vendor/unit terbanyak: " + "; ".join(f"{re.sub(r'^\\s*\\d{3,}\\s*-\\s*', '', n)} ({_fmt_int(c)})" for n, c in top_v.items()) + "."
        out.append(text)
    if not out:
        return None
    text = "\n".join(out)
    if empty:
        text += f"\n(Tidak ada transaksi untuk: {', '.join(empty)} pada periode tersebut.)"
    if note:
        text += "\n" + note
    return text + _basis(ctx.idx, total_n, scope_label)


def _answer_ranking(ctx: Ctx, req: dict) -> str | None:
    f = ctx.f
    rank, dim, metric = req["rank"], req["dim"], req["metric"]
    if not rank:
        return None
    if dim is None:
        dim = "vendor"
    sub = _slice(f, years=req["years"], months=req["months"], trx=req["trx"] or None)
    scope_ctx = _period_label(req["years"], req["months"])
    topn = req["topn"] or (5 if dim in ("vendor", "cabang", "nomor") else 10)
    min_n = 5
    if dim == "stage":
        sm = _stage_means(sub)
        items = [(STAGE_LABEL[k], v) for k, v in sm.items() if k != "TOTAL WAKTU" and v is not None]
        if not items:
            return None
        items.sort(key=lambda kv: -kv[1] if rank in ("slow", "many") else kv[1])
        word = "terlama" if rank in ("slow", "many") else "tercepat"
        txt = f"Tahap {word}{(' ' + scope_ctx) if scope_ctx else ''}: " + "; ".join(f"{i + 1}. {n} ({_ds(v)})" for i, (n, v) in enumerate(items)) + "."
        return txt + _basis(ctx.idx, len(sub), scope_ctx or "seluruh data")
    if dim == "nomor":
        col = sub.dropna(subset=[metric])
        if col.empty:
            return None
        asc = rank == "fast"
        top = col.nsmallest(topn, metric) if asc else col.nlargest(topn, metric)
        word = "tercepat" if asc else "terlama"
        txt = f"Transaksi {word}{(' ' + scope_ctx) if scope_ctx else ''} (SLA {STAGE_LABEL[metric]}):\n" + "\n".join(
            f"{i + 1}. {n} — {_ds(t)} ({p}, {tr})" for i, (n, t, p, tr) in enumerate(zip(top["nomor"], top[metric], top["periode"], top["trx"])))
        return txt + _basis(ctx.idx, len(col), scope_ctx or "seluruh data")
    key = {"vendor": "vendor", "cabang": "vendor", "trx": "trx", "bulan": "month_key", "tahun": "year"}[dim]
    work = sub
    if dim == "cabang":
        work = work[work["vendor"].str.contains("GM Cabang", case=False, na=False)]
    elif dim == "vendor":
        work = work[~work["vendor"].str.contains("GM Cabang|Kantor Pusat", case=False, na=False)]
    work = work[work[key].astype(str).ne("") & work[key].notna()]
    if work.empty:
        return None
    # cabang: SLA fungsional (aturan Tab Vendor) kecuali pengguna menyebut tahap lain
    use_metric = metric
    if dim == "cabang" and metric == "TOTAL WAKTU" and not _has(req["q"], r"total|keseluruhan"):
        use_metric = "FUNGSIONAL"
    g = work.groupby(key)
    agg = pd.DataFrame({"n": g.size(), "valid": g[use_metric].count(), "mean": g[use_metric].mean()})
    if rank in ("slow", "fast"):
        agg = agg[(agg["valid"] >= (min_n if key in ("vendor",) else 3)) & agg["mean"].notna()]
        if agg.empty:
            return None
        agg = agg.sort_values("mean", ascending=(rank == "fast"))
    else:
        agg = agg.sort_values("n", ascending=(rank == "few"))
    top = agg.head(topn)

    def nice(k):
        if key == "month_key":
            return f"{MONTH_NAMES[int(str(k)[5:7])]} {str(k)[:4]}"
        if key == "vendor":
            return re.sub(r"^\s*\d{3,}\s*-\s*", "", str(k)).strip()
        return str(k)

    word = {"slow": "paling lambat", "fast": "tercepat", "many": "terbanyak", "few": "tersedikit"}[rank]
    dim_word = {"vendor": "Vendor", "cabang": "Cabang", "trx": "Jenis transaksi", "bulan": "Bulan", "tahun": "Tahun"}[dim]
    if rank in ("slow", "fast"):
        body = "\n".join(f"{i + 1}. {nice(k)} — rata-rata {_ds(r['mean'])} ({_fmt_int(r['n'])} trx)" for i, (k, r) in enumerate(top.iterrows()))
        extra = f" (hanya yang punya minimal {min_n} transaksi valid agar tidak terdistorsi satu-dua transaksi)" if key == "vendor" else ""
        metric_text = STAGE_LABEL[use_metric] if use_metric != "TOTAL WAKTU" else "total"
        head = f"{dim_word} {word}{(' ' + scope_ctx) if scope_ctx else ''} berdasarkan SLA {metric_text}{extra}:"
    else:
        body = "\n".join(f"{i + 1}. {nice(k)} — {_fmt_int(r['n'])} transaksi (rata-rata SLA {_ds(r['mean'])})" for i, (k, r) in enumerate(top.iterrows()))
        head = f"{dim_word} dengan transaksi {word}{(' ' + scope_ctx) if scope_ctx else ''}:"
    return head + "\n" + body + _basis(ctx.idx, int(agg["n"].sum()), scope_ctx or "seluruh data")


def _answer_global(ctx: Ctx, req: dict) -> str | None:
    """Pertanyaan tanpa entitas: threshold/median/kpi/count/trend untuk seluruh data atau periode."""
    f = ctx.f
    ops, metric = req["ops"], req["metric"]
    sub = _slice(f, years=req["years"], months=req["months"], trx=req["trx"] or None)
    scope = _period_label(req["years"], req["months"])
    if sub.empty:
        if req["has_period"]:
            last_p = f["periode"].iloc[-1] if len(f) else "-"
            return f"Belum ada data untuk {scope}. Data yang saya baca berakhir di {last_p}."
        return None
    scope_all = scope or "seluruh data"
    if "threshold" in ops and req["thr"]:
        direction, days, human = req["thr"]
        s = sub[metric].dropna()
        s = s[s >= 0]
        if not len(s):
            return None
        sel = (s > days * 86400) if direction == ">" else (s <= days * 86400)
        k = int(sel.sum())
        word = "lebih dari" if direction == ">" else "selesai dalam"
        txt = f"Pada {scope_all}, {_fmt_int(k)} dari {_fmt_int(len(s))} transaksi ({_fmt_num(100 * k / len(s), 1)} persen) memiliki SLA {STAGE_LABEL[metric]} {word} {human}."
        yrs = sub.dropna(subset=["year"]).groupby("year")
        if not req["years"] and not req["months"] and yrs.ngroups >= 2:
            parts = []
            for y, g in yrs:
                gs = g[metric].dropna()
                gs = gs[gs >= 0]
                if len(gs):
                    gk = int(((gs > days * 86400) if direction == ">" else (gs <= days * 86400)).sum())
                    parts.append(f"{y}: {_fmt_num(100 * gk / len(gs), 1)}%")
            txt += " Per tahun: " + "; ".join(parts) + "."
        return txt + _basis(ctx.idx, len(s), scope_all)
    if "median" in ops:
        st_ = _stats(sub, metric)
        if st_.get("valid"):
            return (f"Pada {scope_all}, median SLA {STAGE_LABEL[metric]} adalah {_ds(st_['median'])}, sedangkan rata-ratanya {_ds(st_['mean'])}. "
                    f"Sembilan dari sepuluh transaksi selesai dalam {_ds(st_['p90'])}; yang terlama {_ds(st_['max'])}." + _basis(ctx.idx, st_["valid"], scope_all))
    if "kpi" in ops:
        if not ctx.kpi:
            return "Target KPI belum ditentukan admin, jadi saya belum bisa membandingkan. Admin bisa mengaturnya di tab Overview."
        s = sub["KEUANGAN"].dropna()
        s = s[s >= 0]
        if not len(s):
            return None
        avg = float(s.mean()) / 86400.0
        ok = avg <= float(ctx.kpi)
        txt = f"Pada {scope_all}, rata-rata tahap Keuangan {_d(avg)} ({_fmt_num(avg, 2)} hari) dibanding Target KPI {_fmt_num(float(ctx.kpi), 2)} hari: {'ON TARGET' if ok else 'belum memenuhi target (NOT ON TARGET)'}."
        yrs = sub.dropna(subset=["year"]).groupby("year")["KEUANGAN"].mean() / 86400.0
        if not req["years"] and len(yrs) >= 2:
            txt += " Per tahun: " + "; ".join(f"{y} {_fmt_num(v, 2)} hari {'✓' if v <= float(ctx.kpi) else '✗'}" for y, v in yrs.dropna().items()) + "."
        return txt + _basis(ctx.idx, len(s), scope_all)
    if "trend" in ops:
        monthly = sub.dropna(subset=["month_key"]).groupby("month_key", sort=True)[metric].agg(["mean", "size"])
        monthly = monthly[monthly["mean"].notna()]
        if len(monthly) >= 3:
            tail = monthly.tail(12)
            first, last = tail.iloc[0], tail.iloc[-1]
            kmax, kmin = tail["mean"].idxmax(), tail["mean"].idxmin()
            nm = lambda k: f"{MONTH_NAMES[int(k[5:7])]} {k[:4]}"
            direction = "turun" if last["mean"] < first["mean"] else "naik"
            return (f"Dalam {len(tail)} bulan terakhir ({nm(tail.index[0])} sampai {nm(tail.index[-1])}), rata-rata SLA {STAGE_LABEL[metric]} {direction} dari {_ds(first['mean'])} menjadi {_ds(last['mean'])}. "
                    f"Bulan tercepat {nm(kmin)} ({_ds(tail.loc[kmin, 'mean'])}), terlama {nm(kmax)} ({_ds(tail.loc[kmax, 'mean'])})." + _basis(ctx.idx, int(tail['size'].sum()), "12 bulan terakhir"))
    if "compare" in ops and (len(req["years"]) >= 2 or len(req["months"]) >= 2):
        keys = req["months"] if len(req["months"]) >= 2 else req["years"]
        field = "month_key" if len(req["months"]) >= 2 else "year"
        base = _slice(f, trx=req["trx"] or None)
        parts, stats_by = [], []
        for k in keys[:4]:
            g = base[base[field] == k]
            st_ = _stats(g, metric)
            nm = f"{MONTH_NAMES[int(k[5:7])]} {k[:4]}" if field == "month_key" else f"tahun {k}"
            parts.append(f"{nm}: {_fmt_int(st_['n'])} transaksi, rata-rata SLA {STAGE_LABEL[metric]} {_ds(st_.get('mean'))}")
            if st_.get("valid"):
                stats_by.append((nm, st_))
        txt = "; ".join(parts) + "."
        if len(stats_by) >= 2:
            a, b = stats_by[0], stats_by[-1]
            dn = ((b[1]["n"] - a[1]["n"]) / a[1]["n"] * 100) if a[1]["n"] else None
            diff = (b[1]["mean"] - a[1]["mean"]) / 86400.0
            txt += f" Volume {'naik' if (dn or 0) > 0 else 'turun'} {_fmt_num(abs(dn), 1)}% dan SLA {'naik' if diff > 0 else 'turun'} {_d(abs(diff))} dari {a[0]} ke {b[0]}." if dn is not None else ""
        return txt + _basis(ctx.idx, int(sum(s[1]['n'] for s in stats_by)), "perbandingan periode")
    if "extreme" in ops:
        col = sub.dropna(subset=[metric])
        if len(col):
            asc = req["rank"] == "fast"
            top = col.nsmallest(3, metric) if asc else col.nlargest(3, metric)
            return (f"Transaksi {'tercepat' if asc else 'terlama'} pada {scope_all}: " + "; ".join(
                f"{n} ({p}, {v}) {_ds(t)}" for n, p, v, t in zip(top["nomor"], top["periode"], top["vendor"], top[metric])) + "."
                    + _basis(ctx.idx, len(col), scope_all))
    if "count" in ops and not _has(req["q"], r"sla|rata|durasi|lama"):
        txt = f"Jumlah transaksi pada {scope_all}: {_fmt_int(len(sub))}."
        if req["has_period"] or req["trx"]:
            by = sub.groupby("trx").size().sort_values(ascending=False).head(4)
            if len(by) > 1:
                txt += " Terbanyak: " + "; ".join(f"{n} ({_fmt_int(c)})" for n, c in by.items()) + "."
        return txt + _basis(ctx.idx, len(sub), scope_all)
    # periode/jenis saja: ringkasan
    if req["has_period"] or req["trx"]:
        st_ = _stats(sub, metric)
        if not st_.get("valid"):
            return None
        ss = _slowest_stage(sub)
        label = ", ".join(req["trx"]) or "Seluruh transaksi"
        txt = f"{label}{(' ' + scope) if scope else ''}: {_fmt_int(st_['n'])} transaksi, rata-rata SLA {STAGE_LABEL[metric]} {_ds(st_['mean'])}, median {_ds(st_['median'])}."
        if ss and metric == "TOTAL WAKTU":
            txt += f" Tahap paling lama: {STAGE_LABEL[ss[0]]} ({_ds(ss[1])})."
        if req["has_period"] and not req["trx"]:
            by = sub.groupby("trx").size().sort_values(ascending=False).head(3)
            if len(by) > 1:
                txt += " Jenis terbanyak: " + "; ".join(f"{n} ({_fmt_int(c)})" for n, c in by.items()) + "."
        return txt + _basis(ctx.idx, len(sub), scope_all)
    return None


def analyze(q_raw: str, state: dict, ctx: Ctx) -> str | None:
    """Jawab pertanyaan data secara deterministik. None bila bukan pertanyaan yang dikenali."""
    if ctx.idx is None or sb is None:
        return None
    q = _n(q_raw)
    req = _parse_request(q_raw, q, ctx, state)
    req = _inherit(req, state)
    if not req["datalike"]:
        return None
    text = None
    try:
        if req["has_entity"]:
            text = _answer_entities(ctx, req)
        if text is None and req["rank"]:
            text = _answer_ranking(ctx, req)
        if text is None and not req["has_entity"]:
            text = _answer_global(ctx, req)
    except Exception:
        text = None
    if text:
        _remember(state, req)
    return text


# ---------------------------------------------------------------------------
# Titik masuk
# ---------------------------------------------------------------------------
SUGGESTIONS = [
    "gimana kinerja GM Cabang Ternate tahun ini?",
    "berapa persen transaksi 2025 yang lebih dari 14 hari?",
    "vendor mana yang paling lambat tahun 2025?",
    "bandingkan SLA Payment AP PR PO tahun 2024 dan 2025",
]


def _unknown(state: dict, q: str, raw: str) -> dict:
    sug = random.sample(SUGGESTIONS, 2)
    if _has(q, r"^(apa|siapa|kapan|di mana|dimana|mengapa|kenapa|bagaimana|berapa|bisa|apakah|tolong|jelaskan|ceritakan)\b") or "?" in raw:
        txt = _pick(state, "unknown_q", [
            "Hmm, soal itu saya belum punya jawabannya. Saya berjalan tanpa internet, jadi pengetahuan umum saya terbatas. Tapi kalau tentang data SLA atau obrolan ringan, saya siap. "
            f"Misalnya: \"{sug[0]}\" atau \"{sug[1]}\".",
            "Maaf, itu di luar yang bisa saya jawab dengan yakin sekarang, dan saya tidak mau asal menebak. Saya paling kuat di data SLA pembayaran dan ngobrol santai. "
            f"Coba tanya: \"{sug[0]}\".",
        ])
    else:
        txt = _pick(state, "unknown_s", [
            "Maaf, saya belum menangkap maksudnya. Bisa dijelaskan sedikit lebih spesifik? "
            f"Contohnya: \"{sug[0]}\" atau \"{sug[1]}\".",
            "Hmm, saya masih bingung maksudnya. Mau tanya tentang data SLA, atau sekadar ngobrol? "
            f"Coba: \"{sug[1]}\".",
        ])
    return {"text": txt, "mood": "neutral", "gesture": "shrug"}


def respond(request: dict, state: dict, idx, payload, kpi, engine_answer: str = "", engine_kind: str = "data", quick: bool = False):
    """Pintu masuk: pahami salah ketik dan pertanyaan majemuk, lalu jawab."""
    args = (request, state, idx, payload, kpi)
    options = {"engine_answer": engine_answer, "engine_kind": engine_kind, "quick": quick}
    if st_think is not None:
        try:
            return st_think.think(_respond_one, *args, **options)
        except Exception:  # pragma: no cover - kembali ke cara lama
            pass
    return _respond_one(*args, **options)


def _respond_one(request: dict, state: dict, idx, payload, kpi, engine_answer: str = "", engine_kind: str = "data", quick: bool = False):
    """
    Proses satu pertanyaan sepenuhnya secara lokal.
    Mengembalikan dict(text, mood, gesture, source). Tidak pernah melempar error.
    """
    raw = str(request.get("question") or "").strip()[:1500]
    now = _client_now(request)
    state.setdefault("turns", 0)
    q = _n(raw)
    result = None
    try:
        if CASUAL_MARKERS.search(" " + raw.lower() + " "):
            state["casual"] = True
        elif re.search(r"\banda\b|\bsaya\b|\bbapak\b|\bibu\b|\bmohon\b|\btolong\b", raw.lower()):
            state["casual"] = False

        # 1. laporan khusus mesin SELA (grafik/tabel/poster/cabang/tahunan) tetap dipakai apa adanya
        if engine_kind == "report" and engine_answer:
            result = {"text": engine_answer, "mood": "neutral", "gesture": "index", "source": "engine"}

        # 1b. daya ingat: "ingat bahwa ...", "apa yang kamu ingat", "lupakan semua"
        notes = state.get("notes", [])
        if sk is not None:
            # catatan dari browser dipakai agar tetap ingat setelah halaman dimuat ulang
            if "memory" in request:
                notes = state["notes"] = sk.clean_notes(request.get("memory"))
            if result is None:
                mem = sk.memory_reply(raw, notes)
                if mem:
                    text, changed = mem
                    if changed is not None:
                        state["notes"] = changed
                    result = {"text": text,
                              "mood": "happy", "gesture": "", "source": "memory"}
                    if changed is not None:
                        result["memory"] = changed

        # 1c. prakiraan cuaca dari data terbuka BMKG
        if result is None and sw is not None and sw.wants_weather(q):
            result = {"text": sw.weather_reply(q), "mood": "neutral", "gesture": "", "source": "weather"}

        # 2. persona & obrolan
        if result is None:
            persona = _persona(q, raw, now, state)
            if persona:
                persona["text"] = _casualize(persona["text"], state)
                persona["source"] = "persona"
                result = persona

        # 3. hitungan, tanggal, glosarium
        if result is None:
            calc = calculate(raw)
            if calc:
                expr, val = calc
                result = {"text": _pick(state, "calc", [f"Hasilnya {_fmt_result(val)}.", f"{_fmt_result(val)}. Mau dihitung yang lain?"]),
                          "mood": "happy", "gesture": "", "source": "calc"}
        if result is None:
            dt = date_answer(q, now, state)
            if dt:
                result = {"text": dt, "mood": "neutral", "gesture": "", "source": "date"}
        if result is None:
            gl = _glossary(q, state)
            if gl:
                result = {"text": gl, "mood": "neutral", "gesture": "index", "source": "glossary"}
        if result is None and sk is not None:
            know = sk.knowledge_reply(q) or sk.general_reply(q)
            if know:
                result = {"text": know, "mood": "neutral", "gesture": "index", "source": "knowledge"}
            else:
                chooser = lambda options: _pick(state, "chat", options)
                chat = sk.talk_reply(q, chooser) or sk.chat_reply(q, chooser) or sk.follow_reply(q, chooser)
                if chat:
                    result = {"text": _casualize(chat, state), "mood": "happy", "gesture": "", "source": "persona"}

        # 3b. permintaan visual (grafik/tabel/poster/briefing): panel dibuat mesin SELA, teksnya dipakai apa adanya
        if result is None and engine_answer and str(request.get("advisor_mode") or "overview") != "overview":
            result = {"text": engine_answer, "mood": "neutral", "gesture": "index", "source": "engine"}

        if quick and result is None:
            return None  # butuh data/indeks: biarkan jalur lengkap yang menjawab

        # 3c. analisis otomatis: kondisi, penyebab, saran (hanya pertanyaan umum tanpa objek tertentu)
        if result is None and idx is not None and si is not None and si.wants_insight(q):
            try:
                insight = si.build_insight(idx.frame, kpi)
            except Exception:
                insight = None
            if insight:
                result = {"text": _casualize("Oke, saya bedah datanya ya.\n" + insight, state), "mood": "neutral",
                          "gesture": "index", "source": "data", "used_detail": True}

        # 4. analisis data berbasis seluruh Excel
        if result is None and idx is not None:
            ctx = Ctx(idx, payload, kpi, now)
            text = analyze(raw, state, ctx)
            if text:
                result = {"text": _lead(state) + text, "mood": "neutral", "gesture": "index", "source": "data", "used_detail": True}

        # 5. jawaban mesin SELA lama untuk pertanyaan data yang dikenalinya
        if result is None and engine_answer and engine_kind in ("data", "report"):
            result = {"text": engine_answer, "mood": "neutral", "gesture": "", "source": "engine"}

        # 6. tidak tahu
        if result is None:
            result = _unknown(state, q, raw)
            result["source"] = "unknown"
    except Exception as exc:  # pragma: no cover - jaring pengaman
        result = {"text": engine_answer or "Maaf, ada kendala saat saya memproses pertanyaan itu. Coba tanyakan dengan kalimat yang sedikit berbeda ya.",
                  "mood": "neutral", "gesture": "", "source": "error", "error": str(exc)}
    if result.get("source") in ("unknown", "error"):
        result["text"] = _casualize(result["text"], state)
    state["turns"] = int(state.get("turns", 0)) + 1
    result.setdefault("mood", "neutral")
    result.setdefault("gesture", "")
    result["ok"] = True
    result["model"] = "SELA lokal"
    return result


def _lead(state: dict) -> str:
    if random.random() < 0.45:
        return _pick(state, "lead", ["Baik, ", "Oke, ", "Siap, ", "Tentu, "]).replace(", ", ". ", 1) if False else _pick(state, "lead", ["Baik. ", "Oke. ", "Siap. ", "Tentu. ", "Oke, ini yang saya temukan. ", "Sudah saya cek ya. "])
    return ""


def _client_now(request: dict) -> datetime:
    raw = str(request.get("client_now") or "")
    try:
        if raw:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            return dt.replace(tzinfo=None) if dt.tzinfo is None else dt.replace(tzinfo=None)
    except Exception:
        pass
    return datetime.now(WIB).replace(tzinfo=None)
