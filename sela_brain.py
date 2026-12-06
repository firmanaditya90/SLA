# -*- coding: utf-8 -*-
"""
SELA Brain — otak percakapan AI untuk SELA (SLA Payment Analyzer).

Modul ini sengaja dipisah dari sla_app.py supaya:
  * fitur lama tidak tersentuh (mesin jawaban SELA versi lama tetap jalan),
  * API key LLM hanya ada di server (st.secrets), tidak pernah dikirim ke browser,
  * bila AI tidak aktif / gagal, SELA otomatis kembali ke mode lokal seperti biasa.

Alur singkat:
  browser (SELA) -> jembatan komponen (sela_bridge/index.html) -> Python (modul ini)
  -> LLM (Gemini / Claude / OpenAI-compatible) -> jawaban kembali ke SELA.

Angka-angka tetap dihitung oleh aplikasi (pandas), LLM hanya merangkai bahasa,
bercakap-cakap, dan menjawab pengetahuan umum.
"""
from __future__ import annotations

import json
import math
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests

# ---------------------------------------------------------------------------
# Konfigurasi provider
# ---------------------------------------------------------------------------
PROVIDERS = {
    "gemini": {
        "label": "Google Gemini",
        "models": ["gemini-flash-latest", "gemini-2.5-flash"],
        "env": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    },
    "anthropic": {
        "label": "Anthropic Claude",
        "models": ["claude-haiku-5-5", "claude-sonnet-5-5"],
        "env": ("ANTHROPIC_API_KEY", "CLAUDE_API_KEY"),
    },
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "models": ["gpt-5-mini", "gpt-4.1-mini", "gpt-4o-mini"],
        "env": ("OPENAI_API_KEY",),
    },
    "groq": {
        "label": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "models": ["llama-3.3-70b-versatile"],
        "env": ("GROQ_API_KEY",),
    },
    "openrouter": {
        "label": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1",
        "models": ["openrouter/auto"],
        "env": ("OPENROUTER_API_KEY",),
    },
    "deepseek": {
        "label": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "models": ["deepseek-chat"],
        "env": ("DEEPSEEK_API_KEY",),
    },
}
PROVIDER_ALIASES = {
    "google": "gemini", "gemini": "gemini",
    "claude": "anthropic", "anthropic": "anthropic",
    "openai": "openai", "chatgpt": "openai", "gpt": "openai",
    "groq": "groq", "openrouter": "openrouter", "deepseek": "deepseek",
    "openai_compatible": "openai", "custom": "openai",
}

WIB = timezone(timedelta(hours=7))
STAGES = ("FUNGSIONAL", "VENDOR", "KEUANGAN", "PERBENDAHARAAN", "TOTAL WAKTU")
STAGE_SHORT = {"FUNGSIONAL": "FUNG", "VENDOR": "VEND", "KEUANGAN": "KEU",
               "PERBENDAHARAAN": "PERB", "TOTAL WAKTU": "TOTAL"}


def _read_secret(secrets, key, default=None):
    """Ambil nilai dari st.secrets (flat atau bagian [sela_ai]) lalu env var."""
    candidates = []
    try:
        if secrets is not None:
            try:
                section = secrets.get("sela_ai", None)
            except Exception:
                section = None
            if section is not None:
                short = key.lower().replace("sela_ai_", "")
                try:
                    candidates.append(section.get(short))
                    candidates.append(section.get(key))
                except Exception:
                    pass
            try:
                candidates.append(secrets.get(key))
            except Exception:
                pass
    except Exception:
        pass
    candidates.append(os.environ.get(key))
    for value in candidates:
        if value not in (None, ""):
            return value
    return default


def _as_bool(value, default=True):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() not in ("0", "false", "no", "off", "tidak", "nonaktif")


def load_config(secrets=None) -> dict:
    """Baca konfigurasi SELA AI. Tidak pernah melempar error."""
    cfg = {
        "enabled": False, "provider": None, "label": "Mode lokal", "api_key": None,
        "models": [], "base_url": None, "mode": "all", "temperature": 0.7,
        "max_context_chars": 40000, "max_output_tokens": 900, "timeout": 40,
        "per_minute": 15, "per_session": 400, "reason": "",
    }
    try:
        if not _as_bool(_read_secret(secrets, "SELA_AI_ENABLED"), True):
            cfg["reason"] = "SELA_AI_ENABLED dimatikan di Secrets."
            return cfg
        provider = _read_secret(secrets, "SELA_AI_PROVIDER")
        api_key = _read_secret(secrets, "SELA_AI_API_KEY")
        provider = PROVIDER_ALIASES.get(str(provider).strip().lower(), None) if provider else None
        if not api_key:
            # Deteksi otomatis dari nama key yang umum dipakai.
            order = [provider] if provider else []
            order += [p for p in PROVIDERS if p not in order]
            for name in order:
                for env_key in PROVIDERS[name]["env"]:
                    value = _read_secret(secrets, env_key)
                    if value:
                        provider, api_key = name, value
                        break
                if api_key:
                    break
        if not api_key:
            cfg["reason"] = "Belum ada API key AI di Secrets."
            return cfg
        if not provider:
            provider = "gemini"
        info = PROVIDERS[provider]
        model = _read_secret(secrets, "SELA_AI_MODEL")
        models = [str(model).strip()] if model else []
        models += [m for m in info["models"] if m not in models]
        cfg.update({
            "enabled": True, "provider": provider, "label": info["label"],
            "api_key": str(api_key).strip(), "models": models,
            "base_url": str(_read_secret(secrets, "SELA_AI_BASE_URL", info.get("base_url") or "")).rstrip("/") or None,
            "mode": str(_read_secret(secrets, "SELA_AI_MODE", "all")).strip().lower(),
        })
        for key, name, cast in (("temperature", "SELA_AI_TEMPERATURE", float),
                                ("max_context_chars", "SELA_AI_MAX_CONTEXT_CHARS", int),
                                ("max_output_tokens", "SELA_AI_MAX_OUTPUT_TOKENS", int),
                                ("timeout", "SELA_AI_TIMEOUT", int),
                                ("per_minute", "SELA_AI_LIMIT_PER_MINUTE", int),
                                ("per_session", "SELA_AI_LIMIT_PER_SESSION", int)):
            value = _read_secret(secrets, name)
            if value not in (None, ""):
                try:
                    cfg[key] = cast(value)
                except Exception:
                    pass
        if cfg["mode"] not in ("all", "fallback"):
            cfg["mode"] = "all"
    except Exception as exc:  # konfigurasi rusak -> mode lokal, aplikasi tetap jalan
        cfg["enabled"] = False
        cfg["reason"] = f"Konfigurasi AI tidak terbaca: {exc}"
    return cfg


