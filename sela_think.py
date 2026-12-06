# -*- coding: utf-8 -*-
"""
Cara "berpikir" otak lokal SELA: memahami salah ketik dan menjawab
beberapa pertanyaan sekaligus. Hanya memakai pustaka bawaan Python.
"""
from __future__ import annotations

import difflib
import re

VOCAB = ("transaksi", "keuangan", "perbendaharaan", "fungsional", "vendor", "cabang", "rata-rata", "berapa",
         "bagaimana", "kenapa", "analisis", "bottleneck", "pembayaran", "permohonan", "tercepat", "terlama",
         "terbanyak", "target", "jumlah", "bandingkan", "tampilkan", "jelaskan", "inflasi", "likuiditas")
_COMMON = {"keuangannya", "transaksinya", "vendornya", "cabangnya", "jumlahnya", "targetnya", "bandingan",
           "tampilan", "jelasnya", "berapaan", "analisa"}
_MEMORY = re.compile(r"^\s*(sela[, ]+)?(tolong |coba |mohon )?(ingat|ingatkan|catat|lupakan|hapus)\b", re.I)
_STARTER = r"(?:apa|siapa|kapan|berapa|bagaimana|gimana|kenapa|mengapa|jelaskan|jelasin|analisis)\b"
_SPLIT = re.compile(r"(?:\?+\s*|\s*[,;]?\s+(?:dan juga|dan|terus|lalu|serta|sekalian)\s+)(?=" + _STARTER + ")", re.I)


def fix_typos(text: str) -> str:
    """Betulkan kata kunci yang salah ketik. Nama, angka, dan kata pendek dibiarkan."""
    if _MEMORY.search(text):
        return text  # isi catatan tidak boleh diubah

    def fix(match):
        word = match.group(0)
        low = word.lower()
        # kata berhuruf kapital di tengah kalimat kemungkinan nama vendor/cabang
        if low in VOCAB or low in _COMMON or (word[0].isupper() and match.start() > 0):
            return word
        close = difflib.get_close_matches(low, VOCAB, n=1, cutoff=0.85)
        return close[0] if close else word

    return re.sub(r"[A-Za-z]{5,}", fix, text)


def split_questions(text: str) -> list:
    """Pecah "apa itu BAST dan berapa 2 x 3" menjadi dua pertanyaan (maksimal tiga)."""
    if _MEMORY.search(text):
        return [text]
    parts = [p.strip(" ?,.") for p in _SPLIT.split(text)]
    parts = [p for p in parts if len(p.split()) >= 2]
    starts_ok = all(re.match(r"(?:sela[, ]+)?" + _STARTER, p, re.I) for p in parts)
    return parts if 2 <= len(parts) <= 3 and starts_ok else [text]


# Tawaran lanjutan setelah jawaban data: (kalimat tawaran, pertanyaan yang dijalankan bila dijawab "iya")
OFFERS = [
    ("Mau saya lanjutkan dengan analisis kondisi keseluruhan?", "analisis kondisi sekarang"),
    ("Mau saya cek juga tahap mana yang paling lama?", "tahap mana yang paling lama"),
    ("Kalau mau, saya bisa tunjukkan siapa yang paling lambat. Lanjut?", "vendor paling lambat"),
]
_YES = re.compile(r"^(iya|ya|yap|yoi|boleh|mau|oke|ok|siap|lanjut|silakan|gas|tentu)( dong| deh| aja| saja| ya| dulu| banget)?$", re.I)
_ENOUGH = re.compile(r"^(sudah|cukup|nggak usah|gak usah|tidak usah|enggak usah)( deh| dulu| ya| makasih| terima kasih)?$", re.I)


def _with_offer(result: dict, state: dict) -> dict:
    """Setelah jawaban data, ajak lanjut seperti teman diskusi (tidak di setiap jawaban)."""
    if not result or result.get("source") != "data" or len(str(result.get("text") or "")) > 900:
        return result
    state["data_answers"] = state.get("data_answers", 0) + 1
    if state["data_answers"] % 2 == 0:  # selang-seling agar tidak cerewet
        return result
    pos = state.get("offer_pos", 0) % len(OFFERS)
    state["offer_pos"] = pos + 1
    sentence, query = OFFERS[pos]
    state["offer"] = query
    result["text"] = str(result["text"]).rstrip() + "\n\n" + sentence
    return result


def think(answer_one, request: dict, state: dict, *args, **kwargs):
    """answer_one = fungsi jawab tunggal. Hasilnya sama bentuk dengan fungsi itu."""
    raw = str(request.get("question") or "")
    offer = state.pop("offer", None)
    plain = " ".join(raw.lower().split()).strip(" ?.!")
    if offer and _YES.match(plain):
        # "iya" atas tawaran SELA: jalankan tawaran itu
        request = dict(request, question=offer)
        raw = offer
        kwargs = dict(kwargs, engine_answer="", engine_kind="fallback")
    elif offer and _ENOUGH.match(plain):
        return {"ok": True, "text": "Siap, kalau ada yang mau dibahas lagi tinggal bilang ya.", "mood": "happy",
                "gesture": "", "source": "persona", "model": "SELA lokal"}
    result = _think_inner(answer_one, raw, request, state, *args, **kwargs)
    return _with_offer(result, state)


def _think_inner(answer_one, raw, request, state, *args, **kwargs):
    fixed = fix_typos(raw)
    # laporan dan panel visual dibuat mesin SELA untuk pertanyaan utuh: jangan diubah
    visual = kwargs.get("engine_kind") == "report" or str(request.get("advisor_mode") or "overview") != "overview"
    parts = [fixed] if visual else split_questions(fixed)
    if len(parts) > 1:
        trial = dict(state)
        results = []
        for part in parts:
            one = dict(kwargs, engine_answer="", engine_kind="fallback")
            result = answer_one(dict(request, question=part), trial, *args, **one)
            if not result or result.get("source") in ("unknown", "error"):
                break
            results.append(result)
        if len(results) == len(parts):
            state.update(trial)
            joined = results[0]
            joined["text"] = "\n\n".join([results[0]["text"]] + ["Lalu, " + r["text"] for r in results[1:]])
            return joined
        if kwargs.get("quick"):
            return None
    return answer_one(dict(request, question=fixed), state, *args, **kwargs)
