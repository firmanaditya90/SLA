# -*- coding: utf-8 -*-
"""
Poster A4 SLA bergaya Hi-Tech (tambahan; poster klasik di sla_app.py tetap ada).

Captain Ferizy tampil berbeda setiap poster dibuat: warna jubah, aura neon, hiasan, sudut miring,
dan kalimat semangat di gelembung ucapan dipilih acak. Pose dasarnya tetap gambar aslinya.
"""
from __future__ import annotations

import io
import math
import os
import random
import re
from datetime import datetime, timedelta, timezone

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

W, H = 2480, 3508
MARGIN = 80

NAVY = (11, 23, 48)
CYAN = (34, 211, 238)
TEAL = (45, 212, 191)
BLUE = (59, 130, 246)
VIOLET = (139, 92, 246)
PINK = (244, 114, 182)
AMBER = (251, 191, 36)
GREEN = (52, 211, 153)
RED = (248, 113, 113)
TEXT = (230, 241, 255)
MUTED = (143, 168, 200)
NEON_CHOICES = [CYAN, PINK, AMBER, VIOLET, GREEN, (251, 146, 60), (96, 165, 250)]

# (nama, putaran warna dalam derajat untuk jubah). Biru asli = 0.
COSTUMES = [("biru laut", 0), ("pink", 125), ("ungu", 75), ("hijau", -55), ("jingga", -165), ("merah", 160)]

PHRASES = [
    "Semangat, Tim Verifikasi!",
    "SLA aman, hati pun tenang!",
    "Ayo berlayar bareng Ferizy!",
    "Dokumen rapi, bayar tepat waktu!",
    "Kerja cerdas, hasil tuntas!",
    "Terima kasih sudah teliti ya!",
    "Satu langkah lebih cepat hari ini!",
    "Siap kawal SLA bersama kalian!",
    "Kapal besar butuh tim hebat!",
    "Hari ini pasti lebih baik!",
    "Pelan tapi pasti, tetap tepat waktu!",
    "Kamu keren, lanjutkan ya!",
    "Yuk, kita tuntaskan hari ini!",
    "Ombak besar, tim kita lebih besar!",
    "Cek, ricek, beres!",
    "Bersama kita lebih cepat!",
]

# Kalimat tambahan, dikelompokkan supaya tiap poster terasa berbeda.
PHRASES += [
    # semangat kerja
    "Satu dokumen beres, satu senyum bertambah!",
    "Tim hebat, kapal melaju kencang!",
    "Jangan tunda, tuntaskan sekarang!",
    "Setiap berkas yang rapi adalah kemenangan kecil.",
    "Ayo, tinggal sedikit lagi sampai pelabuhan!",
    "Fokus dulu, kopi menyusul ya!",
    "Kerja tim bikin SLA makin mantap!",
    "Hari ini kita buat target tersenyum!",
    "Teliti hari ini, tenang besok pagi!",
    "Tidak ada ombak yang terlalu besar buat kita!",
    "Mulai dari yang kecil, selesai dengan rapi!",
    "Kita pasti bisa, ayo tancap layar!",
    # syukur dan apresiasi
    "Terima kasih sudah menjaga SLA tetap sehat!",
    "Kerja kalian bikin Ferizy bangga!",
    "Salut buat tim yang selalu tepat waktu!",
    "Apresiasi buat semua yang bekerja di balik layar!",
    "Hebat! Pelan-pelan semua jadi rapi.",
    "Kalian bintang di pelabuhan data ini!",
    # humor ringan
    "Data aman, Ferizy pun senang!",
    "Awas, jangan sampai dokumen nyasar ke laut!",
    "Ferizy siaga, dokumen jangan ditunda!",
    "Kalau SLA hijau, Ferizy ikut joget!",
    "Yuk, cek lagi sebelum kapal berangkat!",
    "Ada yang belum diverifikasi? Ferizy intip dulu!",
    "Jangan lupa minum air putih ya!",
    "Es krim habis, kerjaan juga harus habis!",
    "Ferizy jaga, Anda tenang!",
    "Lapor! Hari ini semuanya terkendali!",
    # ajakan dan pengingat
    "Cek tagihan yang belum selesai hari ini ya!",
    "Dokumen lengkap, pembayaran lancar!",
    "Verifikasi cepat, vendor pun senang!",
    "Kirim tepat waktu, SLA tetap terjaga!",
    "Ayo kawal tagihan sampai tuntas!",
    "Pantau terus tren SLA kita ya!",
    "Yang lambat kita bantu, yang cepat kita contoh!",
    "Satu tahap lebih cepat, satu hari lebih hemat!",
    "Rapikan arsip, tenangkan pikiran!",
    "Jangan biarkan berkas menunggu terlalu lama!",
    # penutup hangat
    "Sampai jumpa di laporan berikutnya!",
    "Tetap semangat dan jaga kesehatan!",
    "Selamat bekerja, Kapten-Kapten hebat!",
    "Tarik napas, lanjutkan dengan senyum!",
    "Pelabuhan sudah dekat, jangan menyerah!",
    "Hari ini lebih baik dari kemarin!",
    "Ferizy selalu di sisi tim keuangan!",
    "Berlayar bersama, tiba bersama!",
]