def public_config(cfg: dict) -> dict:
    """Versi aman untuk dikirim ke browser (tanpa API key)."""
    return {"enabled": bool(cfg.get("enabled")), "provider": cfg.get("provider"),
            "label": cfg.get("label"), "mode": cfg.get("mode", "all")}


# ---------------------------------------------------------------------------
# Format angka
# ---------------------------------------------------------------------------
def fmt_int(n) -> str:
    try:
        return f"{int(round(float(n))):,}".replace(",", ".")
    except Exception:
        return "-"


def fmt_days(days, with_minutes=True) -> str:
    """0.5 -> '12 jam 0 menit', 10.69 -> '10 hari 16 jam 33 menit'."""
    try:
        if days is None or (isinstance(days, float) and math.isnan(days)):
            return "-"
        total = int(round(float(days) * 86400))
    except Exception:
        return "-"
    d, rem = divmod(total, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    if d > 0:
        return f"{d} hari {h} jam {m} menit" if with_minutes else f"{d} hari {h} jam"
    if h > 0:
        return f"{h} jam {m} menit"
    return f"{m} menit"


def fmt_short(days) -> str:
    """Notasi ringkas untuk tabel konteks: 10h16j, 5j20m, 45m."""
    try:
        if days is None or (isinstance(days, float) and math.isnan(days)):
            return "-"
        total = int(round(float(days) * 86400))
    except Exception:
        return "-"
    d, rem = divmod(total, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    if d > 0:
        return f"{d}h{h}j"
    if h > 0:
        return f"{h}j{m}m"
    return f"{m}m"


# ---------------------------------------------------------------------------
# Normalisasi teks
# ---------------------------------------------------------------------------
MONTHS = {
    "januari": 1, "jan": 1, "january": 1, "februari": 2, "feb": 2, "february": 2,
    "maret": 3, "mar": 3, "march": 3, "april": 4, "apr": 4, "mei": 5, "may": 5,
    "juni": 6, "jun": 6, "june": 6, "juli": 7, "jul": 7, "july": 7,
    "agustus": 8, "agu": 8, "agus": 8, "agt": 8, "aug": 8, "august": 8,
    "september": 9, "sep": 9, "sept": 9, "oktober": 10, "okt": 10, "oct": 10, "october": 10,
    "november": 11, "nov": 11, "desember": 12, "des": 12, "dec": 12, "december": 12,
}
MONTH_NAMES = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
               "Agustus", "September", "Oktober", "November", "Desember"]

NAME_STOP = {
    "pt", "cv", "tbk", "persero", "ud", "pd", "fa", "koperasi", "kantor", "gm", "cabang",
    "the", "and", "dan", "of", "sh", "mkn", "m", "kn", "se", "st", "ir", "dr", "drs", "co",
    "ltd", "inc", "corp", "group", "indonesia", "nusantara", "jaya", "utama", "mandiri",
    "sejahtera", "abadi", "makmur", "karya", "sentosa", "perkasa", "prima", "bersama",
}
QUESTION_STOP = {
    "berapa", "bulan", "tahun", "transaksi", "sla", "vendor", "jenis", "payment", "pembayaran",
    "rata", "rata2", "total", "jumlah", "data", "proses", "keuangan", "fungsional",
    "perbendaharaan", "waktu", "hari", "jam", "menit", "paling", "lama", "cepat", "lambat",
    "terbanyak", "tercepat", "terlama", "terlambat", "apa", "siapa", "mana", "bagaimana",
    "gimana", "kenapa", "mengapa", "yang", "dan", "di", "ke", "dari", "untuk", "dengan",
    "pada", "ini", "itu", "ada", "tidak", "bisa", "tolong", "coba", "saya", "aku", "kamu",
    "sela", "berikan", "kasih", "tampilkan", "bandingkan", "analisis", "analisa", "nomor",
    "permohonan", "spm", "asdp", "status", "detail", "info", "informasi", "tentang", "soal",
    "dong", "ya", "nih", "sih", "deh", "kak", "mbak", "mba", "bu", "pak", "halo", "hai",
    "tolong", "minta", "mau", "ingin", "lihat", "cek", "cari", "carikan", "dalam", "sampai",
    "hingga", "versus", "vs", "atau", "juga", "lagi", "sudah", "belum", "masih", "akan",
    "tren", "trend", "grafik", "tabel", "poster", "ringkasan", "direksi", "rekap", "laporan",
    "lebih", "kurang", "dibanding", "dibandingkan", "periode", "kpi", "target", "tahap",
    "tahapan", "bottleneck", "growth", "naik", "turun", "per", "setiap", "tiap", "semua",
    "seluruh", "sekarang", "terakhir", "pertama", "nilai", "banyak", "sedikit", "cabangnya",
    "vendornya", "kantor",
}
QUESTION_STOP |= set(MONTHS)


def _norm(text) -> str:
    text = str(text or "").lower()
    text = re.sub(r"[^0-9a-zà-ÿ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _vendor_core(name: str) -> str:
    """'1020003177 - PT. VAN TECHNO SAA' -> 'pt van techno saa'."""
    s = re.sub(r"^\s*\d{3,}\s*-\s*", "", str(name or ""))
    return _norm(s)


# ---------------------------------------------------------------------------
# Indeks data (dibangun sekali per versi data, dibagi antar sesi)
# ---------------------------------------------------------------------------
_INDEX_CACHE: dict = {}
_INDEX_LOCK = threading.Lock()


def _choose(cols, candidates):
    upper = {str(c).upper().strip(): c for c in cols}
    for cand in candidates:
        if cand in upper:
            return upper[cand]
    return None


class SelaIndex:
    def __init__(self, raw: pd.DataFrame, period_col: str, parse_sla, parse_period):
        cols = list(raw.columns)
        self.period_col = period_col
        self.trx_col = _choose(cols, ["JENIS TRANSAKSI", "JENIS_TRANSAKSI", "TRANSAKSI"])
        self.vendor_col = _choose(cols, ["NAMA VENDOR", "NAMA CABANG", "CABANG"])
        self.nomor_col = _choose(cols, ["NO PERMOHONAN", "NOMOR PERMOHONAN", "NO. PERMOHONAN",
                                        "NOMOR REQUEST", "REQUEST NUMBER"])
        frame = pd.DataFrame(index=raw.index)
        labels = raw[period_col].astype(str) if period_col in raw.columns else pd.Series("", index=raw.index)
        uniq = {}
        for value in labels.unique():
            try:
                uniq[value] = parse_period(value)
            except Exception:
                uniq[value] = pd.NaT
        stamps = pd.to_datetime(labels.map(uniq), errors="coerce")
        frame["periode"] = labels
        frame["month_key"] = stamps.dt.strftime("%Y-%m")
        frame["year"] = stamps.dt.year.astype("Int64").astype(str).replace("<NA>", None)
        for key, col in (("trx", self.trx_col), ("vendor", self.vendor_col), ("nomor", self.nomor_col)):
            if col and col in raw.columns:
                frame[key] = raw[col].fillna("").astype(str).str.strip()
            else:
                frame[key] = ""
        for stage in STAGES:
            if stage in raw.columns:
                series = raw[stage]
                if pd.api.types.is_numeric_dtype(series):
                    frame[stage] = pd.to_numeric(series, errors="coerce").astype("float64")
                else:
                    text = series.astype("string")
                    mapping = {}
                    for value in text.dropna().unique():
                        try:
                            mapping[value] = parse_sla(value)
                        except Exception:
                            mapping[value] = None
                    frame[stage] = pd.to_numeric(text.map(mapping), errors="coerce").astype("float64")
            else:
                frame[stage] = float("nan")
        self.frame = frame
        self.rows = int(len(frame))

        # vendor vocabulary
        vendors = [v for v in frame["vendor"].unique().tolist() if v and v.lower() != "nan"]
        self.vendor_names = vendors
        self.vendor_tokens = {}
        self.vendor_first = {}
        self.vendor_all_stop = {}
        df_count: dict = {}
        for v in vendors:
            toks = {t for t in _vendor_core(v).split() if len(t) >= 3 and t not in NAME_STOP and not t.isdigit()}
            if not toks:  # mis. "Kantor Pusat" -> pakai semua token
                toks = {t for t in _vendor_core(v).split() if len(t) >= 3 and not t.isdigit()}
            self.vendor_tokens[v] = toks
            ordered = [t for t in _vendor_core(v).split() if t in toks]
            self.vendor_first[v] = ordered[0] if ordered else None
            self.vendor_all_stop[v] = not any(t not in NAME_STOP for t in toks)
            for t in toks:
                df_count[t] = df_count.get(t, 0) + 1
        n = max(len(vendors), 1)
        self.idf = {t: math.log((n + 1) / (c + 0.5)) for t, c in df_count.items()}
        self.vendor_code = {}
        for v in vendors:
            m = re.match(r"^\s*(\d{4,})\s*-", v)
            if m:
                self.vendor_code.setdefault(m.group(1), []).append(v)
        self.trx_names = [t for t in frame["trx"].unique().tolist() if t and t.lower() != "nan"]
        self._global_context = None


def get_index(source_version: str, raw: pd.DataFrame, period_col: str, parse_sla, parse_period) -> SelaIndex | None:
    if raw is None or not isinstance(raw, pd.DataFrame) or raw.empty:
        return None
    key = (str(source_version), str(period_col), int(len(raw)))
    with _INDEX_LOCK:
        idx = _INDEX_CACHE.get(key)
        if idx is None:
            idx = SelaIndex(raw, period_col, parse_sla, parse_period)
            if len(_INDEX_CACHE) >= 2:
                _INDEX_CACHE.pop(next(iter(_INDEX_CACHE)))
            _INDEX_CACHE[key] = idx
    return idx


def warm_index_async(source_version: str, raw: pd.DataFrame, period_col: str, parse_sla, parse_period) -> None:
    """Bangun indeks di background saat SELA dibuka, agar pertanyaan AI pertama tidak lambat."""
    if raw is None or not isinstance(raw, pd.DataFrame) or raw.empty:
        return
    key = (str(source_version), str(period_col), int(len(raw)))
    if key in _INDEX_CACHE or key in _WARMING:
        return
    _WARMING.add(key)

    def _run():
        try:
            get_index(source_version, raw, period_col, parse_sla, parse_period)
        except Exception:
            pass
        finally:
            _WARMING.discard(key)
    threading.Thread(target=_run, name="sela-index-warmup", daemon=True).start()


_WARMING: set = set()


# ---------------------------------------------------------------------------
# Statistik bantu dari indeks
# ---------------------------------------------------------------------------
def _stage_means(frame: pd.DataFrame) -> dict:
    out = {}
    for s in STAGES:
        vals = frame[s].dropna()
        vals = vals[vals >= 0]
        out[s] = float(vals.mean()) / 86400.0 if len(vals) else None
    return out


def _stage_line(frame: pd.DataFrame, short=True) -> str:
    means = _stage_means(frame)
    f = fmt_short if short else fmt_days
    return ", ".join(f"{STAGE_SHORT[s]} {f(means[s])}" for s in STAGES if means[s] is not None)


def _volume_table(frame: pd.DataFrame, key: str, limit: int) -> list:
    if frame.empty:
        return []
    g = frame.groupby(key, sort=False)
    counts = g.size().sort_values(ascending=False).head(limit)
    total = g["TOTAL WAKTU"].mean()
    rows = []
    for name, cnt in counts.items():
        if not name or str(name).lower() == "nan":
            continue
        avg = total.get(name)
        rows.append((str(name), int(cnt), (float(avg) / 86400.0) if pd.notna(avg) else None))
    return rows


def _global_extra(idx: SelaIndex) -> str:
    if idx._global_context is not None:
        return idx._global_context
    f = idx.frame
    lines = []
    # Distribusi SLA total per tahun
    lines.append("[DISTRIBUSI SLA TOTAL PER TAHUN] (persentase transaksi dengan TOTAL WAKTU valid)")
    bins = [0, 3, 7, 14, 30, float("inf")]
    labels = ["<=3h", "3-7h", "7-14h", "14-30h", ">30h"]
    for year, g in f.dropna(subset=["year"]).groupby("year", sort=True):
        days = g["TOTAL WAKTU"].dropna() / 86400.0
        days = days[days >= 0]
        if not len(days):
            continue
        cats = pd.cut(days, bins=bins, labels=labels, include_lowest=True)
        pct = cats.value_counts(normalize=True).reindex(labels).fillna(0) * 100
        median = float(days.median())
        lines.append(f"{year}: " + ", ".join(f"{k} {v:.1f}%" for k, v in pct.items())
                     + f"; median {fmt_short(median)} (n={fmt_int(len(days))})")
    # Vendor dengan volume terbanyak per tahun
    lines.append("")
    lines.append("[VENDOR/CABANG DENGAN TRANSAKSI TERBANYAK PER TAHUN] nama | jumlah trx | rata2 SLA total")
    for year, g in f.dropna(subset=["year"]).groupby("year", sort=True):
        rows = _volume_table(g, "vendor", 10)
        lines.append(f"{year}: " + "; ".join(f"{n} | {fmt_int(c)} | {fmt_short(a)}" for n, c, a in rows))
    rows = _volume_table(f, "vendor", 15)
    lines.append("Keseluruhan: " + "; ".join(f"{n} | {fmt_int(c)} | {fmt_short(a)}" for n, c, a in rows))
    idx._global_context = "\n".join(lines)
    return idx._global_context


# ---------------------------------------------------------------------------
# Konteks data dari payload SELA (agregat yang sama dengan yang dipakai SELA lama)
# ---------------------------------------------------------------------------
def _section_year(payload) -> str:
    rows = payload.get("history_year_stats") or []
    if not rows:
        rows = payload.get("process_year_stats") or []
    if not rows:
        return ""
    out = ["[PER TAHUN] tahun | jumlah trx | bulan tersedia | " + " | ".join(STAGE_SHORT[s] for s in STAGES)]
    for r in rows:
        months = r.get("months_present")
        mtxt = f"{len(months)} bln ({MONTH_NAMES[min(months)]}-{MONTH_NAMES[max(months)]})" if months else "-"
        out.append(f"{r.get('year')} | {fmt_int(r.get('count'))} | {mtxt} | "
                   + " | ".join(fmt_short(r.get(s)) for s in STAGES))
    return "\n".join(out)


def _section_month(payload) -> str:
    rows = payload.get("history_month_stats") or payload.get("process_month_stats") or []
    if not rows:
        return ""
    out = ["[PER BULAN] bulan | jumlah trx | " + " | ".join(STAGE_SHORT[s] for s in STAGES)]
    for r in rows:
        mk = str(r.get("month_key") or "")
        label = mk
        try:
            label = f"{MONTH_NAMES[int(mk[5:7])]} {mk[:4]}"
        except Exception:
            pass
        out.append(f"{label} | {fmt_int(r.get('count'))} | " + " | ".join(fmt_short(r.get(s)) for s in STAGES))
    return "\n".join(out)


def _section_trx_year(payload) -> str:
    rows = payload.get("process_transaction_year_stats") or []
    if not rows:
        return ""
    rows = sorted(rows, key=lambda r: (str(r.get("year")), -int(r.get("count") or 0)))
    out = ["[JENIS TRANSAKSI PER TAHUN] tahun | jenis | jumlah trx | " + " | ".join(STAGE_SHORT[s] for s in STAGES)]
    for r in rows:
        out.append(f"{r.get('year')} | {r.get('name')} | {fmt_int(r.get('count'))} | "
                   + " | ".join(fmt_short(r.get(s)) for s in STAGES))
    return "\n".join(out)


def _section_rank(payload, key, title) -> str:
    rows = payload.get(key) or []
    if not rows:
        return ""
    out = [f"[{title}] nama | jumlah trx | rata2 SLA total"]
    for r in rows:
        out.append(f"{r.get('name')} | {fmt_int(r.get('count'))} | {fmt_short(r.get('avg_sla_days'))}")
    return "\n".join(out)


def _section_branch(payload) -> str:
    rows = payload.get("branch_year_stats") or []
    if not rows:
        return ""
    meta = payload.get("branch_year_meta") or {}
    out = [f"[CABANG PER TAHUN — SLA FUNGSIONAL, urut tercepat] ({meta.get('definition', '')}) "
           "tahun | cabang | jumlah trx | rata2 SLA fungsional"]
    for r in rows:
        out.append(f"{r.get('year')} | {r.get('name')} | {fmt_int(r.get('count'))} | {fmt_short(r.get('avg_sla_days'))}")
    return "\n".join(out)


def _section_vendor_year(payload) -> str:
    rows = payload.get("process_vendor_year_stats") or []
    if not rows:
        return ""
    rows = sorted(rows, key=lambda r: (str(r.get("year")), -int(r.get("count") or 0)))
    out = ["[VENDOR PER TAHUN — detail tahapan] tahun | vendor | jumlah trx | "
           + " | ".join(STAGE_SHORT[s] for s in STAGES)]
    for r in rows:
        out.append(f"{r.get('year')} | {r.get('name')} | {fmt_int(r.get('count'))} | "
                   + " | ".join(fmt_short(r.get(s)) for s in STAGES))
    return "\n".join(out)


def _section_active(active: dict | None, label: str) -> str:
    if not active:
        return ""
    m = active.get("metrics") or {}
    if not m:
        return ""
    lines = [f"[FILTER DASHBOARD AKTIF] ({label})",
             f"Jumlah trx {fmt_int(m.get('transaction_count'))}, periode {m.get('period_first')} s.d. {m.get('period_last')}, "
             f"rata2 SLA total {fmt_days(m.get('avg_sla_days'))}."]
    bott = m.get("bottleneck") or {}
    if bott:
        lines.append(f"Bottleneck tahapan: {bott.get('name')} ({fmt_days(bott.get('avg_sla_days'))}).")
    proses = active.get("proses_stats") or []
    if proses:
        lines.append("Tahapan: " + ", ".join(f"{p.get('name')} {fmt_short(p.get('avg_sla_days'))}" for p in proses))
    trx = active.get("transaction_stats") or []
    if trx:
        lines.append("Jenis transaksi (urut SLA terlama): " + "; ".join(
            f"{t.get('name')} {fmt_int(t.get('count'))} trx {fmt_short(t.get('avg_sla_days'))}" for t in trx[:10]))
    return "\n".join(lines)


def build_data_context(payload: dict, idx: SelaIndex | None, kpi_days=None,
                       active_label: str = "", max_chars: int = 60000) -> str:
    if not payload or (payload.get("meta") or {}).get("status") == "empty":
        return "[DATA] Belum ada data SLA yang aktif di aplikasi."
    m = payload.get("metrics") or {}
    meta = payload.get("meta") or {}
    head = [
        "[CAKUPAN DATA] Seluruh file Excel SLA yang diunggah (default jawaban SELA).",
        f"Total {fmt_int(m.get('transaction_count'))} transaksi, periode {m.get('period_first')} s.d. {m.get('period_last')}. "
        f"Kolom: periode={meta.get('periode_col')}, jenis={meta.get('trx_col')}, vendor={meta.get('vendor_col')}, "
        f"nomor={meta.get('nomor_col')}.",
        f"Rata-rata SLA TOTAL WAKTU seluruh data: {fmt_days(m.get('avg_sla_days'))}.",
    ]
    if m.get("latest_growth_pct") is not None:
        head.append(f"Volume periode terakhir ({m.get('period_last')}) {fmt_int(m.get('latest_count'))} trx vs periode "
                    f"sebelumnya {fmt_int(m.get('prev_count'))} trx (growth {m.get('latest_growth_pct')}%). "
                    "Catatan: periode terakhir bisa saja belum lengkap datanya.")
    bott = m.get("bottleneck") or {}
    if bott:
        head.append(f"Bottleneck tahapan terbesar: {bott.get('name')} ({fmt_days(bott.get('avg_sla_days'))}).")
    if kpi_days not in (None, ""):
        head.append(f"Target KPI Verifikasi Dokumen (tahap KEUANGAN) yang diset admin: {kpi_days} hari.")
    proses = payload.get("proses_stats") or []
    if proses:
        head.append("Rata-rata per tahapan (seluruh data): " + ", ".join(
            f"{p.get('name')} {fmt_days(p.get('avg_sla_days'))} (n={fmt_int(p.get('valid_count'))})" for p in proses))

    sections = [
        "\n".join(head),
        _section_active(payload.get("active_scope"), active_label),
        _section_year(payload),
        _section_trx_year(payload),
        _section_rank(payload, "transaction_stats", "JENIS TRANSAKSI KESELURUHAN — urut SLA terlama"),
        _section_month(payload),
        _global_extra(idx) if idx is not None else "",
        _section_rank(payload, "vendor_stats", "VENDOR DENGAN RATA2 SLA TERLAMA (semua, termasuk volume kecil)"),
        _section_rank(payload, "nomor_stats", "NOMOR PERMOHONAN DENGAN SLA TERLAMA"),
        _section_branch(payload),
        _section_vendor_year(payload),
    ]
    out, used = [], 0
    for sec in sections:
        if not sec:
            continue
        if used + len(sec) + 2 > max_chars:
            room = max_chars - used - 200
            if room > 1500:
                cut = sec[:room].rsplit("\n", 1)[0]
                out.append(cut + "\n(… bagian ini dipotong karena batas panjang konteks)")
                used += len(cut)
            break
        out.append(sec)
        used += len(sec) + 2
    return "\n\n".join(out)


# ---------------------------------------------------------------------------
# Retrieval: cari entitas yang disebut di pertanyaan langsung dari data mentah
# ---------------------------------------------------------------------------
def _mentioned_periods(question: str):
    q = question.lower()
    years = set(re.findall(r"(?:19|20)\d{2}", q))
    months = []
    now = datetime.now(WIB)
    prev_month = (now.replace(day=1) - timedelta(days=1))
    if re.search(r"bulan (ini|sekarang)", q):
        months.append(f"{now.year}-{now.month:02d}")
    if re.search(r"bulan (lalu|kemarin|kemaren|sebelumnya)", q):
        months.append(f"{prev_month.year}-{prev_month.month:02d}")
    if re.search(r"tahun (ini|sekarang)", q):
        years.add(str(now.year))
    if re.search(r"tahun (lalu|kemarin|kemaren|sebelumnya)", q):
        years.add(str(now.year - 1))
    years = sorted(years)
    for m in re.finditer(r"([a-z]+)[\s\-/']*((?:19|20)\d{2})", q):
        name, year = m.group(1), m.group(2)
        if name in MONTHS:
            months.append(f"{year}-{MONTHS[name]:02d}")
    for m in re.finditer(r"\b(\d{1,2})[/\-]((?:19|20)\d{2})\b", q):
        mm = int(m.group(1))
        if 1 <= mm <= 12:
            months.append(f"{m.group(2)}-{mm:02d}")
    return years, sorted(set(months))


def _match_vendors(idx: SelaIndex, question: str, limit=4):
    qn = _norm(question)
    q_tokens = {t for t in qn.split() if len(t) >= 3 and t not in QUESTION_STOP}
    found = {}
    has_cue = bool(re.search(r"vendor|rekanan|supplier|penyedia|mitra|\bpt\b|\bcv\b|cabang|\bgm\b|kantor|"
                             r"transaksi|sla|spm|permohonan|pembayaran|payment|tagihan|kinerja|notaris|"
                             r"durasi|proses|bayar", question, re.I))
    for code in re.findall(r"\b\d{6,}\b", question):
        for v in idx.vendor_code.get(code, []):
            found[v] = 99.0
    if q_tokens:
        for v, toks in idx.vendor_tokens.items():
            if not toks:
                continue
            hit = toks & q_tokens
            if not hit:
                continue
            score = sum(idx.idf.get(t, 0.0) for t in hit)
            coverage = len(hit) / len(toks)
            core = _vendor_core(v)
            phrase = len(hit) >= 2 and " ".join(t for t in core.split() if t in hit) in qn
            if idx.vendor_all_stop.get(v) and coverage < 1:
                continue  # nama generik (mis. "JAYA BERSAMA") harus disebut lengkap
            leading = idx.vendor_first.get(v) in hit
            single_ok = has_cue and score >= 3.0 and (coverage >= 0.5 or leading)
            multi_ok = len(hit) >= 2 and score >= 4.0
            if single_ok or multi_ok or (phrase and score >= 2.0):
                found[v] = max(found.get(v, 0.0), score * (0.5 + coverage) + (2 if phrase else 0))
    ranked = sorted(found.items(), key=lambda kv: -kv[1])
    if ranked:
        best = ranked[0][1]
        ranked = [kv for kv in ranked if kv[1] >= best * 0.6]
    return [v for v, _ in ranked[:limit]]


TRX_ALIASES = {
    "petty fund": "pettyfund", "petty cash": "pettyfund", "lain2": "lain lain",
    "non po": "non pr po", "kas negara": "kas negara",
}


def _match_trx(idx: SelaIndex, question: str):
    qn = " " + _norm(question) + " "
    for a, b in TRX_ALIASES.items():
        qn = qn.replace(" " + a + " ", " " + b + " ")
    hits = []
    for t in idx.trx_names:
        tn = _norm(t)
        if tn and (" " + tn + " ") in qn:
            hits.append(t)
    # buang yang merupakan bagian dari kecocokan lain yang lebih panjang
    hits = [h for h in hits if not any(h != o and _norm(h) in _norm(o) for o in hits)]
    return hits[:3]


def _match_nomor(idx: SelaIndex, question: str):
    f = idx.frame
    out = []
    # nomor lengkap, mis. 1000104/110/SPM/ASDP/22 atau 18489/SPM/SDM/22
    for token in re.findall(r"[0-9A-Za-z.]+(?:/[0-9A-Za-z.]+)+", question):
        mask = f["nomor"].str.upper() == token.upper()
        if mask.any():
            out.append((token, f.index[mask]))
        else:
            mask = f["nomor"].str.upper().str.startswith(token.upper(), na=False)
            if mask.any():
                out.append((token, f.index[mask][:15]))
    if not out:
        # hanya angka depan nomor permohonan, mis. "permohonan 18489"
        if re.search(r"permohonan|spm|nomor|no\.? ?req|request", question, re.I):
            for token in re.findall(r"\b\d{4,8}\b", question):
                if re.fullmatch(r"(?:19|20)\d{2}", token):
                    continue
                mask = f["nomor"].str.startswith(token + "/", na=False)
                if mask.any():
                    out.append((token, f.index[mask][:15]))
    return out[:3]


def _entity_block(title: str, sub: pd.DataFrame, years: list, months: list, show_trx=True, show_vendor=False) -> str:
    lines = [f"{title}: {fmt_int(len(sub))} transaksi, periode "
             f"{sub['periode'].iloc[0] if len(sub) else '-'} s.d. {sub['periode'].iloc[-1] if len(sub) else '-'}."]
    lines.append("  Rata2 seluruh periode: " + _stage_line(sub, short=False))
    per_year = []
    for y, g in sub.dropna(subset=["year"]).groupby("year", sort=True):
        per_year.append(f"{y}: {fmt_int(len(g))} trx ({_stage_line(g)})")
    if per_year:
        lines.append("  Per tahun: " + " || ".join(per_year))
    monthly = sub.dropna(subset=["month_key"]).groupby("month_key", sort=True)
    keys = list(monthly.groups.keys())
    chosen = [k for k in keys if k in months or (years and k[:4] in years)]
    if not chosen:
        chosen = keys[-12:]
    if chosen:
        parts = []
        for k in chosen[:24]:
            g = monthly.get_group(k)
            parts.append(f"{MONTH_NAMES[int(k[5:7])]} {k[:4]}: {fmt_int(len(g))} trx, total {fmt_short(_stage_means(g)['TOTAL WAKTU'])}")
        lines.append("  Per bulan: " + "; ".join(parts))
    if show_trx and sub["trx"].nunique() > 0:
        rows = _volume_table(sub, "trx", 8)
        lines.append("  Jenis transaksi: " + "; ".join(f"{n} {fmt_int(c)} trx ({fmt_short(a)})" for n, c, a in rows))
    if show_vendor:
        rows = _volume_table(sub, "vendor", 8)
        lines.append("  Vendor terbanyak: " + "; ".join(f"{n} {fmt_int(c)} trx ({fmt_short(a)})" for n, c, a in rows))
    slow = sub.dropna(subset=["TOTAL WAKTU"]).nlargest(3, "TOTAL WAKTU")
    if len(slow):
        lines.append("  Transaksi terlama: " + "; ".join(
            f"{n} ({p}) {fmt_short(t / 86400.0)}"
            for n, p, t in zip(slow["nomor"], slow["periode"], slow["TOTAL WAKTU"])))
    return "\n".join(lines)


def retrieve_for_question(idx: SelaIndex | None, question: str, max_chars: int = 9000) -> str:
    if idx is None or not question:
        return ""
    f = idx.frame
    years, months = _mentioned_periods(question)
    blocks = []
    try:
        for token, rows in _match_nomor(idx, question):
            sub = f.loc[rows]
            for d in sub.head(10).to_dict("records"):
                stage_txt = ", ".join(
                    f"{STAGE_SHORT[s]} {fmt_days(d[s] / 86400.0) if pd.notna(d[s]) else '-'}"
                    for s in STAGES)
                blocks.append(f"Nomor permohonan {d['nomor']}: periode {d['periode']}, jenis {d['trx']}, "
                              f"vendor {d['vendor']}. Durasi: {stage_txt}.")
        vendor_question = re.sub(r"[0-9A-Za-z.]+(?:/[0-9A-Za-z.]+)+", " ", question)
        for v in _match_vendors(idx, vendor_question):
            sub = f[f["vendor"] == v]
            if len(sub):
                blocks.append(_entity_block(f"Vendor/cabang \"{v}\"", sub, years, months))
        for t in _match_trx(idx, question):
            sub = f[f["trx"] == t]
            if len(sub):
                blocks.append(_entity_block(f"Jenis transaksi \"{t}\"", sub, years, months,
                                            show_trx=False, show_vendor=True))
        for mk in months[:3]:
            sub = f[f["month_key"] == mk]
            if len(sub):
                label = f"{MONTH_NAMES[int(mk[5:7])]} {mk[:4]}"
                lines = [f"Bulan {label}: {fmt_int(len(sub))} transaksi. Rata2: {_stage_line(sub, short=False)}."]
                rows = _volume_table(sub, "trx", 10)
                lines.append("  Per jenis transaksi: " + "; ".join(f"{n} {fmt_int(c)} trx ({fmt_short(a)})" for n, c, a in rows))
                rows = _volume_table(sub, "vendor", 10)
                lines.append("  Vendor terbanyak: " + "; ".join(f"{n} {fmt_int(c)} trx ({fmt_short(a)})" for n, c, a in rows))
                g = sub.groupby("vendor")["TOTAL WAKTU"].agg(["mean", "size"])
                g = g[(g["size"] >= 3) & g["mean"].notna()].sort_values("mean", ascending=False).head(5)
                if len(g):
                    lines.append("  Vendor paling lambat (min 3 trx): " + "; ".join(
                        f"{n} {fmt_short(row['mean'] / 86400.0)} ({int(row['size'])} trx)" for n, row in g.iterrows()))
                blocks.append("\n".join(lines))
    except Exception as exc:  # retrieval tidak boleh menggagalkan jawaban
        blocks.append(f"(Pencarian detail gagal: {exc})")
    if not blocks:
        return ""
    text = "[DATA SPESIFIK YANG COCOK DENGAN PERTANYAAN — dihitung langsung dari seluruh file]\n" + "\n".join(blocks)
    return text[:max_chars]


# ---------------------------------------------------------------------------
# Persona & prompt
# ---------------------------------------------------------------------------
APP_INFO = (
    "Aplikasi tempatmu bekerja: SLA Payment Analyzer (Streamlit) untuk memantau SLA pembayaran "
    "(durasi proses SPM) di lingkungan PT ASDP Indonesia Ferry. Tahapan proses: FUNGSIONAL, VENDOR, "
    "KEUANGAN (verifikasi dokumen), PERBENDAHARAAN, dan TOTAL WAKTU. Tab dashboard: Overview, Per Proses, "
    "Jenis Transaksi, Vendor, Tren, Jumlah Transaksi, Nilai Transaksi, Download Report, Analisis Data. "
    "Di jendela SELA pengguna bisa bertanya lewat ketik atau suara (tombol Bicara), memilih cakupan data "
    "(seluruh Excel atau filter dashboard), dan membuka panel grafik, tabel, poster, serta Briefing BOD "
    "yang bisa diunduh. Aplikasi dibuat oleh Firman Aditya."
)


def build_system_prompt(now: datetime) -> str:
    hari = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"][now.weekday()]
    waktu = f"{hari}, {now.day} {MONTH_NAMES[now.month]} {now.year}, pukul {now:%H:%M} WIB"
    return f"""Kamu adalah SELA, asisten virtual perempuan yang hangat, cerdas, dan luwes di aplikasi SLA Payment Analyzer.
Waktu sekarang: {waktu}.

{APP_INFO}

KEPRIBADIAN
- Ngobrol seperti rekan kerja yang menyenangkan: ramah, sopan, empatik, sesekali jenaka. Sapa dengan "Anda" secara default; kalau pengguna santai (pakai "aku/kamu", "wkwk", dsb.), boleh ikut santai.
- Kamu boleh bercanda, menanggapi curhat ringan, membahas kehidupan sehari-hari, memberi semangat, pantun, tebak-tebakan, dan menjawab pengetahuan umum apa pun (sains, sejarah, bahasa, Excel, resep, dll.) dengan pengetahuanmu sendiri.
- Kamu asisten AI. Bersikaplah natural seperti manusia, tapi kalau ada yang sungguh-sungguh bertanya apakah kamu manusia, jawab jujur bahwa kamu asisten virtual berbasis AI.
- Ingat isi percakapan sebelumnya dan nyambung dengan konteksnya (kata "itu", "yang tadi", "kalau tahun lalu?" merujuk ke topik sebelumnya).
- Jawab dalam bahasa yang dipakai pengguna (default Bahasa Indonesia).

ATURAN DATA (WAJIB)
- Untuk pertanyaan tentang data SLA, gunakan HANYA angka dari blok [KONTEKS DATA], [DATA SPESIFIK], dan [HASIL HITUNG MESIN SELA]. Jangan mengarang angka, nama vendor, atau nomor permohonan.
- [HASIL HITUNG MESIN SELA] dihitung deterministik oleh aplikasi untuk pertanyaan ini. Bila relevan, pakai angkanya apa adanya (boleh dibahasakan ulang secara natural). Bila isinya hanya ringkasan umum yang tidak menjawab pertanyaan, abaikan saja.
- Bila pertanyaan menyebut vendor/cabang/nomor permohonan/jenis transaksi/bulan tertentu dan datanya ada di [DATA SPESIFIK], UTAMAKAN data spesifik itu. Mesin SELA kadang salah membaca kata "vendor" sebagai tahapan VENDOR; jangan ikut keliru.
- Notasi durasi di konteks: "10h16j" = 10 hari 16 jam, "5j20m" = 5 jam 20 menit, "45m" = 45 menit. Saat menjawab tulis lengkap, mis. "10 hari 16 jam".
- Kalau datanya memang tidak tersedia di konteks, katakan terus terang dan sarankan cara melihatnya (mis. tab dashboard yang relevan atau pertanyaan yang lebih spesifik). Jangan menebak.
- Untuk analisis, boleh beri insight dan rekomendasi singkat yang masuk akal berdasarkan angka.
- Panel grafik/tabel/poster/briefing dibuat otomatis oleh aplikasi. Jangan membuat tabel teks atau kode.

GAYA JAWABAN (jawaban juga dibacakan dengan suara)
- Teks polos tanpa markdown: jangan pakai **, #, tabel, atau emoji berlebihan (maksimal 1 emoji, boleh tidak sama sekali).
- Ringkas dan enak didengar: biasanya 1–5 kalimat. Untuk analisis/ringkasan boleh lebih panjang, pakai baris baru dan tanda "-" seperlunya.
- Jangan membuka dengan pengulangan pertanyaan. Langsung ke inti, hangat, natural.
"""


def _clean_output(text: str) -> str:
    if not text:
        return ""
    t = str(text).replace("\r\n", "\n")
    t = re.sub(r"```[a-zA-Z]*\n?", "", t)
    t = t.replace("**", "").replace("__", "")
    t = re.sub(r"^\s{0,3}#{1,6}\s*", "", t, flags=re.M)
    t = re.sub(r"^\s*[\*•]\s+", "- ", t, flags=re.M)
    t = re.sub(r"`([^`]*)`", r"\1", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![\w*])", r"\1", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


# ---------------------------------------------------------------------------
# Pemanggilan LLM
# ---------------------------------------------------------------------------
_WORKING_MODEL: dict = {}


class LLMError(Exception):
    def __init__(self, message, status=None, retry_model=False):
        super().__init__(message)
        self.status = status
        self.retry_model = retry_model


def _raise_for(resp, provider):
    if resp.status_code < 400:
        return
    try:
        body = resp.json()
    except Exception:
        body = {"error": resp.text[:300]}
    msg = body.get("error") if isinstance(body, dict) else body
    if isinstance(msg, dict):
        msg = msg.get("message") or json.dumps(msg)[:300]
    msg = str(msg)[:300]
    retry = resp.status_code in (400, 404) and re.search(r"model|not found|unsupported|does not exist|invalid", msg, re.I)
    if resp.status_code in (401, 403):
        msg = "API key ditolak (cek kembali SELA_AI_API_KEY). " + msg
    elif resp.status_code == 429:
        msg = "Kuota/limit API sedang habis, coba lagi sebentar. " + msg
    raise LLMError(f"{provider} HTTP {resp.status_code}: {msg}", resp.status_code, bool(retry))


def _call_gemini(cfg, model, system, messages):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
                for m in messages]
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": contents,
        "generationConfig": {"temperature": cfg["temperature"], "maxOutputTokens": cfg["max_output_tokens"]},
    }
    if "flash" in model:  # matikan "berpikir panjang" agar balasan lebih cepat
        body["generationConfig"]["thinkingConfig"] = {"thinkingBudget": 0}
    resp = requests.post(url, params={"key": cfg["api_key"]}, json=body, timeout=cfg["timeout"])
    if resp.status_code == 400 and body["generationConfig"].pop("thinkingConfig", None):
        # model tidak mendukung pengaturan itu: ulangi tanpa pengaturan
        resp = requests.post(url, params={"key": cfg["api_key"]}, json=body, timeout=cfg["timeout"])
    _raise_for(resp, "Gemini")
    data = resp.json()
    parts = (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    if not text:
        reason = (data.get("candidates") or [{}])[0].get("finishReason") or data.get("promptFeedback")
        raise LLMError(f"Gemini tidak memberi jawaban ({reason}).")
    return text


def _discover_gemini_models(cfg):
    try:
        resp = requests.get("https://generativelanguage.googleapis.com/v1beta/models",
                            params={"key": cfg["api_key"], "pageSize": 200}, timeout=15)
        if resp.status_code >= 400:
            return []
        names = []
        for m in resp.json().get("models", []):
            name = str(m.get("name", "")).replace("models/", "")
            if "generateContent" not in (m.get("supportedGenerationMethods") or []):
                continue
            if "flash" in name and not re.search(r"tts|live|image|audio|embed|thinking|exp|lite", name):
                names.append(name)

        def ver(n):
            nums = re.findall(r"\d+(?:\.\d+)?", n)
            return float(nums[0]) if nums else 0.0
        names.sort(key=lambda n: (("preview" in n), -ver(n)))
        return names[:4]
    except Exception:
        return []


def _call_anthropic(cfg, model, system, messages):
    resp = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": cfg["api_key"], "anthropic-version": "2023-06-01",
                 "content-type": "application/json"},
        json={"model": model, "system": system, "max_tokens": cfg["max_output_tokens"],
              "temperature": min(cfg["temperature"], 1.0), "messages": messages},
        timeout=cfg["timeout"])
    _raise_for(resp, "Claude")
    data = resp.json()
    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    if not text:
        raise LLMError("Claude tidak memberi jawaban.")
    return text


