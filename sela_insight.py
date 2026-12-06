# -*- coding: utf-8 -*-
"""
Analisis otomatis untuk otak lokal SELA: kondisi, penyebab, dan saran.
Semua angka dihitung dari seluruh baris data; tidak memakai internet.
"""
from __future__ import annotations

import re

STAGE_LABEL = {"FUNGSIONAL": "Fungsional", "VENDOR": "Vendor", "KEUANGAN": "Keuangan",
               "PERBENDAHARAAN": "Perbendaharaan"}
MONTHS = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
          "Agustus", "September", "Oktober", "November", "Desember"]
MIN_ROWS = 20  # kelompok yang lebih kecil terlalu mudah menyesatkan

_ASK = re.compile(r"\b(analisis|analisa|analisakan|evaluasi|insight|diagnosa|penyebab|"
                  r"(kenapa|mengapa) .*(lambat|lama|telat)|apa yang (perlu|harus) (diperbaiki|dibenahi|diperhatikan))\b")
# Menyebut waktu, tahap, atau objek tertentu -> dijawab mesin data yang sudah ada.
_SPECIFIC = re.compile(r"\d|\b(januari|februari|maret|april|mei|juni|juli|agustus|september|oktober|november|desember|"
                       r"bulan|tahun|cabang|vendor|pt|cv|nomor|spm|jenis|fungsional|keuangan|perbendaharaan)\b")


def wants_insight(q: str) -> bool:
    return bool(_ASK.search(q)) and not _SPECIFIC.search(q)


def _num(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def _month(key: str) -> str:
    return f"{MONTHS[int(key[5:7])]} {key[:4]}"


def build_insight(frame, kpi=None):
    """frame = SelaIndex.frame (kolom tahap dalam detik, month_key, vendor)."""
    valid = frame[frame["TOTAL WAKTU"] >= 0]
    total = valid["TOTAL WAKTU"]
    if total.empty:
        return None
    parts = [f"Secara keseluruhan, rata-rata proses {_num(total.mean() / 86400)} hari, "
             f"dengan nilai tengah {_num(total.median() / 86400)} hari."]

    means = {}
    for stage in STAGE_LABEL:
        values = frame[stage].dropna()
        values = values[values >= 0]
        if len(values):
            means[stage] = values.mean() / 86400
    worst = max(means, key=means.get) if means else None
    if worst:
        parts.append(f"Tahap paling lama adalah {STAGE_LABEL[worst]}, rata-rata {_num(means[worst])} hari.")

    try:
        target = float(kpi)
    except (TypeError, ValueError):
        target = None
    if target is not None and "KEUANGAN" in means:
        verdict = "masih di dalam" if means["KEUANGAN"] <= target else "sudah melewati"
        parts.append(f"Tahap Keuangan {_num(means['KEUANGAN'])} hari, {verdict} target {_num(target)} hari.")

    monthly = valid.dropna(subset=["month_key"]).groupby("month_key")["TOTAL WAKTU"].agg(["mean", "size"]).sort_index()
    monthly = monthly[monthly["size"] >= MIN_ROWS]
    if len(monthly) >= 2:
        diff = (monthly["mean"].iloc[-1] - monthly["mean"].iloc[-2]) / 86400
        trend = "relatif sama" if abs(diff) < 0.05 else f"{'lebih lambat' if diff > 0 else 'lebih cepat'} {_num(abs(diff))} hari"
        parts.append(f"Dibanding {_month(monthly.index[-2])}, {_month(monthly.index[-1])} {trend} "
                     "(bulan terakhir bisa saja belum lengkap).")

    # Penyumbang keterlambatan: jumlah kelebihan waktu di atas rata-rata keseluruhan.
    named = valid.assign(excess=((total - total.mean()) / 86400).clip(lower=0))
    named = named[~named["vendor"].astype(str).str.strip().str.lower().isin(["", "nan"])]
    groups = named.groupby("vendor").agg(excess=("excess", "sum"), size=("excess", "size"), mean=("TOTAL WAKTU", "mean"))
    groups = groups[(groups["size"] >= MIN_ROWS) & (groups["excess"] > 0)].nlargest(3, "excess")
    if len(groups):
        listed = "; ".join(f"{name} ({int(size)} transaksi, rata-rata {_num(mean / 86400)} hari)"
                           for name, size, mean in zip(groups.index, groups["size"], groups["mean"]))
        parts.append(f"Penyumbang keterlambatan terbesar (vendor atau cabang): {listed}.")

    if worst:
        parts.append(f"Saran saya: mulai dari tahap {STAGE_LABEL[worst]}, cek kelengkapan dokumen pada penyumbang di atas, "
                     "lalu pantau lagi bulan depan. Ini petunjuk awal dari angka, penyebab pastinya perlu dikonfirmasi ke unit terkait.")
    return "\n".join(parts)
