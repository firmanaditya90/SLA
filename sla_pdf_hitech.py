# -*- coding: utf-8 -*-
"""
Laporan PDF bergaya Hi-Tech untuk SLA Payment Analyzer (PT ASDP Indonesia Ferry).

Modul ini sengaja terpisah dari sla_app.py agar laporan klasik tetap utuh sebagai cadangan.
Modul tidak memakai pandas: data dikirim sebagai list/dict biasa (lihat build_report).

Halaman: Sampul, Daftar Isi, Overview, SLA per Proses, SLA per Jenis Transaksi (bisa lebih dari satu
halaman), Tren SLA, Jumlah Transaksi, Kesimpulan, dan Penutup dengan kutipan penyemangat acak.
"""
from __future__ import annotations

import io
import math
import random
from datetime import datetime, timedelta, timezone

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas

W, H = landscape(A4)
MARGIN = 36
TOP = H - 96          # batas atas area isi (di bawah header)
BOTTOM = 62           # batas bawah area isi (di atas footer)

C = {
    "bg": "#040A17", "panel": "#0B1730", "panel2": "#102448", "line": "#1C3A6B",
    "cyan": "#22D3EE", "teal": "#2DD4BF", "blue": "#3B82F6", "violet": "#8B5CF6",
    "pink": "#F472B6", "amber": "#FBBF24", "red": "#F87171", "green": "#34D399",
    "text": "#E6F1FF", "muted": "#8FA8C8",
}
SERIES_COLORS = ["#22D3EE", "#F472B6", "#FBBF24", "#8B5CF6", "#34D399", "#3B82F6"]
MONTHS_ID = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
             "September", "Oktober", "November", "Desember"]
MONTH_SHORT = {"Januari": "Jan", "Februari": "Feb", "Maret": "Mar", "April": "Apr", "Mei": "Mei", "Juni": "Jun",
               "Juli": "Jul", "Agustus": "Agu", "September": "Sep", "Oktober": "Okt", "November": "Nov",
               "Desember": "Des"}

# Kutipan penyemangat. Ditulis sebagai kalimat umum tanpa nama tokoh, agar tidak keliru mengutip.
QUOTES = [
    "Pekerjaan besar selesai bukan karena satu lompatan, melainkan karena langkah kecil yang dilakukan setiap hari.",
    "Kualitas bukan kebetulan. Ia lahir dari niat yang tulus, usaha yang cerdas, dan ketelitian yang dijaga.",
    "Waktu yang kita hemat hari ini adalah kepercayaan yang kita bangun untuk esok hari.",
    "Data tidak pernah berbohong, tetapi ia menunggu orang yang mau mendengarkannya.",
    "Berakit-rakit ke hulu, berenang-renang ke tepian. Bersakit-sakit dahulu, bersenang-senang kemudian.",
    "Sedikit demi sedikit, lama-lama menjadi bukit.",
    "Ketelitian hari ini mencegah pekerjaan ulang esok hari.",
    "Pelayanan terbaik dimulai dari kebiasaan menepati janji pada hal-hal kecil.",
    "Setiap dokumen yang selesai tepat waktu adalah bukti bahwa tim ini saling menjaga.",
    "Jangan menunggu sempurna untuk memulai. Mulailah, lalu perbaiki sambil berjalan.",
    "Yang membuat tim hebat bukan karena tidak pernah salah, melainkan karena cepat belajar dari yang salah.",
    "Angka yang membaik adalah hasil dari banyak orang yang memilih peduli.",
    "Hari yang berat melatih kita menjadi lebih kuat untuk hari yang menantang berikutnya.",
    "Kerja keras membuka pintu, kerja cerdas menemukan jalannya, kerja ikhlas menjaga semangatnya.",
    "Satu perbaikan kecil yang konsisten lebih berharga daripada seribu rencana yang tidak dijalankan.",
    "Ukur apa yang penting, perbaiki apa yang terukur, rayakan apa yang membaik.",
    "Kapal besar pun bergerak karena kemudi yang kecil. Perhatikan detail, arahkan perubahan.",
    "Laut yang tenang tidak melahirkan pelaut tangguh. Hadapi tantangan dengan kepala tegak.",
    "Kepercayaan dibangun dari ketepatan, dan ketepatan dibangun dari disiplin.",
    "Tidak ada proses yang terlalu kecil untuk dibuat lebih baik.",
    "Semangat itu menular. Mulailah dari diri sendiri, tim akan mengikuti.",
    "Hari ini lebih baik dari kemarin, besok lebih baik dari hari ini. Itulah kemajuan.",
    "Kolaborasi mengubah beban menjadi tanggung jawab bersama, dan tanggung jawab bersama terasa ringan.",
    "Kesabaran dan ketekunan adalah dua layar yang membawa kita sampai ke dermaga tujuan.",
    "Kerjakan yang benar dengan cara yang benar, hasil yang baik akan mengikuti.",
    "Jadilah alasan seseorang merasa urusannya dipermudah hari ini.",
    "Perubahan besar sering dimulai dari pertanyaan sederhana: apa yang bisa kita percepat hari ini?",
    "Kemenangan kecil yang dikumpulkan setiap hari akan menjadi prestasi yang tak bisa diabaikan.",
    "Rendah hati dalam belajar, teguh dalam bekerja, hangat dalam melayani.",
    "Tantangan adalah undangan untuk tumbuh, bukan alasan untuk berhenti.",
    "Integritas adalah bekerja dengan benar saat tidak ada yang melihat.",
    "Proses yang rapi membuat kerja tim terasa mudah dan hasilnya terasa membanggakan.",
    "Jangan hanya mengejar target. Kejar juga makna di balik angka-angkanya.",
    "Istirahat sejenak itu bukan menyerah. Itu cara menjaga tenaga untuk perjalanan panjang.",
    "Syukuri kemajuan sekecil apa pun, lalu lanjutkan dengan semangat yang sama.",
    "Dermaga selalu menunggu kapal yang berlayar dengan perencanaan yang matang.",
    "Dokumen yang lengkap hari ini menghemat banyak pertanyaan esok hari.",
    "Pemimpin yang baik menunjukkan arah, tim yang baik menyempurnakan jalannya.",
    "Keberhasilan adalah hasil dari persiapan yang tekun dan keberanian untuk mencoba.",
    "Bekerjalah seolah setiap pembayaran adalah janji yang harus ditepati dengan baik.",
    "Mulailah hari dengan niat baik, akhiri dengan rasa syukur.",
    "Mereka yang terus belajar tidak pernah benar-benar tertinggal.",
    "Konsistensi mengalahkan semangat sesaat.",
    "Bersama kita lebih cepat, bersama kita lebih tepat, bersama kita lebih hebat.",
    "Hal besar dimulai dari kebiasaan sederhana yang dijaga dengan setia.",
    "Teknologi mempercepat kerja, tetapi ketulusan yang membuat pelayanan terasa hangat.",
    "Tidak ada kerja yang sia-sia bila dilakukan dengan sungguh-sungguh.",
    "Ketika ragu, kembali ke dasar: lengkap, tepat, tepat waktu.",
    "Setiap periode adalah halaman baru. Tulislah dengan lebih baik dari halaman sebelumnya.",
    "Kinerja terbaik lahir dari tim yang saling percaya dan saling mengingatkan.",
]