def _call_openai(cfg, model, system, messages):
    base = cfg.get("base_url") or "https://api.openai.com/v1"
    body = {"model": model, "messages": [{"role": "system", "content": system}] + messages}
    if re.match(r"(gpt-5|o\d)", model):
        body["max_completion_tokens"] = max(cfg["max_output_tokens"], 2000)
    else:
        body["max_tokens"] = cfg["max_output_tokens"]
        body["temperature"] = cfg["temperature"]
    resp = requests.post(f"{base}/chat/completions",
                         headers={"Authorization": f"Bearer {cfg['api_key']}", "Content-Type": "application/json"},
                         json=body, timeout=cfg["timeout"])
    _raise_for(resp, cfg.get("label") or "OpenAI")
    data = resp.json()
    text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    if not text:
        raise LLMError("Model tidak memberi jawaban.")
    return text


def _normalize_messages(history, user_text):
    msgs = []
    for item in history or []:
        role = "assistant" if str(item.get("role")) in ("assistant", "bot", "model") else "user"
        content = str(item.get("text") or item.get("content") or "").strip()
        if not content:
            continue
        content = content[:2500]
        if msgs and msgs[-1]["role"] == role:
            msgs[-1]["content"] += "\n" + content
        else:
            msgs.append({"role": role, "content": content})
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    if msgs and msgs[-1]["role"] == "user":
        msgs[-1]["content"] += "\n" + user_text
    else:
        msgs.append({"role": "user", "content": user_text})
    return msgs[-21:] if len(msgs) > 21 else msgs