# ----------------------------------------------------------------------------------------------
# Font dan format angka
# ----------------------------------------------------------------------------------------------
_FONT_CACHE = {}


def _mpl_font(name):
    try:
        import matplotlib
        path = os.path.join(matplotlib.get_data_path(), "fonts", "ttf", name)
        return path if os.path.isfile(path) else None
    except Exception:
        return None


def _font(kind, size, assets_dir=None):
    key = (kind, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    candidates = []
    if kind == "title" and assets_dir:
        candidates.append(os.path.join(assets_dir, "Anton-Regular.ttf"))
    if kind in ("title", "bold"):
        candidates.append(_mpl_font("DejaVuSans-Bold.ttf"))
    elif kind == "mono":
        candidates.append(_mpl_font("DejaVuSansMono-Bold.ttf"))
    else:
        candidates.append(_mpl_font("DejaVuSans.ttf"))
    font = None
    for path in candidates:
        if path and os.path.isfile(path):
            try:
                font = ImageFont.truetype(path, size)
                break
            except Exception:
                continue
    if font is None:
        try:
            font = ImageFont.load_default(size)
        except TypeError:
            font = ImageFont.load_default()
    _FONT_CACHE[key] = font
    return font


def _ok(v):
    try:
        return v is not None and not math.isnan(float(v))
    except (TypeError, ValueError):
        return False


def _num(v, digits=2):
    try:
        t = f"{float(v):,.{digits}f}"
    except (TypeError, ValueError):
        return "-"
    return t.replace(",", "_").replace(".", ",").replace("_", ".")


def _int(v):
    try:
        return f"{int(round(float(v))):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "-"


def _fit(draw, text, kind, max_size, max_w, assets_dir, min_size=24):
    size = max_size
    while size > min_size:
        f = _font(kind, size, assets_dir)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 4
    return _font(kind, min_size, assets_dir)


def _ellipsize(draw, text, font, max_w):
    text = str(text)
    if draw.textlength(text, font=font) <= max_w:
        return text
    while text and draw.textlength(text + "...", font=font) > max_w:
        text = text[:-1]
    return text.rstrip() + "..."


# ----------------------------------------------------------------------------------------------
# Latar dan komponen dasar
# ----------------------------------------------------------------------------------------------
def _glow_blob(base, box, color, blur, alpha, shape="round", radius=40):
    x0, y0, x1, y1 = [int(v) for v in box]
    pad = int(blur * 3)
    layer = Image.new("RGBA", (x1 - x0 + 2 * pad, y1 - y0 + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rect = (pad, pad, pad + (x1 - x0), pad + (y1 - y0))
    if shape == "ellipse":
        d.ellipse(rect, fill=color + (alpha,))
    else:
        d.rounded_rectangle(rect, radius=radius, fill=color + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    base.paste(layer, (x0 - pad, y0 - pad), layer)


def _background(rng):
    y = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    top = np.array([13, 36, 84], dtype=np.float32)
    mid = np.array([6, 15, 38], dtype=np.float32)
    bot = np.array([3, 8, 20], dtype=np.float32)
    t = np.where(y < 0.5, y / 0.5, (y - 0.5) / 0.5)
    col = np.where(y < 0.5, top + (mid - top) * t, mid + (bot - mid) * t)
    arr = np.repeat(col[:, None, :], W, axis=1).astype(np.uint8)
    base = Image.fromarray(arr).convert("RGBA")

    _glow_blob(base, (W - 900, -300, W + 300, 700), BLUE, 160, 70, "ellipse")
    _glow_blob(base, (-400, H - 900, 700, H + 300), VIOLET, 170, 60, "ellipse")
    _glow_blob(base, (W // 2 - 600, 1500, W // 2 + 600, 2300), (20, 70, 150), 220, 30, "ellipse")

    d = ImageDraw.Draw(base, "RGBA")
    for x in range(0, W + 1, 80):
        d.line([(x, 0), (x, H)], fill=CYAN + (13,), width=2)
    for yy in range(0, H + 1, 80):
        d.line([(0, yy), (W, yy)], fill=CYAN + (13,), width=2)
    # jalur sirkuit di tepi
    for side_x in (34, W - 34):
        d.line([(side_x, 300), (side_x, H - 300)], fill=CYAN + (60,), width=3)
        for k in range(14):
            py = 340 + k * ((H - 680) // 13)
            r = 7 if k % 3 == 0 else 4
            d.ellipse((side_x - r, py - r, side_x + r, py + r), fill=CYAN + (110,))
    # heksagon dekoratif
    for cx, cy, r in ((W - 210, 640, 60), (W - 120, 700, 60), (W - 300, 700, 60), (150, 2200, 50), (220, 2250, 50)):
        pts = [(cx + r * math.cos(math.radians(60 * i + 30)), cy + r * math.sin(math.radians(60 * i + 30))) for i in range(6)]
        d.polygon(pts, outline=CYAN + (55,))
    return base


def _corner_brackets(d, box, color, length=64, width=8, alpha=230):
    x0, y0, x1, y1 = box
    c = color + (alpha,)
    for (px, py, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        d.line([(px, py), (px + dx * length, py)], fill=c, width=width)
        d.line([(px, py), (px, py + dy * length)], fill=c, width=width)


def _panel(base, box, border=CYAN, fill=NAVY, alpha=205, radius=44):
    _glow_blob(base, box, border, 26, 55, radius=radius)
    d = ImageDraw.Draw(base, "RGBA")
    d.rounded_rectangle(box, radius=radius, fill=fill + (alpha,), outline=border + (95,), width=3)
    _corner_brackets(d, box, border)
    return d


def _pill(base, box):
    _glow_blob(base, box, CYAN, 22, 95, radius=(box[3] - box[1]) // 2)
    d = ImageDraw.Draw(base, "RGBA")
    d.rounded_rectangle(box, radius=(box[3] - box[1]) // 2, fill=(255, 255, 255, 255))


def _paste_fit(base, path, box, pad=0):
    try:
        img = Image.open(path).convert("RGBA")
    except Exception as exc:
        print(f"[POSTER HITECH] gambar gagal dimuat '{path}': {type(exc).__name__}: {exc}")
        return None
    x0, y0, x1, y1 = box
    fitted = ImageOps.contain(img, (int(x1 - x0 - 2 * pad), int(y1 - y0 - 2 * pad)), Image.Resampling.LANCZOS)
    px = int(x0 + (x1 - x0 - fitted.width) / 2)
    py = int(y0 + (y1 - y0 - fitted.height) / 2)
    base.paste(fitted, (px, py), fitted)
    return fitted


def _databar(base, x, y, w, ratio, color, h=16):
    d = ImageDraw.Draw(base, "RGBA")
    ratio = 0.0 if not _ok(ratio) else max(0.0, min(1.0, ratio))
    d.rounded_rectangle((x, y, x + w, y + h), radius=h // 2, fill=(28, 58, 107, 150))
    if ratio > 0:
        bw = max(h, int(w * ratio))
        _glow_blob(base, (x, y, x + bw, y + h), color, 8, 120, radius=h // 2)
        d = ImageDraw.Draw(base, "RGBA")
        d.rounded_rectangle((x, y, x + bw, y + h), radius=h // 2, fill=color + (255,))


def _chart_image(buf, max_w, max_h):
    if buf is None:
        return None
    try:
        img = Image.open(buf).convert("RGBA")
    except Exception:
        return None
    return ImageOps.contain(img, (int(max_w), int(max_h)), Image.Resampling.LANCZOS)


# ----------------------------------------------------------------------------------------------
# Captain Ferizy: berubah setiap poster
# ----------------------------------------------------------------------------------------------
def _hue_matrix(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([
        [0.213 + c * 0.787 - s * 0.213, 0.715 - c * 0.715 - s * 0.715, 0.072 - c * 0.072 + s * 0.928],
        [0.213 - c * 0.213 + s * 0.143, 0.715 + c * 0.285 + s * 0.140, 0.072 - c * 0.072 - s * 0.283],
        [0.213 - c * 0.213 - s * 0.787, 0.715 - c * 0.715 + s * 0.715, 0.072 + c * 0.928 + s * 0.072],
    ], dtype=np.float32)


def _recolor_cape(img, degrees):
    """Ubah warna jubah saja (sisi kanan bawah). Baju dan tulisan 'ferizy' tidak disentuh."""
    rgba = np.array(img)
    alpha = rgba[..., 3]
    rgb = rgba[..., :3]
    hsv = np.array(Image.fromarray(rgb).convert("HSV"))
    h, w = alpha.shape
    yy, xx = np.mgrid[0:h, 0:w]
    region = (xx > 0.58 * w) & (yy > 0.50 * h)
    mask = region & (hsv[..., 0] >= 115) & (hsv[..., 0] <= 165) & (hsv[..., 1] > 45) & (alpha > 20)
    if not mask.any():
        return img
    rotated = np.clip(rgb.astype(np.float32) @ _hue_matrix(degrees).T, 0, 255).astype(np.uint8)
    out = np.where(mask[..., None], rotated, rgb)
    result = Image.fromarray(out).convert("RGBA")
    result.putalpha(Image.fromarray(alpha))
    return result


def _star_pts(cx, cy, r, points=5, inner=0.45, rot=-90):
    pts = []
    for i in range(points * 2):
        rad = r if i % 2 == 0 else r * inner
        a = math.radians(rot + i * 180 / points)
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    return pts


def _heart_pts(cx, cy, size):
    pts = []
    for i in range(60):
        t = math.pi * 2 * i / 60
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * size / 17, cy - y * size / 17))
    return pts


def _draw_prop(d, kind, cx, cy, size, color, rng):
    if kind == "star":
        d.polygon(_star_pts(cx, cy, size), fill=color + (255,), outline=(255, 255, 255, 255))
    elif kind == "sparkle":
        d.polygon(_star_pts(cx, cy, size, points=4, inner=0.28, rot=-90), fill=(255, 255, 255, 255))
    elif kind == "heart":
        d.polygon(_heart_pts(cx, cy, size * 1.6), fill=color + (255,), outline=(255, 255, 255, 255))
    elif kind == "confetti":
        a = rng.uniform(0, math.pi)
        w, h = size * 0.5, size * 1.1
        pts = [(cx + dx * math.cos(a) - dy * math.sin(a), cy + dx * math.sin(a) + dy * math.cos(a))
               for dx, dy in ((-w, -h), (w, -h), (w, h), (-w, h))]
        d.polygon(pts, fill=color + (255,))
    else:  # bubble
        d.ellipse((cx - size, cy - size, cx + size, cy + size), outline=color + (255,), width=6)
        d.ellipse((cx - size * 0.45, cy - size * 0.55, cx - size * 0.1, cy - size * 0.2), fill=(255, 255, 255, 200))


STYLES = ["stiker", "neon", "komik"]   # 'hologram' sengaja tidak dipakai: wajah sulit dikenali


def ferizy_pool(assets_dir):
    """Daftar gambar Ferizy: gambar asli + semua PNG di folder 'ferizy/' (pose tambahan)."""
    default = os.path.join(assets_dir, "Captain Ferizy.png")
    pool = [default] if os.path.isfile(default) else []
    extra_dir = os.path.join(assets_dir, "ferizy")
    try:
        for name in sorted(os.listdir(extra_dir)):
            if name.lower().endswith((".png", ".webp")):
                pool.append(os.path.join(extra_dir, name))
    except OSError:
        pass
    return pool


def _style_body(body, style, neon):
    """Ubah tampilan gambar sesuai gaya. Bentuk dan pose tidak berubah."""
    rgb = body.convert("RGB")
    alpha = body.split()[3]
    if style == "hologram":
        gray = ImageOps.grayscale(rgb)
        light = tuple(min(255, c + 70) for c in neon)
        tint = ImageOps.colorize(gray, black=(4, 14, 40), white=light, mid=neon)
        arr = np.array(alpha, dtype=np.float32)
        rows = (np.arange(arr.shape[0]) % 9) < 3
        arr = np.where(rows[:, None], arr * 0.55, arr * 0.92)
        out = tint.convert("RGBA")
        out.putalpha(Image.fromarray(arr.astype(np.uint8)))
        return out
    if style == "komik":
        pop = ImageOps.posterize(rgb, 3)
        pop = ImageEnhance.Color(pop).enhance(1.35)
        pop = ImageEnhance.Contrast(pop).enhance(1.15)
        out = pop.convert("RGBA")
        out.putalpha(alpha)
        return out
    return body


def _outline_layers(style, neon):
    """(radius blur, warna) dari terluar ke dalam."""
    if style == "neon":
        return [(11, neon)]
    if style == "hologram":
        return [(7, neon)]
    if style == "komik":
        return [(20, (10, 20, 50)), (12, (255, 255, 255))]
    return [(15, (255, 255, 255))]


def make_ferizy(assets_dir, rng, target_h=1200, left_limit=1430):
    """Kembalikan (sprite RGBA, info). Sprite berisi Ferizy lengkap dengan aura, garis, dan hiasan.
    Gambar dipilih acak dari pool (gambar asli + pose tambahan di folder 'ferizy/'), lalu diberi gaya acak."""
    pool = ferizy_pool(assets_dir)
    if not pool:
        raise FileNotFoundError("Captain Ferizy.png tidak ditemukan")
    # pilih acak; bila sebuah gambar gagal dibaca (mis. format tidak didukung), coba yang lain,
    # dan gambar asli selalu jadi cadangan terakhir
    order = list(pool)
    rng.shuffle(order)
    default_path = os.path.join(assets_dir, "Captain Ferizy.png")
    if os.path.isfile(default_path) and default_path not in order[:1]:
        order = [p_ for p_ in order if p_ != default_path] + [default_path]
    src, asset_path = None, None
    for cand in order:
        try:
            src = Image.open(cand).convert("RGBA")
            asset_path = cand
            break
        except Exception as exc:
            print(f"[POSTER HITECH] gambar '{os.path.basename(cand)}' gagal dibuka: {type(exc).__name__}: {exc}")
    if src is None:
        raise FileNotFoundError("Tidak ada gambar Captain Ferizy yang bisa dibuka")
    is_default = os.path.basename(asset_path).lower() == "captain ferizy.png"
    style = rng.choice(STYLES)
    costume_name, deg = "bawaan", 0
    if is_default:
        costume_name, deg = rng.choice(COSTUMES)
    if deg:
        try:
            src = _recolor_cape(src, deg)
        except Exception as exc:
            print(f"[POSTER HITECH] warna jubah gagal diubah: {type(exc).__name__}: {exc}")
            costume_name = "biru laut"
    s = target_h / src.height
    src = src.resize((max(1, round(src.width * s)), target_h), Image.Resampling.LANCZOS)
    angle = rng.uniform(-4.0, 4.0)
    body = src.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    # pose tambahan bisa berukuran lebih lebar dari kolom poster: batasi lebarnya
    if body.width > 1150:
        k = 1150 / body.width
        body = body.resize((1150, max(1, round(body.height * k))), Image.Resampling.LANCZOS)

    pad = 150
    cw, ch = body.width + 2 * pad, body.height + 2 * pad
    canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    neon = rng.choice(NEON_CHOICES)

    # aura neon dan cincin HUD di belakang
    cx, cy = cw // 2, int(ch * 0.46)
    sx_poster = W - cw + pad - 10               # posisi kiri sprite di poster
    lim = max(300, int(sx_poster + cx - left_limit))   # jari-jari maksimum agar aura tidak menutupi kartu di kiri
    aura_w = min(520, lim)
    _glow_blob(canvas, (cx - aura_w, cy - 560, cx + aura_w, cy + 560), neon, 110, 120, "ellipse")
    ring = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    for rad, wd, a in ((560, 6, 200), (610, 3, 120), (660, 2, 70)):
        rad = min(rad, lim)
        rd.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), outline=neon + (a,), width=wd)
    arc_r = min(585, lim - 10)
    for start in (rng.randint(0, 359), rng.randint(0, 359)):
        rd.arc((cx - arc_r, cy - arc_r, cx + arc_r, cy + arc_r), start, start + 70, fill=neon + (255,), width=14)
    canvas.alpha_composite(ring)

    # garis tepi sesuai gaya + bayangan
    try:
        styled = _style_body(body, style, neon)
    except Exception as exc:
        print(f"[POSTER HITECH] gaya '{style}' gagal: {type(exc).__name__}: {exc}")
        styled, style = body, "stiker"
    alpha = body.split()[3]
    layers = _outline_layers(style, neon)
    grown = None
    for blur, color in layers:
        g = alpha.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: 255 if v > 6 else 0).filter(ImageFilter.GaussianBlur(2))
        if grown is None:
            grown = g
            shadow = Image.new("RGBA", body.size, (0, 0, 0, 255))
            shadow.putalpha(g.point(lambda v: int(v * 0.45)))
            shadow = shadow.filter(ImageFilter.GaussianBlur(14))
            canvas.paste(shadow, (pad + 14, pad + 22), shadow)
            if style in ("neon", "hologram"):
                halo = Image.new("RGBA", body.size, color + (255,))
                halo.putalpha(g.filter(ImageFilter.GaussianBlur(18)).point(lambda v: int(v * 0.7)))
                canvas.paste(halo, (pad, pad), halo)
        ring = Image.new("RGBA", body.size, color + (255,))
        ring.putalpha(g)
        canvas.paste(ring, (pad, pad), ring)
    if style in ("neon", "hologram"):
        # bagian dalam diberi dasar gelap agar warna gambar terbaca di atas aura
        base_fill = Image.new("RGBA", body.size, (8, 16, 38, 255))
        base_fill.putalpha(alpha.point(lambda v: int(v * (0.55 if style == "hologram" else 0.0))))
        canvas.paste(base_fill, (pad, pad), base_fill)
    canvas.paste(styled, (pad, pad), styled)

    # hiasan: tidak menutupi Ferizy (dicek lewat mask)
    occupied = Image.new("L", (cw, ch), 0)
    occupied.paste(grown, (pad, pad))
    occ = occupied.resize((max(1, cw // 8), max(1, ch // 8))).filter(ImageFilter.MaxFilter(5))
    props = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    pd = ImageDraw.Draw(props)
    kinds = rng.sample(["star", "heart", "sparkle", "confetti", "bubble"], 3)
    palette = [neon, AMBER, PINK, CYAN, GREEN, (255, 255, 255)]
    placed = 0
    for _ in range(11):
        kind = rng.choice(kinds)
        for _try in range(40):
            px, py = rng.randint(max(60, int(left_limit - sx_poster)), cw - 60), rng.randint(60, ch - 60)
            if occ.getpixel((min(occ.width - 1, px // 8), min(occ.height - 1, py // 8))) < 20:
                _draw_prop(pd, kind, px, py, rng.randint(26, 52), rng.choice(palette), rng)
                placed += 1
                break
    glow = props.filter(ImageFilter.GaussianBlur(10))
    canvas.alpha_composite(glow)
    canvas.alpha_composite(props)

    bbox = alpha.getbbox() or (0, 0, body.width, body.height)
    head_frac = 0.41 if is_default else 0.5
    info = {
        "costume": costume_name, "neon": neon, "angle": angle, "pad": pad, "props": placed,
        "style": style, "source": os.path.basename(asset_path),
        # perkiraan titik tengah kepala dan puncak topi di dalam sprite
        "head": (pad + bbox[0] + (bbox[2] - bbox[0]) * head_frac, pad + bbox[1] + (bbox[3] - bbox[1]) * 0.30),
        "hat_top": pad + bbox[1],
        "phrase": rng.choice(PHRASES),
    }
    return canvas, info


def _speech_bubble(base, text, anchor_x, bottom_y, tail_x, assets_dir, accent):
    d = ImageDraw.Draw(base, "RGBA")
    font = _font("bold", 56, assets_dir)
    max_w = 800
    words, lines, cur = text.split(), [], ""
    for wd in words:
        trial = (cur + " " + wd).strip()
        if d.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    lines = lines[:3]
    tw = max(d.textlength(t, font=font) for t in lines)
    bw, bh = int(tw + 110), int(len(lines) * 76 + 70)
    x0 = int(min(max(anchor_x - bw / 2, 1430), W - 70 - bw))
    y0 = int(bottom_y - bh)
    box = (x0, y0, x0 + bw, y0 + bh)
    _glow_blob(base, box, accent, 20, 110, radius=48)
    d = ImageDraw.Draw(base, "RGBA")
    tx = int(min(max(tail_x, x0 + 70), x0 + bw - 70))
    d.polygon([(tx - 38, y0 + bh - 6), (tx + 38, y0 + bh - 6), (tx + 6, y0 + bh + 62)], fill=(255, 255, 255, 255))
    d.rounded_rectangle(box, radius=48, fill=(255, 255, 255, 255), outline=accent + (255,), width=7)
    d.polygon([(tx - 34, y0 + bh - 4), (tx + 34, y0 + bh - 4), (tx + 6, y0 + bh + 54)], fill=(255, 255, 255, 255))
    yy = y0 + 36
    for t in lines:
        d.text((x0 + bw / 2, yy), t, font=font, fill=(11, 30, 70), anchor="mt")
        yy += 76


# ----------------------------------------------------------------------------------------------
# Poster
# ----------------------------------------------------------------------------------------------
def _stamp():
    months = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September",
              "Oktober", "November", "Desember"]
    now = datetime.now(timezone(timedelta(hours=7)))
    return f"{now.day} {months[now.month]} {now.year}, {now:%H:%M} WIB"


def _list_rows(base, x, y, w, rows, row_h, color_fn, assets_dir):
    d = ImageDraw.Draw(base, "RGBA")
    f_lab = _font("reg", 34, assets_dir)
    f_val = _font("mono", 34, assets_dir)
    for i, (label, value) in enumerate(rows):
        yy = y + i * row_h
        if i % 2 == 0:
            d.rounded_rectangle((x, yy, x + w, yy + row_h - 6), radius=10, fill=(28, 58, 107, 95))
        d.text((x + 16, yy + (row_h - 6) / 2), _ellipsize(d, label, f_lab, w - 230), font=f_lab, fill=TEXT, anchor="lm")
        d.text((x + w - 16, yy + (row_h - 6) / 2), value, font=f_val, fill=color_fn(i), anchor="rm")


def build_poster(data, assets_dir, rng=None):
    """Bangun poster dan kembalikan bytes PNG (A4, 2480x3508)."""
    import sla_pdf_hitech as hi

    rng = rng or random.SystemRandom()
    p = lambda name: os.path.join(assets_dir, name)

    base = _background(rng)
    d = ImageDraw.Draw(base, "RGBA")

    # ---- header: logo ASDP dan Danantara
    _pill(base, (MARGIN, 70, MARGIN + 600, 230))
    _paste_fit(base, data.get("logo_danantara") or p("Danantara.png"), (MARGIN, 70, MARGIN + 600, 230), pad=26)
    _pill(base, (W - MARGIN - 420, 70, W - MARGIN, 230))
    _paste_fit(base, data.get("logo_asdp") or p("asdp_logo.png"), (W - MARGIN - 420, 70, W - MARGIN, 230), pad=22)

    d = ImageDraw.Draw(base, "RGBA")
    d.text((W / 2, 258), "// SLA PAYMENT PERFORMANCE CENTER", font=_font("mono", 34, assets_dir), fill=CYAN, anchor="mt")
    title = data.get("title") or "SLA DOKUMEN PENAGIHAN"
    f_title = _fit(d, title, "title", 210, W - 2 * MARGIN - 100, assets_dir)
    _glow_blob(base, (W / 2 - 500, 340, W / 2 + 500, 480), CYAN, 60, 40, "ellipse")
    d = ImageDraw.Draw(base, "RGBA")
    d.text((W / 2, 310), title, font=f_title, fill=TEXT, anchor="mt")

    period = str(data.get("period_text") or "-").strip()
    period = re.sub(r"(?i)^periode\s*(dari)?\s*:?\s*", "", period)
    period = re.sub(r"(?i)\s+(sampai|s\.d\.|sd)\s+", " \u2013 ", period).upper() or "-"
    f_per = _fit(d, period, "bold", 46, W - 2 * MARGIN - 330, assets_dir, min_size=28)
    pw = int(d.textlength(period, font=f_per)) + 280
    pw = min(pw, W - 2 * MARGIN)
    px0 = (W - pw) // 2
    d.rounded_rectangle((px0, 545, px0 + pw, 625), radius=40, outline=CYAN + (170,), width=3, fill=(11, 23, 48, 160))
    d.text((px0 + 36, 585), "PERIODE", font=_font("mono", 28, assets_dir), fill=CYAN, anchor="lm")
    d.text((px0 + 200, 585), period, font=f_per, fill=TEXT, anchor="lm")

    # ---- kartu KPI
    avg, kpi = data.get("avg_keu_days"), data.get("kpi_days")
    status = None
    if _ok(avg) and _ok(kpi):
        status = "ON TARGET" if float(avg) <= float(kpi) else "NOT ON TARGET"
    st_col = GREEN if status == "ON TARGET" else (RED if status else MUTED)
    gap = 40
    cw = (W - 2 * MARGIN - 2 * gap) // 3
    cards = [
        ("JUMLAH TRANSAKSI", _int(data.get("total_trx")), "", CYAN),
        ("RATA-RATA SLA KEUANGAN", _num(avg) if _ok(avg) else "-", "hari" if _ok(avg) else "", TEAL),
        ("TARGET KPI", _num(kpi) if _ok(kpi) else "Belum diatur", "hari" if _ok(kpi) else "", st_col if status else AMBER),
    ]
    for i, (label, value, unit, col) in enumerate(cards):
        x0 = MARGIN + i * (cw + gap)
        box = (x0, 680, x0 + cw, 880)
        d = _panel(base, box, border=col, alpha=215, radius=36)
        d.rounded_rectangle((x0 + 4, 710, x0 + 14, 850), radius=5, fill=col + (255,))
        d.text((x0 + 44, 722), label, font=_font("mono", 28, assets_dir), fill=MUTED, anchor="lt")
        f_val = _fit(d, value, "title", 120, cw - 90 - (130 if unit else 0), assets_dir)
        d.text((x0 + 44, 770), value, font=f_val, fill=TEXT, anchor="lt")
        if unit:
            vw = d.textlength(value, font=f_val)
            d.text((x0 + 44 + vw + 18, 838), unit, font=_font("bold", 40, assets_dir), fill=col, anchor="ls")
    if status:
        d.text((MARGIN + 2 * (cw + gap) + cw - 36, 722), status, font=_font("mono", 30, assets_dir), fill=st_col, anchor="rt")

    # ---- kartu SLA per proses
    pr_box = (MARGIN, 920, W - MARGIN, 1650)
    d = _panel(base, pr_box)
    d.text((MARGIN + 44, 950), "// RATA-RATA SLA PER TAHAP PROSES (HARI)", font=_font("mono", 32, assets_dir), fill=CYAN, anchor="lt")
    names, days = data["proc"]["names"], data["proc"]["days"]
    chart = _chart_image(hi.chart_hbars(names, days, size=(4.6, 2.5)), 1400, 590)
    if chart:
        base.paste(chart, (MARGIN + 50, 1010 + (590 - chart.height) // 2), chart)
    else:
        d.text((MARGIN + 700, 1300), "Data proses tidak tersedia", font=_font("mono", 34, assets_dir), fill=MUTED, anchor="mm")
    valid = [(n, v) for n, v in zip(names, days) if _ok(v)][:7]
    top_v = max((v for _, v in valid), default=0)
    low_v = min((v for _, v in valid), default=0)
    lx, lw = 1600, W - MARGIN - 1600 - 50
    row_h = 78
    for i, (n, v) in enumerate(valid):
        yy = 1018 + i * row_h
        col = AMBER if v == top_v else (GREEN if v == low_v else CYAN)
        label = str(n).title() if str(n).isupper() else str(n)
        d.text((lx, yy), _ellipsize(d, label, _font("bold", 34, assets_dir), lw - 230), font=_font("bold", 34, assets_dir), fill=TEXT, anchor="lt")
        d.text((lx + lw, yy), f"{_num(v)} hari", font=_font("mono", 32, assets_dir), fill=col, anchor="rt")
        _databar(base, lx, yy + 46, lw, (v / top_v) if top_v else 0, col, h=14)
        d = ImageDraw.Draw(base, "RGBA")

    # ---- kartu jumlah transaksi (kolom kiri; kolom kanan untuk Ferizy)
    tr_box = (MARGIN, 1710, 1390, 2800)
    d = _panel(base, tr_box, border=TEAL)
    d.text((MARGIN + 44, 1740), "// JUMLAH TRANSAKSI PER PERIODE", font=_font("mono", 32, assets_dir), fill=TEAL, anchor="lt")
    d.text((1390 - 44, 1736), f"TOTAL {_int(data.get('total_trx'))}", font=_font("title", 52, assets_dir), fill=TEXT, anchor="rt")
    periods, counts = data["trx"]["periods"], data["trx"]["counts"]
    chart = _chart_image(hi.chart_bars(periods, counts, size=(4.8, 2.3)), 1200, 560)
    if chart:
        base.paste(chart, (MARGIN + 55, 1800), chart)
    d = ImageDraw.Draw(base, "RGBA")
    rows = [(hi._short_period(p_), _int(c_)) for p_, c_ in zip(periods, counts)][-24:]
    half = math.ceil(len(rows) / 2) if rows else 0
    left_rows, right_rows = rows[:half], rows[half:]
    peak = max((c_ for c_ in counts if _ok(c_)), default=None)
    counts_tail = [c_ for c_ in counts][-24:]

    def _col(i_global):
        c_ = counts_tail[i_global] if 0 <= i_global < len(counts_tail) else None
        return AMBER if (peak is not None and c_ == peak) else TEXT

    row_h2 = min(54, 380 // max(1, half)) if half else 54
    _list_rows(base, MARGIN + 44, 2390, 590, left_rows, row_h2, lambda i: _col(i), assets_dir)
    _list_rows(base, MARGIN + 44 + 620, 2390, 590, right_rows, row_h2, lambda i: _col(i + half), assets_dir)

    # ---- panel status + Kemudi
    st_box = (MARGIN, 2860, 1390, 3160)
    d = _panel(base, st_box, border=st_col if status else CYAN)
    _paste_fit(base, p("Kemudi.png"), (MARGIN + 36, 2895, MARGIN + 290, 3125))
    d = ImageDraw.Draw(base, "RGBA")
    d.text((MARGIN + 330, 2915), "STATUS KPI KEUANGAN", font=_font("mono", 30, assets_dir), fill=MUTED, anchor="lt")
    label = status or "TARGET BELUM DIATUR"
    f_st = _fit(d, label, "title", 120, 1390 - (MARGIN + 330) - 50, assets_dir)
    d.text((MARGIN + 330, 2965), label, font=f_st, fill=st_col if status else AMBER, anchor="lt")
    if _ok(avg) and _ok(kpi):
        d.text((MARGIN + 330, 3090), f"Rata-rata {_num(avg)} hari dari target {_num(kpi)} hari",
               font=_font("reg", 34, assets_dir), fill=TEXT, anchor="lt")

    # ---- logo Transformation + keterangan
    _paste_fit(base, p("Transformation.png"), (MARGIN, 3335, MARGIN + 520, 3470))
    d = ImageDraw.Draw(base, "RGBA")
    d.text((MARGIN + 560, 3402), "Dibuat otomatis oleh SLA Payment Analyzer", font=_font("reg", 30, assets_dir), fill=MUTED, anchor="lm")
    d.text((MARGIN + 560, 3444), _stamp(), font=_font("mono", 26, assets_dir), fill=MUTED, anchor="lm")

    # ---- Captain Ferizy (berubah setiap poster)
    fer_info = None
    try:
        sprite, fer_info = make_ferizy(assets_dir, rng, left_limit=1430)
        sx = W - sprite.width + fer_info["pad"] - 10
        sy = H - sprite.height + fer_info["pad"]
        base.paste(sprite, (sx, sy), sprite)
        head_x = sx + fer_info["head"][0]
        hat_top = sy + fer_info["hat_top"]
        _speech_bubble(base, fer_info["phrase"], head_x, hat_top - 60, head_x - 60, assets_dir, fer_info["neon"])
    except Exception as exc:
        print(f"[POSTER HITECH] Captain Ferizy gagal dibuat: {type(exc).__name__}: {exc}")

    out = io.BytesIO()
    base.convert("RGB").save(out, format="PNG")
    return out.getvalue(), fer_info


if __name__ == "__main__":  # contoh cepat: python sla_poster_hitech.py
    import sys
    here = os.path.dirname(os.path.abspath(__file__))
    months = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
    demo = {
        "period_text": "JANUARI 2026 \u2013 DESEMBER 2026", "total_trx": 48259, "avg_keu_days": 4.04, "kpi_days": 12.0,
        "proc": {"names": ["FUNGSIONAL", "VENDOR", "KEUANGAN", "PERBENDAHARAAN"], "days": [3.2, 4.1, 4.04, 6.6]},
        "trx": {"periods": [f"{m} 2026" for m in months], "counts": [3200, 3400, 3900, 3600, 3300, 3700, 4100, 3800, 3500, 3600, 3300, 3438]},
    }
    for i in range(3):
        png, info = build_poster(demo, here)
        name = os.path.join(here, f"contoh_poster_hitech_{i + 1}.png")
        with open(name, "wb") as fh:
            fh.write(png)
        print("ditulis:", name, info and info["costume"], info and info["phrase"])