# ----------------------------------------------------------------------------------------------
# Utilitas dasar
# ----------------------------------------------------------------------------------------------
def _h(hex_color):
    return colors.HexColor(hex_color)


def _alpha(c, fill=1.0, stroke=1.0):
    try:
        c.setFillAlpha(fill)
        c.setStrokeAlpha(stroke)
    except Exception:  # versi lama tanpa dukungan transparansi
        pass


def _num(value, digits=2):
    """1234.5 -> '1.234,50' (format Indonesia)."""
    try:
        text = f"{float(value):,.{digits}f}"
    except (TypeError, ValueError):
        return "-"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def _int(value):
    try:
        return f"{int(round(float(value))):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "-"


def _ok(value):
    try:
        return value is not None and not math.isnan(float(value))
    except (TypeError, ValueError):
        return False


def _short_period(label):
    text = str(label)
    for full, short in MONTH_SHORT.items():
        text = text.replace(full, short)
    return text


def _now_wib():
    return datetime.now(timezone(timedelta(hours=7)))


def _stamp(dt):
    return f"{dt.day} {MONTHS_ID[dt.month]} {dt.year}, {dt:%H:%M} WIB"


class _Fonts:
    title = "Helvetica-Bold"
    mono = "Courier-Bold"
    body = "Helvetica"
    bold = "Helvetica-Bold"
    italic = "Helvetica-Oblique"


def _register_fonts(font_path):
    if font_path:
        try:
            pdfmetrics.registerFont(TTFont("AntonSLA", str(font_path)))
            _Fonts.title = "AntonSLA"
        except Exception:
            _Fonts.title = "Helvetica-Bold"


def _fit_size(text, font, max_size, max_width):
    width_at_one = pdfmetrics.stringWidth(text, font, 1) or 1
    return max(6, min(max_size, max_width / width_at_one))


def _ellipsize(text, font, size, max_width):
    text = str(text)
    if pdfmetrics.stringWidth(text, font, size) <= max_width:
        return text
    while text and pdfmetrics.stringWidth(text + "...", font, size) > max_width:
        text = text[:-1]
    return text.rstrip() + "..."


def _text(c, x, y, s, font="Helvetica", size=10, color=None, align="l", alpha=1.0):
    c.setFont(font, size)
    c.setFillColor(_h(color or C["text"]))
    _alpha(c, alpha, 1)
    s = str(s)
    if align == "c":
        c.drawCentredString(x, y, s)
    elif align == "r":
        c.drawRightString(x, y, s)
    else:
        c.drawString(x, y, s)
    _alpha(c)


def _para(c, x, y_top, width, text, font="Helvetica", size=10, color=None, leading=None, align="l",
          max_lines=None, alpha=1.0):
    """Tulis paragraf berbungkus kata. Mengembalikan posisi y setelah baris terakhir."""
    leading = leading or size * 1.4
    lines = simpleSplit(str(text), font, size, width)
    if max_lines and len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = _ellipsize(lines[-1] + " ...", font, size, width)
    y = y_top - size
    for line in lines:
        if align == "c":
            _text(c, x + width / 2, y, line, font, size, color, "c", alpha)
        else:
            _text(c, x, y, line, font, size, color, "l", alpha)
        y -= leading
    return y + leading - size * 0.3


def _logo(c, path, x, y, w, h):
    if not path:
        return
    try:
        c.drawImage(ImageReader(str(path)), x, y, width=w, height=h, preserveAspectRatio=True,
                    anchor="c", mask="auto")
    except Exception as exc:  # logo hilang tidak boleh menggagalkan seluruh laporan
        print(f"[PDF HITECH] logo gagal dimuat '{path}': {type(exc).__name__}: {exc}")


# ----------------------------------------------------------------------------------------------
# Elemen visual
# ----------------------------------------------------------------------------------------------
def _background(c):
    c.setFillColor(_h(C["bg"]))
    c.rect(0, 0, W, H, stroke=0, fill=1)
    c.saveState()
    try:
        clip = c.beginPath()
        clip.rect(0, 0, W, H)
        c.clipPath(clip, stroke=0, fill=0)
        c.linearGradient(0, H, W, 0, (_h("#0C2250"), _h("#050B1A"), _h("#030812")), (0, 0.55, 1), extend=False)
    except Exception:
        pass
    finally:
        c.restoreState()
    # kisi tipis
    c.setStrokeColor(_h(C["cyan"]))
    c.setLineWidth(0.4)
    _alpha(c, 1, 0.045)
    x = 0
    while x <= W:
        c.line(x, 0, x, H)
        x += 30
    y = 0
    while y <= H:
        c.line(0, y, W, y)
        y += 30
    # cahaya sudut
    c.setFillColor(_h(C["blue"]))
    for k in range(14):
        _alpha(c, 0.014, 1)
        c.circle(W * 0.92, H * 0.96, 40 + k * 16, stroke=0, fill=1)
    c.setFillColor(_h(C["violet"]))
    for k in range(10):
        _alpha(c, 0.012, 1)
        c.circle(W * 0.04, H * 0.05, 30 + k * 16, stroke=0, fill=1)
    _alpha(c)
    # heksagon dekoratif
    c.setStrokeColor(_h(C["cyan"]))
    c.setLineWidth(0.7)
    for cx, cy, r in ((W - 70, 80, 22), (W - 40, 106, 22), (W - 100, 106, 22), (48, H - 130, 16), (70, H - 148, 16)):
        _hexagon(c, cx, cy, r, 0.16)
    _alpha(c)


def _hexagon(c, cx, cy, r, alpha=0.2):
    path = c.beginPath()
    for i in range(6):
        ang = math.radians(60 * i + 30)
        px, py = cx + r * math.cos(ang), cy + r * math.sin(ang)
        if i == 0:
            path.moveTo(px, py)
        else:
            path.lineTo(px, py)
    path.close()
    _alpha(c, 1, alpha)
    c.drawPath(path, stroke=1, fill=0)
    _alpha(c)