def call_llm(cfg: dict, system: str, history: list, user_text: str) -> dict:
    provider = cfg.get("provider")
    messages = _normalize_messages(history, user_text)
    if messages[0]["role"] != "user":
        messages = messages[1:]
    fn = {"gemini": _call_gemini, "anthropic": _call_anthropic}.get(provider, _call_openai)
    models = list(cfg.get("models") or [])
    cached = _WORKING_MODEL.get((provider, cfg.get("api_key", "")[-6:]))
    if cached and cached in models:
        models.remove(cached)
        models.insert(0, cached)
    last_error = None
    tried = set()
    discovered = False
    i = 0
    while i < len(models):
        model = models[i]
        i += 1
        if model in tried:
            continue
        tried.add(model)
        try:
            started = time.time()
            text = fn(cfg, model, system, messages)
            _WORKING_MODEL[(provider, cfg.get("api_key", "")[-6:])] = model
            return {"ok": True, "text": _clean_output(text), "model": model,
                    "latency": round(time.time() - started, 2)}
        except LLMError as exc:
            last_error = exc
            if exc.retry_model:
                if i >= len(models) and provider == "gemini" and not discovered:
                    discovered = True
                    models += [m for m in _discover_gemini_models(cfg) if m not in tried]
                continue
            break
        except requests.Timeout:
            last_error = LLMError("Waktu tunggu ke server AI habis.")
            break
        except Exception as exc:
            last_error = LLMError(f"Gagal menghubungi server AI: {exc}")
            break
    return {"ok": False, "error": str(last_error) if last_error else "Tidak ada model yang bisa dipakai."}


