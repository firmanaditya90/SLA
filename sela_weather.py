# -*- coding: utf-8 -*-
"""
Prakiraan cuaca untuk SELA dari data terbuka BMKG (gratis, tanpa API key).
Yang dikirim ke BMKG hanya kode wilayah; tidak ada data aplikasi maupun isi pertanyaan.
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

URL = "https://api.bmkg.go.id/publik/prakiraan-cuaca?adm4="
WIB = timezone(timedelta(hours=7))
CACHE_SECONDS = 1800
_CACHE: dict = {}

# Tiap kota diwakili satu kelurahan. (kata kunci) -> (nama tampil, kode adm4)
PLACES = {
    "jakarta pusat": ("Jakarta Pusat", "31.71.03.1001"),
    "jakarta utara": ("Jakarta Utara", "31.72.01.1001"),
    "jakarta barat": ("Jakarta Barat", "31.73.01.1001"),
    "jakarta selatan": ("Jakarta Selatan", "31.74.01.1001"),
    "jakarta timur": ("Jakarta Timur", "31.75.01.1001"),
    "bekasi": ("Bekasi", "32.75.01.1001"),
    "bogor": ("Bogor", "32.71.01.1001"),
    "depok": ("Depok", "32.76.06.1001"),
    "tangerang": ("Tangerang", "36.71.01.1001"),
    "bandung": ("Bandung", "32.73.01.1001"),
    "cilegon": ("Cilegon", "36.72.04.1001"),
    "semarang": ("Semarang", "33.74.01.1001"),
    "surabaya": ("Surabaya", "35.78.01.1001"),
    "banyuwangi": ("Banyuwangi", "35.10.16.1001"),
}
DEFAULT = ("jakarta pusat", "bekasi", "bogor", "bandung")
_ASK = re.compile(r"\bcuaca\b|prakiraan|\bbakal hujan\b|\bhujan (tidak|nggak|enggak|gak|ga)\b|\bsuhu (di|udara)\b")
_SKIP = re.compile(r"pantun|puisi|lelucon|apa itu|ingat|catat")


def wants_weather(q: str) -> bool:
    return bool(_ASK.search(q)) and not _SKIP.search(q)


def places_in(q: str) -> list:
    found = [key for key in PLACES if key in q]
    if not found and "jakarta" in q:
        found = ["jakarta pusat"]
    elif "jakarta" in q and not any(k.startswith("jakarta") for k in found):
        found.insert(0, "jakarta pusat")
    return found


def _fetch(code: str):
    cached = _CACHE.get(code)
    if cached and time.time() - cached[0] < CACHE_SECONDS:
        return cached[1]
    try:
        req = urllib.request.Request(URL + code, headers={"User-Agent": "weather-client"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.load(resp)
        entries = [e for day in data["data"][0]["cuaca"] for e in day]
    except Exception:
        return None
    _CACHE[code] = (time.time(), entries)
    return entries


def _pick_entry(entries, now_utc: datetime, tomorrow: bool):
    dated = []
    for e in entries:
        try:
            dated.append((datetime.strptime(e["utc_datetime"], "%Y-%m-%d %H:%M:%S"), e))
        except Exception:
            continue
    if tomorrow:
        # sekitar tengah hari WIB (05.00 UTC) keesokan harinya
        target = ((now_utc + timedelta(hours=7)).replace(hour=5, minute=0, second=0, microsecond=0)
                  + timedelta(days=1))
    else:
        target = now_utc
    near = [(abs((t - target).total_seconds()), i, e) for i, (t, e) in enumerate(dated)]
    near = [n for n in near if n[0] <= 3 * 3600]  # data basi tidak dipakai
    return min(near)[2] if near else None


def weather_reply(q: str, fetch=_fetch, now_utc: datetime | None = None) -> str:
    keys = places_in(q)
    unknown_place = not keys and re.search(r"\b(di|kota|daerah) (?!sini|luar|kantor)[a-z]{4,}", q)
    if unknown_place:
        names = ", ".join(v[0] for v in PLACES.values())
        return f"Maaf, kota itu belum ada di daftarku. Yang bisa aku cek: {names}."
    keys = (keys or list(DEFAULT))[:5]
    now_utc = now_utc or datetime.now(timezone.utc).replace(tzinfo=None)
    tomorrow = "besok" in q
    with ThreadPoolExecutor(max_workers=len(keys)) as pool:
        results = list(pool.map(lambda k: fetch(PLACES[k][1]), keys))
    lines, rainy = [], False
    for key, entries in zip(keys, results):
        entry = _pick_entry(entries or [], now_utc, tomorrow)
        if not entry:
            continue
        desc = str(entry.get("weather_desc") or "-")
        rainy = rainy or "hujan" in desc.lower() or "petir" in desc.lower()
        local = str(entry.get("local_datetime") or "")[11:16]
        lines.append(f"{PLACES[key][0]}: {desc.lower()}, {entry.get('t')} derajat, "
                     f"kelembapan {entry.get('hu')} persen (pukul {local} waktu setempat).")
    if not lines:
        return "Maaf, data cuaca BMKG sedang tidak bisa diambil. Coba lagi sebentar ya, atau cek langsung di situs BMKG."
    head = "Ini prakiraan untuk besok siang ya:" if tomorrow else "Ini prakiraan cuaca terdekat ya:"
    tail = "Jangan lupa bawa payung ya." if rainy else "Semoga aktivitasnya lancar."
    return "\n".join([head] + lines + [tail, "Sumber: BMKG."])