def _brackets(c, x, y, w, h, size=9, color=None, alpha=0.9):
    c.setStrokeColor(_h(color or C["cyan"]))
    c.setLineWidth(1.4)
    _alpha(c, 1, alpha)
    for (px, py, dx, dy) in ((x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
        c.line(px, py, px + dx * size, py)
        c.line(px, py, px, py + dy * size)
    _alpha(c)


def _panel(c, x, y, w, h, fill=None, alpha=0.86, border=None, r=10, brackets=True):
    c.setFillColor(_h(fill or C["panel"]))
    _alpha(c, alpha, 1)
    c.roundRect(x, y, w, h, r, stroke=0, fill=1)
    c.setStrokeColor(_h(border or C["cyan"]))
    c.setLineWidth(0.8)
    _alpha(c, 1, 0.32)
    c.roundRect(x, y, w, h, r, stroke=1, fill=0)
    _alpha(c)
    if brackets:
        _brackets(c, x, y, w, h)


def _pill(c, x, y, w, h):
    """Panel putih untuk logo (logo ASDP dan Danantara bertulisan gelap)."""
    c.setFillColor(_h(C["cyan"]))
    for k, a in ((6, 0.05), (4, 0.08), (2, 0.14)):
        _alpha(c, a, 1)
        c.roundRect(x - k, y - k, w + 2 * k, h + 2 * k, h / 2 + k, stroke=0, fill=1)
    _alpha(c)
    c.setFillColor(colors.white)
    c.roundRect(x, y, w, h, h / 2, stroke=0, fill=1)


def _rule(c, x1, y, x2, color=None, alpha=0.5, lw=1.0):
    c.setStrokeColor(_h(color or C["cyan"]))
    c.setLineWidth(lw)
    _alpha(c, 1, alpha)
    c.line(x1, y, x2, y)
    _alpha(c)


def _header(c, ctx, idx, title):
    pill_h = 40
    top = H - 34
    _pill(c, MARGIN, top - pill_h, 150, pill_h)
    _logo(c, ctx["logo_danantara"], MARGIN + 14, top - pill_h + 6, 122, pill_h - 12)
    _pill(c, W - MARGIN - 112, top - pill_h, 112, pill_h)
    _logo(c, ctx["logo_asdp"], W - MARGIN - 112 + 14, top - pill_h + 5, 84, pill_h - 10)
    _text(c, W / 2, H - 36, f"// SECTION {idx:02d}", _Fonts.mono, 8, C["cyan"], "c", 0.9)
    size = _fit_size(title, _Fonts.title, 26, 480)
    _text(c, W / 2, H - 64, title, _Fonts.title, size, C["text"], "c")
    _rule(c, MARGIN, H - 82, W - MARGIN, C["cyan"], 0.22, 0.8)
    _rule(c, W / 2 - 80, H - 82, W / 2 + 80, C["cyan"], 0.95, 1.8)


def _footer(c, ctx, page):
    _rule(c, MARGIN, 42, W - MARGIN, C["cyan"], 0.18, 0.6)
    _text(c, MARGIN, 28, "PT ASDP INDONESIA FERRY (PERSERO)  //  SLA PAYMENT ANALYZER", _Fonts.mono, 7, C["muted"])
    _text(c, W / 2, 28, ctx["generated"], _Fonts.mono, 7, C["muted"], "c")
    _text(c, W - MARGIN, 28, f"HAL {page:02d} / {ctx['total_pages']:02d}", _Fonts.mono, 8, C["cyan"], "r")


def _hud(c, cx, cy, r):
    """Cincin ala antarmuka teknologi tinggi."""
    c.setStrokeColor(_h(C["cyan"]))
    for rad, a, lw, dash in ((r, 0.55, 1.6, None), (r * 0.88, 0.35, 0.8, (2, 5)),
                             (r * 0.74, 0.55, 2.2, None), (r * 0.6, 0.28, 0.8, (1, 3))):
        c.setLineWidth(lw)
        c.setDash(*dash) if dash else c.setDash([], 0)
        _alpha(c, 1, a)
        c.circle(cx, cy, rad, stroke=1, fill=0)
    c.setDash([], 0)
    # garis skala
    c.setLineWidth(0.8)
    for i in range(120):
        ang = math.radians(i * 3)
        r1 = r * 1.06
        r2 = r1 + (9 if i % 5 == 0 else 4)
        _alpha(c, 1, 0.7 if i % 5 == 0 else 0.35)
        c.line(cx + r1 * math.cos(ang), cy + r1 * math.sin(ang), cx + r2 * math.cos(ang), cy + r2 * math.sin(ang))
    # busur tebal bercahaya
    for start, extent, col in ((20, 70, C["cyan"]), (140, 55, C["violet"]), (235, 80, C["teal"])):
        for lw, a in ((9, 0.10), (6, 0.18), (3, 0.9)):
            c.setStrokeColor(_h(col))
            c.setLineWidth(lw)
            c.setLineCap(1)
            _alpha(c, 1, a)
            rr = r * 0.74
            c.arc(cx - rr, cy - rr, cx + rr, cy + rr, start, extent)
    # titik orbit
    c.setFillColor(_h(C["cyan"]))
    for ang in (35, 160, 275, 330):
        a = math.radians(ang)
        _alpha(c, 0.95, 1)
        c.circle(cx + r * math.cos(a), cy + r * math.sin(a), 3.2, stroke=0, fill=1)
    _alpha(c)


def _kpi_card(c, x, y, w, h, label, value, unit="", accent=None):
    accent = accent or C["cyan"]
    _panel(c, x, y, w, h, fill=C["panel2"], border=accent)
    c.setFillColor(_h(accent))
    _alpha(c, 0.9, 1)
    c.rect(x, y + 10, 3, h - 20, stroke=0, fill=1)
    _alpha(c)
    _text(c, x + 16, y + h - 22, label, _Fonts.mono, 7.5, C["muted"])
    size = _fit_size(str(value), _Fonts.title, 30, w - 40 - (len(unit) * 7 if unit else 0))
    _text(c, x + 16, y + 20, value, _Fonts.title, size, C["text"])
    if unit:
        vw = pdfmetrics.stringWidth(str(value), _Fonts.title, size)
        _text(c, x + 22 + vw, y + 20, unit, _Fonts.bold, 10, accent)


def _insight(c, x, y, w, h, text, tag="SELA INSIGHT"):
    _panel(c, x, y, w, h, fill=C["panel2"], border=C["violet"])
    _text(c, x + 16, y + h - 20, f"// {tag}", _Fonts.mono, 8, C["violet"])
    _para(c, x + 16, y + h - 26, w - 32, text or "-", _Fonts.body, 9.5, C["text"], leading=13, max_lines=3)


def _databar(c, x, y, w, ratio, color):
    ratio = 0 if not _ok(ratio) else max(0.0, min(1.0, ratio))
    c.setFillColor(_h(C["line"]))
    _alpha(c, 0.6, 1)
    c.roundRect(x, y, w, 7, 3.5, stroke=0, fill=1)
    _alpha(c)
    if ratio > 0:
        c.setFillColor(_h(color))
        for k, a in ((4, 0.12), (2, 0.2)):
            _alpha(c, a, 1)
            c.roundRect(x - 1, y - k / 2, max(7, w * ratio) + 2, 7 + k, 4, stroke=0, fill=1)
        _alpha(c)
        c.roundRect(x, y, max(7, w * ratio), 7, 3.5, stroke=0, fill=1)


def _triangle(c, cx, cy, size, up, color):
    path = c.beginPath()
    if up:
        path.moveTo(cx - size, cy - size * 0.7)
        path.lineTo(cx + size, cy - size * 0.7)
        path.lineTo(cx, cy + size * 0.8)
    else:
        path.moveTo(cx - size, cy + size * 0.7)
        path.lineTo(cx + size, cy + size * 0.7)
        path.lineTo(cx, cy - size * 0.8)
    path.close()
    c.setFillColor(_h(color))
    c.drawPath(path, stroke=0, fill=1)


# ----------------------------------------------------------------------------------------------
# Grafik (matplotlib, tanpa pyplot agar aman dipakai di server)
# ----------------------------------------------------------------------------------------------
def _new_fig(width_in, height_in):
    from matplotlib.figure import Figure
    fig = Figure(figsize=(width_in, height_in), dpi=220)
    fig.patch.set_alpha(0)
    ax = fig.add_subplot(111)
    ax.set_facecolor("none")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#2A4A80")
    ax.tick_params(colors="#9DB4D6", labelsize=7.5, length=3)
    ax.grid(True, color="#22406F", alpha=0.55, lw=0.5, ls=(0, (2, 3)))
    ax.set_axisbelow(True)
    return fig, ax


def _png(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", transparent=True, bbox_inches="tight", pad_inches=0.06)
    buf.seek(0)
    return buf


def _xticks(ax, labels):
    n = len(labels)
    step = max(1, math.ceil(n / 10))
    idx = list(range(0, n, step))
    ax.set_xticks(idx)
    rotate = n > 5
    ax.set_xticklabels([_short_period(labels[i]) for i in idx], rotation=30 if rotate else 0,
                       ha="right" if rotate else "center")


def _values(seq):
    return [float(v) if _ok(v) else float("nan") for v in seq]


def chart_lines(labels, series, target=None, size=(8.0, 3.3)):
    if not labels or not series or not any(_ok(v) for vals in series.values() for v in vals):
        return None
    fig, ax = _new_fig(*size)
    x = list(range(len(labels)))
    for i, (name, vals) in enumerate(series.items()):
        col = SERIES_COLORS[i % len(SERIES_COLORS)]
        y = _values(vals)
        for lw, a in ((7, 0.05), (4.5, 0.09), (2.8, 0.16)):
            ax.plot(x, y, color=col, lw=lw, alpha=a, solid_capstyle="round")
        ax.plot(x, y, color=col, lw=1.8, marker="o", ms=3.6, mfc=col, mec="#040A17", mew=0.6, label=str(name))
        if len(series) == 1:
            ax.fill_between(x, y, [0] * len(y), color=col, alpha=0.10)
    if _ok(target):
        ax.axhline(float(target), color="#FBBF24", lw=1.2, ls=(0, (5, 3)))
        ax.text(len(labels) - 1, float(target), f"  Target {_num(target)} hari", color="#FBBF24", fontsize=7.5,
                va="bottom", ha="right")
    _xticks(ax, labels)
    ax.set_ylabel("hari", color="#9DB4D6", fontsize=7.5)
    if len(series) > 1:
        ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=min(len(series), 5), frameon=False,
                  fontsize=7.5, labelcolor="#CFE0F7")
    return _png(fig)


def chart_bars(labels, values, size=(6.6, 3.9), color="#2DD4BF", highlight_max=True):
    vals = _values(values)
    if not labels or not any(_ok(v) for v in vals):
        return None
    fig, ax = _new_fig(*size)
    x = list(range(len(labels)))
    top = max((v for v in vals if _ok(v)), default=0)
    colors_ = [("#FBBF24" if (highlight_max and _ok(v) and v == top) else color) for v in vals]
    clean = [0 if not _ok(v) else v for v in vals]
    ax.bar(x, clean, width=0.86, color=colors_, alpha=0.13)
    ax.bar(x, clean, width=0.64, color=colors_, alpha=0.95)
    _xticks(ax, labels)
    return _png(fig)


def chart_hbars(names, values, size=(5.6, 4.2)):
    vals = _values(values)
    if not names or not any(_ok(v) for v in vals):
        return None
    fig, ax = _new_fig(*size)
    order = sorted(range(len(names)), key=lambda i: (vals[i] if _ok(vals[i]) else -1))
    y = list(range(len(order)))
    clean = [vals[i] if _ok(vals[i]) else 0 for i in order]
    top = max(clean) if clean else 0
    low = min(clean) if clean else 0
    cols = ["#FBBF24" if v == top else ("#34D399" if v == low else "#22D3EE") for v in clean]
    ax.barh(y, clean, height=0.82, color=cols, alpha=0.13)
    ax.barh(y, clean, height=0.56, color=cols, alpha=0.95)
    ax.set_yticks(y)
    ax.set_yticklabels([str(names[i]).title() if str(names[i]).isupper() else str(names[i]) for i in order])
    for yy, v in zip(y, clean):
        ax.text(v, yy, f"  {_num(v)}", va="center", color="#E6F1FF", fontsize=8)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("hari", color="#9DB4D6", fontsize=7.5)
    return _png(fig)


def _draw_chart(c, buf, x, y, w, h, empty_text="Data tidak tersedia"):
    if buf is None:
        _text(c, x + w / 2, y + h / 2, empty_text, _Fonts.mono, 9, C["muted"], "c")
        return
    try:
        c.drawImage(ImageReader(buf), x, y, width=w, height=h, preserveAspectRatio=True, anchor="c", mask="auto")
    except Exception as exc:
        print(f"[PDF HITECH] grafik gagal digambar: {type(exc).__name__}: {exc}")
        _text(c, x + w / 2, y + h / 2, "Grafik tidak dapat ditampilkan", _Fonts.mono, 9, C["muted"], "c")


# ----------------------------------------------------------------------------------------------
# Halaman
# ----------------------------------------------------------------------------------------------
def _page_cover(c, ctx, d):
    _background(c)
    # logo kiri atas (Danantara) dan kanan atas (ASDP), tetap dipertahankan
    _pill(c, MARGIN, H - 36 - 48, 176, 48)
    _logo(c, ctx["logo_danantara"], MARGIN + 16, H - 36 - 48 + 7, 144, 34)
    _pill(c, W - MARGIN - 124, H - 36 - 48, 124, 48)
    _logo(c, ctx["logo_asdp"], W - MARGIN - 124 + 14, H - 36 - 48 + 6, 96, 36)

    hud_x, hud_y, hud_r = W - 232, H / 2 - 18, 162
    _hud(c, hud_x, hud_y, hud_r)
    # logo ASDP di tengah cincin
    c.setFillColor(_h(C["cyan"]))
    for k, a in ((14, 0.05), (9, 0.08), (5, 0.14)):
        _alpha(c, a, 1)
        c.circle(hud_x, hud_y, hud_r * 0.5 + k, stroke=0, fill=1)
    _alpha(c)
    c.setFillColor(colors.white)
    c.circle(hud_x, hud_y, hud_r * 0.5, stroke=0, fill=1)
    box = hud_r * 0.78
    _logo(c, ctx["logo_asdp"], hud_x - box / 2, hud_y - box / 2, box, box)

    left = 62
    max_w = 360
    _text(c, left, 372, "// SLA PAYMENT PERFORMANCE CENTER", _Fonts.mono, 10, C["cyan"])
    size = _fit_size("LAPORAN SLA", _Fonts.title, 70, max_w)
    _text(c, left, 300, "LAPORAN SLA", _Fonts.title, size, C["text"])
    sub = "VERIFIKASI DOKUMEN PENAGIHAN"
    size = _fit_size(sub, _Fonts.title, 28, max_w)
    _text(c, left, 262, sub, _Fonts.title, size, C["cyan"])
    _rule(c, left, 246, left + max_w, C["cyan"], 0.9, 2.0)
    _rule(c, left + max_w, 246, left + max_w + 60, C["cyan"], 0.25, 1.0)
    _text(c, left, 222, "PT ASDP INDONESIA FERRY (PERSERO)", _Fonts.bold, 14, C["text"])

    period = d.get("period_label") or "-"
    label_w = pdfmetrics.stringWidth("PERIODE", _Fonts.mono, 8) + 30
    value_w = pdfmetrics.stringWidth(period, _Fonts.bold, 12)
    chip_w = min(max_w + 40, label_w + value_w + 26)
    c.setStrokeColor(_h(C["cyan"]))
    c.setLineWidth(1)
    _alpha(c, 1, 0.55)
    c.roundRect(left, 166, chip_w, 30, 15, stroke=1, fill=0)
    _alpha(c)
    _text(c, left + 16, 177, "PERIODE", _Fonts.mono, 8, C["cyan"])
    _text(c, left + label_w + 4, 176, period, _Fonts.bold, 12, C["text"])
    _text(c, left, 140, f"{_int(d.get('total_trx'))} TRANSAKSI  //  DIBUAT {ctx['generated'].upper()}",
          _Fonts.mono, 8.5, C["muted"])
    _rule(c, MARGIN, 52, W - MARGIN, C["cyan"], 0.2, 0.6)
    _text(c, MARGIN, 36, "SLA ANALYTICS  //  PAYMENT PERFORMANCE  //  EXECUTIVE REPORT", _Fonts.mono, 7.5, C["muted"])
    _text(c, W - MARGIN, 36, f"HAL 01 / {ctx['total_pages']:02d}", _Fonts.mono, 8, C["cyan"], "r")


def _page_toc(c, ctx, d, entries):
    _background(c)
    _header(c, ctx, 1, "DAFTAR ISI")
    px, py, pw, ph = MARGIN, BOTTOM, 490, TOP - BOTTOM + 4
    _panel(c, px, py, pw, ph)
    y = TOP - 30
    for i, (title, page) in enumerate(entries, 1):
        _text(c, px + 26, y - 6, f"{i:02d}", _Fonts.title, 22, C["cyan"])
        _text(c, px + 82, y - 4, title, _Fonts.bold, 13, C["text"])
        tw = pdfmetrics.stringWidth(title, _Fonts.bold, 13)
        c.setStrokeColor(_h(C["muted"]))
        c.setLineWidth(1)
        c.setDash(1, 3)
        _alpha(c, 1, 0.5)
        c.line(px + 82 + tw + 10, y - 4, px + pw - 62, y - 4)
        c.setDash([], 0)
        _alpha(c)
        _text(c, px + pw - 28, y - 5, f"{page:02d}", _Fonts.mono, 13, C["cyan"], "r")
        y -= 52
    # ringkasan data di kanan
    sx = MARGIN + pw + 14
    sw = W - MARGIN - sx
    _panel(c, sx, py, sw, ph, fill=C["panel2"], border=C["violet"])
    _text(c, sx + 18, py + ph - 26, "// SNAPSHOT DATA", _Fonts.mono, 9, C["violet"])
    rows = [("TRANSAKSI", _int(d.get("total_trx"))),
            ("PERIODE", f"{d.get('period_count', 0)} periode"),
            ("SLA KEUANGAN", f"{_num(d.get('avg_keu_days'))} hari" if _ok(d.get("avg_keu_days")) else "-"),
            ("TARGET KPI", f"{_num(d.get('kpi_days'))} hari" if _ok(d.get("kpi_days")) else "-")]
    yy = py + ph - 62
    for label, value in rows:
        _text(c, sx + 18, yy, label, _Fonts.mono, 7.5, C["muted"])
        size = _fit_size(value, _Fonts.title, 22, sw - 36)
        _text(c, sx + 18, yy - 24, value, _Fonts.title, size, C["text"])
        _rule(c, sx + 18, yy - 36, sx + sw - 18, C["line"], 0.9, 0.6)
        yy -= 66
    status = ctx["status"]
    if status:
        col = C["green"] if status == "ON TARGET" else C["red"]
        c.setStrokeColor(_h(col))
        c.setLineWidth(1.4)
        c.roundRect(sx + 18, py + 20, sw - 36, 30, 15, stroke=1, fill=0)
        _text(c, sx + sw / 2, py + 30, status, _Fonts.mono, 11, col, "c")
    _footer(c, ctx, 2)


def _page_overview(c, ctx, d, page):
    _background(c)
    _header(c, ctx, 2, "OVERVIEW")
    gap = 14
    cw = (W - 2 * MARGIN - 3 * gap) / 4
    ch = 78
    cy = TOP - ch
    avg, kpi = d.get("avg_keu_days"), d.get("kpi_days")
    status = ctx["status"]
    _kpi_card(c, MARGIN, cy, cw, ch, "JUMLAH TRANSAKSI", _int(d.get("total_trx")), "", C["cyan"])
    _kpi_card(c, MARGIN + (cw + gap), cy, cw, ch, "RATA-RATA SLA KEUANGAN", _num(avg) if _ok(avg) else "-", "hari", C["teal"])
    _kpi_card(c, MARGIN + 2 * (cw + gap), cy, cw, ch, "TARGET KPI", _num(kpi) if _ok(kpi) else "-", "hari" if _ok(kpi) else "", C["amber"])
    _kpi_card(c, MARGIN + 3 * (cw + gap), cy, cw, ch, "STATUS KPI", status or "-", "",
              C["green"] if status == "ON TARGET" else (C["red"] if status else C["muted"]))

    main_top = cy - 14
    main_y = 130
    main_h = main_top - main_y
    chart_w = 520
    _panel(c, MARGIN, main_y, chart_w, main_h)
    _text(c, MARGIN + 16, main_y + main_h - 20, "// TREN SLA KEUANGAN PER PERIODE", _Fonts.mono, 8, C["cyan"])
    chart = chart_lines(d["periods"], {"SLA Keuangan": d.get("keu_series", [])}, target=kpi, size=(7.4, 3.5))
    _draw_chart(c, chart, MARGIN + 10, main_y + 8, chart_w - 20, main_h - 34)

    tx = MARGIN + chart_w + gap
    tw = W - MARGIN - tx
    _panel(c, tx, main_y, tw, main_h, fill=C["panel2"])
    _text(c, tx + 14, main_y + main_h - 20, "// SLA KEUANGAN (HARI)", _Fonts.mono, 8, C["cyan"])
    pairs = [(p, v) for p, v in zip(d["periods"], d.get("keu_series", []))][-12:]
    row_h = min(19, (main_h - 52) / max(1, len(pairs)))
    yy = main_y + main_h - 44
    for p, v in pairs:
        c.setFillColor(_h(C["line"]))
        _alpha(c, 0.25, 1)
        c.rect(tx + 10, yy - 5, tw - 20, row_h - 2, stroke=0, fill=1)
        _alpha(c)
        _text(c, tx + 16, yy, _ellipsize(_short_period(p), _Fonts.body, 8.5, tw - 90), _Fonts.body, 8.5, C["text"])
        _text(c, tx + tw - 38, yy, _num(v) if _ok(v) else "-", _Fonts.mono, 8.5, C["text"], "r")
        if _ok(v) and _ok(kpi):
            c.setFillColor(_h(C["green"] if v <= kpi else C["red"]))
            c.circle(tx + tw - 22, yy + 3, 3.2, stroke=0, fill=1)
        yy -= row_h
    _insight(c, MARGIN, BOTTOM, W - 2 * MARGIN, 56, d["narr"].get("overview"))
    _footer(c, ctx, page)


def _page_process(c, ctx, d, page):
    _background(c)
    _header(c, ctx, 3, "SLA PER PROSES")
    main_y, main_h = 130, TOP - 130
    cw = 470
    _panel(c, MARGIN, main_y, cw, main_h)
    _text(c, MARGIN + 16, main_y + main_h - 20, "// RATA-RATA SLA PER TAHAP (HARI)", _Fonts.mono, 8, C["cyan"])
    names, days = d["proc"]["names"], d["proc"]["days"]
    _draw_chart(c, chart_hbars(names, days, size=(6.2, 4.6)), MARGIN + 10, main_y + 8, cw - 20, main_h - 34)

    lx = MARGIN + cw + 14
    lw = W - MARGIN - lx
    _panel(c, lx, main_y, lw, main_h, fill=C["panel2"])
    _text(c, lx + 16, main_y + main_h - 20, "// RINCIAN PROSES", _Fonts.mono, 8, C["cyan"])
    valid = [(n, v) for n, v in zip(names, days) if _ok(v)][:8]
    top_v = max((v for _, v in valid), default=0)
    low_v = min((v for _, v in valid), default=0)
    yy = main_y + main_h - 56
    for n, v in valid:
        col = C["amber"] if v == top_v else (C["green"] if v == low_v else C["cyan"])
        _text(c, lx + 16, yy, _ellipsize(str(n).title() if str(n).isupper() else n, _Fonts.bold, 10, lw - 100), _Fonts.bold, 10, C["text"])
        _text(c, lx + lw - 16, yy, f"{_num(v)} hari", _Fonts.mono, 9, col, "r")
        _databar(c, lx + 16, yy - 14, lw - 32, (v / top_v) if top_v else 0, col)
        yy -= 40
    if not valid:
        _text(c, lx + lw / 2, main_y + main_h / 2, "Data proses tidak tersedia", _Fonts.mono, 9, C["muted"], "c")
    _insight(c, MARGIN, BOTTOM, W - 2 * MARGIN, 56, d["narr"].get("proses"))
    _footer(c, ctx, page)


def _page_jenis(c, ctx, d, rows, part, parts, page):
    _background(c)
    title = "SLA PER JENIS TRANSAKSI" + (f"  ({part}/{parts})" if parts > 1 else "")
    _header(c, ctx, 4, title)
    px, py, pw, ph = MARGIN, BOTTOM, W - 2 * MARGIN, TOP - BOTTOM + 4
    _panel(c, px, py, pw, ph)
    head_y = py + ph - 26
    _text(c, px + 20, head_y, "NO", _Fonts.mono, 8, C["cyan"])
    _text(c, px + 62, head_y, "JENIS TRANSAKSI", _Fonts.mono, 8, C["cyan"])
    _text(c, px + 430, head_y, "JUMLAH", _Fonts.mono, 8, C["cyan"], "r")
    _text(c, px + 520, head_y, "SLA (HARI)", _Fonts.mono, 8, C["cyan"], "r")
    _text(c, px + 548, head_y, "BANDING TERLAMA", _Fonts.mono, 8, C["cyan"])
    _rule(c, px + 14, head_y - 8, px + pw - 14, C["cyan"], 0.4, 0.8)
    top_v = max((r[2] for r in d["jenis"] if _ok(r[2])), default=0)
    start_no = d["_jenis_offset"][part - 1]
    row_h = 38
    yy = head_y - 34
    for k, (name, count, days) in enumerate(rows):
        if k % 2 == 0:
            c.setFillColor(_h(C["line"]))
            _alpha(c, 0.18, 1)
            c.rect(px + 10, yy - 12, pw - 20, row_h - 4, stroke=0, fill=1)
            _alpha(c)
        ratio = (days / top_v) if (_ok(days) and top_v) else 0
        col = C["amber"] if ratio >= 0.85 else (C["cyan"] if ratio >= 0.4 else C["green"])
        _text(c, px + 20, yy, f"{start_no + k + 1:02d}", _Fonts.mono, 10, col)
        _text(c, px + 62, yy, _ellipsize(name, _Fonts.bold, 10.5, 340), _Fonts.bold, 10.5, C["text"])
        _text(c, px + 430, yy, _int(count), _Fonts.mono, 10, C["text"], "r")
        _text(c, px + 520, yy, _num(days) if _ok(days) else "-", _Fonts.mono, 10, col, "r")
        _databar(c, px + 548, yy - 1, pw - 548 - 28, ratio, col)
        yy -= row_h
    if not rows:
        _text(c, px + pw / 2, py + ph / 2, "Data jenis transaksi tidak tersedia", _Fonts.mono, 9, C["muted"], "c")
    if part == parts and d["narr"].get("jenis"):
        _para(c, px + 20, py + 38, pw - 40, "// " + d["narr"]["jenis"], _Fonts.body, 9.5, C["text"], leading=13, max_lines=2)
    _footer(c, ctx, page)


def _page_trend(c, ctx, d, page):
    _background(c)
    _header(c, ctx, 5, "TREN SLA")
    chart_y = 250
    chart_h = TOP - chart_y
    _panel(c, MARGIN, chart_y, W - 2 * MARGIN, chart_h)
    _text(c, MARGIN + 16, chart_y + chart_h - 20, "// TREN SLA PER TAHAP (HARI)", _Fonts.mono, 8, C["cyan"])
    tr = d["trend"]
    chart = chart_lines(tr["periods"], tr["series"], size=(11.2, 3.3))
    _draw_chart(c, chart, MARGIN + 10, chart_y + 6, W - 2 * MARGIN - 20, chart_h - 30)

    names = list(tr["series"].keys())[:6]
    n = max(1, len(names))
    gap = 10
    cw = (W - 2 * MARGIN - (n - 1) * gap) / n
    cy, chh = 132, 100
    for i, name in enumerate(names):
        vals = [v for v in tr["series"][name] if _ok(v)]
        x = MARGIN + i * (cw + gap)
        col = SERIES_COLORS[i % len(SERIES_COLORS)]
        _panel(c, x, cy, cw, chh, fill=C["panel2"], border=col, brackets=False)
        c.setFillColor(_h(col))
        c.circle(x + 14, cy + chh - 18, 3.5, stroke=0, fill=1)
        _text(c, x + 24, cy + chh - 22, _ellipsize(name, _Fonts.mono, 8, cw - 36), _Fonts.mono, 8, C["muted"])
        if vals:
            last, first = vals[-1], vals[0]
            _text(c, x + 14, cy + 38, f"{_num(last)}", _Fonts.title, _fit_size(_num(last), _Fonts.title, 26, cw - 60), C["text"])
            delta = last - first
            if abs(delta) < 0.005:
                _text(c, x + 14, cy + 16, "stabil", _Fonts.mono, 8, C["muted"])
            else:
                good = delta < 0  # SLA lebih kecil = lebih baik
                _triangle(c, x + 20, cy + 20, 5, delta > 0, C["green"] if good else C["red"])
                _text(c, x + 30, cy + 16, f"{_num(abs(delta))} hari", _Fonts.mono, 8.5, C["green"] if good else C["red"])
        else:
            _text(c, x + 14, cy + 30, "-", _Fonts.title, 22, C["muted"])
    _insight(c, MARGIN, BOTTOM, W - 2 * MARGIN, 56, d["narr"].get("tren"))
    _footer(c, ctx, page)


def _page_count(c, ctx, d, page):
    _background(c)
    _header(c, ctx, 6, "JUMLAH TRANSAKSI")
    main_y, main_h = 130, TOP - 130
    cw = 500
    _panel(c, MARGIN, main_y, cw, main_h)
    _text(c, MARGIN + 16, main_y + main_h - 20, "// JUMLAH TRANSAKSI PER PERIODE", _Fonts.mono, 8, C["cyan"])
    counts = d["trx_counts"]
    _draw_chart(c, chart_bars(d["periods"], counts, size=(6.8, 3.9)), MARGIN + 10, main_y + 8, cw - 20, main_h - 34)

    vals = [v for v in counts if _ok(v)]
    stats = []
    if vals:
        pi = max(range(len(counts)), key=lambda i: counts[i] if _ok(counts[i]) else -1)
        li = min(range(len(counts)), key=lambda i: counts[i] if _ok(counts[i]) else float("inf"))
        stats = [("TERTINGGI", _int(counts[pi]), _short_period(d["periods"][pi]), C["amber"]),
                 ("RATA-RATA / PERIODE", _int(sum(vals) / len(vals)), f"{len(vals)} periode", C["cyan"]),
                 ("TERENDAH", _int(counts[li]), _short_period(d["periods"][li]), C["green"])]
    rx = MARGIN + cw + 14
    rw = W - MARGIN - rx
    gap = 12
    ch = (main_h - 2 * gap) / 3
    for i, (label, value, sub, col) in enumerate(stats):
        y = main_y + main_h - (i + 1) * ch - i * gap
        _panel(c, rx, y, rw, ch, fill=C["panel2"], border=col)
        _text(c, rx + 16, y + ch - 24, label, _Fonts.mono, 8, C["muted"])
        _text(c, rx + 16, y + 38, value, _Fonts.title, _fit_size(value, _Fonts.title, 34, rw - 32), C["text"])
        _text(c, rx + 16, y + 16, sub, _Fonts.mono, 8.5, col)
    _insight(c, MARGIN, BOTTOM, W - 2 * MARGIN, 56, d["narr"].get("trx"))
    _footer(c, ctx, page)


def _page_conclusion(c, ctx, d, page):
    _background(c)
    _header(c, ctx, 7, "KESIMPULAN")
    sh = 122
    sy = TOP - sh
    _panel(c, MARGIN, sy, W - 2 * MARGIN, sh, fill=C["panel2"], border=C["violet"])
    _text(c, MARGIN + 18, sy + sh - 22, "// RINGKASAN EKSEKUTIF", _Fonts.mono, 8.5, C["violet"])
    _para(c, MARGIN + 18, sy + sh - 30, W - 2 * MARGIN - 36, d["summary"], _Fonts.body, 10, C["text"], leading=14, max_lines=6)

    recs = d["recs"][:6]
    area_top = sy - 14
    gap = 12
    ch = (area_top - BOTTOM - gap) / 2
    cw = (W - 2 * MARGIN - 2 * gap) / 3
    _text(c, MARGIN, area_top + 2, "", _Fonts.mono, 8, C["cyan"])
    for i, rec in enumerate(recs):
        col_i, row_i = i % 3, i // 3
        x = MARGIN + col_i * (cw + gap)
        y = area_top - (row_i + 1) * ch - row_i * gap
        accent = SERIES_COLORS[i % len(SERIES_COLORS)]
        _panel(c, x, y, cw, ch, border=accent)
        _text(c, x + 18, y + ch - 46, f"{i + 1:02d}", _Fonts.title, 34, accent, alpha=0.95)
        _text(c, x + cw - 18, y + ch - 24, "REKOMENDASI", _Fonts.mono, 7, C["muted"], "r")
        _para(c, x + 18, y + ch - 60, cw - 36, rec, _Fonts.bold, 11, C["text"], leading=15, max_lines=4)
    _footer(c, ctx, page)


def _page_closing(c, ctx, d, page):
    _background(c)
    _header(c, ctx, 8, "PENUTUP")
    px, pw = 96, W - 192
    py, ph = 170, 270
    _panel(c, px, py, pw, ph, fill=C["panel2"], border=C["cyan"])
    _text(c, px + 34, py + ph - 56, '"', _Fonts.title, 90, C["cyan"], alpha=0.35)
    text = ctx["quote"]
    size = 25 if len(text) <= 95 else (21 if len(text) <= 140 else 18)
    font = _Fonts.italic
    lines = simpleSplit(text, font, size, pw - 130)
    block_h = len(lines) * size * 1.4
    y = py + ph / 2 + block_h / 2 - 6
    for line in lines:
        _text(c, px + pw / 2, y - size, line, font, size, C["text"], "c")
        y -= size * 1.4
    _rule(c, px + pw / 2 - 60, py + 44, px + pw / 2 + 60, C["cyan"], 0.9, 1.6)
    _text(c, px + pw / 2, py + 22, "SEMANGAT HARI INI", _Fonts.mono, 8, C["cyan"], "c")
    _text(c, W / 2, H - 126, "TERIMA KASIH", _Fonts.title, 34, C["text"], "c")
    # logo penutup
    _pill(c, W / 2 - 200, 84, 190, 54)
    _logo(c, ctx["logo_danantara"], W / 2 - 200 + 18, 84 + 8, 154, 38)
    _pill(c, W / 2 + 10, 84, 150, 54)
    _logo(c, ctx["logo_asdp"], W / 2 + 10 + 16, 84 + 7, 118, 40)
    _text(c, W / 2, 64, "Dokumen ini dihasilkan otomatis oleh SLA Payment Analyzer", _Fonts.mono, 7.5, C["muted"], "c")
    _footer(c, ctx, page)


# ----------------------------------------------------------------------------------------------
# Pintu masuk
# ----------------------------------------------------------------------------------------------
JENIS_PER_PAGE = 9


def build_report(data, logo_danantara, logo_asdp, font_path=None, quote=None, rng=None):
    """
    Bangun PDF dan kembalikan bytes.

    data: dict berisi
      period_label, total_trx, avg_keu_days, kpi_days, periods[list str], keu_series[list],
      proc{names,days}, jenis[(nama, jumlah, hari)], trend{periods,series{nama:list}},
      trx_counts[list], narr{overview,proses,jenis,tren,trx}, summary(str), recs[list str]
    quote: kutipan tertentu (untuk uji); bila None dipilih acak setiap laporan dibuat.
    """
    _register_fonts(font_path)
    rng = rng or random.SystemRandom()
    quote = quote or rng.choice(QUOTES)

    d = dict(data)
    d.setdefault("periods", [])
    d.setdefault("keu_series", [])
    d.setdefault("proc", {"names": [], "days": []})
    d.setdefault("jenis", [])
    d.setdefault("trend", {"periods": [], "series": {}})
    d.setdefault("trx_counts", [])
    d.setdefault("narr", {})
    d.setdefault("recs", [])
    d["period_count"] = len(d["periods"])

    jenis_pages = [d["jenis"][i:i + JENIS_PER_PAGE] for i in range(0, len(d["jenis"]), JENIS_PER_PAGE)] or [[]]
    d["_jenis_offset"] = [i * JENIS_PER_PAGE for i in range(len(jenis_pages))]
    nj = len(jenis_pages)
    total_pages = 8 + nj

    kpi, avg = d.get("kpi_days"), d.get("avg_keu_days")
    status = None
    if _ok(kpi) and _ok(avg):
        status = "ON TARGET" if float(avg) <= float(kpi) else "NOT ON TARGET"

    now = _now_wib()
    ctx = {"logo_danantara": logo_danantara, "logo_asdp": logo_asdp, "generated": _stamp(now),
           "total_pages": total_pages, "quote": quote, "status": status}

    toc_entries = [("OVERVIEW", 3), ("SLA PER PROSES", 4), ("SLA PER JENIS TRANSAKSI", 5),
                   ("TREN SLA", 5 + nj), ("JUMLAH TRANSAKSI", 6 + nj), ("KESIMPULAN", 7 + nj),
                   ("PENUTUP", 8 + nj)]

    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(W, H))
    c.setTitle("Laporan SLA Verifikasi Dokumen Penagihan - PT ASDP Indonesia Ferry (Persero)")
    c.setAuthor("SLA Payment Analyzer")
    c.setSubject("Laporan kinerja SLA pembayaran")

    page = 1
    _page_cover(c, ctx, d)
    c.showPage()
    page += 1
    _page_toc(c, ctx, d, toc_entries)
    c.showPage()
    page += 1
    _page_overview(c, ctx, d, page)
    c.showPage()
    page += 1
    _page_process(c, ctx, d, page)
    c.showPage()
    for part, rows in enumerate(jenis_pages, 1):
        page += 1
        _page_jenis(c, ctx, d, rows, part, nj, page)
        c.showPage()
    page += 1
    _page_trend(c, ctx, d, page)
    c.showPage()
    page += 1
    _page_count(c, ctx, d, page)
    c.showPage()
    page += 1
    _page_conclusion(c, ctx, d, page)
    c.showPage()
    page += 1
    _page_closing(c, ctx, d, page)
    c.showPage()
    c.save()
    return buf.getvalue()


if __name__ == "__main__":  # contoh cepat: python sla_pdf_hitech.py
    import os
    import sys
    here = os.path.dirname(os.path.abspath(__file__))
    periods = [f"{m} 2026" for m in MONTHS_ID[1:]]
    demo = {
        "period_label": "JANUARI 2026 \u2013 DESEMBER 2026", "total_trx": 43838, "avg_keu_days": 9.8, "kpi_days": 12.0,
        "periods": periods, "keu_series": [11.2, 10.4, 9.9, 9.1, 10.8, 9.5, 8.9, 9.7, 10.1, 9.3, 8.8, 9.0],
        "proc": {"names": ["FUNGSIONAL", "VENDOR", "KEUANGAN", "PERBENDAHARAAN"], "days": [3.2, 4.1, 9.8, 12.6]},
        "jenis": [(f"Jenis Transaksi Contoh {i + 1}", 1000 - i * 37, 14 - i * 0.6) for i in range(13)],
        "trend": {"periods": periods, "series": {"FUNGSIONAL": [3, 3.2, 3.1, 3.4, 3.0, 3.3, 3.1, 3.2, 3.0, 2.9, 3.1, 3.0],
                                                 "KEUANGAN": [11.2, 10.4, 9.9, 9.1, 10.8, 9.5, 8.9, 9.7, 10.1, 9.3, 8.8, 9.0]}},
        "trx_counts": [3200, 3400, 3900, 3600, 3300, 3700, 4100, 3800, 3500, 3600, 3300, 3438],
        "narr": {k: "Contoh narasi untuk pengujian tampilan laporan." for k in ("overview", "proses", "jenis", "tren", "trx")},
        "summary": "Ringkasan contoh. " * 20, "recs": ["Rekomendasi contoh nomor %d untuk pengujian tata letak." % i for i in range(1, 7)],
    }
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "contoh_laporan_hitech.pdf")
    with open(out, "wb") as fh:
        fh.write(build_report(demo, os.path.join(here, "Danantara.png"), os.path.join(here, "asdp_logo.png"),
                              os.path.join(here, "Anton-Regular.ttf")))
    print("ditulis:", out)