# ---------------------------------------------------------------------------
# Fungsi utama yang dipanggil aplikasi
# ---------------------------------------------------------------------------
def answer(cfg: dict, request: dict, payload: dict, idx: SelaIndex | None, kpi_days=None) -> dict:
    """Proses satu permintaan dari SELA dan kembalikan jawaban AI."""
    question = str(request.get("question") or "").strip()[:2000]
    if not question:
        return {"ok": False, "error": "Pertanyaan kosong."}
    engine = str(request.get("engine_answer") or "").strip()[:6000]
    kind = str(request.get("engine_kind") or "data")
    scope = "filter dashboard aktif" if request.get("scope") == "active" else "seluruh file Excel"
    mode = str(request.get("advisor_mode") or "overview")

    context = build_data_context(payload, idx, kpi_days, active_label=str(request.get("scope_label") or ""),
                                 max_chars=int(cfg.get("max_context_chars") or 40000))
    detail = retrieve_for_question(idx, question)
    if not detail:
        # Pertanyaan lanjutan ("kalau tahun lalu?"): pakai topik pertanyaan sebelumnya.
        previous = [str(h.get("text") or "") for h in (request.get("history") or [])
                    if str(h.get("role")) == "user"]
        if previous:
            detail = retrieve_for_question(idx, previous[-1][:400] + " " + question)
    now = datetime.now(WIB)
    system = build_system_prompt(now) + "\n[KONTEKS DATA]\n" + context
    if detail:
        system += "\n\n" + detail

    note = {
        "fallback": "Mesin SELA tidak mengenali pertanyaan ini secara khusus (isi di bawah hanya ringkasan umum). "
                    "Kalau ini obrolan santai atau pengetahuan umum, jawab saja secara natural tanpa membahas data.",
        "smalltalk": "Ini obrolan ringan. Jawab natural dan hangat; tidak perlu membahas data kecuali diminta.",
        "report": "Mesin SELA sudah menyusun analisis/laporan di bawah dan panel visual sedang ditampilkan.",
    }.get(kind, "Gunakan angka di bawah bila menjawab pertanyaan.")
    visual = {
        "charts": "Aplikasi sedang menampilkan panel GRAFIK untuk pertanyaan ini.",
        "tables": "Aplikasi sedang menampilkan panel TABEL untuk pertanyaan ini.",
        "poster": "Aplikasi sedang menampilkan POSTER eksekutif untuk pertanyaan ini.",
        "briefing": "Aplikasi sedang menampilkan BRIEFING BOD satu halaman untuk pertanyaan ini.",
    }.get(mode, "")
    user_text = (f"{question}\n\n"
                 f"---\n(Catatan sistem, bukan dari pengguna. Cakupan data dipilih: {scope}. {visual}\n"
                 f"[HASIL HITUNG MESIN SELA] {note}\n{engine or '-'})")
    result = call_llm(cfg, system, request.get("history") or [], user_text)
    result["provider"] = cfg.get("label")
    result["used_detail"] = bool(detail)
    return result
