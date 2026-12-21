# -*- coding: utf-8 -*-
# =========================================
# app.py \u2014 SLA Payment Analyzer + Poster A4
# =========================================

import streamlit as st
import pandas as pd
import re
import math
import os
import time
import base64
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import io
import requests
import json
import html as slae_html
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime
from io import BytesIO   # << tambahkan ini
import base64
import streamlit.components.v1 as components
import hashlib
import inspect

# SELA v20: lapisan percakapan AI (opsional). Bila modul/API key tidak ada,
# SELA tetap berjalan persis seperti sebelumnya (mode lokal).
try:
    import sela_local
except Exception:  # pragma: no cover
    sela_local = None
try:
    import sela_brain
except Exception:  # pragma: no cover - modul opsional
    sela_brain = None

st.set_page_config(page_title="SLA Payment Analyzer", layout="wide", page_icon="\U0001f6a2")

if "show_sela" not in st.session_state:
    st.session_state["show_sela"] = False

# SELA launcher uses Streamlit's native widget state, not links or query parameters.
# This prevents duplicate Chrome tabs and keeps the dashboard in the same session.

from datetime import datetime

KPI_FILE = os.path.join("data", "kpi_target.json")
KPI_GITHUB_PATH = "data/kpi_target.json"

def load_kpi():
    """Load target KPI dari GitHub (utama) atau lokal (fallback)."""
    # 1) Coba ambil dari GitHub
    if GITHUB_TOKEN and GITHUB_REPO:
        info = github_get_file_info(KPI_GITHUB_PATH)
        if info and "content" in info:
            try:
                decoded = base64.b64decode(info["content"]).decode()
                return json.loads(decoded).get("target_kpi", None)
            except Exception as e:
                st.error(f"Gagal parse KPI dari GitHub: {e}")
                return None

    # 2) Fallback ke lokal
    if os.path.exists(KPI_FILE):
        try:
            with open(KPI_FILE, "r") as f:
                return json.load(f).get("target_kpi", None)
        except Exception as e:
            st.error(f"Gagal baca KPI lokal: {e}")
            return None
    return None


def save_kpi(value):
    """Simpan target KPI ke lokal & GitHub."""
    data = {"target_kpi": value}

    # 1) Simpan ke lokal
    with open(KPI_FILE, "w") as f:
        json.dump(data, f)

    # 2) Simpan ke GitHub
    if GITHUB_TOKEN and GITHUB_REPO:
        upload_file_to_github(
            json.dumps(data).encode(),
            path=KPI_GITHUB_PATH,
            message="Update Target KPI (via app)"
        )

def format_duration(seconds):
    """Convert detik jadi 'xx hari xx jam xx menit xx detik'"""
    days = int(seconds // 86400)
    hours = int((seconds % 86400) // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    return f"{days} hari {hours} jam {minutes} menit {secs} detik"

import os
import io
import base64
import requests
import pandas as pd
import streamlit as st
from io import BytesIO

# ============================
# KONFIGURASI
# ============================
DATA_PATH = os.path.join("data", "last_data.xlsx")
SLA_DATA_PATH = DATA_PATH
ROCKET_GIF_PATH = "rocket.gif"
LOGO_PATH = "asdp_logo.png"

# GitHub config (gunakan secrets di Streamlit)
try:
    GITHUB_TOKEN = st.secrets["GITHUB_TOKEN"]
    GITHUB_REPO = st.secrets["GITHUB_REPO"]     # contoh: "firmanaditya90/SLA"
    GITHUB_BRANCH = st.secrets.get("GITHUB_BRANCH", "main")
    GITHUB_PATH = st.secrets.get("GITHUB_PATH", "data/last_data.xlsx")
except Exception:
    GITHUB_TOKEN = GITHUB_REPO = None
    GITHUB_BRANCH = "main"
    GITHUB_PATH = "data/last_data.xlsx"

_headers = {"Authorization": f"token {GITHUB_TOKEN}"} if GITHUB_TOKEN else {}

# ============================
# HELPER FUNCTIONS
# ============================
@st.cache_data(ttl=45, max_entries=24, show_spinner=False)
def _github_file_info_cached(repo: str, branch: str, path: str):
    """GitHub version+content check, cached briefly between Streamlit reruns."""
    if not (repo and GITHUB_TOKEN):
        return None
    url = f"https://api.github.com/repos/{repo}/contents/{path}"
    try:
        response = requests.get(
            url, params={"ref": branch}, headers=_headers, timeout=(4, 12)
        )
        if response.status_code == 200:
            return response.json()
    except requests.RequestException:
        pass
    return None


def github_get_file_info(path: str, use_cache: bool = True):
    """Keep legacy helper interface; bypass cache for GitHub writes."""
    if not (GITHUB_TOKEN and GITHUB_REPO):
        return None
    if use_cache:
        return _github_file_info_cached(GITHUB_REPO, GITHUB_BRANCH, path)
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{path}"
    try:
        response = requests.get(
            url, params={"ref": GITHUB_BRANCH}, headers=_headers, timeout=(4, 12)
        )
        return response.json() if response.status_code == 200 else None
    except requests.RequestException:
        return None

def download_file_from_github(path: str = None) -> bytes | None:
    if not (GITHUB_TOKEN and GITHUB_REPO):
        return None
    path = path or GITHUB_PATH
    info = github_get_file_info(path)
    if not info:
        return None
    if info.get("content"):
        return base64.b64decode(info["content"].encode())
    download_url = info.get("download_url")
    if download_url and str(download_url).startswith('https://'):
        try:
            response = requests.get(download_url, headers=_headers, timeout=(5, 40))
            response.raise_for_status()
            return response.content
        except requests.RequestException:
            return None
    return None

def upload_file_to_github(file_bytes: bytes, path: str = None, message="Update SLA data"):
    if not (GITHUB_TOKEN and GITHUB_REPO):
        return None
    path = path or GITHUB_PATH
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{path}"
    info = github_get_file_info(path, use_cache=False)
    sha = info.get("sha") if info else None
    data = {
        "message": message,
        "content": base64.b64encode(file_bytes).decode(),
        "branch": GITHUB_BRANCH
    }
    if sha:
        data["sha"] = sha
    try:
        r = requests.put(url, headers=_headers, json=data, timeout=(4, 25))
        if r.status_code in (200, 201):
            _github_file_info_cached.clear()
            return r.json()
    except requests.RequestException:
        pass
    return None

@st.cache_data
def read_excel_cached(path, size, mtime):
    return pd.read_excel(path, header=[0, 1])

def gif_b64(filepath):
    with open(filepath, "rb") as f:
        data = f.read()
    return base64.b64encode(data).decode("utf-8")

def delete_file_from_github(path: str = None, message="Delete SLA data"):
    if not (GITHUB_TOKEN and GITHUB_REPO):
        return None
    path = path or GITHUB_PATH
    info = github_get_file_info(path, use_cache=False)
    if not info or "sha" not in info:
        return None
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{path}"
    data = {
        "message": message,
        "sha": info["sha"],
        "branch": GITHUB_BRANCH
    }
    try:
        r = requests.delete(url, headers=_headers, json=data, timeout=(4, 15))
        if r.status_code == 200:
            _github_file_info_cached.clear()
            return r.json()
    except requests.RequestException:
        pass
    return None


# ============================
# SLA SMART DATA ENGINE -- deferred load (single pass, versioned cache).
# Main dataset is loaded only once, AFTER any new upload is processed.
# ============================
@st.cache_data(show_spinner=False, max_entries=8)
def _read_sla_excel_bytes_cached(file_version: str, _contents: bytes) -> pd.DataFrame:
    """Read a newly uploaded Excel once by its SHA-256 content digest."""
    return pd.read_excel(BytesIO(_contents), header=[0, 1])


@st.cache_data(show_spinner=False, max_entries=8)
def _read_sla_github_cached(file_version: str, _info: dict) -> pd.DataFrame:
    """Parse a GitHub version once, including files >1MB with no inline content."""
    content = _info.get('content')
    if content:
        data = base64.b64decode(content)
    else:
        download_url = _info.get('download_url')
        if not download_url or not str(download_url).startswith('https://'):
            raise ValueError('GitHub tidak menyediakan konten atau download_url')
        response = requests.get(download_url, headers=_headers, timeout=(5, 40))
        response.raise_for_status()
        data = response.content
    return pd.read_excel(BytesIO(data), header=[0, 1])


@st.cache_data(show_spinner=False, max_entries=8)
def _read_sla_local_cached(file_path: str, file_size: int, mtime_ns: int) -> pd.DataFrame:
    """mtime_ns and size invalidate the cache when local source changes."""
    return pd.read_excel(file_path, header=[0, 1])


def _load_sla_dataset(prefer_uploaded: bytes | None = None):
    """Choose one authoritative source (new upload / GitHub / local fallback)."""
    if prefer_uploaded is not None:
        digest = hashlib.sha256(prefer_uploaded).hexdigest()
        return _read_sla_excel_bytes_cached('upload:' + digest, prefer_uploaded), 'upload:' + digest, 'upload'

    # GitHub remains shared source when configured; metadata refreshes every 45 s.
    if GITHUB_TOKEN and GITHUB_REPO:
        info = github_get_file_info(GITHUB_PATH)
        if info and (info.get('content') or info.get('download_url')):
            sha = str(info.get('sha') or '')
            try:
                # Content is decoded/downloaded only when its version changes.
                version = f'github:{GITHUB_REPO}:{GITHUB_BRANCH}:{GITHUB_PATH}:{sha}'
                return _read_sla_github_cached(version, info), version, 'github'
            except Exception:
                # If GitHub is unavailable, retain the local fallback.
                pass

    if os.path.exists(SLA_DATA_PATH):
        stat = os.stat(SLA_DATA_PATH)
        version = f'local:{os.path.abspath(SLA_DATA_PATH)}:{stat.st_size}:{stat.st_mtime_ns}'
        return _read_sla_local_cached(SLA_DATA_PATH, stat.st_size, stat.st_mtime_ns), version, 'local'

    return None, None, None


# ==============================
# Konfigurasi Halaman (TIDAK DIUBAH)
# ==============================
# Page configuration initialized before any UI output (see startup block).

# ------------------------------
# (Opsional) Pakai tema dark:
# Buat file .streamlit/config.toml:
# [theme]
# base="dark"
# primaryColor="#00BFFF"
# backgroundColor="#0E1117"
# secondaryBackgroundColor="#1B1F24"
# textColor="#E6E6E6"
# font="sans serif"
# ------------------------------

# ==============================
# Fungsi untuk baca data dengan animasi ferry  (TIDAK DIUBAH)
# ==============================
@st.cache_data
def load_data(file_path):
    ferry_html = """
    <div style="display:flex;justify-content:center;">
        <lottie-player src="https://assets10.lottiefiles.com/packages/lf20_xpdp3p.json"
            background="transparent"
            speed="1"
            style="width: 300px; height: 300px;"
            loop
            autoplay>
        </lottie-player>
    </div>
    """
    with st.spinner("Memuat data..."):
        st.components.v1.html(
            '<script src="https://unpkg.com/@lottiefiles/lottie-player@latest/dist/lottie-player.js"></script>'
            + ferry_html,
            height=350,
        )
        time.sleep(2)  # simulasi loading
        return pd.read_excel(file_path)

# ==============================
# Styling: CSS untuk look modern (TIDAK DIUBAH)
# ==============================
st.markdown("""
<style>
/* Ringkasan Cards */
.summary-card {
  background: rgba(25, 30, 55, 0.55);
  border-radius: 18px;
  padding: 18px 20px;
  border: 1px solid rgba(255,255,255,0.12);
  box-shadow: 0 6px 20px rgba(0,0,0,0.25);
  backdrop-filter: blur(10px);
  text-align: center;
  transition: all 0.25s ease;
}
.summary-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 10px 28px rgba(0,0,0,0.35);
}
.summary-icon {
  font-size: 28px;
  margin-bottom: 6px;
  opacity: 0.9;
}
.summary-label {
  font-size: 13px;
  text-transform: uppercase;
  opacity: 0.7;
  margin-bottom: 2px;
}
.summary-value {
  font-size: 26px;
  font-weight: 800;
  background: linear-gradient(90deg, #00eaff, #00ff9d);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}
/* Modern KPI Cards */
.kpi-card {
  background: rgba(20, 25, 45, 0.55);
  border-radius: 20px;
  padding: 18px 20px;
  border: 1px solid rgba(255,255,255,0.15);
  box-shadow: 0 8px 25px rgba(0,0,0,0.25);
  backdrop-filter: blur(12px);
  text-align: center;
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}
.kpi-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 12px 32px rgba(0,0,0,0.35);
}
.kpi-label {
  font-size: 13px;
  opacity: 0.75;
  margin-bottom: 4px;
  letter-spacing: 0.5px;
  text-transform: uppercase;
}
.kpi-value {
  font-size: 28px;
  font-weight: 800;
  background: linear-gradient(90deg, #00eaff, #00ff9d);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}
.kpi-sub {
  font-size: 12px;
  opacity: 0.65;
}
.kpi-status-on {
  font-size: 24px;
  font-weight: 800;
  color: #00ffb0;
  text-shadow: 0 0 8px rgba(0,255,160,0.7);
}
.kpi-status-off {
  font-size: 24px;
  font-weight: 800;
  color: #ff4f70;
  text-shadow: 0 0 8px rgba(255,80,100,0.7);
}
/* Hero gradient title */
.hero {
  text-align: center;
  padding: 12px 0 6px 0;
}
.hero h1 {
  margin: 0;
  background: linear-gradient(90deg, #00BFFF 0%, #7F7FD5 50%, #86A8E7 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  font-weight: 800;
  letter-spacing: 0.5px;
}
.hero p {
  opacity: 0.85;
  margin: 8px 0 0 0;
}
/* Glass cards */
.card {
  background: rgba(255,255,255,0.06);
  border-radius: 16px;
  padding: 14px 16px;
  border: 1px solid rgba(255,255,255,0.08);
  box-shadow: 0 6px 24px rgba(0,0,0,0.12);
}
.kpi {
  display: flex; flex-direction: column; gap: 6px;
}
.kpi .label { font-size: 12px; opacity: 0.7; }
.kpi .value { font-size: 22px; font-weight: 700; }
.small {
  font-size: 12px; opacity: 0.75;
}
hr.soft { border: none; height: 1px; background: linear-gradient(90deg, transparent, rgba(255,255,255,0.18), transparent); margin: 10px 0 14px 0; }
.poster {
  background: linear-gradient(135deg, #1a2a6c, #b21f1f, #fdbb2d);
  border-radius: 20px;
  padding: 25px;
  margin: 20px 0;
  color: white;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.poster-left {
  flex: 1;
  padding-right: 20px;
  border-right: 2px solid rgba(255,255,255,0.4);
}
.poster-right {
  flex: 2;
  padding-left: 20px;
}

.avatar-photo{background:transparent!important;filter:drop-shadow(0 18px 30px rgba(8,23,41,.36));border-radius:0!important}
.avatar-overlay,.avatar-grid{display:none!important}
.avatar-card::before{content:"";position:absolute;inset:auto 12% 12px 12%;height:56px;border-radius:50%;background:radial-gradient(circle,rgba(95,226,208,.18),rgba(95,226,208,0));filter:blur(12px);z-index:0}
.avatar-card > *{position:relative;z-index:1}


  </style>
""", unsafe_allow_html=True)

# Visual-only CSS overlay: contains no widget, data or server-side operations.
st.markdown(r"""
<style>
/* ===============================================================
   ASDP SLA PAYMENT ANALYZER - EXECUTIVE PREMIUM DESIGN SYSTEM
   Pure CSS visual overlay. No application logic or chart datasets.
   Local fonts only. No external assets, JS, animations, or HTTP.
   =============================================================== */
:root {
  --sla-ink: #122945;
  --sla-navy: #0b2747;
  --sla-navy-mid: #174c70;
  --sla-blue: #3474ba;
  --sla-teal: #0ca9a3;
  --sla-mint: #27c7af;
  --sla-gold: #d7a956;
  --sla-muted: #5b728b;
  --sla-border: #dbe6f0;
  --sla-paper: #ffffff;
  --sla-shadow: 0 5px 14px rgba(18, 51, 83, .035),
                0 18px 46px rgba(18, 51, 83, .075);
  --sla-radius: 16px;
}

/* App canvas - calm luxury, restrained highlights and generous whitespace. */
[data-testid="stAppViewContainer"] {
  background: radial-gradient(circle at 98% -8%,rgba(39,189,188,.075),transparent 34%),
              radial-gradient(circle at 15% 4%,rgba(59,121,193,.07),transparent 34%),
              linear-gradient(180deg,#f5f9fd 0%,#f9fbfe 42%,#f5f8fc 100%);
  color: var(--sla-ink);
}
[data-testid="stAppViewContainer"] > .main,
[data-testid="stMain"] {background: transparent;}
[data-testid="stMainBlockContainer"] {
  padding-top: 1.65rem;
  padding-bottom: 3.5rem;
}
[data-testid="stMain"] {font-family: Inter, 'Segoe UI', -apple-system, BlinkMacSystemFont, Arial, sans-serif;}
[data-testid="stMain"] [data-testid="stMarkdownContainer"] p {line-height: 1.56;}
[data-testid="stMain"] [data-testid="stHeadingWithActionElements"] h2,
[data-testid="stMain"] [data-testid="stHeadingWithActionElements"] h3 {
  color: var(--sla-navy);
  font-weight: 780;
  letter-spacing: -.55px;
}
[data-testid="stMain"] [data-testid="stHeadingWithActionElements"] h2 {
  padding-top: .3rem;
  margin-bottom: .45rem;
}
[data-testid="stMain"] [data-testid="stHeadingWithActionElements"] h3 {letter-spacing: -.35px;}

/* Page masthead - original title and description preserved. */
.sla-hero-premium {
  display: grid;
  grid-template-columns: minmax(0,1fr) auto;
  gap: 16px;
  align-items: center;
  padding: 30px 34px 31px;
  margin: 2px 0 27px;
  border-radius: 23px;
  border: 1px solid rgba(105,194,220,.25);
  background: radial-gradient(circle at 87% 14%,rgba(32,192,181,.16),transparent 36%),
              radial-gradient(circle at 5% 100%,rgba(76,116,204,.17),transparent 43%),
              linear-gradient(115deg,#091e3b 0%,#0c345a 55%,#165474 100%);
  box-shadow: 0 15px 40px rgba(10,34,68,.16);
  color: #f7fbff;
  overflow: hidden;
  position: relative;
}
.sla-hero-premium::before {
  content: "";
  position: absolute;
  width: 260px;
  height: 260px;
  border: 1px solid rgba(176,222,243,.14);
  border-radius: 50%;
  right: -105px;
  top: -125px;
  pointer-events: none;
}
.sla-hero-premium::after {
  content: "";
  position: absolute;
  bottom: 0;
  left: 32px;
  width: 160px;
  height: 3px;
  background: linear-gradient(90deg,var(--sla-mint),#bde2f4,transparent);
}
.sla-hero-premium .sla-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  color: #79e2d6;
  font-size: 10px;
  font-weight: 820;
  letter-spacing: 2.1px;
  text-transform: uppercase;
  margin-bottom: 10px;
}
.sla-hero-premium .sla-eyebrow::before {
  content: "";
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #54d9c1;
  box-shadow: 0 0 0 4px rgba(84,217,193,.13);
}
.sla-hero-premium h1 {
  margin: 0;
  font-weight: 840;
  font-size: clamp(26px, 3.2vw, 42px);
  line-height: 1.18;
  letter-spacing: -1.5px;
  color: #fff !important;
  background: none !important;
  -webkit-text-fill-color: #fff !important;
}
.sla-hero-premium .sla-hero-description {
  margin: 12px 0 0;
  color: #d3e5f1;
  font-size: clamp(12px, 1vw, 14px);
  max-width: 780px;
}
.sla-hero-premium .sla-hero-seal {
  display: flex;
  flex-direction: column;
  gap: 5px;
  align-items: center;
  justify-content: center;
  color: #d9eff5;
  border: 1px solid rgba(205,238,243,.24);
  background: rgba(255,255,255,.075);
  border-radius: 15px;
  padding: 17px 20px;
  min-width: 130px;
  white-space: nowrap;
}
.sla-hero-premium .sla-hero-seal strong {font-size: 17px;letter-spacing: 1.5px;color:#fff;}
.sla-hero-premium .sla-hero-seal span {font-size: 9px;letter-spacing: 1.3px;color:#8be4d5;}

/* Sidebar: crisp white navigation panel, readable in bright environments. */
[data-testid="stSidebar"] {
  background: #f9fbfe;
  border-right: 1px solid #e1eaf2;
  box-shadow: 3px 0 24px rgba(21,61,101,.035);
}
[data-testid="stSidebar"] > div:first-child {
  background: linear-gradient(180deg,#fff 0%,#f9fbfe 100%);
}
[data-testid="stSidebar"] [data-testid="stImage"] img {
  object-fit: contain;
  max-width: 100%;
}
.sla-side-brand {
  margin: 7px 0 19px;
  padding: 16px 13px;
  border-radius: 14px;
  border: 1px solid #e1eaf1;
  background: linear-gradient(145deg,#fff,#f2f8fc);
  text-align: center;
}
.sla-side-brand strong {display:block;color:#0a3458;font-size:14px;letter-spacing:-.2px;}
.sla-side-brand span {display:block;color:#5d8e9f;font-size:9px;font-weight:800;letter-spacing:1.35px;margin-top:5px;}
[data-testid="stSidebar"] h3 {font-weight: 800 !important;color: #113456 !important;font-size: 15px;}
[data-testid="stSidebar"] label {font-weight:600;color:#39536c;}
[data-testid="stSidebar"] [data-testid="stExpander"] {
  border-radius: 12px;
  background: #fff;
  border: 1px solid #dce7ef;
  box-shadow: 0 2px 8px rgba(18,52,87,.035);
}

/* Tabs: compact, touch-friendly, clearly distinguish active section. */
[data-testid="stTabs"] [data-baseweb="tab-list"] {
  gap: 4px;
  padding: 7px 7px 6px;
  margin: 8px 0 13px;
  border-radius: 14px;
  border: 1px solid #dce7f0;
  background: #fff;
  box-shadow: 0 5px 19px rgba(21,60,99,.05);
  overflow-x: auto;
  scrollbar-width: thin;
}
[data-testid="stTabs"] [data-baseweb="tab"] {
  border-radius: 10px;
  padding: 10px 12px;
  font-size: 12px;
  font-weight: 690;
  color: #52687d;
  border: 1px solid transparent;
  background: transparent;
  transition: background-color .12s ease, color .12s ease;
  white-space: nowrap;
}
[data-testid="stTabs"] [data-baseweb="tab"]:hover {
  background: #ecf6fb;
  color: #173b5b;
}
[data-testid="stTabs"] [data-baseweb="tab"][aria-selected="true"] {
  background: linear-gradient(120deg,#0d3158,#16627c);
  border-color: #286781;
  color: #fff;
  box-shadow: 0 4px 10px rgba(16,55,92,.14);
}
[data-testid="stTabs"] [data-baseweb="tab-highlight"],
[data-testid="stTabs"] [data-baseweb="tab-border"] {display:none;}
[data-testid="stTabs"] [data-baseweb="tab-panel"] {padding-top: .35rem;}

/* Native widgets - only borders, surface and focus; no runtime state. */
[data-testid="stSelectbox"] [data-baseweb="select"] > div,
[data-testid="stMultiSelect"] [data-baseweb="select"] > div,
[data-testid="stDateInput"] [data-baseweb="input"] > div,
[data-testid="stTextInput"] [data-baseweb="input"] > div,
[data-testid="stNumberInput"] [data-baseweb="input"] > div {
  border: 1px solid #cfdeea;
  border-radius: 11px;
  background: #fff;
  box-shadow: 0 2px 4px rgba(19,62,98,.025);
  min-height: 40px;
}
[data-testid="stSelectbox"] [data-baseweb="select"] > div:focus-within,
[data-testid="stMultiSelect"] [data-baseweb="select"] > div:focus-within,
[data-testid="stTextInput"] [data-baseweb="input"] > div:focus-within {
  border-color: #19aca5;
  box-shadow: 0 0 0 3px rgba(24,172,166,.11);
}
[data-testid="stFileUploader"] {
  border: 1px dashed #bbd4e3;
  border-radius: 13px;
  background: #f9fdff;
  padding: 7px;
}
[data-testid="stButton"] button,
[data-testid="stDownloadButton"] button,
[data-testid="stFormSubmitButton"] button {
  min-height: 39px;
  border-radius: 10px;
  font-weight: 700;
  letter-spacing: .08px;
  border: 1px solid #d3e2ed;
  background: linear-gradient(180deg,#fff,#f5faff);
  color: #184466;
  box-shadow: 0 2px 7px rgba(25,64,99,.045);
  transition: background-color .12s ease, box-shadow .12s ease;
}
[data-testid="stButton"] button:hover,
[data-testid="stDownloadButton"] button:hover,
[data-testid="stFormSubmitButton"] button:hover {
  border-color: #23aeb0;
  background: #ebf9f7;
  color: #115c64;
  box-shadow: 0 5px 12px rgba(13,74,86,.09);
}
[data-testid="stButton"] button[kind="primary"],
[data-testid="stDownloadButton"] button[kind="primary"],
[data-testid="stFormSubmitButton"] button[kind="primary"] {
  color: #fff;
  border-color: #145777;
  background: linear-gradient(120deg,#123e69,#137b87);
}
[data-testid="stButton"] button[kind="primary"]:hover,
[data-testid="stDownloadButton"] button[kind="primary"]:hover {
  color: #fff;
  background: linear-gradient(120deg,#174f81,#139e99);
}

/* Native reporting surfaces, dataframes, expander and KPI widgets. */
[data-testid="stMetric"] {
  background: #fff;
  border-radius: 15px;
  border: 1px solid var(--sla-border);
  padding: 16px 18px;
  box-shadow: 0 7px 19px rgba(22,53,86,.055);
  min-height: 109px;
}
[data-testid="stMetricLabel"] {color: #5a758e;font-weight:680;}
[data-testid="stMetricValue"] {color: #0c3758;font-weight:810;letter-spacing:-.8px;}
[data-testid="stDataFrame"] {
  background: #fff;
  border: 1px solid #d8e5ef;
  border-radius: 14px;
  overflow: hidden;
  box-shadow: 0 8px 24px rgba(20,51,83,.055);
  margin-top: 5px;
  margin-bottom: 9px;
}
[data-testid="stTable"] {
  border: 1px solid #dae8f1;
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 4px 12px rgba(20,54,84,.045);
}
[data-testid="stExpander"] {
  border-radius: 13px;
  border: 1px solid #dbe7f0;
  background: #fff;
  box-shadow: 0 4px 13px rgba(18,53,89,.035);
}
[data-testid="stExpander"] summary {
  font-weight: 700;
  color: #1c4868;
}
[data-testid="stPlotlyChart"],
[data-testid="stPyplotGlobalUse"] {
  border-radius: 15px;
  overflow: hidden;
  border: 1px solid rgba(198,216,231,.82);
  box-shadow: 0 7px 25px rgba(19,52,84,.055);
  background: #fff;
}
[data-testid="stAlert"] {
  border-radius: 12px;
  border-left-width: 3px;
}
[data-testid="stCaptionContainer"] {color: #647e94;}

/* Existing custom HTML KPI card surfaces: uplift without altering values. */
.kpi-card {
  background: linear-gradient(145deg,#fff,#f5faff);
  border: 1px solid #dbe7f1;
  border-radius: 16px;
  box-shadow: var(--sla-shadow);
  padding: 20px 18px;
  backdrop-filter: none;
}
.kpi-card:hover {box-shadow: 0 12px 31px rgba(21,59,93,.115);transform: translateY(-2px);}
.kpi-label {color: #56758f;opacity: 1;font-weight: 720;letter-spacing: .8px;}
.kpi-value {
  color: #0b496e;
  background: linear-gradient(100deg,#0b3d6b,#0ba99d);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  letter-spacing: -.9px;
}
.kpi-sub {color:#6a8092;opacity:1;}
.kpi-status-on {color:#078970;text-shadow:none;}
.kpi-status-off {color:#ca4b53;text-shadow:none;}
.card {
  background: #fff;
  border: 1px solid #dbe7f0;
  box-shadow: 0 5px 16px rgba(20,50,79,.045);
}
hr.soft {background:linear-gradient(90deg,transparent,#cbdce9,transparent);}

/* ---------------------------------------------------------------
   SLA TABLES: Per Proses & Tren — lightweight visual-only upgrade
   Isolated class names, no JS / fonts / network requests.
   --------------------------------------------------------------- */
.slae-wrap{margin:12px 0 16px;min-width:0;}
.slae-kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:14px 0 18px;}
.slae-kpi{border:1px solid #d9e7ef;border-radius:15px;padding:15px 17px;
  background:linear-gradient(140deg,#fff 0%,#f5fafc 100%);
  box-shadow:0 5px 19px rgba(20,56,86,.045);min-width:0;}
.slae-kpi-label{color:#537088;font-size:10px;font-weight:800;letter-spacing:.7px;text-transform:uppercase;}
.slae-kpi-value{color:#102e4e;font-size:21px;line-height:1.28;font-weight:840;
  letter-spacing:-.5px;margin-top:9px;overflow-wrap:anywhere;font-variant-numeric:tabular-nums;}
.slae-kpi-sub{color:#6f8597;font-size:11px;margin-top:5px;line-height:1.4;}
.slae-panel{background:#fff;border:1px solid #d9e6ef;border-radius:18px;overflow:hidden;
  box-shadow:0 10px 31px rgba(13,47,76,.085);}
.slae-panel-head{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;
  background:linear-gradient(112deg,#0a2748 0%,#134e70 80%,#126472 100%);padding:17px 20px;}
.slae-panel-title{font-weight:850;font-size:16px;letter-spacing:.1px;color:#fff;line-height:1.4;}
.slae-panel-note{color:#a6f0dc;font-size:10px;font-weight:800;letter-spacing:.8px;text-transform:uppercase;}
.slae-scroll{overflow-x:auto;overflow-y:auto;max-height:620px;scrollbar-width:thin;}
.slae-table{border-collapse:separate;border-spacing:0;min-width:720px;width:100%;
  font-family:Inter,'Segoe UI',Arial,sans-serif;font-size:12px;color:#213b54;}
.slae-table th{position:sticky;top:0;z-index:2;background:#ecf3f9;color:#37536b;
  letter-spacing:.55px;text-transform:uppercase;font-size:10px;font-weight:850;
  text-align:left;padding:15px 15px;border-bottom:1px solid #d7e4ee;white-space:nowrap;}
.slae-table td{padding:13px 15px;border-bottom:1px solid #e6eef4;vertical-align:middle;}
.slae-table tbody tr:nth-child(even){background:#f7fafd;}
.slae-table tbody tr:hover{background:#eaf8f6;}
.slae-table tbody tr:last-child td{border-bottom:0;}
.slae-table .slae-numeric{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;}
.slae-label{font-size:12px;font-weight:800;color:#173957;}
.slae-hint{font-size:10px;color:#74899b;margin-top:3px;line-height:1.35;}
.slae-duration{font-weight:820;color:#183f63;font-variant-numeric:tabular-nums;white-space:nowrap;}
.slae-days{font-weight:800;color:#0c7e79;white-space:nowrap;font-variant-numeric:tabular-nums;}
.slae-pill{display:inline-block;border-radius:999px;padding:4px 9px;
  background:#e5f6f2;color:#087a6a;font-size:10px;font-weight:850;white-space:nowrap;}
.slae-pill-e2e{background:#e7edf9;color:#294b83;}
.slae-pill-current{background:#e0f6ef;color:#13765d;}
.slae-track{min-width:95px;width:100%;background:#e7eef4;height:8px;border-radius:99px;overflow:hidden;}
.slae-track-fill{height:100%;background:linear-gradient(90deg,#2d83c3,#1bb7a8);border-radius:99px;}
.slae-trend-table{min-width:920px;}
.slae-trend-table th:first-child,.slae-trend-table td:first-child{position:sticky;left:0;z-index:1;
  background:#f4f8fc;box-shadow:1px 0 0 #e2ebf3;}
.slae-trend-table th:first-child{z-index:4;background:#e6f0f8;}
.slae-trend-table tr.slae-latest td{background:#ecf9f6;}
.slae-trend-table tr.slae-latest td:first-child{background:#e1f5ef;}
.slae-trend-table .slae-small-value{font-size:10px;color:#768b9b;margin-top:3px;white-space:nowrap;}
.slae-trend-table .slae-period{font-weight:850;color:#184565;white-space:nowrap;}
.slae-empty{font-size:12px;color:#8896a7;}
.slae-foot{font-size:11px;color:#637d91;margin:10px 3px 4px;line-height:1.6;}
@media(max-width:1100px){.slae-kpis{grid-template-columns:repeat(2,minmax(0,1fr));}}
@media(max-width:640px){.slae-kpis{grid-template-columns:1fr 1fr;gap:8px;}
  .slae-kpi{padding:12px;}.slae-kpi-value{font-size:17px;}
  .slae-panel-head{padding:14px;}.slae-panel-title{font-size:14px;}}

/* Loading and UI for narrower viewports. */
@media(max-width: 1100px) {
  [data-testid="stMainBlockContainer"] {padding-top: 1rem;}
  .sla-hero-premium {padding: 24px 24px 25px;}
}
@media(max-width: 700px) {
  .sla-hero-premium {grid-template-columns:1fr;padding: 22px 21px;margin-bottom:18px;}
  .sla-hero-premium .sla-hero-seal {display:none;}
  .sla-hero-premium h1 {font-size:27px;letter-spacing:-.9px;}
  [data-testid="stTabs"] [data-baseweb="tab"] {padding:9px 10px;font-size:11px;}
  [data-testid="stMainBlockContainer"] {padding-left: 1rem;padding-right: 1rem;}
}
@media(prefers-reduced-motion: reduce) {
  [data-testid="stTabs"] [data-baseweb="tab"],
  [data-testid="stButton"] button,
  [data-testid="stDownloadButton"] button,
  .kpi-card {transition:none!important;}
}

</style>
""", unsafe_allow_html=True)

st.markdown("""
<section class="sla-hero-premium" aria-label="SLA Payment Analyzer">
  <div>
    <div class="sla-eyebrow">PT ASDP INDONESIA FERRY &middot; PAYMENT INTELLIGENCE</div>
    <h1>\U0001f6a2 SLA Payment Analyzer</h1>
    <p class="sla-hero-description">Dashboard modern untuk melihat &amp; menganalisis SLA dokumen penagihan</p>
  </div>
  <div class="sla-hero-seal" aria-hidden="true">
    <strong>ASDP</strong>
    <span>EXECUTIVE VIEW</span>
  </div>
</section>
""", unsafe_allow_html=True)

# ==============================
# Logo di Sidebar (TIDAK DIUBAH)
# ==============================
with st.sidebar:
    st.image(
        "https://raw.githubusercontent.com/firmanaditya90/SLA/main/asdp_logo.png",
        width=180
    )
    st.markdown(
        '<div class="sla-side-brand">'
        '<strong>\U0001f680 SLA Payment Analyzer</strong>'
        '<span>PAYMENT PERFORMANCE CENTER</span>'
        '</div>',
        unsafe_allow_html=True,
    )

# ==============================
# Path & Assets (TIDAK DIUBAH)
# ==============================
os.makedirs("data", exist_ok=True)
os.makedirs("assets", exist_ok=True)  # taruh assets/rocket.gif
DATA_PATH = os.path.join("data", "last_data.xlsx")
ROCKET_GIF_PATH = os.path.join("assets", "rocket.gif")

def gif_b64(path: str) -> str | None:
    try:
        with open(path, "rb") as f:
            return f"data:image/gif;base64,{base64.b64encode(f.read()).decode('utf-8')}"
    except Exception:
        return None

rocket_b64 = gif_b64(ROCKET_GIF_PATH)

# ==============================
# Admin password (TIDAK DIUBAH)
# ==============================
try:
    ADMIN_PASSWORD = st.secrets.get("ADMIN_PASSWORD", None)
except Exception:
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", None)

st.sidebar.markdown("### \U0001f510 Admin")
if ADMIN_PASSWORD:
    password_input = st.sidebar.text_input("Password admin (untuk upload)", type="password")
    is_admin = password_input == ADMIN_PASSWORD
else:
    st.sidebar.warning("Admin password belum dikonfigurasi (Secrets/ENV). App berjalan dalam mode read-only.")
    is_admin = False
    
# ==============================
# Util SLA (TIDAK DIUBAH)
# ==============================
def parse_sla(s):
    if pd.isna(s):
        return None
    s = str(s).upper().replace("SLA", "").strip()
    days = hours = minutes = seconds = 0
    day_match = re.search(r'(\d+)\s*DAY', s)
    if day_match:
        days = int(day_match.group(1))
    time_match = re.search(r'(\d{1,2}):(\d{2})(?::(\d{2}))?', s)
    if time_match:
        hours = int(time_match.group(1))
        minutes = int(time_match.group(2))
        if time_match.group(3):
            seconds = int(time_match.group(3))
    return days * 86400 + hours * 3600 + minutes * 60 + seconds

def seconds_to_sla_format(total_seconds):
    if total_seconds is None or (isinstance(total_seconds, float) and math.isnan(total_seconds)):
        return "-"
    total_seconds = int(round(total_seconds))
    days = total_seconds // 86400
    remainder = total_seconds % 86400
    hours = remainder // 3600
    remainder %= 3600
    minutes = remainder // 60
    seconds = remainder % 60
    parts = []
    if days > 0:
        parts.append(f"{days} hari")
    if hours > 0 or days > 0:
        parts.append(f"{hours} jam")
    if minutes > 0 or hours > 0 or days > 0:
        parts.append(f"{minutes} menit")
    parts.append(f"{seconds} detik")
    return " ".join(parts)

# ==============================
# Upload (hanya admin) (TIDAK DIUBAH)
# ==============================
with st.sidebar.expander("\U0001f4e4 Upload Data (Admin Only)", expanded=is_admin):
    # A new widget identity after Reset ensures the previous upload is not
    # submitted again automatically during st.rerun().
    _sla_uploader_generation = st.session_state.setdefault('_sla_uploader_generation', 0)
    uploaded_file = (
        st.file_uploader(
            "Upload file Excel (.xlsx)", type="xlsx",
            key=f"sla_main_uploader_{_sla_uploader_generation}"
        ) if is_admin else None
    )

# ==============================
# SMART UPLOAD + SINGLE DATA LOAD (performance-safe revision)
# Upload-once per file digest prevents uploading again on every widget rerun.
# The GitHub remote file stays authoritative across users; local is fallback.
# ==============================
load_status = st.empty()
_sla_just_uploaded_bytes = None
if uploaded_file is not None and is_admin:
    # Compute digest using buffer without changing filename/format.
    _sla_upload_buffer = uploaded_file.getvalue()
    _sla_upload_digest = hashlib.sha256(_sla_upload_buffer).hexdigest()
    if st.session_state.get('_sla_last_uploaded_digest') != _sla_upload_digest:
        with st.spinner("\U0001f680 Mengunggah & menyiapkan data..."):
            if rocket_b64:
                st.markdown(
                    f'<div style="text-align:center;"><img src="{rocket_b64}" width="160"/></div>',
                    unsafe_allow_html=True
                )
            # Validate spreadsheet BEFORE replacing an existing good file.
            try:
                _sla_verified_upload = _read_sla_excel_bytes_cached(
                    'upload:' + _sla_upload_digest, _sla_upload_buffer
                )
                if _sla_verified_upload.empty:
                    raise ValueError("File Excel kosong.")
            except Exception as exc:
                st.error(f"File Excel tidak dapat dibaca; data lama dipertahankan: {exc}")
            else:
                with open(SLA_DATA_PATH, "wb") as f:
                    f.write(_sla_upload_buffer)
                _sla_just_uploaded_bytes = _sla_upload_buffer
                _result = upload_file_to_github(
                    _sla_upload_buffer, path=GITHUB_PATH,
                    message="Update SLA data (via app)"
                )
                st.session_state['_sla_last_uploaded_digest'] = _sla_upload_digest
                if _result:
                    st.session_state['_sla_upload_prefer_local'] = False
                    st.success("\u2705 Data baru berhasil diunggah & disinkronkan ke GitHub!")
                else:
                    st.session_state['_sla_upload_prefer_local'] = True
                    st.warning("\u26a0\ufe0f Data tersimpan lokal, tapi gagal update ke GitHub.")

# If the current upload has not synced, use it in this session (no stale remote override).
if _sla_just_uploaded_bytes is None and st.session_state.get('_sla_upload_prefer_local'):
    if os.path.exists(SLA_DATA_PATH):
        with open(SLA_DATA_PATH, 'rb') as f:
            _sla_just_uploaded_bytes = f.read()

with st.spinner("\U0001f504 Membaca data terakhir..."):
    df_raw, _sla_source_version, _sla_source_kind = _load_sla_dataset(_sla_just_uploaded_bytes)

if df_raw is None:
    st.warning("\u26a0\ufe0f Belum ada file SLA yang diunggah atau sumber data tidak dapat diakses.")
    st.stop()

if _sla_source_kind == 'github':
    st.info("\u2705 Menampilkan data terbaru dari GitHub.")
elif _sla_source_kind == 'local':
    st.info("\u2139\ufe0f Menampilkan data dari upload terakhir (lokal).")
else:
    st.info("\u2139\ufe0f Menampilkan data dari upload terakhir.")

# Tombol reset (hanya admin) (TIDAK DIUBAH + FIX sinkron GitHub)
with st.sidebar.expander("\U0001f6e0\ufe0f Admin Tools", expanded=False):
    if is_admin and os.path.exists(DATA_PATH):
        if st.button("\U0001f5d1\ufe0f Reset Data (hapus data terakhir)"):
            # Hapus lokal
            os.remove(SLA_DATA_PATH)
            st.session_state.pop('_sla_last_uploaded_digest', None)
            st.session_state.pop('_sla_upload_prefer_local', None)
            st.session_state['_sla_uploader_generation'] = st.session_state.get('_sla_uploader_generation', 0) + 1
            _read_sla_local_cached.clear()
            _read_sla_excel_bytes_cached.clear()
            
            # Hapus juga di GitHub
            result = delete_file_from_github(path=GITHUB_PATH, message="Reset SLA data (via app)")
            if result:
                st.success("\u2705 Data berhasil dihapus dari lokal & GitHub.")
            else:
                st.warning("\u26a0\ufe0f Data lokal terhapus, tapi gagal menghapus dari GitHub.")

            st.rerun()


# ==============================
# Preprocessing kolom (TIDAK DIUBAH)
# ==============================
# Normalisasi header multiindex
df_raw.columns = [
    f"{col0}_{col1}" if "SLA" in str(col0).upper() else col0
    for col0, col1 in df_raw.columns
]
rename_map = {
    "SLA_FUNGSIONAL": "FUNGSIONAL",
    "SLA_VENDOR": "VENDOR",
    "SLA_KEUANGAN": "KEUANGAN",
    "SLA_PERBENDAHARAAN": "PERBENDAHARAAN",
    "SLA_TOTAL WAKTU": "TOTAL WAKTU"
}
df_raw.rename(columns=rename_map, inplace=True)

# Panel: daftar kolom
with st.expander("🧾 Kolom yang terdeteksi di file"):
    st.write(list(df_raw.columns))

# Deteksi kolom periode
periode_col = next((col for col in df_raw.columns if "PERIODE" in str(col).upper()), None)
if not periode_col:
    st.error("Kolom PERIODE tidak ditemukan.")
    st.stop()

# Parse SLA (tunda heavy parsing sampai setelah filter)
sla_cols = ["FUNGSIONAL", "VENDOR", "KEUANGAN", "PERBENDAHARAAN", "TOTAL WAKTU"]

# Helper periode: sorting & default range yang konsisten di seluruh tab/laporan.
MONTH_MAP_ID = {
    "januari": 1, "jan": 1, "january": 1,
    "februari": 2, "feb": 2, "february": 2,
    "maret": 3, "mar": 3, "march": 3,
    "april": 4, "apr": 4,
    "mei": 5, "may": 5,
    "juni": 6, "jun": 6, "june": 6,
    "juli": 7, "jul": 7, "july": 7,
    "agustus": 8, "agu": 8, "agus": 8, "agt": 8, "aug": 8, "august": 8,
    "september": 9, "sep": 9, "sept": 9,
    "oktober": 10, "okt": 10, "oct": 10, "october": 10,
    "november": 11, "nov": 11,
    "desember": 12, "des": 12, "dec": 12, "december": 12,
}

def parse_period_label_to_timestamp(value):
    """Parse label periode menjadi timestamp awal bulan.
    Mendukung format: Oktober 2026, Okt-2026, 2026-10, 10/2026, datetime, dll.
    """
    if value is None or pd.isna(value):
        return pd.NaT

    if isinstance(value, (pd.Timestamp, datetime)):
        try:
            return pd.Timestamp(year=value.year, month=value.month, day=1)
        except Exception:
            return pd.NaT

    s = str(value).strip()
    if not s:
        return pd.NaT

    # Coba parser umum terlebih dahulu untuk format numerik / ISO.
    dt = pd.to_datetime(s, errors='coerce', dayfirst=True)
    if pd.notna(dt):
        return pd.Timestamp(year=dt.year, month=dt.month, day=1)

    s_lower = s.lower()
    year_match = re.search(r'(?:19|20)\d{2}', s_lower)
    if not year_match:
        return pd.NaT
    year = int(year_match.group(0))

    month = None
    for label, month_num in sorted(MONTH_MAP_ID.items(), key=lambda kv: len(kv[0]), reverse=True):
        if re.search(r'(^|[^a-z])' + re.escape(label) + r'([^a-z]|$)', s_lower):
            month = month_num
            break

    if month is None:
        patterns = [
            r'((?:19|20)\d{2})[^0-9]([01]?\d)',
            r'([01]?\d)[^0-9]((?:19|20)\d{2})',
        ]
        for pat in patterns:
            m = re.search(pat, s_lower)
            if m:
                g1, g2 = m.groups()
                cand = int(g2) if len(g1) == 4 else int(g1)
                if 1 <= cand <= 12:
                    month = cand
                    break

    if month is None:
        return pd.NaT

    try:
        return pd.Timestamp(year=year, month=month, day=1)
    except Exception:
        return pd.NaT


def build_sorted_period_list(series):
    values = [str(v).strip() for v in series.dropna().tolist() if str(v).strip()]
    unique_values = list(dict.fromkeys(values))
    tagged = [(label, parse_period_label_to_timestamp(label)) for label in unique_values]
    parsed = [(label, ts) for label, ts in tagged if pd.notna(ts)]
    unparsed = [label for label, ts in tagged if pd.isna(ts)]
    parsed_sorted = [label for label, _ in sorted(parsed, key=lambda item: (item[1], str(item[0]).lower()))]
    return parsed_sorted + unparsed


def get_default_period_range(periode_values):
    if not periode_values:
        return None, None

    parsed = [(label, parse_period_label_to_timestamp(label)) for label in periode_values]
    parsed = [(label, ts) for label, ts in parsed if pd.notna(ts)]

    if not parsed:
        return periode_values[0], periode_values[-1]

    latest_label, latest_ts = max(parsed, key=lambda item: item[1])
    target_year = latest_ts.year

    same_year = [(label, ts) for label, ts in parsed if ts.year == target_year]
    january_candidates = [label for label, ts in same_year if ts.month == 1]

    if january_candidates:
        default_start = january_candidates[0]
    elif same_year:
        default_start = min(same_year, key=lambda item: item[1])[0]
    else:
        default_start = periode_values[0]

    return default_start, latest_label


# Parse only UNIQUE period labels (typically tens rather than 90k rows).
# .map preserves source labels and yields same date values as the legacy .apply.
try:
    _sla_period_labels = df_raw[periode_col].astype(str)
    _sla_unique_labels = _sla_period_labels.unique().tolist()
    _sla_period_lookup = {
        label: parse_period_label_to_timestamp(label)
        for label in _sla_unique_labels
    }
    df_raw['PERIODE_DATETIME'] = _sla_period_labels.map(_sla_period_lookup)
except Exception:
    df_raw['PERIODE_DATETIME'] = pd.NaT

# ==============================
# Sidebar: filter periode (REVISI)
# Default: Januari pada tahun dari periode terbaru s.d. periode upload terakhir.
# Seluruh tab dan laporan memakai filter yang sama melalui df_filtered & selected_periode.
# ==============================
periode_list = build_sorted_period_list(df_raw[periode_col])
if not periode_list:
    st.error("Data periode tidak ditemukan pada file upload.")
    st.stop()

default_start_periode, default_end_periode = get_default_period_range(periode_list)
period_signature = "||".join(periode_list)

should_reset_period_state = (
    st.session_state.get('_periode_options_signature') != period_signature
    or st.session_state.get('periode_mulai') not in periode_list
    or st.session_state.get('periode_akhir') not in periode_list
)

if should_reset_period_state:
    st.session_state['periode_mulai'] = default_start_periode
    st.session_state['periode_akhir'] = default_end_periode
    st.session_state['_periode_options_signature'] = period_signature

with st.sidebar:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.subheader("📅 Filter Rentang Periode")

    start_periode = st.selectbox(
        "Periode Mulai",
        periode_list,
        index=periode_list.index(st.session_state.get('periode_mulai', default_start_periode)),
        key="periode_mulai",
    )
    end_periode = st.selectbox(
        "Periode Akhir",
        periode_list,
        index=periode_list.index(st.session_state.get('periode_akhir', default_end_periode)),
        key="periode_akhir",
    )

idx_start = periode_list.index(start_periode)
idx_end = periode_list.index(end_periode)
if idx_start > idx_end:
    st.warning("Periode Mulai lebih besar dari Periode Akhir. Filter otomatis dikembalikan ke rentang default dataset aktif.")
    start_periode = default_start_periode
    end_periode = default_end_periode
    st.session_state['periode_mulai'] = start_periode
    st.session_state['periode_akhir'] = end_periode
    idx_start = periode_list.index(start_periode)
    idx_end = periode_list.index(end_periode)

selected_periode = periode_list[idx_start:idx_end+1]
df_filtered = df_raw[df_raw[periode_col].astype(str).isin(selected_periode)].copy()

st.markdown(f'<div class="small">Menampilkan data periode dari <b>{start_periode}</b> sampai <b>{end_periode}</b> \u2014 total baris: <b>{len(df_filtered)}</b></div>', unsafe_allow_html=True)

available_sla_cols = [col for col in sla_cols if col in df_filtered.columns]
proses_grafik_cols = [c for c in ["FUNGSIONAL", "VENDOR", "KEUANGAN", "PERBENDAHARAAN"] if c in available_sla_cols]

# Created by
st.sidebar.markdown(
    "<p style='text-align:center; font-size:12px; color:gray;'>Created by. Firman Aditya</p>",
    unsafe_allow_html=True,
)

# Backup launcher di sidebar. Arahkan ke modal yang sama dengan tombol melayang.
with st.sidebar:
    st.markdown("### 🤖 Tanya SELA")
    _sela_sidebar_clicked = st.button(
        "💬 Buka SELA", key="sela_sidebar_launcher_v15",
        help="Buka asisten pribadi SELA di halaman ini tanpa tab baru.",
    )
    st.caption("SELA tetap ringan: hanya diproses saat dibuka. Gunakan ikon SELA Premium di kanan atas layar.")
    try:
        _sela_ai_sidebar_cfg = sela_brain.load_config(st.secrets) if sela_brain else None
    except Exception:
        _sela_ai_sidebar_cfg = None
    if _sela_ai_sidebar_cfg and _sela_ai_sidebar_cfg.get("enabled"):
        st.caption(f"✨ Percakapan AI aktif ({_sela_ai_sidebar_cfg.get('label')}). SELA bisa diajak ngobrol apa saja.")
    else:
        st.caption("🧠 SELA memakai otak lokal cerdas: bisa ngobrol santai dan menganalisis seluruh data tanpa API. Tambahkan API key AI di Secrets bila ingin pengetahuan umum yang lebih luas.")

# Floating action button akan dirender pada akhir script, setelah semua fungsi SELA tersedia.
# CSS berikut hanya memengaruhi tombol SELA; komponen dashboard lain tidak diubah.
st.markdown("""
<style>
/* SELA Premium Top-right Launcher — display-only upgrade to the working v15 button.
   The Streamlit widget key and dialog callback are unchanged. */
.st-key-sela_floating_launcher_v15 {
  position:fixed!important;
  top:82px!important;
  right:24px!important;
  bottom:auto!important;
  width:max-content!important;
  max-width:calc(100vw - 24px)!important;
  z-index:9998!important;
  pointer-events:auto!important;
}
.st-key-sela_floating_launcher_v15 button {
  display:flex!important;
  align-items:center!important;
  justify-content:center!important;
  gap:11px!important;
  min-height:56px!important;
  min-width:185px!important;
  padding:8px 12px 8px 9px!important;
  border-radius:18px!important;
  border:1px solid rgba(104,218,219,.53)!important;
  background:linear-gradient(125deg,#0b2948 0%,#0e3f62 55%,#13576d 100%)!important;
  box-shadow:0 14px 32px rgba(5,28,51,.23),inset 0 1px 0 rgba(255,255,255,.14)!important;
  color:#f5fbff!important;
  font-family:Inter,'Segoe UI',sans-serif!important;
  font-size:15px!important;
  font-weight:850!important;
  letter-spacing:.03em!important;
  white-space:nowrap!important;
  cursor:pointer!important;
  transition:transform .16s ease, box-shadow .16s ease, border-color .16s ease!important;
}
/* A compact premium assistant insignia, without an extra image or network request. */
.st-key-sela_floating_launcher_v15 button::before {
  content:"✦";
  flex:0 0 40px;
  width:40px;
  height:40px;
  display:grid;
  place-items:center;
  border-radius:13px;
  background:linear-gradient(145deg,#74f5df 0%,#48bed7 56%,#6e96f7 100%);
  box-shadow:0 5px 15px rgba(35,193,204,.31),inset 0 1px 0 rgba(255,255,255,.55);
  color:#06344d;
  font-size:22px;
  font-weight:900;
  line-height:1;
}
.st-key-sela_floating_launcher_v15 button::after {
  content:"AI";
  margin-left:2px;
  padding:5px 7px;
  border-radius:8px;
  border:1px solid rgba(150,236,236,.23);
  background:rgba(255,255,255,.09);
  color:#bdf7f1;
  font-size:10px;
  font-weight:800;
  letter-spacing:.12em;
}
.st-key-sela_floating_launcher_v15 button:hover {
  transform:translateY(-2px)!important;
  border-color:rgba(125,246,229,.83)!important;
  box-shadow:0 19px 38px rgba(5,28,51,.30),0 0 0 3px rgba(84,213,214,.07)!important;
}
.st-key-sela_floating_launcher_v15 button:active {
  transform:translateY(0)!important;
}
.st-key-sela_floating_launcher_v15 button:focus-visible {
  outline:3px solid #7ef1dd!important;
  outline-offset:3px!important;
}
/* Never cover the popup's close button while the personal assistant is open. */
body:has([data-testid="stDialog"] [role="dialog"])
  .st-key-sela_floating_launcher_v15 {
  visibility:hidden!important;
  pointer-events:none!important;
}
/* Keep the native SELA dialog scrollable without changing its content. */
div[data-testid="stDialog"] div[role="dialog"] {
  max-height:calc(100dvh - 30px)!important;
  overflow-y:auto!important;
}
@media(max-width:700px){
  .st-key-sela_floating_launcher_v15 {
    top:72px!important;
    right:12px!important;
  }
  .st-key-sela_floating_launcher_v15 button {
    min-height:49px!important;
    min-width:136px!important;
    font-size:13px!important;
    padding:6px 10px 6px 6px!important;
    gap:7px!important;
    border-radius:15px!important;
  }
  .st-key-sela_floating_launcher_v15 button::before {
    flex-basis:35px;
    width:35px;
    height:35px;
    border-radius:11px;
    font-size:20px;
  }
  .st-key-sela_floating_launcher_v15 button::after {
    font-size:9px;
    padding:4px 5px;
  }
}
@media(prefers-reduced-motion:reduce){
  .st-key-sela_floating_launcher_v15 button {transition:none!important;}
}
</style>
""", unsafe_allow_html=True)

# ==============================
# Parsing SLA setelah filter (TIDAK DIUBAH)
# ==============================
@st.cache_data(show_spinner=False, max_entries=12)
def _parse_sla_filtered_cached(source_version: str, period_keys: tuple, _filtered_input: pd.DataFrame, sla_names: tuple):
    """Reuse exact legacy parser result while version+period selection is unchanged."""
    output = _filtered_input.copy()
    for col in sla_names:
        output[col] = output[col].apply(parse_sla)
    return output

with st.status("\u23f1\ufe0f Memproses kolom SLA setelah filter...", expanded=False) as status:
    df_filtered = _parse_sla_filtered_cached(
        _sla_source_version,
        tuple(selected_periode),
        df_filtered,
        tuple(available_sla_cols),
    )
    status.update(label="\u2705 Parsing SLA selesai", state="complete")

# Preserve the original SLA upload before another tab can rebind df_raw.
# SELA's historical comparison must never use the separate nilai-transaksi sheet.
_sela_full_history_source = df_raw

import io, base64

def render_sparkline(data, width=180, height=60, color="#00eaff"):
    """Render sparkline sederhana (line chart kecil) sebagai PNG base64"""
    if not data or len(data) == 0:
        return ""
    fig, ax = plt.subplots(figsize=(width/100, height/100))
    ax.plot(data, color=color, linewidth=2, marker='o', markersize=3)
    ax.set_facecolor("none")
    ax.axis('off')
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", transparent=True)
    buf.seek(0)
    plt.close(fig)
    return f"data:image/png;base64,{base64.b64encode(buf.read()).decode()}"

import streamlit.components.v1 as components

# ==============================
# KPI Ringkasan (2x2 Digital Cards + Count-Up FIX)
# ==============================
st.markdown("## \U0001f4c8 Ringkasan")

jumlah_transaksi = len(df_filtered)
if "TOTAL WAKTU" in available_sla_cols and len(df_filtered) > 0:
    avg_total_days = float(df_filtered["TOTAL WAKTU"].mean()) / 86400
else:
    avg_total_days = 0.0
fastest_process = "Perbendaharaan"
valid_ratio = (df_filtered[periode_col].notna().mean() * 100.0) if len(df_filtered) > 0 else 0.0

html_code = f"""
<style>
.summary-grid {{
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 18px;
    justify-items: center;
    margin: 15px auto 25px auto;
    max-width: 880px;
}}
.summary-card {{
    box-sizing: border-box;
    width: 100%;
    min-height: 116px;
    border-radius: 17px;
    padding: 17px 16px;
    text-align: center;
    color: #f8fcff;
    font-family: 'Segoe UI', Arial, sans-serif;
    border: 1px solid rgba(209,236,249,.20);
    box-shadow: 0 12px 25px rgba(11,38,75,.16);
    transition: transform .16s ease, box-shadow .16s ease;
}}
.summary-card:hover {{
    transform: translateY(-2px);
    box-shadow: 0 16px 31px rgba(11,38,75,.20);
}}
.summary-icon {{ font-size: 22px; margin-bottom: 6px; }}
.summary-label {{ font-size: 12px; font-weight: 750; opacity: .85; letter-spacing: 1px; text-transform: uppercase; }}
.summary-value {{ font-size: 25px; font-weight: 850; margin-top: 7px; letter-spacing: -.7px; }}
.card-1 {{ background: linear-gradient(125deg, #0c3156, #194d79); }}
.card-2 {{ background: linear-gradient(125deg, #07545f, #0c8e91); }}
.card-3 {{ background: linear-gradient(125deg, #293e6b, #405a94); }}
.card-4 {{ background: linear-gradient(125deg, #173956, #205f74); }}
@media(max-width:520px){{
    .summary-grid{{gap:10px;margin:8px auto 12px;}}
    .summary-card{{min-height:120px;padding:12px 9px;}}
    .summary-label{{font-size:10px;}}
    .summary-value{{font-size:18px;}}
}}
</style>

<div class="summary-grid">
  <div class="summary-card card-1">
    <div class="summary-icon">\U0001f9fe</div>
    <div class="summary-label">Jumlah Transaksi</div>
    <div id="val1" class="summary-value">0</div>
  </div>
  <div class="summary-card card-2">
    <div class="summary-icon">\u23f1\ufe0f</div>
    <div class="summary-label">Rata-rata TOTAL Waktu</div>
    <div id="val2" class="summary-value">0</div>
  </div>
  <div class="summary-card card-3">
    <div class="summary-icon">\u26a1</div>
    <div class="summary-label">Proses Tercepat</div>
    <div class="summary-value">{fastest_process}</div>
  </div>
  <div class="summary-card card-4">
    <div class="summary-icon">\u2705</div>
    <div class="summary-label">Kualitas Data</div>
    <div id="val4" class="summary-value">0</div>
  </div>
</div>

<script>
function animateValue(id, start, end, duration, decimals=0, suffix="") {{
    var obj = document.getElementById(id);
    if (!obj) return;
    var range = end - start;
    var current = start;
    var increment = range / 60;
    var stepTime = duration / 60;
    var timer = setInterval(function() {{
        current += increment;
        if ((increment > 0 && current >= end) || (increment < 0 && current <= end)) {{
            current = end;
            clearInterval(timer);
        }}
        obj.innerHTML = Number(current).toFixed(decimals) + suffix;
    }}, stepTime);
}}

animateValue("val1", 0, {jumlah_transaksi}, 1000, 0, "");
animateValue("val2", 0, {avg_total_days:.2f}, 1000, 2, " hari");
animateValue("val4", 0, {valid_ratio:.1f}, 1000, 1, "%");
</script>
"""

components.html(html_code, height=350)

# ==============================
# Tabs untuk konten (TIDAK DIUBAH)
# ==============================
_SLA_TAB_LABELS = [
    "\U0001f50d Overview", "\U0001f9ee Per Proses", "\U0001f9fe Jenis Transaksi",
    "\U0001f3f7\ufe0f Vendor", "\U0001f4c8 Tren", "\U0001f4ca Jumlah Transaksi",
    "\U0001f4b0 Nilai Transaksi", "\U0001f4e5 Download Report", "\U0001f9e0 Analisis Data"
]
try:
    _SLA_LAZY_TABS = "on_change" in inspect.signature(st.tabs).parameters
except (ValueError, TypeError):
    _SLA_LAZY_TABS = False

# No UI changes: the original nine tab labels and their internal layout are preserved.
if _SLA_LAZY_TABS:
    _sla_main_tabs = st.tabs(_SLA_TAB_LABELS, on_change="rerun", key="sla_active_main_tab")
else:
    _sla_main_tabs = st.tabs(_SLA_TAB_LABELS)

tab_overview, tab_proses, tab_transaksi, tab_vendor, tab_tren, tab_jumlah, tab_nilai, tab_report, tab_analisis = _sla_main_tabs

# Keep explicit-key widget selections across tab changes in lazy-render mode.
# Streamlit normally cleans up widget state when its tab was not rendered.
if _SLA_LAZY_TABS:
    _sla_backup = st.session_state.setdefault('_sla_saved_widget_values', {})
    for _sla_key, _sla_value in list(_sla_backup.items()):
        if _sla_key not in st.session_state:
            st.session_state[_sla_key] = _sla_value


if (not _SLA_LAZY_TABS) or bool(getattr(tab_overview, "open", False)):
    with tab_overview:
        st.subheader("\U0001f4ca KPI Verifikasi Dokumen Penagihan")

        # Hitung rata-rata SLA Keuangan
        if "KEUANGAN" in df_filtered.columns and len(df_filtered) > 0:
            avg_keu_seconds = df_filtered["KEUANGAN"].mean()
            avg_keu_days = round(avg_keu_seconds / 86400, 2)  # format desimal hari
            avg_keu_text = seconds_to_sla_format(avg_keu_seconds)  # format hari jam menit detik
        else:
            avg_keu_seconds = None
            avg_keu_days = None
            avg_keu_text = "-"

        # Load target KPI dari file
        saved_kpi = load_kpi()

        # Input Target KPI (hanya admin)
        if is_admin:
            st.markdown("### \U0001f3af Atur Target KPI (Admin Only)")
            new_kpi = st.number_input(
                "Target KPI (hari, desimal)", 
                min_value=0.0, step=0.1,
                value=saved_kpi if saved_kpi else 1.5,
                key="target_kpi_input"
            )
            if st.button("\U0001f4be Simpan Target KPI"):
                save_kpi(new_kpi)
                st.success(f"Target KPI berhasil disimpan: {new_kpi} hari")
                saved_kpi = new_kpi
        else:
            if saved_kpi is None:
                st.info("Belum ada Target KPI yang ditentukan admin.")

        # Layout 3 kolom KPI
        col1, col2, col3 = st.columns(3)

        with col1:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">Target KPI Verifikasi Dokumen</div>
                <div class="kpi-value">{saved_kpi if saved_kpi else "-" } hari</div>
            </div>
        """, unsafe_allow_html=True)

        with col2:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">Pencapaian</div>
                <div class="kpi-value">{avg_keu_text}</div>
                <div class="kpi-sub">({avg_keu_days if avg_keu_days is not None else "-"} hari)</div>
            </div>
        """, unsafe_allow_html=True)

        with col3:
            if saved_kpi and avg_keu_days is not None:
                if avg_keu_days <= saved_kpi:
                    st.markdown("""
                    <div class="kpi-card">
                        <div class="kpi-label">Status</div>
                        <div class="kpi-status-on">\u2705 ON TARGET</div>
                    </div>
                """, unsafe_allow_html=True)
                else:
                    st.markdown("""
                    <div class="kpi-card">
                        <div class="kpi-label">Status</div>
                        <div class="kpi-status-off">\u274c NOT ON TARGET</div>
                    </div>
                """, unsafe_allow_html=True)
            else:
                st.markdown("""
                <div class="kpi-card">
                    <div class="kpi-label">Status</div>
                    <div class="kpi-value">-</div>
                </div>
            """, unsafe_allow_html=True)

        # ==============================
        # Tabel Rata-rata SLA Keuangan per Periode (wide format)
        # ==============================
        if "KEUANGAN" in df_filtered.columns and len(df_filtered) > 0:
            st.markdown("<hr class='soft'/>", unsafe_allow_html=True)
            st.subheader("\U0001f4ca Tabel Rata-rata SLA Keuangan (Hari) per Periode")

            # Hitung rata-rata per periode
            trend_keu = df_filtered.groupby(df_filtered[periode_col].astype(str))["KEUANGAN"].mean().reset_index()
            trend_keu["PERIODE_SORTED"] = pd.Categorical(trend_keu[periode_col], categories=selected_periode, ordered=True)
            trend_keu = trend_keu.sort_values("PERIODE_SORTED")

            # Konversi ke hari desimal
            trend_keu["Rata-rata SLA (hari)"] = (trend_keu["KEUANGAN"] / 86400).round(2)

            # Bentuk tabel wide format
            table_data = pd.DataFrame(
                [trend_keu["Rata-rata SLA (hari)"].tolist()],
                columns=trend_keu[periode_col].tolist(),
                index=["SLA Verifikasi Dokumen Penagihan"]
            )

            # Tampilkan tabel dengan styling
            st.dataframe(table_data.style.format("{:.2f}"), use_container_width=True)

        # ==============================
        # Grafik SLA Keuangan per Periode (dengan label angka)
        # ==============================
        if "KEUANGAN" in df_filtered.columns and len(df_filtered) > 0:
            st.markdown("<hr class='soft'/>", unsafe_allow_html=True)
            st.subheader("\U0001f4c8 Trend Rata-rata SLA Keuangan per Periode")

            # Hitung rata-rata per periode
            trend_keu = df_filtered.groupby(df_filtered[periode_col].astype(str))["KEUANGAN"].mean().reset_index()
            trend_keu["PERIODE_SORTED"] = pd.Categorical(trend_keu[periode_col], categories=selected_periode, ordered=True)
            trend_keu = trend_keu.sort_values("PERIODE_SORTED")

            # Konversi ke hari desimal
            trend_keu["Rata-rata SLA (hari)"] = (trend_keu["KEUANGAN"] / 86400).round(2)

            # Plot line chart dengan label di dot
            fig, ax = plt.subplots(figsize=(10, 5))
            ax.plot(trend_keu[periode_col], trend_keu["Rata-rata SLA (hari)"], marker='o', color='#1f77b4')

            # Label angka
            for i, val in enumerate(trend_keu["Rata-rata SLA (hari)"]):
                ax.text(i, val, f"{val}", ha='center', va='bottom', fontsize=9, color="black", weight="bold")

            ax.set_title("Trend Rata-rata SLA Keuangan per Periode")
            ax.set_xlabel("Periode")
            ax.set_ylabel("Rata-rata SLA (hari)")
            ax.grid(True, linestyle='--', alpha=0.7)

            for label in ax.get_xticklabels():
                label.set_rotation(45)
                label.set_ha('right')

            st.pyplot(fig)
        else:
            st.info("Tidak ada kolom SLA Keuangan yang bisa ditampilkan.")

if (not _SLA_LAZY_TABS) or bool(getattr(tab_proses, "open", False)):
    with tab_proses:
        if available_sla_cols:
            st.subheader("\U0001f4cc Rata-rata SLA per Proses (format hari jam menit detik)")
            rata_proses_seconds = df_filtered[available_sla_cols].mean()
            rata_proses = rata_proses_seconds.reset_index()
            rata_proses.columns = ["Proses", "Rata-rata (detik)"]
            rata_proses["Rata-rata SLA"] = rata_proses["Rata-rata (detik)"].apply(seconds_to_sla_format)
            # PREMIUM TABLE: murni presentasi, rata-rata existing tidak dimodifikasi.
            # Tabel Streamlit original tetap tersedia untuk sort/copy/audit.
            _slae_proc_names = [c for c in proses_grafik_cols if c in rata_proses_seconds.index]
            _slae_valid_proc = [c for c in _slae_proc_names if pd.notna(rata_proses_seconds[c])]
            _slae_fast = (min(_slae_valid_proc, key=lambda c: rata_proses_seconds[c])
                          if _slae_valid_proc else None)
            _slae_slow = (max(_slae_valid_proc, key=lambda c: rata_proses_seconds[c])
                          if _slae_valid_proc else None)
            _slae_total_seconds = (rata_proses_seconds.get("TOTAL WAKTU")
                                   if "TOTAL WAKTU" in rata_proses_seconds.index else None)
            _slae_total_days = (float(_slae_total_seconds) / 86400
                                if _slae_total_seconds is not None and pd.notna(_slae_total_seconds) else None)
            _slae_max_raw = max(
                [float(v) for v in rata_proses_seconds if pd.notna(v) and float(v) > 0],
                default=0.0,
            )
            _slae_proc_cards = [
                ("TAHAPAN DIPANTAU", str(len(_slae_proc_names)), "Di luar total end-to-end"),
                ("TAHAP TERCEPAT", (_slae_fast or "—").title(),
                 seconds_to_sla_format(rata_proses_seconds[_slae_fast]) if _slae_fast else "Belum tersedia"),
                ("DURASI TERTINGGI", (_slae_slow or "—").title(),
                 seconds_to_sla_format(rata_proses_seconds[_slae_slow]) if _slae_slow else "Belum tersedia"),
                ("TOTAL WAKTU", (f"{_slae_total_days:.2f}".replace(".", ",") + " hari")
                 if _slae_total_days is not None else "—", "Rata-rata end-to-end bila tersedia"),
            ]
            _slae_cards_html = "".join(
                '<div class="slae-kpi"><div class="slae-kpi-label">' + slae_html.escape(k) +
                '</div><div class="slae-kpi-value">' + slae_html.escape(v) +
                '</div><div class="slae-kpi-sub">' + slae_html.escape(d) + '</div></div>'
                for k, v, d in _slae_proc_cards
            )
            _slae_proc_rows = []
            for _, _slae_record in rata_proses.iterrows():
                _slae_name = str(_slae_record["Proses"])
                _slae_sec = _slae_record["Rata-rata (detik)"]
                _slae_ok = pd.notna(_slae_sec)
                _slae_days_str = (f"{float(_slae_sec)/86400:.2f}".replace(".", ",") + " hari") if _slae_ok else "—"
                _slae_pct = (max(0.0, min(100.0, float(_slae_sec) / _slae_max_raw * 100))
                             if _slae_ok and _slae_max_raw > 0 else 0.0)
                _slae_is_total = _slae_name == "TOTAL WAKTU"
                _slae_kind = "End-to-End" if _slae_is_total else "Tahapan proses"
                _slae_badge = "slae-pill slae-pill-e2e" if _slae_is_total else "slae-pill"
                _slae_proc_rows.append(
                    '<tr><td><div class="slae-label">' + slae_html.escape(_slae_name) +
                    '</div><div class="slae-hint"><span class="' + _slae_badge + '">' + _slae_kind +
                    '</span></div></td><td><span class="slae-duration">' +
                    slae_html.escape(str(_slae_record["Rata-rata SLA"])) +
                    '</span></td><td class="slae-numeric"><span class="slae-days">' + _slae_days_str +
                    '</span></td><td class="slae-numeric">' +
                    f'{int(df_filtered[_slae_name].count()):,}'.replace(',', '.') +
                    '</td><td><div class="slae-track" title="Skala relatif terhadap durasi rata-rata tertinggi">'
                    '<div class="slae-track-fill" style="width:' + f'{_slae_pct:.1f}' + '%"></div>'
                    '</div></td></tr>'
                )
            st.markdown(
                '<div class="slae-wrap"><div class="slae-kpis">' + _slae_cards_html +
                '</div><section class="slae-panel"><div class="slae-panel-head">'
                '<div class="slae-panel-title">Process SLA Performance Ledger</div>'
                '<div class="slae-panel-note">ASDP · PROCESS INTELLIGENCE</div></div>'
                '<div class="slae-scroll"><table class="slae-table"><thead><tr>'
                '<th>Proses</th><th>Rata-rata SLA</th><th style="text-align:right">Dalam Hari</th>'
                '<th style="text-align:right">Data Valid</th><th>Durasi Relatif</th>'
                '</tr></thead><tbody>' + ''.join(_slae_proc_rows) +
                '</tbody></table></div></section><div class="slae-foot">'
                'Bar menunjukkan skala relatif terhadap durasi rata-rata terbesar, bukan persentase '
                'kontribusi proses. Nilai berasal dari agregasi SLA existing; angka grafik dan laporan tidak diubah.'
                '</div></div>',
                unsafe_allow_html=True,
            )
            with st.expander("🔎 Tabel original — sortir, salin & audit", expanded=False):
                st.dataframe(rata_proses[["Proses", "Rata-rata SLA"]], use_container_width=True)

            if proses_grafik_cols:
                fig2, ax2 = plt.subplots(figsize=(8, 4))
                values_hari = [rata_proses_seconds[col] / 86400 for col in proses_grafik_cols]
                ax2.bar(proses_grafik_cols, values_hari, color='#75c8ff')
                ax2.set_title("Rata-rata SLA per Proses (hari)")
                ax2.set_ylabel("Rata-rata SLA (hari)")
                ax2.set_xlabel("Proses")
                ax2.grid(axis='y', linestyle='--', alpha=0.7)
                st.pyplot(fig2)

if (not _SLA_LAZY_TABS) or bool(getattr(tab_transaksi, "open", False)):
    with tab_transaksi:
        import os
        import io
        import html
        import base64
        import numpy as np
        import pandas as pd
        import plotly.express as px
        import plotly.graph_objects as go
        import streamlit.components.v1 as components
        from PIL import Image, ImageDraw, ImageFont, ImageFilter

        st.subheader("\U0001f9fe Analisis SLA per Jenis Transaksi")

        # =====================================================
        # LOCAL HELPERS
        # =====================================================
        def trx_fmt_int(x):
            try:
                return f"{int(x):,}".replace(",", ".")
            except Exception:
                return "-"

        def trx_fmt_hari(x):
            try:
                if x is None or pd.isna(x):
                    return "-"
                return f"{float(x):.2f} hari"
            except Exception:
                return "-"

        def trx_seconds_to_text(seconds):
            try:
                if seconds is None or pd.isna(seconds):
                    return "-"
                seconds = int(round(float(seconds)))
                days = seconds // 86400
                seconds %= 86400
                hours = seconds // 3600
                seconds %= 3600
                minutes = seconds // 60
                secs = seconds % 60

                parts = []
                if days > 0:
                    parts.append(f"{days} hari")
                if hours > 0 or days > 0:
                    parts.append(f"{hours} jam")
                if minutes > 0 or hours > 0 or days > 0:
                    parts.append(f"{minutes} menit")
                parts.append(f"{secs} detik")
                return " ".join(parts)
            except Exception:
                return "-"

        def trx_safe_text(x, max_len=55):
            x = str(x)
            return x if len(x) <= max_len else x[:max_len] + "..."

        def trx_html_list(items, max_items=None):
            if not items:
                return "<li>Belum ada insight yang dapat ditampilkan.</li>"
            if max_items:
                items = items[:max_items]
            return "".join([f"<li>{html.escape(str(x))}</li>" for x in items])


        def trx_norm_col_name(col):
            """Normalisasi nama kolom agar deteksi kolom tahan terhadap spasi/titik/underscore."""
            s = str(col).upper()
            s = re.sub(r"[^A-Z0-9]+", " ", s)
            return re.sub(r"\s+", " ", s).strip()

        def trx_detect_permohonan_col(df):
            """Deteksi kolom Nomor Permohonan secara fleksibel."""
            exact_candidates = {
                "NOMOR PERMOHONAN",
                "NO PERMOHONAN",
                "NO PERMOHONAN DOKUMEN",
                "NOMOR PERMINTAAN",
                "NO PERMINTAAN",
                "NO REQUEST",
                "REQUEST NUMBER",
            }

            for col in df.columns:
                norm = trx_norm_col_name(col)
                if norm in exact_candidates:
                    return col

            for col in df.columns:
                norm = trx_norm_col_name(col)
                has_number_hint = any(token in norm.split() for token in ["NO", "NOMOR", "NUMBER"])
                has_request_hint = any(token in norm for token in ["PERMOHONAN", "PERMINTAAN", "REQUEST"])
                if has_number_hint and has_request_hint:
                    return col

            return None

        def trx_sorted_unique(series):
            """Ambil unique value sebagai string, urut natural, dan tetap aman untuk NaN."""
            values = (
                series
                .dropna()
                .astype(str)
                .map(str.strip)
            )
            values = [v for v in values.unique().tolist() if v and v.upper() not in ["NAN", "NONE"]]

            def natural_key(x):
                return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", str(x))]

            return sorted(values, key=natural_key)

        def trx_apply_main_filters(df_input, nomor_col, selected_permohonan, selected_jenis_data):
            """Filter utama berbasis baris transaksi, sebelum proses agregasi jenis transaksi."""
            df_out = df_input.copy()

            if nomor_col and selected_permohonan and "ALL" not in selected_permohonan:
                df_out = df_out[
                    df_out[nomor_col]
                    .astype(str)
                    .str.strip()
                    .isin([str(x).strip() for x in selected_permohonan])
                ].copy()

            if selected_jenis_data and "ALL" not in selected_jenis_data:
                df_out = df_out[
                    df_out["JENIS TRANSAKSI"]
                    .astype(str)
                    .str.strip()
                    .isin([str(x).strip() for x in selected_jenis_data])
                ].copy()

            return df_out

        def trx_filter_label(selected_values, all_label="ALL"):
            if not selected_values or all_label in selected_values:
                return "ALL"
            if len(selected_values) <= 3:
                return ", ".join([str(x) for x in selected_values])
            return f"{len(selected_values)} pilihan"

        def trx_get_font(size=28, bold=False):
            candidates = []
            if bold:
                candidates = [
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                    "C:/Windows/Fonts/arialbd.ttf",
                    "arialbd.ttf",
                ]
            else:
                candidates = [
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                    "C:/Windows/Fonts/arial.ttf",
                    "arial.ttf",
                ]

            for path in candidates:
                try:
                    return ImageFont.truetype(path, size)
                except Exception:
                    pass

            return ImageFont.load_default()

        def trx_resample_filter():
            try:
                return Image.Resampling.LANCZOS
            except Exception:
                return Image.LANCZOS

        def trx_base_dir():
            try:
                return os.path.dirname(os.path.abspath(__file__))
            except Exception:
                return os.getcwd()

        def trx_logo_paths():
            base_dir = trx_base_dir()
            return [
                os.path.join(base_dir, "asdp_logo.png"),
                os.path.join(os.getcwd(), "asdp_logo.png"),
                "asdp_logo.png",
            ]

        def trx_load_logo_image():
            for path in trx_logo_paths():
                if os.path.exists(path):
                    try:
                        return Image.open(path).convert("RGBA")
                    except Exception:
                        pass
            return None

        def trx_logo_data_uri():
            for path in trx_logo_paths():
                if os.path.exists(path):
                    try:
                        with open(path, "rb") as f:
                            b64 = base64.b64encode(f.read()).decode("utf-8")
                        return f"data:image/png;base64,{b64}"
                    except Exception:
                        pass
            return ""

        def trx_draw_wrapped_text(draw, text, xy, font, fill, max_width, line_gap=7):
            x, y = xy
            words = str(text).split()
            lines = []
            current = ""

            for word in words:
                test = current + (" " if current else "") + word
                bbox = draw.textbbox((0, 0), test, font=font)
                width = bbox[2] - bbox[0]

                if width <= max_width:
                    current = test
                else:
                    if current:
                        lines.append(current)
                    current = word

            if current:
                lines.append(current)

            for line in lines:
                draw.text((x, y), line, font=font, fill=fill)
                bbox = draw.textbbox((0, 0), line, font=font)
                y += (bbox[3] - bbox[1]) + line_gap

            return y

        def trx_round_rect(draw, box, radius, fill, outline=None, width=1):
            draw.rounded_rectangle(
                box,
                radius=radius,
                fill=fill,
                outline=outline,
                width=width,
            )

        def trx_gradient_bg(width, height):
            img = Image.new("RGB", (width, height), "#07111f")
            draw = ImageDraw.Draw(img)

            top = (4, 13, 33)
            mid = (10, 38, 84)
            bottom = (0, 105, 120)

            for y in range(height):
                t = y / max(height - 1, 1)
                if t < 0.55:
                    k = t / 0.55
                    r = int(top[0] * (1 - k) + mid[0] * k)
                    g = int(top[1] * (1 - k) + mid[1] * k)
                    b = int(top[2] * (1 - k) + mid[2] * k)
                else:
                    k = (t - 0.55) / 0.45
                    r = int(mid[0] * (1 - k) + bottom[0] * k)
                    g = int(mid[1] * (1 - k) + bottom[1] * k)
                    b = int(mid[2] * (1 - k) + bottom[2] * k)

                draw.line([(0, y), (width, y)], fill=(r, g, b))

            return img.convert("RGBA")

        # =====================================================
        # AI INSIGHT
        # =====================================================
        def trx_generate_ai_insight(trx_ai_base, proses_bottleneck_cols):
            if trx_ai_base is None or trx_ai_base.empty:
                return {
                    "headline": "Belum ada data yang cukup untuk menghasilkan insight.",
                    "summary": [],
                    "risks": [],
                    "recommendations": [],
                    "priority_df": pd.DataFrame(),
                    "status_label": "NO DATA",
                    "status_class": "trx-status-neutral",
                    "p1_count": 0,
                    "bottleneck_proses": "-",
                    "bottleneck_value": np.nan,
                }

            df_ai = trx_ai_base.copy()

            fastest = df_ai.sort_values("SLA Utama (hari)", ascending=True).iloc[0]
            slowest = df_ai.sort_values("SLA Utama (hari)", ascending=False).iloc[0]
            biggest = df_ai.sort_values("Jumlah Transaksi", ascending=False).iloc[0]

            avg_sla = df_ai["SLA Utama (hari)"].mean()
            max_sla = df_ai["SLA Utama (hari)"].max()

            proses_hari_cols = [
                f"{p} (hari)"
                for p in proses_bottleneck_cols
                if f"{p} (hari)" in df_ai.columns
            ]

            bottleneck_proses = "-"
            bottleneck_value = np.nan
            bottleneck_text = "-"

            if proses_hari_cols:
                proses_mean = df_ai[proses_hari_cols].mean().dropna().sort_values(ascending=False)
                if not proses_mean.empty:
                    bottleneck_col = proses_mean.index[0]
                    bottleneck_proses = bottleneck_col.replace(" (hari)", "")
                    bottleneck_value = proses_mean.iloc[0]
                    bottleneck_text = f"{bottleneck_proses} dengan rata-rata {trx_fmt_hari(bottleneck_value)}"

            sla_threshold = df_ai["SLA Utama (hari)"].median()
            volume_threshold = df_ai["Jumlah Transaksi"].median()

            def priority_label(row):
                high_sla = row["SLA Utama (hari)"] >= sla_threshold
                high_vol = row["Jumlah Transaksi"] >= volume_threshold

                if high_sla and high_vol:
                    return "Prioritas 1 \u2014 SLA tinggi & volume besar"
                elif high_sla and not high_vol:
                    return "Prioritas 2 \u2014 SLA tinggi"
                elif not high_sla and high_vol:
                    return "Prioritas 3 \u2014 Volume besar"
                else:
                    return "Normal"

            df_ai["Prioritas AI"] = df_ai.apply(priority_label, axis=1)

            priority_order = {
                "Prioritas 1 \u2014 SLA tinggi & volume besar": 1,
                "Prioritas 2 \u2014 SLA tinggi": 2,
                "Prioritas 3 \u2014 Volume besar": 3,
                "Normal": 4,
            }

            df_ai["__PRIORITY_SORT__"] = df_ai["Prioritas AI"].map(priority_order).fillna(9)

            priority_df = (
                df_ai[
                    [
                        "JENIS TRANSAKSI",
                        "Jumlah Transaksi",
                        "SLA Utama (hari)",
                        "Prioritas AI",
                        "__PRIORITY_SORT__",
                    ]
                ]
                .sort_values(
                    by=["__PRIORITY_SORT__", "SLA Utama (hari)", "Jumlah Transaksi"],
                    ascending=[True, False, False],
                )
                .drop(columns=["__PRIORITY_SORT__"])
            )

            p1_df = df_ai[df_ai["Prioritas AI"].str.contains("Prioritas 1", na=False)]
            p1_count = len(p1_df)

            if p1_count >= 3:
                status_label = "CRITICAL"
                status_class = "trx-status-critical"
            elif p1_count >= 1:
                status_label = "WATCHLIST"
                status_class = "trx-status-watch"
            else:
                status_label = "CONTROLLED"
                status_class = "trx-status-good"

            if not p1_df.empty:
                top_priority = p1_df.sort_values(
                    ["SLA Utama (hari)", "Jumlah Transaksi"],
                    ascending=[False, False],
                ).iloc[0]

                headline = (
                    f"Fokus utama perbaikan adalah jenis transaksi "
                    f"\u201c{trx_safe_text(top_priority['JENIS TRANSAKSI'])}\u201d karena memiliki kombinasi "
                    f"SLA relatif tinggi ({trx_fmt_hari(top_priority['SLA Utama (hari)'])}) "
                    f"dan volume transaksi besar ({trx_fmt_int(top_priority['Jumlah Transaksi'])} transaksi)."
                )
            else:
                headline = (
                    f"Secara umum, SLA jenis transaksi relatif terkendali. "
                    f"Namun jenis transaksi \u201c{trx_safe_text(slowest['JENIS TRANSAKSI'])}\u201d tetap perlu dimonitor "
                    f"karena menjadi kategori dengan SLA paling lama, yaitu "
                    f"{trx_fmt_hari(slowest['SLA Utama (hari)'])}."
                )

            summary = [
                f"Jenis transaksi tercepat adalah \u201c{trx_safe_text(fastest['JENIS TRANSAKSI'])}\u201d dengan SLA rata-rata {trx_fmt_hari(fastest['SLA Utama (hari)'])}.",
                f"Jenis transaksi terlama adalah \u201c{trx_safe_text(slowest['JENIS TRANSAKSI'])}\u201d dengan SLA rata-rata {trx_fmt_hari(slowest['SLA Utama (hari)'])}.",
                f"Jenis transaksi dengan volume terbesar adalah \u201c{trx_safe_text(biggest['JENIS TRANSAKSI'])}\u201d sebanyak {trx_fmt_int(biggest['Jumlah Transaksi'])} transaksi.",
                f"Bottleneck proses terbesar terindikasi pada proses {bottleneck_text}.",
            ]

            risks = []

            if pd.notna(avg_sla) and avg_sla > 0 and pd.notna(max_sla) and max_sla > avg_sla * 1.5:
                risks.append(
                    f"Terdapat outlier SLA: kategori \u201c{trx_safe_text(slowest['JENIS TRANSAKSI'])}\u201d jauh di atas rata-rata keseluruhan."
                )

            if p1_count > 0:
                risks.append(
                    f"Terdapat {p1_count} jenis transaksi prioritas tinggi karena SLA dan volume sama-sama relatif besar."
                )

            if bottleneck_proses != "-" and not pd.isna(bottleneck_value):
                risks.append(
                    f"Proses {bottleneck_proses} berpotensi menjadi titik perlambatan utama pada siklus dokumen."
                )

            if not risks:
                risks.append("Tidak terdapat anomali besar pada data yang sedang ditampilkan.")

            recommendations = []

            if not p1_df.empty:
                top3 = p1_df.sort_values(
                    ["SLA Utama (hari)", "Jumlah Transaksi"],
                    ascending=[False, False],
                ).head(3)

                focus_names = ", ".join(
                    [f"\u201c{trx_safe_text(x)}\u201d" for x in top3["JENIS TRANSAKSI"].tolist()]
                )

                recommendations.append(
                    f"Prioritaskan review proses untuk {focus_names}, karena kategori tersebut paling berdampak terhadap SLA keseluruhan."
                )
            else:
                recommendations.append(
                    f"Fokus monitoring cukup diarahkan pada kategori dengan SLA tertinggi, yaitu \u201c{trx_safe_text(slowest['JENIS TRANSAKSI'])}\u201d."
                )

            if bottleneck_proses != "-":
                recommendations.append(
                    f"Lakukan pendalaman pada proses {bottleneck_proses}, termasuk cek antrean dokumen, approval, kelengkapan dokumen, dan pola keterlambatan per vendor/unit."
                )

            recommendations.append(
                "Gunakan bubble matrix untuk menentukan quick win: dahulukan titik kanan-atas karena menunjukkan volume besar dan SLA tinggi."
            )

            return {
                "headline": headline,
                "summary": summary,
                "risks": risks,
                "recommendations": recommendations,
                "priority_df": priority_df,
                "status_label": status_label,
                "status_class": status_class,
                "p1_count": p1_count,
                "bottleneck_proses": bottleneck_proses,
                "bottleneck_value": bottleneck_value,
            }

        # =====================================================
        # CHART BUILDERS
        # =====================================================
        def trx_build_rank_fig(trx_view, sla_utama_label):
            fig = px.bar(
                trx_view.sort_values("SLA Utama (hari)", ascending=True),
                x="SLA Utama (hari)",
                y="JENIS TRANSAKSI",
                orientation="h",
                text="SLA Utama (hari)",
                color="SLA Utama (hari)",
                color_continuous_scale="Tealrose",
                hover_data={"Jumlah Transaksi": True, "SLA Utama (hari)": ":.2f"},
                title=f"Ranking Rata-rata SLA \u2014 Acuan: {sla_utama_label}",
            )

            fig.update_traces(
                texttemplate="%{text:.2f} hari",
                textposition="outside",
                marker_line_width=0,
            )

            fig.update_layout(
                height=max(430, 42 * len(trx_view)),
                xaxis_title="Rata-rata SLA (hari)",
                yaxis_title="Jenis Transaksi",
                coloraxis_showscale=False,
                margin=dict(l=20, r=80, t=70, b=30),
                title_font=dict(size=20),
            )

            return fig

        def trx_build_heat_fig(trx_view, chart_proses_cols):
            value_cols = [
                f"{c} (hari)"
                for c in chart_proses_cols
                if f"{c} (hari)" in trx_view.columns
            ]

            if not value_cols:
                return None

            heatmap_data = trx_view.set_index("JENIS TRANSAKSI")[value_cols].copy()
            heatmap_data.columns = [c.replace(" (hari)", "") for c in value_cols]

            fig = px.imshow(
                heatmap_data,
                text_auto=".2f",
                aspect="auto",
                color_continuous_scale="Turbo",
                title="Peta Panas Rata-rata SLA: Jenis Transaksi vs Proses",
            )

            fig.update_layout(
                height=max(430, 38 * len(heatmap_data)),
                xaxis_title="Proses",
                yaxis_title="Jenis Transaksi",
                margin=dict(l=20, r=20, t=70, b=40),
                title_font=dict(size=20),
            )

            fig.update_traces(
                hovertemplate="<b>%{y}</b><br>Proses: %{x}<br>SLA: %{z:.2f} hari<extra></extra>"
            )

            return fig

        def trx_build_group_fig(trx_long_view):
            fig = px.bar(
                trx_long_view,
                x="JENIS TRANSAKSI",
                y="Rata-rata SLA (hari)",
                color="Proses",
                barmode="group",
                text="Rata-rata SLA (hari)",
                title="Rata-rata SLA Masing-masing Proses per Jenis Transaksi",
                hover_data={"Jumlah Transaksi": True, "Rata-rata SLA (hari)": ":.2f"},
            )

            fig.update_traces(
                texttemplate="%{text:.1f}",
                textposition="outside",
            )

            fig.update_layout(
                height=560,
                xaxis_title="Jenis Transaksi",
                yaxis_title="Rata-rata SLA (hari)",
                legend_title="Proses",
                margin=dict(l=20, r=20, t=70, b=140),
                title_font=dict(size=20),
                xaxis_tickangle=-35,
            )

            return fig

        def trx_build_bubble_fig(trx_view):
            median_volume = trx_view["Jumlah Transaksi"].median()
            median_sla = trx_view["SLA Utama (hari)"].median()

            fig = px.scatter(
                trx_view,
                x="Jumlah Transaksi",
                y="SLA Utama (hari)",
                size="Jumlah Transaksi",
                color="SLA Utama (hari)",
                color_continuous_scale="Plasma",
                hover_name="JENIS TRANSAKSI",
                text="JENIS TRANSAKSI",
                size_max=58,
                title="Peta Prioritas: Volume Besar dan SLA Tinggi",
            )

            fig.add_vline(
                x=median_volume,
                line_dash="dash",
                line_color="gray",
                annotation_text="Median Volume",
                annotation_position="top left",
            )

            fig.add_hline(
                y=median_sla,
                line_dash="dash",
                line_color="gray",
                annotation_text="Median SLA",
                annotation_position="bottom right",
            )

            fig.update_traces(
                textposition="top center",
                marker=dict(opacity=0.78, line=dict(width=1, color="white")),
            )

            fig.update_layout(
                height=580,
                xaxis_title="Jumlah Transaksi",
                yaxis_title="Rata-rata SLA (hari)",
                coloraxis_colorbar_title="SLA Hari",
                margin=dict(l=20, r=20, t=70, b=40),
                title_font=dict(size=20),
            )

            return fig

        def trx_build_donut_fig(trx_view):
            fig = px.pie(
                trx_view,
                values="Jumlah Transaksi",
                names="JENIS TRANSAKSI",
                hole=0.58,
                title="Komposisi Transaksi berdasarkan Jenis Transaksi",
            )

            fig.update_traces(
                textposition="inside",
                textinfo="percent+label",
                pull=[0.03] * len(trx_view),
            )

            fig.update_layout(
                height=530,
                margin=dict(l=20, r=20, t=70, b=30),
                title_font=dict(size=20),
                legend_title="Jenis Transaksi",
            )

            return fig

        def trx_build_process_fig(data_proses, proses):
            col_hari = f"{proses} (hari)"

            fig = px.bar(
                data_proses,
                x=col_hari,
                y="JENIS TRANSAKSI",
                orientation="h",
                text=col_hari,
                color=col_hari,
                color_continuous_scale="Blues",
                title=f"SLA {proses}",
            )

            fig.update_traces(
                texttemplate="%{text:.2f}",
                textposition="outside",
                marker_line_width=0,
            )

            fig.update_layout(
                height=max(360, 32 * len(data_proses)),
                xaxis_title="Hari",
                yaxis_title="",
                coloraxis_showscale=False,
                margin=dict(l=10, r=55, t=55, b=25),
                title_font=dict(size=16),
            )

            return fig

        def trx_build_detail_fig(detail_chart, selected_detail):
            fig = go.Figure()

            fig.add_trace(
                go.Bar(
                    x=detail_chart["Proses"],
                    y=detail_chart["Rata-rata SLA (hari)"],
                    text=detail_chart["Rata-rata SLA (hari)"],
                    texttemplate="%{text:.2f} hari",
                    textposition="outside",
                    marker=dict(
                        color=detail_chart["Rata-rata SLA (hari)"],
                        colorscale="Viridis",
                        line=dict(width=0),
                    ),
                )
            )

            fig.update_layout(
                title=f"Profil SLA per Proses \u2014 {selected_detail}",
                height=470,
                xaxis_title="Proses",
                yaxis_title="Rata-rata SLA (hari)",
                margin=dict(l=20, r=20, t=70, b=40),
                title_font=dict(size=20),
            )

            return fig

        # =====================================================
        # EXECUTIVE IMAGE + PDF
        # =====================================================
        def trx_make_summary_image(trx_exec_base, ai_result, sla_utama_label, start_periode, end_periode):
            W, H = 1920, 1080

            img = trx_gradient_bg(W, H)
            draw = ImageDraw.Draw(img)

            glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glow)
            gd.ellipse((-220, -180, 520, 520), fill=(0, 234, 255, 55))
            gd.ellipse((1320, 650, 2150, 1420), fill=(56, 239, 125, 45))
            gd.ellipse((1280, -220, 2100, 480), fill=(255, 65, 108, 28))
            glow = glow.filter(ImageFilter.GaussianBlur(22))

            img = Image.alpha_composite(img, glow)
            draw = ImageDraw.Draw(img)

            font_title = trx_get_font(54, True)
            font_sub = trx_get_font(22, False)
            font_h = trx_get_font(28, True)
            font_kpi_label = trx_get_font(18, True)
            font_kpi_value = trx_get_font(36, True)
            font_body = trx_get_font(21, False)
            font_body_bold = trx_get_font(21, True)
            font_small = trx_get_font(15, False)
            font_badge = trx_get_font(21, True)

            exec_df = trx_exec_base.copy()

            total_jenis_exec = exec_df["JENIS TRANSAKSI"].nunique()
            total_trx_exec = int(exec_df["Jumlah Transaksi"].sum())
            avg_sla_exec = float(exec_df["SLA Utama (hari)"].mean())

            fastest_exec = exec_df.sort_values("SLA Utama (hari)", ascending=True).iloc[0]
            slowest_exec = exec_df.sort_values("SLA Utama (hari)", ascending=False).iloc[0]
            biggest_exec = exec_df.sort_values("Jumlah Transaksi", ascending=False).iloc[0]

            priority_df_exec = ai_result.get("priority_df", pd.DataFrame()).copy()
            p1_count = ai_result.get("p1_count", 0)
            status_label = ai_result.get("status_label", "CONTROLLED")
            bottleneck_proses = ai_result.get("bottleneck_proses", "-")
            bottleneck_value = ai_result.get("bottleneck_value", np.nan)
            headline = ai_result.get("headline", "-")
            reco_items = ai_result.get("recommendations", [])[:3]

            if status_label == "CRITICAL":
                status_fill = (255, 65, 108, 235)
                status_outline = (255, 180, 195, 255)
            elif status_label == "WATCHLIST":
                status_fill = (255, 180, 60, 235)
                status_outline = (255, 235, 150, 255)
            else:
                status_fill = (40, 200, 145, 235)
                status_outline = (160, 255, 210, 255)

            logo = trx_load_logo_image()
            title_x = 70

            if logo is not None:
                logo = logo.copy()
                logo.thumbnail((210, 82), trx_resample_filter())
                img.alpha_composite(logo, (70, 42))
                title_x = 310

            draw.text((title_x, 52), "EXECUTIVE SUMMARY", font=font_title, fill=(255, 255, 255, 255))
            draw.text(
                (title_x + 3, 122),
                f"SLA Jenis Transaksi | Periode {start_periode} s.d. {end_periode} | Acuan: {sla_utama_label}",
                font=font_sub,
                fill=(210, 235, 255, 235),
            )

            badge_box = (1495, 58, 1835, 118)
            trx_round_rect(draw, badge_box, 30, status_fill, status_outline, 2)

            bbox = draw.textbbox((0, 0), status_label, font=font_badge)
            draw.text(
                (
                    badge_box[0] + (badge_box[2] - badge_box[0] - (bbox[2] - bbox[0])) / 2,
                    badge_box[1] + 15,
                ),
                status_label,
                font=font_badge,
                fill=(255, 255, 255, 255),
            )

            headline_box = (70, 170, 1850, 300)
            trx_round_rect(draw, headline_box, 30, (10, 25, 55, 235), (0, 234, 255, 125), 3)

            trx_draw_wrapped_text(
                draw,
                headline,
                (105, 205),
                trx_get_font(26, True),
                (255, 255, 255, 245),
                1705,
                9,
            )

            kpis = [
                ("TOTAL TRANSAKSI", trx_fmt_int(total_trx_exec), "Filter jenis transaksi aktif"),
                ("JENIS TRANSAKSI", trx_fmt_int(total_jenis_exec), "Kategori dianalisis"),
                ("RATA-RATA SLA", trx_fmt_hari(avg_sla_exec), "SLA utama"),
                ("PRIORITAS TINGGI", trx_fmt_int(p1_count), "SLA tinggi & volume besar"),
            ]

            card_y = 330
            card_w = 420
            card_h = 138
            card_gap = 35

            for i, (label, value, sub) in enumerate(kpis):
                x = 70 + i * (card_w + card_gap)
                box = (x, card_y, x + card_w, card_y + card_h)

                trx_round_rect(draw, box, 26, (10, 25, 55, 230), (255, 255, 255, 95), 2)

                draw.text((x + 28, card_y + 24), label, font=font_kpi_label, fill=(130, 230, 255, 255))
                draw.text((x + 28, card_y + 58), value, font=font_kpi_value, fill=(255, 255, 255, 255))
                draw.text((x + 28, card_y + 108), sub, font=font_small, fill=(205, 225, 240, 220))

            left_box = (70, 505, 1050, 955)
            trx_round_rect(draw, left_box, 30, (10, 25, 55, 230), (255, 255, 255, 85), 2)

            draw.text((105, 535), "Executive Notes", font=font_h, fill=(255, 255, 255, 255))

            notes = [
                f"Jenis tercepat: {trx_safe_text(fastest_exec['JENIS TRANSAKSI'], 54)} ({trx_fmt_hari(fastest_exec['SLA Utama (hari)'])}).",
                f"Jenis terlama: {trx_safe_text(slowest_exec['JENIS TRANSAKSI'], 54)} ({trx_fmt_hari(slowest_exec['SLA Utama (hari)'])}).",
                f"Volume terbesar: {trx_safe_text(biggest_exec['JENIS TRANSAKSI'], 54)} ({trx_fmt_int(biggest_exec['Jumlah Transaksi'])} trx).",
                f"Bottleneck proses: {bottleneck_proses}"
                + ("" if pd.isna(bottleneck_value) else f" ({trx_fmt_hari(bottleneck_value)})."),
            ]

            y = 585

            for note in notes:
                draw.text((112, y), "\u2022", font=font_body_bold, fill=(0, 234, 255, 255))
                y = trx_draw_wrapped_text(
                    draw,
                    note,
                    (140, y),
                    font_body,
                    (245, 250, 255, 245),
                    850,
                    6,
                )
                y += 8

            draw.text((105, 760), "Recommended Actions", font=font_h, fill=(255, 255, 255, 255))

            y = 810

            if not reco_items:
                reco_items = ["Lakukan monitoring berkala terhadap jenis transaksi dengan SLA tertinggi."]

            for reco in reco_items:
                draw.text((112, y), "\u2713", font=font_body_bold, fill=(56, 239, 125, 255))
                y = trx_draw_wrapped_text(
                    draw,
                    reco,
                    (145, y),
                    font_body,
                    (245, 250, 255, 245),
                    830,
                    6,
                )
                y += 8

            right_box = (1090, 505, 1850, 955)
            trx_round_rect(draw, right_box, 30, (10, 25, 55, 230), (255, 255, 255, 85), 2)

            draw.text((1125, 535), "Top Priority Transactions", font=font_h, fill=(255, 255, 255, 255))

            if priority_df_exec.empty:
                priority_df_exec = exec_df[
                    ["JENIS TRANSAKSI", "Jumlah Transaksi", "SLA Utama (hari)"]
                ].copy()
                priority_df_exec["Prioritas AI"] = "Prioritas belum tersedia"

            top_priority = priority_df_exec.head(5).copy()

            max_sla = top_priority["SLA Utama (hari)"].max()
            max_sla = max_sla if pd.notna(max_sla) and max_sla > 0 else 1

            y = 595

            for _, row in top_priority.iterrows():
                name = trx_safe_text(row["JENIS TRANSAKSI"], 40)
                sla_val = float(row["SLA Utama (hari)"])
                trx_val = int(row["Jumlah Transaksi"])
                prio = str(row.get("Prioritas AI", ""))

                row_box = (1125, y, 1815, y + 62)
                trx_round_rect(draw, row_box, 18, (18, 42, 88, 245), (0, 234, 255, 90), 1)

                draw.text((1148, y + 9), name, font=trx_get_font(19, True), fill=(255, 255, 255, 250))
                draw.text((1148, y + 35), prio[:48], font=trx_get_font(14, False), fill=(200, 225, 240, 220))

                bar_x = 1515
                bar_y = y + 40
                bar_w = 170
                bar_h = 9

                trx_round_rect(draw, (bar_x, bar_y, bar_x + bar_w, bar_y + bar_h), 5, (255, 255, 255, 55), None, 1)

                fill_w = int(bar_w * min(sla_val / max_sla, 1))

                trx_round_rect(draw, (bar_x, bar_y, bar_x + fill_w, bar_y + bar_h), 5, (0, 234, 255, 240), None, 1)

                draw.text((1705, y + 9), trx_fmt_hari(sla_val), font=trx_get_font(16, True), fill=(255, 255, 255, 245))
                draw.text((1705, y + 34), f"{trx_fmt_int(trx_val)} trx", font=trx_get_font(14, False), fill=(200, 225, 240, 220))

                y += 72

            draw.text(
                (70, 1005),
                "Generated automatically from Tab Jenis Transaksi filter.",
                font=font_small,
                fill=(210, 230, 245, 190),
            )

            draw.text(
                (1415, 1005),
                "SLA Payment Analyzer | Executive View",
                font=font_small,
                fill=(210, 230, 245, 190),
            )

            return img.convert("RGB")

        def trx_image_to_png_bytes(img):
            out_png = io.BytesIO()
            img.save(out_png, format="PNG", quality=95)
            return out_png.getvalue()

        def trx_make_placeholder_page(title, message):
            W, H = 1920, 1080
            page = trx_gradient_bg(W, H)
            draw = ImageDraw.Draw(page)

            trx_round_rect(draw, (90, 100, 1830, 980), 35, (10, 25, 55, 230), (0, 234, 255, 100), 2)

            draw.text((140, 150), title, font=trx_get_font(44, True), fill=(255, 255, 255, 255))

            trx_draw_wrapped_text(
                draw,
                message,
                (140, 240),
                trx_get_font(26, False),
                (230, 245, 255, 230),
                1600,
                10,
            )

            return page.convert("RGB")

        def trx_fig_to_pdf_page(fig, title):
            W, H = 1920, 1080
            page = trx_gradient_bg(W, H)
            draw = ImageDraw.Draw(page)

            try:
                png_bytes = fig.to_image(
                    format="png",
                    width=1600,
                    height=820,
                    scale=2,
                )
                chart_img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
            except Exception as e:
                return trx_make_placeholder_page(
                    title,
                    "Chart tidak dapat dirender ke PDF. Pastikan dependency 'kaleido' sudah masuk ke requirements.txt.\n\nDetail error: "
                    + str(e),
                )

            draw.text((70, 48), title, font=trx_get_font(42, True), fill=(255, 255, 255, 255))

            trx_round_rect(
                draw,
                (70, 115, 1850, 1015),
                28,
                (245, 250, 255, 245),
                (0, 234, 255, 95),
                2,
            )

            chart_img.thumbnail((1710, 840), trx_resample_filter())

            x = 70 + (1780 - chart_img.width) // 2
            y = 135 + (860 - chart_img.height) // 2

            page.alpha_composite(chart_img, (x, y))

            return page.convert("RGB")

        def trx_table_pages(df, title, subtitle="", rows_per_page=24, max_pages=8):
            if df is None or df.empty:
                return [trx_make_placeholder_page(title, "Tidak ada data tabel yang dapat ditampilkan.")]

            df_show = df.copy().astype(str)
            pages = []
            total_rows = len(df_show)

            chunks = [
                df_show.iloc[i:i + rows_per_page]
                for i in range(0, total_rows, rows_per_page)
            ][:max_pages]

            for page_idx, chunk in enumerate(chunks, start=1):
                W, H = 1920, 1080
                page = trx_gradient_bg(W, H)
                draw = ImageDraw.Draw(page)

                draw.text((70, 45), title, font=trx_get_font(42, True), fill=(255, 255, 255, 255))

                if subtitle:
                    draw.text((72, 98), subtitle, font=trx_get_font(20, False), fill=(210, 235, 255, 220))

                draw.text(
                    (1560, 98),
                    f"Page {page_idx}/{len(chunks)}",
                    font=trx_get_font(20, True),
                    fill=(210, 235, 255, 220),
                )

                box = (70, 140, 1850, 1010)
                trx_round_rect(draw, box, 28, (10, 25, 55, 230), (0, 234, 255, 90), 2)

                cols = list(chunk.columns)
                table_x = 105
                table_y = 180
                table_w = 1710
                row_h = 31
                header_h = 38
                col_w = max(120, table_w // max(len(cols), 1))

                for j, col in enumerate(cols):
                    x = table_x + j * col_w
                    if x >= table_x + table_w:
                        continue

                    draw.rectangle(
                        (
                            x,
                            table_y,
                            min(x + col_w, table_x + table_w),
                            table_y + header_h,
                        ),
                        fill=(0, 160, 190, 210),
                    )

                    draw.text(
                        (x + 8, table_y + 9),
                        trx_safe_text(col, 18),
                        font=trx_get_font(15, True),
                        fill=(255, 255, 255, 255),
                    )

                y = table_y + header_h

                for i, (_, row) in enumerate(chunk.iterrows()):
                    fill = (255, 255, 255, 22) if i % 2 == 0 else (255, 255, 255, 12)
                    draw.rectangle((table_x, y, table_x + table_w, y + row_h), fill=fill)

                    for j, col in enumerate(cols):
                        x = table_x + j * col_w
                        if x >= table_x + table_w:
                            continue

                        draw.text(
                            (x + 8, y + 8),
                            trx_safe_text(row[col], 24),
                            font=trx_get_font(14, False),
                            fill=(235, 245, 255, 235),
                        )

                    y += row_h

                if total_rows > rows_per_page * max_pages and page_idx == len(chunks):
                    draw.text(
                        (105, 970),
                        f"Catatan: tabel dibatasi sampai {rows_per_page * max_pages} baris pertama agar ukuran PDF tetap wajar.",
                        font=trx_get_font(16, False),
                        fill=(255, 220, 150, 230),
                    )

                pages.append(page.convert("RGB"))

            return pages

        def trx_make_full_pdf_report(
            summary_img,
            trx_view,
            trx_long_view,
            chart_proses_cols,
            sla_utama_label,
            priority_df,
            transaksi_display,
            detail_df,
            detail_chart,
            selected_detail,
        ):
            pages = [summary_img.convert("RGB")]

            chart_pages = [
                ("Ranking SLA per Jenis Transaksi", trx_build_rank_fig(trx_view, sla_utama_label)),
                ("Perbandingan SLA Masing-masing Proses", trx_build_group_fig(trx_long_view)),
                ("Bubble Matrix Volume vs SLA", trx_build_bubble_fig(trx_view)),
                ("Komposisi Jumlah Transaksi", trx_build_donut_fig(trx_view)),
            ]

            fig_heat = trx_build_heat_fig(trx_view, chart_proses_cols)
            if fig_heat is not None:
                chart_pages.insert(1, ("Heatmap SLA per Proses", fig_heat))

            if detail_chart is not None and not detail_chart.empty:
                chart_pages.append(
                    (
                        f"Drilldown SLA \u2014 {selected_detail}",
                        trx_build_detail_fig(detail_chart, selected_detail),
                    )
                )

            for title, fig in chart_pages:
                pages.append(trx_fig_to_pdf_page(fig, title))

            for proses in chart_proses_cols:
                col_hari = f"{proses} (hari)"
                if col_hari in trx_view.columns:
                    data_proses = trx_view.sort_values(col_hari, ascending=True)
                    pages.append(
                        trx_fig_to_pdf_page(
                            trx_build_process_fig(data_proses, proses),
                            f"Grafik SLA Proses {proses}",
                        )
                    )

            priority_table = priority_df.copy()

            if not priority_table.empty and "SLA Utama (hari)" in priority_table.columns:
                priority_table["SLA Utama (hari)"] = priority_table["SLA Utama (hari)"].round(2)

            pages.extend(
                trx_table_pages(
                    priority_table,
                    "Tabel Matriks Prioritas AI",
                    "Prioritas berdasarkan kombinasi SLA dan volume transaksi.",
                    rows_per_page=24,
                    max_pages=6,
                )
            )

            pages.extend(
                trx_table_pages(
                    transaksi_display,
                    "Tabel Rata-rata SLA per Jenis Transaksi",
                    "Ringkasan rata-rata SLA setiap proses per jenis transaksi sesuai tampilan aktif.",
                    rows_per_page=24,
                    max_pages=8,
                )
            )

            if detail_df is not None and not detail_df.empty:
                detail_pdf_df = detail_df.head(120).copy()

                pages.extend(
                    trx_table_pages(
                        detail_pdf_df,
                        f"Tabel Detail Data \u2014 {selected_detail}",
                        "Menampilkan maksimum 120 baris pertama agar ukuran PDF tetap stabil.",
                        rows_per_page=20,
                        max_pages=6,
                    )
                )

            out_pdf = io.BytesIO()

            pages[0].save(
                out_pdf,
                format="PDF",
                save_all=True,
                append_images=pages[1:],
                resolution=150.0,
            )

            return out_pdf.getvalue()

        # =====================================================
        # MAIN TAB LOGIC
        # =====================================================
        if "JENIS TRANSAKSI" not in df_filtered.columns or not available_sla_cols:
            st.info("Kolom 'JENIS TRANSAKSI' tidak ditemukan atau tidak ada kolom SLA yang tersedia.")

        else:
            df_trx = df_filtered.copy()

            df_trx["JENIS TRANSAKSI"] = (
                df_trx["JENIS TRANSAKSI"]
                .fillna("TIDAK TERDETEKSI")
                .astype(str)
            )

            proses_cols = [
                c for c in [
                    "FUNGSIONAL",
                    "VENDOR",
                    "KEUANGAN",
                    "PERBENDAHARAAN",
                    "TOTAL WAKTU",
                ]
                if c in available_sla_cols
            ]

            proses_bottleneck_cols = [
                c for c in [
                    "FUNGSIONAL",
                    "VENDOR",
                    "KEUANGAN",
                    "PERBENDAHARAAN",
                ]
                if c in proses_cols
            ]

            chart_proses_cols = proses_cols.copy()

            if not proses_cols:
                st.info("Tidak ada kolom SLA yang dapat dianalisis.")

            else:
                # =====================================================
                # FILTER DATA UTAMA \u2014 sebelum agregasi
                # =====================================================
                # Catatan penting:
                # Filter Nomor Permohonan dan Jenis Transaksi harus dilakukan di level baris
                # sebelum groupby, agar seluruh KPI, AI Insight, Executive Summary, grafik,
                # PDF, dan drilldown membaca subset data yang sama.
                nomor_permohonan_col = trx_detect_permohonan_col(df_trx)

                st.markdown("### \U0001f39b\ufe0f Filter Data Transaksi")

                fcol1, fcol2 = st.columns([1.35, 1.25])

                with fcol1:
                    if nomor_permohonan_col:
                        nomor_options = trx_sorted_unique(df_trx[nomor_permohonan_col])

                        # =====================================================
                        # FIX HIGH-CARDINALITY MULTISELECT
                        # =====================================================
                        # Streamlit/React Multiselect dapat mengalami
                        # ``RangeError: Maximum call stack size exceeded`` jika
                        # puluhan ribu opsi dikirim sekaligus ke browser.
                        #
                        # Untuk dataset kecil, perilaku lama DIPERTAHANKAN.
                        # Untuk dataset besar, filter otomatis beralih ke mode
                        # pencarian server-side sehingga widget hanya menerima
                        # sebagian kecil opsi. Downstream tetap menerima format
                        # selected_permohonan yang sama: ["ALL"] atau list nomor.
                        TRX_NOMOR_DIRECT_LIMIT = 800
                        TRX_NOMOR_SEARCH_LIMIT = 250

                        if len(nomor_options) <= TRX_NOMOR_DIRECT_LIMIT:
                            selected_permohonan = st.multiselect(
                                "Filter Nomor Permohonan",
                                options=["ALL"] + nomor_options,
                                default=["ALL"],
                                help=(
                                    "Bisa pilih 1 atau lebih Nomor Permohonan. "
                                    "Pilih ALL untuk menampilkan seluruh nomor."
                                ),
                                key="trx_filter_nomor_permohonan_main",
                            )
                        else:
                            st.markdown("**Filter Nomor Permohonan**")
                            st.caption(
                                f"Terdeteksi {trx_fmt_int(len(nomor_options))} Nomor Permohonan unik. "
                                "Mode pencarian aman diaktifkan agar dashboard tetap ringan dan tidak error."
                            )

                            use_all_nomor = st.checkbox(
                                "Gunakan seluruh Nomor Permohonan (ALL)",
                                value=True,
                                key="trx_filter_nomor_all_safe_v1",
                                help=(
                                    "Aktifkan untuk menganalisis seluruh Nomor Permohonan. "
                                    "Nonaktifkan jika ingin mencari dan memilih nomor tertentu."
                                ),
                            )

                            if use_all_nomor:
                                selected_permohonan = ["ALL"]
                            else:
                                nomor_query = st.text_input(
                                    "Cari Nomor Permohonan",
                                    value="",
                                    placeholder="Ketik nomor / sebagian nomor. Bisa beberapa, pisahkan dengan koma.",
                                    key="trx_filter_nomor_search_safe_v1",
                                    help=(
                                        "Pencarian dilakukan sebelum opsi dikirim ke multiselect. "
                                        "Gunakan koma, titik koma, atau baris baru untuk mencari beberapa nomor sekaligus."
                                    ),
                                )

                                search_terms = [
                                    token.strip().casefold()
                                    for token in re.split(r"[,;\n]+", nomor_query or "")
                                    if token.strip()
                                ]

                                matched_nomor = []
                                if search_terms:
                                    matched_nomor = [
                                        value
                                        for value in nomor_options
                                        if any(term in str(value).casefold() for term in search_terms)
                                    ]

                                safe_key = "trx_filter_nomor_permohonan_safe_v1"
                                if safe_key not in st.session_state:
                                    st.session_state[safe_key] = []

                                # Opsi yang sudah dipilih tetap dipertahankan walau
                                # user mengganti kata pencarian, sehingga pilihan
                                # beberapa nomor dapat dikumpulkan bertahap.
                                previous_selected = [
                                    str(v) for v in st.session_state.get(safe_key, [])
                                    if str(v) in set(nomor_options)
                                ]

                                matched_limited = matched_nomor[:TRX_NOMOR_SEARCH_LIMIT]
                                safe_options = list(dict.fromkeys(previous_selected + matched_limited))

                                # Pastikan state widget tidak membawa value yang
                                # sudah tidak tersedia setelah periode/filter berubah.
                                if st.session_state.get(safe_key, []) != previous_selected:
                                    st.session_state[safe_key] = previous_selected

                                selected_permohonan = st.multiselect(
                                    "Pilih Nomor Permohonan hasil pencarian",
                                    options=safe_options,
                                    key=safe_key,
                                    help=(
                                        "Pilih satu atau lebih nomor dari hasil pencarian. "
                                        "Pilihan yang sudah dipilih tetap tersimpan saat kata pencarian diganti."
                                    ),
                                )

                                if not search_terms and not selected_permohonan:
                                    st.info(
                                        "Ketik Nomor Permohonan pada kolom pencarian di atas. "
                                        "Selama belum ada nomor yang dipilih, filter Nomor Permohonan dianggap ALL."
                                    )
                                    selected_permohonan = ["ALL"]
                                elif search_terms and not matched_nomor and not selected_permohonan:
                                    st.warning("Nomor Permohonan yang dicari tidak ditemukan pada periode aktif.")
                                    # Gunakan sentinel agar hasil benar-benar kosong,
                                    # bukan tanpa sengaja kembali ke ALL.
                                    selected_permohonan = ["__NO_MATCH__"]
                                elif len(matched_nomor) > TRX_NOMOR_SEARCH_LIMIT:
                                    st.caption(
                                        f"Ditemukan {trx_fmt_int(len(matched_nomor))} hasil. "
                                        f"Hanya {trx_fmt_int(TRX_NOMOR_SEARCH_LIMIT)} hasil pertama ditampilkan; "
                                        "ketik pencarian yang lebih spesifik untuk mempersempit hasil."
                                    )
                                elif search_terms:
                                    st.caption(
                                        f"Ditemukan {trx_fmt_int(len(matched_nomor))} hasil pencarian."
                                    )
                    else:
                        selected_permohonan = ["ALL"]
                        st.warning(
                            "Kolom Nomor Permohonan tidak terdeteksi. "
                            "Pastikan nama kolom mengandung kata 'Nomor/No' dan 'Permohonan/Permintaan/Request'."
                        )

                with fcol2:
                    jenis_options_data = trx_sorted_unique(df_trx["JENIS TRANSAKSI"])
                    selected_jenis_data = st.multiselect(
                        "Filter Jenis Transaksi",
                        options=["ALL"] + jenis_options_data,
                        default=["ALL"],
                        help="Bisa pilih 1 atau lebih jenis transaksi. Filter ini bekerja sebelum agregasi SLA.",
                        key="trx_filter_jenis_data_main",
                    )

                df_trx_before_filter = df_trx.copy()
                df_trx = trx_apply_main_filters(
                    df_input=df_trx_before_filter,
                    nomor_col=nomor_permohonan_col,
                    selected_permohonan=selected_permohonan,
                    selected_jenis_data=selected_jenis_data,
                )

                kf1, kf2, kf3, kf4 = st.columns(4)
                kf1.metric("Baris Awal", trx_fmt_int(len(df_trx_before_filter)))
                kf2.metric("Baris Terfilter", trx_fmt_int(len(df_trx)))
                kf3.metric("Nomor Dipilih", trx_filter_label(selected_permohonan))
                kf4.metric("Jenis Dipilih", trx_filter_label(selected_jenis_data))

                if df_trx.empty:
                    st.warning("Tidak ada data untuk kombinasi filter Nomor Permohonan dan Jenis Transaksi yang dipilih.")

                trx_mean_sec = (
                    df_trx
                    .groupby("JENIS TRANSAKSI")[proses_cols]
                    .mean()
                    .reset_index()
                )

                trx_count = (
                    df_trx
                    .groupby("JENIS TRANSAKSI")
                    .size()
                    .reset_index(name="Jumlah Transaksi")
                )

                trx_summary = trx_mean_sec.merge(
                    trx_count,
                    on="JENIS TRANSAKSI",
                    how="left",
                )

                for col in proses_cols:
                    trx_summary[f"{col} (hari)"] = trx_summary[col] / 86400

                if "TOTAL WAKTU" in proses_cols:
                    trx_summary["SLA Utama (detik)"] = trx_summary["TOTAL WAKTU"]
                    trx_summary["SLA Utama (hari)"] = trx_summary["TOTAL WAKTU (hari)"]
                    sla_utama_label = "TOTAL WAKTU"
                else:
                    trx_summary["SLA Utama (detik)"] = trx_summary[proses_cols].mean(axis=1)
                    trx_summary["SLA Utama (hari)"] = trx_summary["SLA Utama (detik)"] / 86400
                    sla_utama_label = "RATA-RATA PROSES"

                trx_summary = trx_summary.dropna(subset=["SLA Utama (hari)"]).copy()

                if trx_summary.empty:
                    st.warning("Tidak ada data SLA valid untuk tab jenis transaksi.")

                else:
                    trx_summary = trx_summary.sort_values("SLA Utama (hari)", ascending=True)

                    # =====================================================
                    # SLA TRANSAKSIONAL DAN KUMULATIF
                    # =====================================================
                    st.markdown("### \U0001f52c SLA Transaksional & Kumulatif atas Filter Aktif")

                    with st.expander("\U0001f4c4 Lihat SLA Transaksional per Baris / Nomor Permohonan", expanded=False):
                        detail_transaksional = df_trx.copy()

                        # Format kolom SLA agar mudah dibaca user. Kolom asli detik tetap tidak diubah.
                        for col in chart_proses_cols:
                            if col in detail_transaksional.columns:
                                detail_transaksional[f"{col} (SLA)"] = detail_transaksional[col].apply(trx_seconds_to_text)

                        base_detail_cols = []
                        for candidate_col in [
                            periode_col,
                            nomor_permohonan_col,
                            "JENIS TRANSAKSI",
                            "NAMA VENDOR",
                            "NILAI TRANSAKSI",
                            "NOMINAL",
                            "TOTAL NILAI",
                        ]:
                            if candidate_col and candidate_col in detail_transaksional.columns and candidate_col not in base_detail_cols:
                                base_detail_cols.append(candidate_col)

                        sla_detail_cols = [
                            f"{col} (SLA)"
                            for col in chart_proses_cols
                            if f"{col} (SLA)" in detail_transaksional.columns
                        ]

                        detail_cols_show = base_detail_cols + sla_detail_cols

                        if detail_cols_show:
                            st.dataframe(
                                detail_transaksional[detail_cols_show],
                                use_container_width=True,
                                hide_index=True,
                            )
                        else:
                            st.dataframe(detail_transaksional, use_container_width=True, hide_index=True)

                    kumulatif_rows = []
                    for col in chart_proses_cols:
                        if col in df_trx.columns:
                            sec_series = pd.to_numeric(df_trx[col], errors="coerce").dropna()
                            if not sec_series.empty:
                                kumulatif_rows.append({
                                    "Proses": col,
                                    "Jumlah Data Valid": int(sec_series.count()),
                                    "Rata-rata SLA": trx_seconds_to_text(sec_series.mean()),
                                    "Rata-rata SLA (hari)": round(float(sec_series.mean()) / 86400, 2),
                                    "Akumulasi SLA": trx_seconds_to_text(sec_series.sum()),
                                    "Akumulasi SLA (hari)": round(float(sec_series.sum()) / 86400, 2),
                                })

                    kumulatif_df = pd.DataFrame(kumulatif_rows)

                    if not kumulatif_df.empty:
                        st.dataframe(kumulatif_df, use_container_width=True, hide_index=True)
                        st.caption(
                            "Catatan: Akumulasi SLA adalah penjumlahan durasi SLA seluruh baris transaksi terfilter. "
                            "Untuk evaluasi performa proses, kolom rata-rata SLA biasanya lebih representatif."
                        )

                    if nomor_permohonan_col and nomor_permohonan_col in df_trx.columns:
                        with st.expander("\U0001f9ee Ringkasan Kumulatif per Nomor Permohonan", expanded=False):
                            group_cols_permohonan = [nomor_permohonan_col, "JENIS TRANSAKSI"]

                            permohonan_summary = (
                                df_trx
                                .groupby(group_cols_permohonan, dropna=False)[proses_cols]
                                .mean()
                                .reset_index()
                            )

                            permohonan_count = (
                                df_trx
                                .groupby(group_cols_permohonan, dropna=False)
                                .size()
                                .reset_index(name="Jumlah Baris")
                            )

                            permohonan_summary = permohonan_summary.merge(
                                permohonan_count,
                                on=group_cols_permohonan,
                                how="left",
                            )

                            for col in proses_cols:
                                permohonan_summary[f"{col} (Rata-rata)"] = permohonan_summary[col].apply(trx_seconds_to_text)

                            permohonan_display_cols = (
                                group_cols_permohonan
                                + ["Jumlah Baris"]
                                + [
                                    f"{col} (Rata-rata)"
                                    for col in proses_cols
                                    if f"{col} (Rata-rata)" in permohonan_summary.columns
                                ]
                            )

                            st.dataframe(
                                permohonan_summary[permohonan_display_cols],
                                use_container_width=True,
                                hide_index=True,
                            )

                    # =====================================================
                    # KPI DIGITAL CARDS
                    # =====================================================
                    total_jenis = trx_summary["JENIS TRANSAKSI"].nunique()
                    total_transaksi_trx = int(trx_summary["Jumlah Transaksi"].sum())

                    fastest_row = trx_summary.sort_values("SLA Utama (hari)", ascending=True).iloc[0]
                    slowest_row = trx_summary.sort_values("SLA Utama (hari)", ascending=False).iloc[0]

                    fastest_name = html.escape(str(fastest_row["JENIS TRANSAKSI"]))
                    slowest_name = html.escape(str(slowest_row["JENIS TRANSAKSI"]))

                    kpi_html = f"""
                <!DOCTYPE html>
                <html>
                <head>
                <style>
                body {{
                    margin: 0;
                    padding: 0;
                    background: transparent;
                    font-family: Segoe UI, sans-serif;
                }}

                .trx-kpi-grid {{
                    display: grid;
                    grid-template-columns: repeat(4, 1fr);
                    gap: 16px;
                    margin: 4px 0 10px 0;
                }}

                .trx-kpi-card {{
                    border-radius: 20px;
                    padding: 18px;
                    color: white;
                    min-height: 135px;
                    box-shadow: 0 12px 30px rgba(0,0,0,0.22);
                    overflow: hidden;
                    position: relative;
                }}

                .trx-kpi-card::after {{
                    content: "";
                    position: absolute;
                    right: -35px;
                    top: -35px;
                    width: 125px;
                    height: 125px;
                    border-radius: 50%;
                    background: rgba(255,255,255,0.18);
                }}

                .trx-kpi-icon {{
                    font-size: 30px;
                    margin-bottom: 8px;
                }}

                .trx-kpi-label {{
                    font-size: 12px;
                    text-transform: uppercase;
                    letter-spacing: 0.6px;
                    opacity: 0.88;
                    margin-bottom: 4px;
                }}

                .trx-kpi-value {{
                    font-size: 25px;
                    font-weight: 900;
                    line-height: 1.12;
                    word-break: break-word;
                }}

                .trx-kpi-sub {{
                    margin-top: 8px;
                    font-size: 11.5px;
                    opacity: 0.82;
                    line-height: 1.32;
                }}

                .trx-blue {{ background: linear-gradient(135deg, #0072ff, #00c6ff); }}
                .trx-green {{ background: linear-gradient(135deg, #11998e, #38ef7d); }}
                .trx-purple {{ background: linear-gradient(135deg, #7f00ff, #e100ff); }}
                .trx-red {{ background: linear-gradient(135deg, #ff416c, #ff4b2b); }}

                @media (max-width: 900px) {{
                    .trx-kpi-grid {{
                        grid-template-columns: repeat(2, 1fr);
                    }}
                }}
                </style>
                </head>

                <body>
                <div class="trx-kpi-grid">
                    <div class="trx-kpi-card trx-blue">
                        <div class="trx-kpi-icon">\U0001f9fe</div>
                        <div class="trx-kpi-label">Total Jenis Transaksi</div>
                        <div class="trx-kpi-value">{trx_fmt_int(total_jenis)}</div>
                        <div class="trx-kpi-sub">Kategori transaksi terdeteksi</div>
                    </div>

                    <div class="trx-kpi-card trx-green">
                        <div class="trx-kpi-icon">\U0001f4c4</div>
                        <div class="trx-kpi-label">Total Transaksi</div>
                        <div class="trx-kpi-value">{trx_fmt_int(total_transaksi_trx)}</div>
                        <div class="trx-kpi-sub">Dalam periode terpilih</div>
                    </div>

                    <div class="trx-kpi-card trx-purple">
                        <div class="trx-kpi-icon">\u26a1</div>
                        <div class="trx-kpi-label">Jenis Tercepat</div>
                        <div class="trx-kpi-value" style="font-size:18px;">{fastest_name}</div>
                        <div class="trx-kpi-sub">{trx_fmt_hari(fastest_row["SLA Utama (hari)"])} berdasarkan {sla_utama_label}</div>
                    </div>

                    <div class="trx-kpi-card trx-red">
                        <div class="trx-kpi-icon">\U0001f6a8</div>
                        <div class="trx-kpi-label">Jenis Terlama</div>
                        <div class="trx-kpi-value" style="font-size:18px;">{slowest_name}</div>
                        <div class="trx-kpi-sub">{trx_fmt_hari(slowest_row["SLA Utama (hari)"])} berdasarkan {sla_utama_label}</div>
                    </div>
                </div>
                </body>
                </html>
                """

                    components.html(kpi_html, height=190, scrolling=False)

                    # =====================================================
                    # FILTER VISUALISASI
                    # =====================================================
                    st.markdown("### \U0001f50e Filter Visualisasi")

                    c_filter1, c_filter2, c_filter3 = st.columns([1.4, 1.2, 1.2])

                    with c_filter1:
                        jenis_options = trx_summary["JENIS TRANSAKSI"].tolist()

                        selected_jenis = st.multiselect(
                            "Pilih Jenis Transaksi untuk visualisasi",
                            options=["ALL"] + jenis_options,
                            default=["ALL"],
                            key="trx_filter_jenis_wow",
                        )

                    if "ALL" in selected_jenis or not selected_jenis:
                        trx_ai_base = trx_summary.copy()
                    else:
                        trx_ai_base = trx_summary[
                            trx_summary["JENIS TRANSAKSI"].isin(selected_jenis)
                        ].copy()

                    with c_filter2:
                        # =====================================================
                        # FIX: slider tidak boleh memiliki min_value == max_value
                        # =====================================================
                        # Kondisi ini terjadi ketika filter utama menyisakan hanya
                        # 1 jenis transaksi. Streamlit melempar StreamlitAPIException
                        # jika st.slider dibuat dengan min=1 dan max=1.
                        max_top_n = min(30, len(trx_ai_base))

                        if max_top_n <= 0:
                            top_n = 0
                            st.metric("Top N ditampilkan", "0")
                        elif max_top_n == 1:
                            top_n = 1
                            # Tetap tampilkan kontrol di posisi yang sama, namun
                            # nonaktif karena hanya ada satu kategori yang tersedia.
                            st.selectbox(
                                "Top N ditampilkan",
                                options=[1],
                                index=0,
                                disabled=True,
                                key="trx_top_n_wow_single",
                                help="Hanya ada 1 jenis transaksi pada filter aktif.",
                            )
                        else:
                            default_top_n = min(10, max_top_n)

                            # Bersihkan state slider lama jika nilainya berada di
                            # luar range baru setelah user mempersempit filter.
                            old_top_n = st.session_state.get("trx_top_n_wow")
                            if old_top_n is not None:
                                try:
                                    old_top_n_int = int(old_top_n)
                                except Exception:
                                    old_top_n_int = default_top_n
                                if old_top_n_int < 1 or old_top_n_int > max_top_n:
                                    st.session_state.pop("trx_top_n_wow", None)

                            top_n = st.slider(
                                "Top N ditampilkan",
                                min_value=1,
                                max_value=max_top_n,
                                value=default_top_n,
                                step=1,
                                key="trx_top_n_wow",
                            )

                    with c_filter3:
                        sort_mode = st.selectbox(
                            "Urutkan berdasarkan",
                            [
                                "SLA tercepat",
                                "SLA terlama",
                                "Jumlah transaksi terbesar",
                            ],
                            key="trx_sort_mode_wow",
                        )

                    if trx_ai_base.empty:
                        st.warning("Tidak ada data untuk kombinasi filter yang dipilih.")

                    else:
                        trx_view = trx_ai_base.copy()

                        if sort_mode == "SLA tercepat":
                            trx_view = trx_view.sort_values("SLA Utama (hari)", ascending=True)
                        elif sort_mode == "SLA terlama":
                            trx_view = trx_view.sort_values("SLA Utama (hari)", ascending=False)
                        else:
                            trx_view = trx_view.sort_values("Jumlah Transaksi", ascending=False)

                        trx_view = trx_view.head(top_n)

                        if trx_view.empty:
                            st.warning("Tidak ada data untuk kombinasi filter yang dipilih.")

                        else:
                            value_vars_chart = [
                                f"{c} (hari)"
                                for c in chart_proses_cols
                                if f"{c} (hari)" in trx_view.columns
                            ]

                            trx_long_view = trx_view.melt(
                                id_vars=["JENIS TRANSAKSI", "Jumlah Transaksi"],
                                value_vars=value_vars_chart,
                                var_name="Proses",
                                value_name="Rata-rata SLA (hari)",
                            )

                            trx_long_view["Proses"] = trx_long_view["Proses"].str.replace(
                                " (hari)",
                                "",
                                regex=False,
                            )

                            trx_long_view = trx_long_view.dropna(subset=["Rata-rata SLA (hari)"])

                            # =====================================================
                            # AI EXECUTIVE INSIGHT
                            # =====================================================
                            st.markdown("### \U0001f916 AI Executive Insight")

                            ai_result = trx_generate_ai_insight(
                                trx_ai_base,
                                proses_bottleneck_cols,
                            )

                            summary_html = trx_html_list(ai_result.get("summary", []))
                            risk_html = trx_html_list(ai_result.get("risks", []))
                            reco_html = trx_html_list(ai_result.get("recommendations", []))

                            status_label = ai_result.get("status_label", "CONTROLLED")
                            status_class = ai_result.get("status_class", "trx-status-good")

                            ai_height = 430 + 28 * max(
                                len(ai_result.get("summary", [])),
                                len(ai_result.get("risks", [])),
                                len(ai_result.get("recommendations", [])),
                            )

                            ai_html = f"""
                        <!DOCTYPE html>
                        <html>
                        <head>
                        <style>
                        body {{
                            margin: 0;
                            padding: 0;
                            background: transparent;
                            font-family: Segoe UI, sans-serif;
                        }}

                        .trx-ai-wrap {{
                            width: 100%;
                            box-sizing: border-box;
                            background:
                                radial-gradient(circle at top left, rgba(0,234,255,0.30), transparent 28%),
                                radial-gradient(circle at bottom right, rgba(225,0,255,0.25), transparent 30%),
                                linear-gradient(135deg, rgba(13,19,45,0.98), rgba(20,28,60,0.94));
                            border: 1px solid rgba(255,255,255,0.18);
                            border-radius: 26px;
                            padding: 24px;
                            box-shadow: 0 18px 48px rgba(0,0,0,0.35);
                            color: white;
                            overflow: hidden;
                        }}

                        .trx-ai-header {{
                            display: flex;
                            flex-wrap: wrap;
                            justify-content: space-between;
                            align-items: center;
                            gap: 12px;
                            margin-bottom: 16px;
                        }}

                        .trx-ai-title {{
                            font-size: 30px;
                            font-weight: 950;
                            letter-spacing: 0.3px;
                            background: linear-gradient(90deg, #00eaff, #38ef7d, #fee140);
                            -webkit-background-clip: text;
                            -webkit-text-fill-color: transparent;
                        }}

                        .trx-ai-badge-row {{
                            display: flex;
                            flex-wrap: wrap;
                            gap: 10px;
                            align-items: center;
                        }}

                        .trx-ai-badge {{
                            background: rgba(255,255,255,0.13);
                            border: 1px solid rgba(255,255,255,0.22);
                            padding: 8px 12px;
                            border-radius: 999px;
                            font-size: 12px;
                            font-weight: 800;
                            color: #dffcff;
                        }}

                        .trx-ai-status {{
                            padding: 8px 14px;
                            border-radius: 999px;
                            font-size: 12px;
                            font-weight: 950;
                            letter-spacing: 0.6px;
                            border: 1px solid rgba(255,255,255,0.20);
                        }}

                        .trx-status-critical {{
                            background: rgba(255,65,108,0.24);
                            color: #ffdce5;
                        }}

                        .trx-status-watch {{
                            background: rgba(254,225,64,0.22);
                            color: #fff4b0;
                        }}

                        .trx-status-good {{
                            background: rgba(56,239,125,0.20);
                            color: #d9ffe9;
                        }}

                        .trx-status-neutral {{
                            background: rgba(255,255,255,0.14);
                            color: #ffffff;
                        }}

                        .trx-ai-headline {{
                            background: rgba(255,255,255,0.10);
                            border: 1px solid rgba(255,255,255,0.16);
                            border-radius: 20px;
                            padding: 18px 20px;
                            font-size: 18px;
                            font-weight: 760;
                            line-height: 1.48;
                            margin-bottom: 18px;
                            box-shadow: inset 0 0 18px rgba(255,255,255,0.05);
                            color: rgba(255,255,255,0.96);
                        }}

                        .trx-ai-grid {{
                            display: grid;
                            grid-template-columns: repeat(3, 1fr);
                            gap: 16px;
                            align-items: stretch;
                        }}

                        .trx-ai-box {{
                            background: rgba(255,255,255,0.09);
                            border: 1px solid rgba(255,255,255,0.14);
                            border-radius: 20px;
                            padding: 18px;
                            backdrop-filter: blur(10px);
                            min-height: 220px;
                        }}

                        .trx-ai-box h4 {{
                            margin: 0 0 12px 0;
                            font-size: 16px;
                            letter-spacing: 0.4px;
                            color: rgba(255,255,255,0.98);
                        }}

                        .trx-ai-box ul {{
                            margin: 0;
                            padding-left: 20px;
                        }}

                        .trx-ai-box li {{
                            margin-bottom: 9px;
                            font-size: 13.5px;
                            line-height: 1.45;
                            color: rgba(255,255,255,0.92);
                        }}

                        .trx-ai-foot {{
                            margin-top: 14px;
                            font-size: 11.5px;
                            opacity: 0.67;
                            text-align: right;
                        }}

                        @media (max-width: 900px) {{
                            .trx-ai-grid {{
                                grid-template-columns: 1fr;
                            }}
                        }}
                        </style>
                        </head>

                        <body>
                        <div class="trx-ai-wrap">
                            <div class="trx-ai-header">
                                <div class="trx-ai-title">\U0001f916 AI Executive Insight</div>
                                <div class="trx-ai-badge-row">
                                    <div class="trx-ai-status {status_class}">{html.escape(status_label)}</div>
                                    <div class="trx-ai-badge">Auto-generated from filtered transaction type</div>
                                </div>
                            </div>

                            <div class="trx-ai-headline">
                                {html.escape(str(ai_result.get("headline", "-")))}
                            </div>

                            <div class="trx-ai-grid">
                                <div class="trx-ai-box">
                                    <h4>\U0001f4cc Key Findings</h4>
                                    <ul>{summary_html}</ul>
                                </div>

                                <div class="trx-ai-box">
                                    <h4>\U0001f6a8 Risk Signals</h4>
                                    <ul>{risk_html}</ul>
                                </div>

                                <div class="trx-ai-box">
                                    <h4>\u2705 Recommended Actions</h4>
                                    <ul>{reco_html}</ul>
                                </div>
                            </div>

                            <div class="trx-ai-foot">
                                Insight mengikuti filter jenis transaksi aktif, namun tidak bias oleh Top N dan sorting visual.
                            </div>
                        </div>
                        </body>
                        </html>
                        """

                            components.html(ai_html, height=ai_height, scrolling=False)

                            # =====================================================
                            # PRIORITY MATRIX TABLE
                            # =====================================================
                            with st.expander("\U0001f9e0 Lihat Matriks Prioritas AI", expanded=False):
                                priority_show = ai_result.get("priority_df", pd.DataFrame()).copy()

                                if not priority_show.empty:
                                    priority_show["SLA Utama (hari)"] = priority_show["SLA Utama (hari)"].round(2)

                                    def style_priority(row):
                                        label = str(row["Prioritas AI"])

                                        if "Prioritas 1" in label:
                                            return [
                                                "background-color: #ffe2e2; color: #7a0000; font-weight: bold"
                                            ] * len(row)
                                        elif "Prioritas 2" in label:
                                            return [
                                                "background-color: #fff3cd; color: #6b4e00; font-weight: bold"
                                            ] * len(row)
                                        elif "Prioritas 3" in label:
                                            return [
                                                "background-color: #dff5ff; color: #004761; font-weight: bold"
                                            ] * len(row)
                                        else:
                                            return [""] * len(row)

                                    st.dataframe(
                                        priority_show.style.apply(style_priority, axis=1),
                                        use_container_width=True,
                                        hide_index=True,
                                    )
                                else:
                                    st.info("Belum ada matriks prioritas yang dapat ditampilkan.")

                            # =====================================================
                            # EXECUTIVE SUMMARY DIREKSI
                            # =====================================================
                            st.markdown("### \U0001f3af Executive Summary Direksi")

                            exec_df = trx_ai_base.copy()

                            total_jenis_exec = exec_df["JENIS TRANSAKSI"].nunique()
                            total_trx_exec = int(exec_df["Jumlah Transaksi"].sum())
                            avg_sla_exec = float(exec_df["SLA Utama (hari)"].mean())

                            fastest_exec = exec_df.sort_values("SLA Utama (hari)", ascending=True).iloc[0]
                            slowest_exec = exec_df.sort_values("SLA Utama (hari)", ascending=False).iloc[0]
                            biggest_exec = exec_df.sort_values("Jumlah Transaksi", ascending=False).iloc[0]

                            priority_df_exec = ai_result.get("priority_df", pd.DataFrame()).copy()
                            p1_count = ai_result.get("p1_count", 0)
                            bottleneck_proses = ai_result.get("bottleneck_proses", "-")
                            bottleneck_value = ai_result.get("bottleneck_value", np.nan)

                            if status_label == "CRITICAL":
                                status_desc = "Perlu perhatian segera karena beberapa jenis transaksi memiliki kombinasi SLA tinggi dan volume besar."
                            elif status_label == "WATCHLIST":
                                status_desc = "Terdapat transaksi prioritas yang perlu dipantau dan ditindaklanjuti."
                            else:
                                status_desc = "Secara umum kondisi transaksi masih terkendali pada filter yang aktif."

                            top_priority_html = ""

                            if not priority_df_exec.empty:
                                priority_show_exec = priority_df_exec.head(5).copy()

                                for _, row in priority_show_exec.iterrows():
                                    trx_name = html.escape(trx_safe_text(row["JENIS TRANSAKSI"], 42))
                                    trx_count = trx_fmt_int(row["Jumlah Transaksi"])
                                    trx_sla = trx_fmt_hari(row["SLA Utama (hari)"])
                                    trx_priority = html.escape(str(row["Prioritas AI"]))

                                    top_priority_html += f"""
                                <div class="trx-exec-prio-row">
                                    <div>
                                        <div class="trx-exec-prio-name">{trx_name}</div>
                                        <div class="trx-exec-prio-sub">{trx_priority}</div>
                                    </div>
                                    <div class="trx-exec-prio-metric">
                                        <b>{trx_sla}</b><br>
                                        <span>{trx_count} trx</span>
                                    </div>
                                </div>
                                """

                            if top_priority_html == "":
                                top_priority_html = """
                            <div class="trx-exec-prio-row">
                                <div>
                                    <div class="trx-exec-prio-name">Belum ada prioritas khusus</div>
                                    <div class="trx-exec-prio-sub">Data prioritas tidak tersedia</div>
                                </div>
                                <div class="trx-exec-prio-metric"><b>-</b></div>
                            </div>
                            """

                            bottleneck_sentence = "."

                            if not pd.isna(bottleneck_value):
                                bottleneck_sentence = f" dengan rata-rata {trx_fmt_hari(bottleneck_value)}."

                            exec_height = 790 + (len(priority_df_exec.head(5)) * 12)

                            exec_fastest_name = html.escape(trx_safe_text(fastest_exec["JENIS TRANSAKSI"]))
                            exec_slowest_name = html.escape(trx_safe_text(slowest_exec["JENIS TRANSAKSI"]))
                            exec_biggest_name = html.escape(trx_safe_text(biggest_exec["JENIS TRANSAKSI"]))

                            logo_src = trx_logo_data_uri()

                            if logo_src:
                                logo_html = f'<img src="{logo_src}" class="trx-exec-logo" />'
                            else:
                                logo_html = '<div class="trx-exec-logo-fallback">ASDP</div>'

                            exec_html = f"""
                        <!DOCTYPE html>
                        <html>
                        <head>
                        <style>
                        body {{
                            margin: 0;
                            padding: 0;
                            background: transparent;
                            font-family: Segoe UI, sans-serif;
                        }}

                        .trx-exec-wrap {{
                            width: 100%;
                            box-sizing: border-box;
                            background:
                                radial-gradient(circle at top left, rgba(0, 234, 255, 0.34), transparent 25%),
                                radial-gradient(circle at bottom right, rgba(56, 239, 125, 0.22), transparent 30%),
                                linear-gradient(135deg, #061126 0%, #102a58 50%, #034e62 100%);
                            border: 1px solid rgba(255,255,255,0.18);
                            border-radius: 28px;
                            padding: 24px;
                            color: white;
                            box-shadow: 0 22px 58px rgba(0,0,0,0.38);
                            overflow: hidden;
                        }}

                        .trx-exec-header {{
                            display: flex;
                            flex-wrap: wrap;
                            justify-content: space-between;
                            align-items: flex-start;
                            gap: 14px;
                            margin-bottom: 18px;
                        }}

                        .trx-exec-brand {{
                            display: flex;
                            align-items: center;
                            gap: 18px;
                        }}

                        .trx-exec-logo {{
                            max-width: 150px;
                            max-height: 58px;
                            object-fit: contain;
                            background: rgba(255,255,255,0.92);
                            padding: 8px 12px;
                            border-radius: 14px;
                        }}

                        .trx-exec-logo-fallback {{
                            width: 120px;
                            height: 46px;
                            display: flex;
                            align-items: center;
                            justify-content: center;
                            background: rgba(255,255,255,0.92);
                            color: #005577;
                            font-weight: 950;
                            border-radius: 14px;
                        }}

                        .trx-exec-title {{
                            font-size: 34px;
                            font-weight: 950;
                            letter-spacing: 0.2px;
                            line-height: 1.08;
                        }}

                        .trx-exec-subtitle {{
                            margin-top: 8px;
                            opacity: 0.82;
                            font-size: 14px;
                            line-height: 1.35;
                        }}

                        .trx-exec-status {{
                            padding: 12px 16px;
                            border-radius: 999px;
                            font-size: 13px;
                            font-weight: 950;
                            letter-spacing: 0.7px;
                            border: 1px solid rgba(255,255,255,0.22);
                        }}

                        .trx-exec-headline {{
                            background: rgba(10,25,55,0.76);
                            border: 1px solid rgba(0,234,255,0.40);
                            border-radius: 22px;
                            padding: 18px 20px;
                            font-size: 18px;
                            font-weight: 760;
                            line-height: 1.48;
                            margin-bottom: 18px;
                        }}

                        .trx-exec-kpi-grid {{
                            display: grid;
                            grid-template-columns: repeat(4, 1fr);
                            gap: 14px;
                            margin-bottom: 18px;
                        }}

                        .trx-exec-kpi {{
                            background: rgba(10,25,55,0.74);
                            border: 1px solid rgba(255,255,255,0.16);
                            border-radius: 20px;
                            padding: 16px;
                            min-height: 110px;
                        }}

                        .trx-exec-kpi-label {{
                            font-size: 12px;
                            opacity: 0.78;
                            text-transform: uppercase;
                            letter-spacing: 0.6px;
                            color: #84eaff;
                        }}

                        .trx-exec-kpi-value {{
                            margin-top: 8px;
                            font-size: 24px;
                            font-weight: 950;
                            color: #ffffff;
                        }}

                        .trx-exec-kpi-sub {{
                            margin-top: 6px;
                            font-size: 11.5px;
                            opacity: 0.76;
                            line-height: 1.28;
                        }}

                        .trx-exec-main-grid {{
                            display: grid;
                            grid-template-columns: minmax(0, 1.1fr) minmax(280px, 0.9fr);
                            gap: 16px;
                        }}

                        .trx-exec-box {{
                            background: rgba(10,25,55,0.74);
                            border: 1px solid rgba(255,255,255,0.14);
                            border-radius: 22px;
                            padding: 18px;
                        }}

                        .trx-exec-box h4 {{
                            margin: 0 0 12px 0;
                            font-size: 16px;
                        }}

                        .trx-exec-box ul {{
                            margin: 0;
                            padding-left: 20px;
                        }}

                        .trx-exec-box li {{
                            margin-bottom: 9px;
                            line-height: 1.42;
                            font-size: 13.5px;
                            color: rgba(255,255,255,0.91);
                        }}

                        .trx-exec-prio-row {{
                            display: flex;
                            justify-content: space-between;
                            gap: 12px;
                            padding: 12px 0;
                            border-bottom: 1px solid rgba(255,255,255,0.14);
                        }}

                        .trx-exec-prio-name {{
                            font-size: 13.5px;
                            font-weight: 850;
                            line-height: 1.25;
                        }}

                        .trx-exec-prio-sub {{
                            font-size: 11px;
                            opacity: 0.76;
                            margin-top: 4px;
                            line-height: 1.25;
                        }}

                        .trx-exec-prio-metric {{
                            text-align: right;
                            font-size: 12px;
                            min-width: 108px;
                        }}

                        .trx-exec-prio-metric span {{
                            opacity: 0.72;
                        }}

                        .trx-exec-note {{
                            margin-top: 14px;
                            font-size: 11.5px;
                            opacity: 0.62;
                            text-align: right;
                        }}

                        .trx-status-critical {{
                            background: rgba(255,65,108,0.24);
                            color: #ffdce5;
                        }}

                        .trx-status-watch {{
                            background: rgba(254,225,64,0.22);
                            color: #fff4b0;
                        }}

                        .trx-status-good {{
                            background: rgba(56,239,125,0.20);
                            color: #d9ffe9;
                        }}

                        .trx-status-neutral {{
                            background: rgba(255,255,255,0.14);
                            color: #ffffff;
                        }}

                        @media (max-width: 950px) {{
                            .trx-exec-kpi-grid {{
                                grid-template-columns: repeat(2, 1fr);
                            }}

                            .trx-exec-main-grid {{
                                grid-template-columns: 1fr;
                            }}
                        }}
                        </style>
                        </head>

                        <body>
                        <div class="trx-exec-wrap">
                            <div class="trx-exec-header">
                                <div class="trx-exec-brand">
                                    {logo_html}
                                    <div>
                                        <div class="trx-exec-title">Executive Summary<br>SLA Jenis Transaksi</div>
                                        <div class="trx-exec-subtitle">
                                            Periode {html.escape(str(start_periode))} s.d. {html.escape(str(end_periode))}
                                            \u2022 Acuan: {html.escape(str(sla_utama_label))}
                                        </div>
                                    </div>
                                </div>

                                <div class="trx-exec-status {status_class}">{html.escape(status_label)}</div>
                            </div>

                            <div class="trx-exec-headline">
                                {html.escape(str(ai_result.get("headline", "-")))}
                            </div>

                            <div class="trx-exec-kpi-grid">
                                <div class="trx-exec-kpi">
                                    <div class="trx-exec-kpi-label">Total Transaksi</div>
                                    <div class="trx-exec-kpi-value">{trx_fmt_int(total_trx_exec)}</div>
                                    <div class="trx-exec-kpi-sub">Jumlah transaksi pada filter jenis transaksi aktif</div>
                                </div>

                                <div class="trx-exec-kpi">
                                    <div class="trx-exec-kpi-label">Jenis Transaksi</div>
                                    <div class="trx-exec-kpi-value">{trx_fmt_int(total_jenis_exec)}</div>
                                    <div class="trx-exec-kpi-sub">Kategori transaksi dianalisis</div>
                                </div>

                                <div class="trx-exec-kpi">
                                    <div class="trx-exec-kpi-label">Rata-rata SLA</div>
                                    <div class="trx-exec-kpi-value">{trx_fmt_hari(avg_sla_exec)}</div>
                                    <div class="trx-exec-kpi-sub">Rata-rata SLA utama</div>
                                </div>

                                <div class="trx-exec-kpi">
                                    <div class="trx-exec-kpi-label">Prioritas Tinggi</div>
                                    <div class="trx-exec-kpi-value">{trx_fmt_int(p1_count)}</div>
                                    <div class="trx-exec-kpi-sub">{html.escape(status_desc)}</div>
                                </div>
                            </div>

                            <div class="trx-exec-main-grid">
                                <div class="trx-exec-box">
                                    <h4>\U0001f4cc Executive Notes</h4>
                                    <ul>
                                        <li>Jenis tercepat: <b>{exec_fastest_name}</b> dengan SLA {trx_fmt_hari(fastest_exec["SLA Utama (hari)"])}.</li>
                                        <li>Jenis terlama: <b>{exec_slowest_name}</b> dengan SLA {trx_fmt_hari(slowest_exec["SLA Utama (hari)"])}.</li>
                                        <li>Volume terbesar: <b>{exec_biggest_name}</b> sebanyak {trx_fmt_int(biggest_exec["Jumlah Transaksi"])} transaksi.</li>
                                        <li>Bottleneck proses: <b>{html.escape(str(bottleneck_proses))}</b>{bottleneck_sentence}</li>
                                    </ul>

                                    <h4 style="margin-top:18px;">\u2705 Recommended Actions</h4>
                                    <ul>{trx_html_list(ai_result.get("recommendations", []), max_items=3)}</ul>
                                </div>

                                <div class="trx-exec-box">
                                    <h4>\U0001f525 Top Priority Transactions</h4>
                                    {top_priority_html}
                                </div>
                            </div>

                            <div class="trx-exec-note">
                                Executive summary otomatis mengikuti filter jenis transaksi aktif.
                            </div>
                        </div>
                        </body>
                        </html>
                        """

                            components.html(exec_html, height=exec_height, scrolling=False)

                            # =====================================================
                            # DETAIL OBJECTS
                            # =====================================================
                            def trx_get_detail_objects(selected_name):
                                detail_df_local = df_trx[
                                    df_trx["JENIS TRANSAKSI"] == selected_name
                                ].copy()

                                detail_mean_local = trx_summary[
                                    trx_summary["JENIS TRANSAKSI"] == selected_name
                                ].copy()

                                detail_chart_local = pd.DataFrame()

                                if not detail_mean_local.empty:
                                    detail_row_local = detail_mean_local.iloc[0]
                                    rows = []

                                    for p in chart_proses_cols:
                                        col_hari = f"{p} (hari)"
                                        if col_hari in detail_row_local.index:
                                            val = detail_row_local[col_hari]
                                            if pd.notna(val):
                                                rows.append(
                                                    {
                                                        "Proses": p,
                                                        "Rata-rata SLA (hari)": val,
                                                    }
                                                )

                                    detail_chart_local = pd.DataFrame(rows)

                                return detail_df_local, detail_mean_local, detail_chart_local

                            detail_options = trx_view["JENIS TRANSAKSI"].tolist()

                            previous_detail = st.session_state.get("trx_detail_select_wow", None)

                            if previous_detail in detail_options:
                                pdf_selected_detail = previous_detail
                            else:
                                pdf_selected_detail = detail_options[0]

                            detail_df_for_pdf, detail_mean_for_pdf, detail_chart_for_pdf = trx_get_detail_objects(
                                pdf_selected_detail
                            )

                            # =====================================================
                            # DOWNLOAD EXECUTIVE PACK
                            # =====================================================
                            st.markdown("### \U0001f4e5 Download Executive Pack")

                            col_down1, col_down2, col_down3 = st.columns([1, 1, 1.25])

                            with col_down1:
                                if st.button("\U0001f3a8 Generate Executive Pack", key="generate_exec_summary_trx"):
                                    try:
                                        transaksi_display_pdf = trx_view.copy()

                                        for col in chart_proses_cols:
                                            if col in transaksi_display_pdf.columns:
                                                transaksi_display_pdf[f"{col} (Rata-rata)"] = transaksi_display_pdf[col].apply(
                                                    trx_seconds_to_text
                                                )

                                        display_cols_pdf = (
                                            ["JENIS TRANSAKSI", "Jumlah Transaksi"]
                                            + [
                                                f"{col} (Rata-rata)"
                                                for col in chart_proses_cols
                                                if f"{col} (Rata-rata)" in transaksi_display_pdf.columns
                                            ]
                                        )

                                        transaksi_display_pdf = transaksi_display_pdf[display_cols_pdf]

                                        summary_img = trx_make_summary_image(
                                            trx_exec_base=trx_ai_base,
                                            ai_result=ai_result,
                                            sla_utama_label=sla_utama_label,
                                            start_periode=start_periode,
                                            end_periode=end_periode,
                                        )

                                        png_bytes = trx_image_to_png_bytes(summary_img)
                                        st.session_state["trx_exec_summary_png"] = png_bytes

                                        try:
                                            pdf_bytes = trx_make_full_pdf_report(
                                                summary_img=summary_img,
                                                trx_view=trx_view,
                                                trx_long_view=trx_long_view,
                                                chart_proses_cols=chart_proses_cols,
                                                sla_utama_label=sla_utama_label,
                                                priority_df=ai_result.get("priority_df", pd.DataFrame()),
                                                transaksi_display=transaksi_display_pdf,
                                                detail_df=detail_df_for_pdf,
                                                detail_chart=detail_chart_for_pdf,
                                                selected_detail=pdf_selected_detail,
                                            )

                                            st.session_state["trx_exec_report_pdf"] = pdf_bytes
                                            st.success("Executive Pack berhasil dibuat. PNG dan PDF lengkap siap di-download.")

                                        except Exception as e_pdf:
                                            if "trx_exec_report_pdf" in st.session_state:
                                                del st.session_state["trx_exec_report_pdf"]

                                            st.warning(
                                                "PNG berhasil dibuat, tetapi PDF gagal dibuat. "
                                                "Pastikan dependency 'kaleido' sudah ada di requirements.txt."
                                            )
                                            st.exception(e_pdf)

                                    except Exception as e:
                                        st.error("Executive Pack gagal dibuat.")
                                        st.exception(e)

                            with col_down2:
                                if "trx_exec_summary_png" in st.session_state:
                                    st.download_button(
                                        "\u2b07\ufe0f Download PNG Summary",
                                        data=st.session_state["trx_exec_summary_png"],
                                        file_name="Executive_Summary_Tab_Transaksi.png",
                                        mime="image/png",
                                        key="download_exec_summary_png",
                                    )

                            with col_down3:
                                if "trx_exec_report_pdf" in st.session_state:
                                    st.download_button(
                                        "\u2b07\ufe0f Download PDF Lengkap",
                                        data=st.session_state["trx_exec_report_pdf"],
                                        file_name="Executive_Report_Tab_Transaksi_Lengkap.pdf",
                                        mime="application/pdf",
                                        key="download_exec_report_pdf",
                                    )

                            if "trx_exec_summary_png" in st.session_state:
                                with st.expander("\U0001f440 Preview Executive Summary 16:9", expanded=True):
                                    st.image(
                                        st.session_state["trx_exec_summary_png"],
                                        caption="Preview Executive Summary 16:9",
                                        use_container_width=True,
                                    )

                            # =====================================================
                            # MAIN CHARTS
                            # =====================================================
                            st.markdown("### \U0001f3c6 Ranking SLA per Jenis Transaksi")
                            fig_rank = trx_build_rank_fig(trx_view, sla_utama_label)
                            st.plotly_chart(fig_rank, use_container_width=True)

                            st.markdown("### \U0001f525 Heatmap SLA per Proses")
                            fig_heat = trx_build_heat_fig(trx_view, chart_proses_cols)

                            if fig_heat is not None:
                                st.plotly_chart(fig_heat, use_container_width=True)
                            else:
                                st.info("Tidak ada kolom proses yang dapat ditampilkan pada heatmap.")

                            st.markdown("### \U0001f4ca Perbandingan SLA Masing-masing Proses")

                            if not trx_long_view.empty:
                                fig_group = trx_build_group_fig(trx_long_view)
                                st.plotly_chart(fig_group, use_container_width=True)
                            else:
                                st.info("Tidak ada data SLA proses yang valid untuk grafik perbandingan.")

                            st.markdown("### \U0001fae7 Bubble Matrix: Volume vs SLA")
                            fig_bubble = trx_build_bubble_fig(trx_view)
                            st.plotly_chart(fig_bubble, use_container_width=True)

                            st.markdown("### \U0001f369 Komposisi Jumlah Transaksi")
                            fig_donut = trx_build_donut_fig(trx_view)
                            st.plotly_chart(fig_donut, use_container_width=True)

                            st.markdown("### \u2699\ufe0f Grafik Masing-masing Proses")

                            cols_per_row = 2
                            proses_chunks = [
                                chart_proses_cols[i:i + cols_per_row]
                                for i in range(0, len(chart_proses_cols), cols_per_row)
                            ]

                            for chunk in proses_chunks:
                                chart_cols = st.columns(len(chunk))

                                for i, proses in enumerate(chunk):
                                    with chart_cols[i]:
                                        col_hari = f"{proses} (hari)"

                                        if col_hari not in trx_view.columns:
                                            continue

                                        data_proses = trx_view.dropna(subset=[col_hari]).sort_values(
                                            col_hari,
                                            ascending=True,
                                        )

                                        if data_proses.empty:
                                            st.info(f"Tidak ada data valid untuk proses {proses}.")
                                        else:
                                            fig_each = trx_build_process_fig(data_proses, proses)
                                            st.plotly_chart(fig_each, use_container_width=True)

                            # =====================================================
                            # TABEL RATA-RATA SLA
                            # =====================================================
                            with st.expander("\U0001f4cb Tabel Detail Rata-rata SLA per Jenis Transaksi", expanded=False):
                                transaksi_display = trx_view.copy()

                                for col in chart_proses_cols:
                                    if col in transaksi_display.columns:
                                        transaksi_display[f"{col} (Rata-rata)"] = transaksi_display[col].apply(
                                            trx_seconds_to_text
                                        )

                                display_cols = (
                                    ["JENIS TRANSAKSI", "Jumlah Transaksi"]
                                    + [
                                        f"{col} (Rata-rata)"
                                        for col in chart_proses_cols
                                        if f"{col} (Rata-rata)" in transaksi_display.columns
                                    ]
                                )

                                st.dataframe(
                                    transaksi_display[display_cols],
                                    use_container_width=True,
                                    hide_index=True,
                                )

                            # =====================================================
                            # DRILLDOWN DETAIL - SAFE MODE TANPA st.fragment
                            # =====================================================
                            st.markdown("### \U0001f50d Drilldown Detail Jenis Transaksi")

                            # Catatan:
                            # Jangan gunakan st.fragment di dalam st.tabs untuk kasus ini.
                            # Pada beberapa versi Streamlit, fragment rerun di dalam tab bisa membuat
                            # output menumpuk / keluar dari konteks tab, sehingga isi tab lain tampak
                            # muncul di bawah tab aktif.

                            if not detail_options:
                                st.info("Tidak ada jenis transaksi yang dapat ditampilkan untuk drilldown.")
                            else:
                                current_value = st.session_state.get(
                                    "trx_detail_select_wow",
                                    detail_options[0],
                                )

                                if current_value not in detail_options:
                                    current_index = 0
                                else:
                                    current_index = detail_options.index(current_value)

                                selected_detail = st.selectbox(
                                    "Pilih jenis transaksi untuk drilldown",
                                    options=detail_options,
                                    index=current_index,
                                    key="trx_detail_select_wow",
                                )

                                detail_df, detail_mean, detail_chart = trx_get_detail_objects(selected_detail)

                                if not detail_mean.empty:
                                    detail_row = detail_mean.iloc[0]

                                    d1, d2, d3 = st.columns(3)

                                    d1.metric(
                                        "Jumlah Transaksi",
                                        trx_fmt_int(detail_row["Jumlah Transaksi"]),
                                    )

                                    d2.metric(
                                        "SLA Utama",
                                        trx_fmt_hari(detail_row["SLA Utama (hari)"]),
                                    )

                                    d3.metric(
                                        "Acuan SLA",
                                        sla_utama_label,
                                    )

                                    if not detail_chart.empty:
                                        fig_detail = trx_build_detail_fig(detail_chart, selected_detail)
                                        st.plotly_chart(
                                            fig_detail,
                                            use_container_width=True,
                                            key="trx_detail_chart_safe_wow",
                                        )
                                    else:
                                        st.info("Tidak ada data SLA proses yang valid untuk jenis transaksi ini.")
                                else:
                                    st.warning("Detail transaksi tidak ditemukan untuk pilihan ini.")

                                with st.expander("\U0001f50e Lihat Data Baris Detail", expanded=False):
                                    st.dataframe(
                                        detail_df,
                                        use_container_width=True,
                                        key="trx_detail_table_safe_wow",
                                    )
# ===================== END OF TAB_TRANSAKSI =====================

if (not _SLA_LAZY_TABS) or bool(getattr(tab_vendor, "open", False)):
    with tab_vendor:
        import plotly.express as px
        import streamlit.components.v1 as components

        # ==============================
        # Helper: format detik -> "x hari x jam x menit x detik"
        # ==============================
        def fmt_duration(seconds):
            if pd.isna(seconds):
                return "-"
            try:
                s = int(round(float(seconds)))
            except Exception:
                return "-"
            days = s // 86400
            s %= 86400
            hours = s // 3600
            s %= 3600
            minutes = s // 60
            secs = s % 60
            return f"{days} hari {hours} jam {minutes} menit {secs} detik"

        if "NAMA VENDOR" in df_filtered.columns:
            # ==============================
            # 1) FILTER KATEGORI
            # ==============================
            kategori_filter = st.selectbox(
                "Pilih Kategori Vendor",
                ["ALL", "ALL CABANG", "ALL PUSAT", "ALL VENDOR"]
            )

            if kategori_filter == "ALL CABANG":
                df_vendor_filtered = df_filtered[
                    df_filtered["NAMA VENDOR"].astype(str).str.upper().str.contains("GM CABANG", na=False)
                ].copy()
                df_vendor_filtered["SLA_USED"] = pd.to_numeric(df_vendor_filtered["FUNGSIONAL"], errors="coerce")

            elif kategori_filter == "ALL PUSAT":
                nama = df_filtered["NAMA VENDOR"].astype(str)
                mask_pusat = nama.str[:3].eq("110") & (nama.str.len() >= 12) & nama.str[11].eq("-")
                df_vendor_filtered = df_filtered[mask_pusat].copy()
                df_vendor_filtered["SLA_USED"] = pd.to_numeric(df_vendor_filtered["FUNGSIONAL"], errors="coerce")

            elif kategori_filter == "ALL VENDOR":
                nama = df_filtered["NAMA VENDOR"].astype(str)
                mask_cabang = nama.str.upper().str.contains("GM CABANG", na=False)
                mask_pusat = nama.str[:3].eq("110") & (nama.str.len() >= 12) & nama.str[11].eq("-")
                df_vendor_filtered = df_filtered[~(mask_cabang | mask_pusat)].copy()
                df_vendor_filtered["SLA_USED"] = pd.to_numeric(df_vendor_filtered["VENDOR"], errors="coerce")

            else:  # "ALL"
                df_vendor_filtered = df_filtered.copy()

                def pick_sla(row):
                    nama = str(row["NAMA VENDOR"]).upper()
                    if "GM CABANG" in nama:
                        return row.get("FUNGSIONAL")
                    elif nama.startswith("110") and len(nama) >= 12 and nama[11] == "-":
                        return row.get("FUNGSIONAL")
                    else:
                        return row.get("VENDOR")

                df_vendor_filtered["SLA_USED"] = df_vendor_filtered.apply(pick_sla, axis=1)
                df_vendor_filtered["SLA_USED"] = pd.to_numeric(df_vendor_filtered["SLA_USED"], errors="coerce")

            df_vendor_filtered["SLA_USED_FMT"] = df_vendor_filtered["SLA_USED"].apply(fmt_duration)

            # ==============================
            # 2) FILTER VENDOR
            # ==============================
            vendor_list = sorted(df_vendor_filtered["NAMA VENDOR"].dropna().astype(str).unique())
            vendor_list_with_all = ["ALL"] + vendor_list
            selected_vendors = st.multiselect("Pilih Vendor", vendor_list_with_all, default=[])

            if not selected_vendors:
                st.info("Silakan pilih vendor untuk melihat analisis.")
            else:
                if "ALL" in selected_vendors:
                    selected_vendors = vendor_list
                df_vendor_filtered = df_vendor_filtered[df_vendor_filtered["NAMA VENDOR"].isin(selected_vendors)]

                # ==============================
                # 3) Kartu Digital Ringkasan
                # ==============================
                total_vendor = df_vendor_filtered["NAMA VENDOR"].nunique()
                total_transaksi = len(df_vendor_filtered)
                rata_sla_global_hari = float(df_vendor_filtered["SLA_USED"].mean() / 86400) if df_vendor_filtered["SLA_USED"].notna().any() else 0.0

                card_template = f"""
            <style>
            .card-container{{display:flex;gap:20px;justify-content:center;margin-top:20px;}}
            .card{{flex:1;padding:20px;border-radius:16px;text-align:center;color:white;
            box-shadow:0 4px 12px rgba(0,0,0,0.2);transition:transform 0.3s ease;}}
            .card:hover{{transform:scale(1.05);box-shadow:0 8px 20px rgba(0,0,0,0.3);}}
            .card-icon{{font-size:40px;}}.card-title{{font-size:18px;font-weight:600;}}.card-value{{font-size:28px;font-weight:800;}}
            </style>
            <div class="card-container">
              <div class="card" style="background:linear-gradient(135deg,#00eaff,#007bff);">
                <div class="card-icon">\U0001f3e2</div><div class="card-title">Total Vendor</div><div id="vendorCount" class="card-value">0</div>
              </div>
              <div class="card" style="background:linear-gradient(135deg,#ff9a9e,#ff4f70);">
                <div class="card-icon">\U0001f4c4</div><div class="card-title">Total Transaksi</div><div id="trxCount" class="card-value">0</div>
              </div>
              <div class="card" style="background:linear-gradient(135deg,#42e695,#3bb2b8);">
                <div class="card-icon">\u23f1\ufe0f</div><div class="card-title">Rata-rata SLA (Hari)</div><div id="slaCount" class="card-value">0.00</div>
              </div>
            </div>
            <script>
            function animateValue(id,start,end,duration){{
                var range=end-start; var current=start;
                var increment=range/100; var stepTime=Math.abs(Math.floor(duration/100));
                var obj=document.getElementById(id);
                var timer=setInterval(function(){{
                    current+=increment;
                    if ((increment>0 && current>=end)||(increment<0&&current<=end)){{current=end;clearInterval(timer);}}
                    obj.innerHTML=current.toFixed(2);
                }},stepTime);}}
            animateValue("vendorCount",0,{total_vendor},1000);
            animateValue("trxCount",0,{total_transaksi},1200);
            animateValue("slaCount",0,{round(rata_sla_global_hari,2)},1500);
            </script>
            """
                components.html(card_template, height=250)

                # ==============================
                # 4) Tabel Data Detail
                # ==============================
                if df_vendor_filtered.shape[0] > 0:
                    st.subheader("\U0001f4cb Data Terfilter")
                    st.dataframe(df_vendor_filtered, use_container_width=True)

                    # ==============================
                    # 5) Agregasi per Vendor
                    # ==============================
                    rata_vendor = (
                        df_vendor_filtered
                        .groupby("NAMA VENDOR", dropna=True)["SLA_USED"]
                        .mean()
                        .reset_index()
                    )
                    rata_vendor["SLA_USED"] = pd.to_numeric(rata_vendor["SLA_USED"], errors="coerce")
                    rata_vendor["SLA (hari)"] = rata_vendor["SLA_USED"] / 86400.0
                    rata_vendor["SLA (format)"] = rata_vendor["SLA_USED"].apply(fmt_duration)

                    # ==============================
                    # 6) Leaderboard Vendor
                    # ==============================
                    st.subheader("\u26a1 Leaderboard SLA Vendor")
                    lb = rata_vendor.dropna(subset=["SLA_USED"]).copy()

                    if not lb.empty:
                        lb_sorted = lb.sort_values("SLA_USED", ascending=True).reset_index(drop=True)
                        min_sla = float(lb_sorted["SLA_USED"].min())
                        max_sla = float(lb_sorted["SLA_USED"].max())

                        rows = ""
                        for i, row in lb_sorted.iterrows():
                            nama = row["NAMA VENDOR"]
                            sla_used = float(row["SLA_USED"])
                            sla_hari = sla_used / 86400.0

                            badge = "\U0001f947" if i == 0 else "\U0001f948" if i == 1 else "\U0001f949" if i == 2 else "\U0001f6a8" if i == len(lb_sorted)-1 else ""

                            ratio = (sla_used - min_sla) / (max_sla - min_sla + 1e-9)
                            red = int(255 * ratio)
                            green = int(255 * (1 - ratio))
                            color = f"rgba({red},{green},120,0.85)"
                            progress_pct = int((sla_used / (max_sla+1e-9)) * 100)

                            rows += f"""
                        <div style='padding:10px 14px;border-radius:12px;background:{color};margin-bottom:8px;'>
                            <div style='display:flex;justify-content:space-between;font-weight:600;color:white;'>
                                <span>{badge} {nama}</span>
                                <span>{sla_hari:.2f} hari</span>
                            </div>
                            <div style="width:100%;background:#333;border-radius:6px;margin-top:6px;">
                                <div style="width:{progress_pct}%;background:#00eaff;height:8px;border-radius:6px;"></div>
                            </div>
                        </div>
                        """

                        leaderboard_html = f"""
                    <div style="max-height:500px;overflow-y:auto;display:flex;flex-direction:column;">
                        {rows}
                    </div>
                    """
                        components.html(leaderboard_html, height=600)

                    # ==============================
                    # 7) Grafik & Drilldown
                    # ==============================
                    st.subheader("\U0001f4ca Interaktif SLA per Vendor")
                    if not rata_vendor.empty and rata_vendor["SLA (hari)"].notna().any():
                        fig = px.bar(
                            rata_vendor, x="NAMA VENDOR", y="SLA (hari)",
                            color="SLA (hari)", color_continuous_scale="Blues",
                            title="Rata-rata SLA per Vendor"
                        )
                        st.plotly_chart(fig, use_container_width=True)

                    clicked_vendor = st.selectbox("\U0001f50d Pilih vendor untuk drill-down detail:",
                                                  rata_vendor["NAMA VENDOR"].tolist() if not rata_vendor.empty else [])
                    if clicked_vendor:
                        df_vendor_detail = df_vendor_filtered[df_vendor_filtered["NAMA VENDOR"] == clicked_vendor]
                        if "JENIS TRANSAKSI" in df_vendor_detail.columns and not df_vendor_detail.empty:
                            st.markdown(f"### \U0001f4ca Detail SLA \u2014 {clicked_vendor}")

                            transaksi_group = (
                                df_vendor_detail
                                .groupby("JENIS TRANSAKSI")["SLA_USED"]
                                .mean()
                                .reset_index()
                            )
                            transaksi_group["SLA (hari)"] = transaksi_group["SLA_USED"] / 86400.0
                            transaksi_group["SLA (format)"] = transaksi_group["SLA_USED"].apply(fmt_duration)
                            st.dataframe(transaksi_group, use_container_width=True)

                            fig2 = px.bar(transaksi_group, x="SLA (hari)", y="JENIS TRANSAKSI",
                                          orientation="h", color="SLA (hari)", color_continuous_scale="Viridis")
                            st.plotly_chart(fig2, use_container_width=True)

                            jumlah_per_transaksi = (
                                df_vendor_detail
                                .groupby("JENIS TRANSAKSI")
                                .size()
                                .reset_index(name="Jumlah")
                            )
                            fig_pie = px.pie(jumlah_per_transaksi, values="Jumlah", names="JENIS TRANSAKSI")
                            st.plotly_chart(fig_pie, use_container_width=True)

                    # ==============================
                    # 8) Distribusi Multi Vendor
                    # ==============================
                    if len(selected_vendors) > 1 and "JENIS TRANSAKSI" in df_vendor_filtered.columns:
                        st.subheader(f"\U0001f4ca Distribusi Transaksi \u2014 {len(selected_vendors)} Vendor")
                        jumlah_multi = (
                            df_vendor_filtered.groupby(["NAMA VENDOR","JENIS TRANSAKSI"])
                            .size()
                            .reset_index(name="Jumlah")
                        )
                        pivot_jumlah = jumlah_multi.pivot(index="NAMA VENDOR", columns="JENIS TRANSAKSI", values="Jumlah").fillna(0)
                        st.dataframe(pivot_jumlah, use_container_width=True)

                else:
                    st.info("Tidak ada data untuk vendor yang dipilih.")
        else:
            st.info("Kolom 'NAMA VENDOR' tidak ditemukan.")

if (not _SLA_LAZY_TABS) or bool(getattr(tab_tren, "open", False)):
    with tab_tren:
        if available_sla_cols:
            st.subheader("\U0001f4c8 Trend Rata-rata SLA per Periode")
        
            # Hitung rata-rata per periode
            trend = df_filtered.groupby(df_filtered[periode_col].astype(str))[available_sla_cols].mean().reset_index()
            trend["PERIODE_SORTED"] = pd.Categorical(trend[periode_col], categories=selected_periode, ordered=True)
            trend = trend.sort_values("PERIODE_SORTED").reset_index(drop=True)

            # Tambahkan kolom nomor urut
            trend.insert(0, "No", range(1, len(trend) + 1))

            # Buat tampilan dengan format detik -> string
            trend_display = trend.copy()
            for col in available_sla_cols:
                trend_display[col] = trend_display[col].apply(seconds_to_sla_format)

            # PREMIUM TREND TABLE: tampilan alternatif dari trend_display yang sama.
            # Tabel native original tetap dipertahankan (sort, copy, audit).
            _slae_trend_last = str(trend.iloc[-1][periode_col]) if len(trend) else "—"
            _slae_trend_total_col = ("TOTAL WAKTU" if "TOTAL WAKTU" in available_sla_cols else
                                     ("KEUANGAN" if "KEUANGAN" in available_sla_cols else available_sla_cols[0]))
            _slae_latest_sec = trend.iloc[-1][_slae_trend_total_col] if len(trend) else None
            _slae_previous_sec = trend.iloc[-2][_slae_trend_total_col] if len(trend) > 1 else None
            _slae_latest_days = (float(_slae_latest_sec) / 86400 if _slae_latest_sec is not None and
                                 pd.notna(_slae_latest_sec) else None)
            _slae_change_days = (float(_slae_latest_sec - _slae_previous_sec) / 86400 if
                                 _slae_latest_sec is not None and pd.notna(_slae_latest_sec) and
                                 _slae_previous_sec is not None and pd.notna(_slae_previous_sec) else None)
            _slae_trend_cards = [
                ("PERIODE TERANALISIS", str(len(trend)), "Periode dengan data pada filter"),
                ("PERIODE TERAKHIR", _slae_trend_last, "Dalam rentang filter aktif"),
                ("SLA TERAKHIR", (f"{_slae_latest_days:.2f}".replace('.', ',') + " hari")
                 if _slae_latest_days is not None else "—", _slae_trend_total_col),
                ("PERUBAHAN SLA", (f"{_slae_change_days:+.2f}".replace('.', ',') + " hari")
                 if _slae_change_days is not None else "—", "Dibandingkan periode data sebelumnya"),
            ]
            _slae_trend_cards_html = "".join(
                '<div class="slae-kpi"><div class="slae-kpi-label">' + slae_html.escape(k) +
                '</div><div class="slae-kpi-value">' + slae_html.escape(v) +
                '</div><div class="slae-kpi-sub">' + slae_html.escape(d) + '</div></div>'
                for k, v, d in _slae_trend_cards
            )
            _slae_trend_head = '<th>Periode</th>' + ''.join(
                '<th>' + slae_html.escape(str(c)) + '</th>' for c in available_sla_cols
            )
            _slae_trend_rows = []
            for _slae_ridx, _slae_record in trend_display.iterrows():
                _slae_current = _slae_ridx == len(trend_display) - 1
                _slae_period_value = slae_html.escape(str(_slae_record[periode_col]))
                _slae_period_badge = (' <span class="slae-pill slae-pill-current">TERBARU</span>'
                                      if _slae_current else '')
                _slae_cells = []
                for _slae_col in available_sla_cols:
                    _slae_raw = trend.iloc[_slae_ridx][_slae_col]
                    _slae_txt = slae_html.escape(str(_slae_record[_slae_col]))
                    _slae_short = (f"{float(_slae_raw)/86400:.2f}".replace('.', ',') + " hari") if pd.notna(_slae_raw) else ""
                    _slae_cells.append(
                        '<td><div class="slae-duration">' + _slae_txt + '</div>' +
                        ('<div class="slae-small-value">' + _slae_short + '</div>' if _slae_short else '') +
                        '</td>'
                    )
                _slae_trend_rows.append(
                    '<tr' + (' class="slae-latest"' if _slae_current else '') + '>'
                    '<td><div class="slae-period">' + _slae_period_value + _slae_period_badge +
                    '</div><div class="slae-hint">Periode ' + str(int(_slae_record['No'])) +
                    '</div></td>' + ''.join(_slae_cells) + '</tr>'
                )
            st.markdown(
                '<div class="slae-wrap"><div class="slae-kpis">' + _slae_trend_cards_html +
                '</div><section class="slae-panel"><div class="slae-panel-head">'
                '<div class="slae-panel-title">Monthly SLA Trend Ledger</div>'
                '<div class="slae-panel-note">ASDP · HISTORICAL PERFORMANCE</div></div>'
                '<div class="slae-scroll"><table class="slae-table slae-trend-table"><thead><tr>' +
                _slae_trend_head + '</tr></thead><tbody>' + ''.join(_slae_trend_rows) +
                '</tbody></table></div></section><div class="slae-foot">'
                'Durasi ditampilkan dalam format asli serta hari desimal untuk memudahkan pembacaan. '
                'Baris terakhir menandai periode terbaru pada filter aktif, bukan data real-time.'
                '</div></div>',
                unsafe_allow_html=True,
            )
            with st.expander("🔎 Tabel Tren original — sortir, salin & audit", expanded=False):
                st.dataframe(
                    trend_display.drop(columns=["PERIODE_SORTED"]).set_index("No").style.hide(axis="index"),
                    use_container_width=True
                )

            # ==============================
            # Grafik TOTAL WAKTU
            # ==============================
            if "TOTAL WAKTU" in available_sla_cols:
                fig, ax = plt.subplots(figsize=(10, 5))
                y_values_days = trend["TOTAL WAKTU"] / 86400
                x_values = trend[periode_col]

                ax.plot(x_values, y_values_days, marker='o', label="TOTAL WAKTU", color='#9467bd')

                # Tambahkan angka di setiap dot (2 angka desimal)
                for x, y in zip(x_values, y_values_days):
                    ax.text(x, y, f"{y:.2f}", ha='center', va='bottom', fontsize=9, color="black", weight="bold")

                ax.set_title("Trend Rata-rata SLA TOTAL WAKTU per Periode")
                ax.set_xlabel("Periode")
                ax.set_ylabel("Rata-rata SLA (hari)")
                ax.grid(True, linestyle='--', alpha=0.7)
                ax.legend()

                for label in ax.get_xticklabels():
                    label.set_rotation(45)
                    label.set_ha('right')

                st.pyplot(fig)

            # ==============================
            # Grafik per proses
            # ==============================
            if proses_grafik_cols:
                fig3, axs = plt.subplots(2, 2, figsize=(14, 8), constrained_layout=True)
                fig3.suptitle("Trend Rata-rata SLA per Proses")
                axs = axs.flatten()

                for i, col in enumerate(proses_grafik_cols):
                    y_days = trend[col] / 86400
                    x_values = trend[periode_col]

                    axs[i].plot(x_values, y_days, marker='o', color='#75c8ff')

                    # Tambahkan angka di setiap dot (2 angka desimal)
                    for x, y in zip(x_values, y_days):
                        axs[i].text(x, y, f"{y:.2f}", ha='center', va='bottom', fontsize=8, color="black")

                    axs[i].set_title(col)
                    axs[i].set_ylabel("Hari")
                    axs[i].grid(True, linestyle='--', alpha=0.7)

                    for label in axs[i].get_xticklabels():
                        label.set_rotation(45)
                        label.set_ha('right')

                st.pyplot(fig3)

        else:
            st.info("Tidak ada kolom SLA yang dapat ditampilkan di tren.")


if (not _SLA_LAZY_TABS) or bool(getattr(tab_jumlah, "open", False)):
    with tab_jumlah:
        st.subheader("\U0001f4ca Jumlah Transaksi per Periode")
        jumlah_transaksi = df_filtered.groupby(df_filtered[periode_col].astype(str)).size().reset_index(name='Jumlah')
        jumlah_transaksi = jumlah_transaksi.sort_values(
            by=periode_col,
            key=lambda x: pd.Categorical(x, categories=selected_periode, ordered=True)
        )
        total_row = pd.DataFrame({periode_col: ["TOTAL"], 'Jumlah': [jumlah_transaksi['Jumlah'].sum()]})
        jumlah_transaksi = pd.concat([jumlah_transaksi, total_row], ignore_index=True)

        def highlight_total(row):
            return ['font-weight: bold' if row[periode_col] == "TOTAL" else '' for _ in row]

        # ========================================================================
        # PREMIUM TRANSACTION TABLE - tambahan visual; data dan grafik existing tetap.
        # ========================================================================
        import html as jtm_html

        jtm_body = jumlah_transaksi[jumlah_transaksi[periode_col].astype(str) != "TOTAL"].copy()
        jtm_total = int(pd.to_numeric(jtm_body["Jumlah"], errors="coerce").fillna(0).sum())
        jtm_n = len(jtm_body)
        jtm_peak = (jtm_body.loc[jtm_body["Jumlah"].idxmax(), periode_col]
                    if jtm_n else "Belum ada data")
        jtm_peak_v = int(jtm_body["Jumlah"].max()) if jtm_n else 0
        jtm_avg = (jtm_total / jtm_n) if jtm_n else 0.0
        jtm_max = max(jtm_peak_v, 1)

        st.markdown("""
    <style>
    .jtm-summary {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:12px 0 19px;}
    .jtm-card {padding:19px 20px;border-radius:17px;min-height:97px;
       background:linear-gradient(125deg,#102b4e,#153f65);color:#fff;
       border:1px solid #295778;box-shadow:0 7px 19px rgba(14,34,63,.12);}
    .jtm-card-label{font-size:11px;letter-spacing:1px;font-weight:750;color:#9fcce7;margin-bottom:11px;}
    .jtm-card-value{font-size:25px;font-weight:850;color:#f5fbff;line-height:1.14;overflow-wrap:anywhere;}
    .jtm-card-sub{color:#aac8dc;font-size:11px;margin-top:6px;}
    .jtm-frame{border:1px solid #d7e5ef;border-radius:20px;overflow:hidden;
       background:#fff;box-shadow:0 11px 30px rgba(13,46,77,.10);margin:7px 0 12px;}
    .jtm-frame-head{background:linear-gradient(110deg,#09294a,#144e72);padding:19px 22px;
       display:flex;justify-content:space-between;gap:8px;align-items:center;flex-wrap:wrap;}
    .jtm-frame-title{color:#fff;font-size:18px;font-weight:850;letter-spacing:.2px;}
    .jtm-frame-meta{color:#a9eae2;font-size:11px;letter-spacing:1px;font-weight:800;}
    .jtm-table-scroll{max-height:560px;overflow:auto;}
    table.jtm-table{border-collapse:separate;border-spacing:0;width:100%;min-width:790px;
       font-family:Segoe UI,Arial,sans-serif;font-size:13px;text-align:left;}
    .jtm-table thead th{position:sticky;top:0;z-index:2;background:#eaf2f9;color:#24425e;
       font-size:11px;letter-spacing:.75px;padding:14px 17px;text-transform:uppercase;
       border-bottom:1px solid #d7e4ee;white-space:nowrap;}
    .jtm-table tbody td{padding:13px 17px;border-bottom:1px solid #e8eef4;color:#213b57;white-space:nowrap;}
    .jtm-table tbody tr:nth-child(even){background:#f4f8fc;}
    .jtm-table tbody tr:hover{background:#eaf9f8;}
    .jtm-table .jtm-num{text-align:right;font-variant-numeric:tabular-nums;font-weight:750;}
    .jtm-tag{display:inline-block;padding:4px 9px;border-radius:50px;font-size:11px;font-weight:800;}
    .jtm-up{background:#e0f8ef;color:#087557;}.jtm-down{background:#ffece7;color:#bd5435;}
    .jtm-flat{background:#eaf0f8;color:#62758e;}
    .jtm-progress{width:100%;min-width:100px;height:8px;background:#e0eaf3;border-radius:20px;overflow:hidden;}
    .jtm-progress-fill{height:100%;border-radius:20px;background:linear-gradient(90deg,#2d85f0,#20ccb7);}
    .jtm-table tfoot td{position:sticky;bottom:0;background:#123b5d;color:#fff;
       font-weight:850;padding:15px 17px;border-top:2px solid #38d1c4;}
    .jtm-table tfoot .jtm-num{color:#76f0d9;}
    .jtm-foot{font-size:11px;color:#688097;margin:10px 3px 18px;line-height:1.6;}
    @media(max-width:1000px){.jtm-summary{grid-template-columns:repeat(2,minmax(0,1fr));}}
    @media(max-width:540px){.jtm-summary{grid-template-columns:1fr;}.jtm-card{min-height:60px;}}
    </style>
    """, unsafe_allow_html=True)

        jtm_kpis = [
            ("TOTAL TRANSAKSI", f"{jtm_total:,}".replace(",", "."), "Periode aktif di sidebar"),
            ("BULAN TERSEDIA", str(jtm_n), "Bulan dengan data transaksi"),
            ("RATA-RATA / BULAN", f"{jtm_avg:,.0f}".replace(",", "."), "Dari bulan yang tersedia"),
            ("BULAN TERTINGGI", f"{jtm_peak_v:,}".replace(",", "."), str(jtm_peak)),
        ]
        jtm_cards_html = "".join(
            f'<div class="jtm-card"><div class="jtm-card-label">{jtm_html.escape(label)}</div>'
            f'<div class="jtm-card-value">{jtm_html.escape(val)}</div>'
            f'<div class="jtm-card-sub">{jtm_html.escape(note)}</div></div>'
            for label, val, note in jtm_kpis
        )
        st.markdown(f'<div class="jtm-summary">{jtm_cards_html}</div>', unsafe_allow_html=True)

        jtm_rows = []
        jtm_previous = None
        jtm_csv_rows = []
        for _, jtm_row in jtm_body.iterrows():
            jtm_period = str(jtm_row[periode_col])
            jtm_count = int(jtm_row["Jumlah"])
            jtm_share = 100 * jtm_count / jtm_total if jtm_total else 0.0
            jtm_width = 100 * jtm_count / jtm_max
            if jtm_previous is None:
                jtm_delta, jtm_growth, jtm_class, jtm_sign = None, None, "jtm-flat", "—"
            else:
                jtm_delta = jtm_count - jtm_previous
                jtm_growth = 100 * jtm_delta / jtm_previous if jtm_previous else None
                jtm_class = "jtm-up" if jtm_delta > 0 else ("jtm-down" if jtm_delta < 0 else "jtm-flat")
                jtm_sign = f"{jtm_delta:+,}".replace(",", ".")
            jtm_growth_html = "—" if jtm_growth is None else f"{jtm_growth:+.2f}%".replace(".", ",")
            jtm_csv_rows.append({
                "PERIODE": jtm_period, "Jumlah": jtm_count,
                "Selisih vs Periode Sebelumnya": jtm_delta,
                "Pertumbuhan (%)": round(jtm_growth, 2) if jtm_growth is not None else None,
                "Kontribusi (%)": round(jtm_share, 2),
            })
            jtm_rows.append(
                '<tr>'
                f'<td><b>{jtm_html.escape(jtm_period)}</b></td>'
                f'<td class="jtm-num">{jtm_count:,}</td>'
                f'<td class="jtm-num"><span class="jtm-tag {jtm_class}">{jtm_sign}</span></td>'
                f'<td class="jtm-num"><span class="jtm-tag {jtm_class}">{jtm_growth_html}</span></td>'
                f'<td class="jtm-num">{jtm_share:.2f}%</td>'
                f'<td><div class="jtm-progress" title="{jtm_count:,} transaksi">'
                f'<div class="jtm-progress-fill" style="width:{jtm_width:.2f}%"></div></div></td>'
                '</tr>'
            )
            jtm_previous = jtm_count

        jtm_table_html = (
            '<div class="jtm-frame"><div class="jtm-frame-head">'
            '<div class="jtm-frame-title">Transaction Volume Ledger</div>'
            '<div class="jtm-frame-meta">LIVE FILTER • MONTHLY PERFORMANCE</div></div>'
            '<div class="jtm-table-scroll"><table class="jtm-table"><thead><tr>'
            '<th>Periode</th><th style="text-align:right">Jumlah Transaksi</th>'
            '<th style="text-align:right">Selisih</th><th style="text-align:right">Growth</th>'
            '<th style="text-align:right">Kontribusi</th><th>Distribusi Volume</th>'
            '</tr></thead><tbody>' + ''.join(jtm_rows) + '</tbody><tfoot><tr>'
            '<td>TOTAL</td><td class="jtm-num">' + f'{jtm_total:,}'.replace(",", ".") + '</td>'
            '<td>—</td><td>—</td><td class="jtm-num">' + ("100,00%" if jtm_total else "—") + '</td><td>—</td>'
            '</tr></tfoot></table></div></div>'
        )
        st.markdown(jtm_table_html, unsafe_allow_html=True)
        st.markdown('<div class="jtm-foot">Selisih &amp; growth membandingkan bulan dengan data sebelumnya dalam filter aktif. '
                    'Tabel asli tetap tersedia untuk disortir dan disalin. Angka pada grafik existing tidak diubah.</div>',
                    unsafe_allow_html=True)
        with st.expander("🔎 Tabel data original — sortir, salin & audit", expanded=False):
            st.dataframe(jumlah_transaksi.style.apply(highlight_total, axis=1),
                         use_container_width=True)
        st.download_button(
            "⬇️ Ekspor tabel Jumlah Transaksi (CSV)",
            data=pd.DataFrame(jtm_csv_rows).to_csv(index=False).encode("utf-8-sig"),
            file_name="SLA_Jumlah_Transaksi_Tabel_Periode.csv", mime="text/csv",
            key="jtm_export_main_table",
        )

        fig_trans, ax_trans = plt.subplots(figsize=(10, 5))
        ax_trans.bar(
            jumlah_transaksi[jumlah_transaksi[periode_col] != "TOTAL"][periode_col],
            jumlah_transaksi[jumlah_transaksi[periode_col] != "TOTAL"]['Jumlah'],
            color='#ff9f7f'
        )
        ax_trans.set_title("Jumlah Transaksi per Periode")
        ax_trans.set_xlabel("Periode")
        ax_trans.set_ylabel("Jumlah Transaksi")
        ax_trans.grid(axis='y', linestyle='--', alpha=0.7)
        for label in ax_trans.get_xticklabels():
            label.set_rotation(45)
            label.set_ha('right')
        st.pyplot(fig_trans)

        # ===========================================================================
        # ADVANCED TRANSACTION VOLUME COMPARISON
        # Tambahan murni di bawah grafik existing tab Jumlah Transaksi.
        # TIDAK memodifikasi df_filtered, periode_list, selected_periode, atau tab lain.
        # Dataset khusus perbandingan = SELURUH periode historis file upload.
        # ===========================================================================
        import html as jt_html
        import plotly.graph_objects as jt_go

        JT_MONTH_NAMES = (
            "Januari", "Februari", "Maret", "April", "Mei", "Juni",
            "Juli", "Agustus", "September", "Oktober", "November", "Desember"
        )
        JT_MONTH_SHORT = ("Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des")
        JT_BLUE = "#4F91FA"
        JT_TEAL = "#21CAB5"
        JT_ORANGE = "#FFBA69"
        JT_WHITE = "#E9F2FE"


        def jt_format_int(num):
            return f"{int(num):,}".replace(",", ".")


        def jt_month_text(period):
            return f"{JT_MONTH_NAMES[period.month - 1]} {period.year}"


        def jt_delta_data(a, b):
            """Pertumbuhan terhadap A; hindari membagi nol/tidak ada data."""
            if a is None or b is None:
                return None, None
            a, b = int(a), int(b)
            gap = b - a
            if a == 0:
                return gap, (0.0 if b == 0 else None)
            return gap, 100 * gap / a


        def jt_format_change_pct(percent):
            return "N/A (basis 0)" if percent is None else f"{percent:+,.2f}%".replace(",", "_").replace(".", ",").replace("_", ".")


        def jt_summary_cards(label_a, label_b, count_a, count_b):
            delta, pct = jt_delta_data(count_a, count_b)
            sign_class = "positive" if delta is not None and delta >= 0 else "negative"
            label_a = jt_html.escape(str(label_a))
            label_b = jt_html.escape(str(label_b))
            cards = [
                ("PERIODE A", label_a, jt_format_int(count_a), "blue"),
                ("PERIODE B", label_b, jt_format_int(count_b), "teal"),
                ("SELISIH TRANSAKSI (B - A)", "Perubahan volume", f"{delta:+,}".replace(",", ".") if delta is not None else "—", sign_class),
                ("PERTUMBUHAN B vs A", "Dibanding periode A", jt_format_change_pct(pct), sign_class),
            ]
            html_cards = "".join(
                f'<div class="jt-kpi jt-kpi-{color}"><div class="jt-kpi-label">{jt_html.escape(k)}</div>'
                f'<div class="jt-kpi-period">{period}</div><div class="jt-kpi-value">{jt_html.escape(value)}</div></div>'
                for k, period, value, color in cards
            )
            st.markdown(f'<div class="jt-kpi-grid">{html_cards}</div>', unsafe_allow_html=True)
            return delta, pct


        def jt_plot_style(fig, title, y_title="Jumlah transaksi", height=410):
            fig.update_layout(
                title=dict(text=title, font=dict(size=19, color=JT_WHITE), x=0.03),
                height=height,
                paper_bgcolor="#0D2648",
                plot_bgcolor="#123155",
                font=dict(family="Segoe UI, Arial, sans-serif", color="#D2E4FA", size=12),
                legend=dict(
                    orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1,
                    title_text="Tahun / Periode", font=dict(size=12, color="#E7F2FF"),
                    bgcolor="rgba(13,38,72,.45)", bordercolor="rgba(130,180,220,.22)", borderwidth=1,
                    itemclick="toggleothers"
                ),
                margin=dict(l=32, r=30, t=95, b=50),
                hovermode="x unified",
                barmode="group",
            )
            fig.update_xaxes(showgrid=False, tickfont=dict(size=11), zeroline=False)
            fig.update_yaxes(title=y_title, showgrid=True, gridcolor="rgba(140,170,200,.15)",
                             zeroline=False, rangemode="tozero")
            return fig


        def jt_months_series(month_counts, year, end_month=12):
            return [month_counts.get(pd.Period(year=year, month=m, freq="M")) for m in range(1, end_month + 1)]


        def jt_count_sum(values):
            return sum(int(x) for x in values if x is not None)


        def jt_export_buttons(df, mode_name, summary, extra_sheets=None):
            """CSV + Excel, mendukung 2 periode klasik maupun multi-pembanding."""
            detail_df = df.copy()
            csv_bytes = detail_df.to_csv(index=False).encode("utf-8-sig")
            left, right = st.columns(2)
            with left:
                jt_download_button_compat(
                    "⬇️ Download Data Perbandingan (CSV)",
                    data=csv_bytes,
                    file_name=f"SLA_Jumlah_Transaksi_{mode_name}.csv",
                    mime="text/csv",
                    key_base=f"jt_csv_{mode_name}_v2",
                )
            with right:
                try:
                    buf = io.BytesIO()
                    summary_df = pd.DataFrame(summary if isinstance(summary, list) else [summary])
                    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
                        summary_df.to_excel(writer, sheet_name="Ringkasan", index=False)
                        detail_df.to_excel(writer, sheet_name="Perbandingan", index=False)
                        if extra_sheets:
                            for sheet_name, sheet_df in extra_sheets.items():
                                if sheet_name not in {"Ringkasan", "Perbandingan", "Metodologi"}:
                                    sheet_df.to_excel(writer, sheet_name=str(sheet_name)[:31], index=False)
                        pd.DataFrame({"Ketentuan": [
                            "Sumber: seluruh histori PERIODE pada file upload terakhir.",
                            "Jumlah transaksi = jumlah baris per bulan, sesuai dashboard existing.",
                            "Tahun, bulan, dan rentang perbandingan dapat dipilih lebih dari dua.",
                            "Selisih/Growth dihitung terhadap acuan yang dipilih pengguna.",
                            "Growth = (Pembanding-Acuan)/Acuan x100%, tidak berlaku jika acuan nol.",
                            "Bulan tidak tersedia tidak diperlakukan sebagai nol transaksi.",
                            "Perbandingan rentang dengan durasi berlainan perlu normalisasi per bulan berdata.",
                            "Filter global tetap mengatur grafik lama; perbandingan memakai histori upload.",
                        ]}).to_excel(writer, sheet_name="Metodologi", index=False)
                    jt_download_button_compat(
                        "⬇️ Download Laporan Perbandingan (Excel)",
                        data=buf.getvalue(),
                        file_name=f"SLA_Jumlah_Transaksi_{mode_name}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key_base=f"jt_xlsx_{mode_name}_v2",
                    )
                except Exception as exc:
                    st.warning(f"Ekspor Excel belum tersedia: {type(exc).__name__}. Gunakan CSV sebagai alternatif.")


        def jt_executive_note(a, b, lab_a, lab_b, extra=""):
            change, pct = jt_delta_data(a, b)
            if change is None:
                headline = "Perbandingan belum memiliki data yang cukup."
            elif change > 0:
                headline = f"Volume transaksi meningkat {jt_format_int(change)} transaksi ({jt_format_change_pct(pct)}) dibandingkan periode A."
            elif change < 0:
                headline = f"Volume transaksi menurun {jt_format_int(abs(change))} transaksi ({jt_format_change_pct(pct)}) dibandingkan periode A."
            else:
                headline = "Volume transaksi pada kedua periode sama."
            st.markdown(
                '<div class="jt-note"><div class="jt-note-head">✦ AUTOMATED EXECUTIVE INSIGHT</div>'
                f'<div>{jt_html.escape(headline)}</div>'
                f'<div class="jt-note-small">Pembanding: {jt_html.escape(str(lab_a))} vs '
                f'{jt_html.escape(str(lab_b))}. {jt_html.escape(extra)}</div></div>',
                unsafe_allow_html=True,
            )


        st.markdown("""
    <style>
    .jt-hero {
      margin: 28px 0 18px; padding: 25px 30px; border-radius: 22px;
      background: radial-gradient(circle at 90% 10%, rgba(36,210,205,.18), transparent 35%),
                  linear-gradient(120deg, #0a234b 0%, #0c3560 48%, #183c71 100%);
      box-shadow: 0 12px 35px rgba(7,31,63,.22);
      border: 1px solid rgba(78,190,255,.27); color: #f2f8ff;
    }
    .jt-eyebrow { color: #5ce0d4; font-size: 12px; letter-spacing: 2px; font-weight: 800; }
    .jt-hero h2 { margin: 5px 0 6px; font-size: clamp(23px, 3vw, 33px); color: #fff !important; }
    .jt-hero p { margin: 0; font-size: 14px; color: #c7ddf9; }
    .jt-kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap: 12px; margin: 18px 0; }
    .jt-kpi { position: relative; overflow: hidden; min-height: 128px; border-radius: 18px;
      background: linear-gradient(135deg, #092341 0%, #15375c 100%);
      border: 1px solid rgba(123,192,235,.26); padding: 17px 16px; box-sizing: border-box;
      box-shadow: 0 8px 24px rgba(5,26,46,.17); color: #fff; }
    .jt-kpi:after { content:""; position:absolute; top:-55px; right:-40px; width:140px; height:140px;
      border-radius:50%; background:rgba(80,175,255,.11); }
    .jt-kpi-teal:after, .jt-kpi-positive:after { background:rgba(39,226,179,.14); }
    .jt-kpi-negative:after { background:rgba(255,150,93,.17); }
    .jt-kpi-label { font-size:10px; color:#98bfdf; font-weight:800; letter-spacing:1.1px; }
    .jt-kpi-period { font-size:12px; color:#d3e2f3; margin:10px 0 6px; min-height:17px; overflow-wrap:anywhere; }
    .jt-kpi-value { color:#fff; font-weight:850; font-size:clamp(20px,2.2vw,28px); overflow-wrap:anywhere; }
    .jt-kpi-teal .jt-kpi-value, .jt-kpi-positive .jt-kpi-value { color: #53efc8; }
    .jt-kpi-negative .jt-kpi-value { color:#ffb487; }
    .jt-note { border-radius:16px; margin:14px 0 15px; padding:18px 22px;
      border:1px solid rgba(80,169,234,.24); background:linear-gradient(100deg,#102e50,#103b55);
      color:#f0f8ff; font-size:15px; line-height:1.5; }
    .jt-note-head { color:#5ce0d4; font-size:11px; letter-spacing:1.1px; font-weight:850; margin-bottom:8px; }
    .jt-note-small { font-size:12px; color:#bbd1e6; margin-top:8px; }
    @media(max-width:980px) {.jt-kpi-grid {grid-template-columns:repeat(2,minmax(0,1fr));}}
    @media(max-width:510px) {.jt-kpi-grid {grid-template-columns:1fr;}.jt-hero{padding:20px;}}
    </style>
    """, unsafe_allow_html=True)

        st.markdown("""
    <div class="jt-hero">
      <div class="jt-eyebrow">ASDP • TRANSACTION INTELLIGENCE</div>
      <h2>Advanced Transaction Comparison</h2>
      <p>Analisis komparatif jumlah transaksi lintas tahun, lintas bulan, dan rentang periode.
         Semua grafik & laporan existing tetap dipertahankan.</p>
    </div>
    """, unsafe_allow_html=True)
        st.caption(
            "💡 Grafik di atas tetap mengikuti Filter Rentang Periode pada sidebar. "
            "Khusus modul perbandingan di bawah, opsi periodenya mencakup seluruh histori "
            "yang tersedia dalam file Excel terakhir sehingga bisa membandingkan lintas tahun."
        )

        # Membaca hanya kolom periode dari data asli (tidak mengubah dataset modul lain).
        if "PERIODE_DATETIME" in df_raw.columns:
            jt_period_dt = pd.to_datetime(df_raw["PERIODE_DATETIME"], errors="coerce")
        else:
            jt_period_dt = df_raw[periode_col].apply(parse_period_label_to_timestamp)

        jt_valid_periods = jt_period_dt.dropna()
        jt_invalid_count = int(len(jt_period_dt) - len(jt_valid_periods))

        if jt_valid_periods.empty:
            st.warning("Tidak tersedia data periode yang dapat dibandingkan. Periksa format PERIODE pada upload terakhir.")
        else:
            jt_period_months = jt_valid_periods.dt.to_period("M")
            jt_grouped = jt_period_months.value_counts(sort=False).sort_index()
            jt_counts = {p: int(count) for p, count in jt_grouped.items()}
            jt_period_options = sorted(jt_counts.keys())
            jt_year_options = sorted({p.year for p in jt_period_options})
            jt_latest = jt_period_options[-1]

            if jt_invalid_count:
                st.warning(f"{jt_format_int(jt_invalid_count)} baris memiliki periode tidak valid/kosong dan tidak digunakan dalam perbandingan.")

            jt_mode_year, jt_mode_month, jt_mode_range = st.tabs([
                "📆 Perbandingan Antar Tahun", "🗓️ Perbandingan Bulan & Tahun", "🔁 Perbandingan Rentang Periode"
            ])

            # ==========================================================================
            # MULTI-COMPARISON UPGRADE (v3): fleksibel 2, 3, atau lebih pembanding.
            # Existing helpers, Grafik Jumlah Transaksi, export CSV/Excel, dan tiga mode
            # tetap dipertahankan. Seluruh kalkulasi di bawah memakai jt_counts historis.
            # ==========================================================================
            JT_MULTI_PALETTE = (
                "#4F91FA", "#21CAB5", "#FFBA69", "#A78BFA", "#F472A1", "#8ECE76",
                "#22D3EE", "#FACC65", "#7CA4FC", "#E879F9", "#F08B6D", "#63D6BA",
            )


            def jt_color_at(position):
                return JT_MULTI_PALETTE[position % len(JT_MULTI_PALETTE)]


            JT_FIXED_YEAR_COLORS = {
                2022: "#F6C445",  # kuning
                2023: "#21CAB5",  # turquoise
                2024: "#5B8FF9",  # biru
                2025: "#A78BFA",  # ungu
                2026: "#F472A1",  # pink
                2027: "#8ECE76",  # hijau
                2028: "#22D3EE",  # cyan
                2029: "#F08B6D",  # coral
                2030: "#7DD3FC",  # sky
            }


            def jt_year_color(year, position=0):
                return JT_FIXED_YEAR_COLORS.get(int(year), jt_color_at(position))


            def jt_text_labels(values):
                labels = []
                for val in values:
                    if val is None or pd.isna(val):
                        labels.append("")
                    else:
                        labels.append(jt_format_int(int(val)))
                return labels


            def jt_download_button_compat(label, *, data, file_name, mime, key_base):
                """Kompatibilitas lintas versi Streamlit agar tombol download tidak crash."""
                try:
                    return st.download_button(
                        label,
                        data=data,
                        file_name=file_name,
                        mime=mime,
                        key=key_base,
                        use_container_width=True,
                    )
                except Exception:
                    # Fallback aman untuk versi Streamlit yang sensitif terhadap state / parameter tertentu.
                    fallback_label = f"{label} • {file_name}"
                    return st.download_button(
                        fallback_label,
                        data=data,
                        file_name=file_name,
                        mime=mime,
                    )


            def jt_num_or_dash(value):
                return "—" if value is None or pd.isna(value) else jt_format_int(value)


            def jt_growth_signed(growth):
                return "N/A (basis 0)" if growth is None else jt_format_change_pct(growth)


            def jt_multi_cards(records, baseline_name):
                """Empat KPI klasik untuk tepat dua periode; kartu adaptif saat 3+."""
                if len(records) == 2:
                    reference = next((r for r in records if r["name"] == baseline_name), records[0])
                    comparison = next((r for r in records if r["name"] != reference["name"]), records[1])
                    return jt_summary_cards(
                        reference["label"], comparison["label"],
                        reference["total"], comparison["total"],
                    )
                baseline = next((record for record in records if record["name"] == baseline_name), records[0])
                cards_html = []
                for i, record in enumerate(records):
                    delta, growth = jt_delta_data(baseline["total"], record["total"])
                    is_baseline = record["name"] == baseline["name"]
                    subtitle = "PERIODE ACUAN" if is_baseline else f"Δ {delta:+,} · {jt_growth_signed(growth)}"
                    subtitle = subtitle.replace(",", ".") if not is_baseline else subtitle
                    cards_html.append(
                        '<div class="jt-multi-card" style="border-top:3px solid ' + jt_color_at(i) + '">'
                        '<div class="jt-multi-label">' + jt_html.escape(str(record["name"])) + '</div>'
                        '<div class="jt-multi-period">' + jt_html.escape(str(record["label"])) + '</div>'
                        '<div class="jt-multi-value">' + jt_format_int(record["total"]) + '</div>'
                        '<div class="jt-multi-sub">' + jt_html.escape(subtitle) + '</div>'
                        '</div>'
                    )
                st.markdown('<div class="jt-multi-grid">' + ''.join(cards_html) + '</div>', unsafe_allow_html=True)


            def jt_multi_note(text, extra=""):
                st.markdown(
                    '<div class="jt-note"><div class="jt-note-head">✦ AUTOMATED EXECUTIVE INSIGHT</div>'
                    '<div>' + jt_html.escape(str(text)) + '</div>'
                    '<div class="jt-note-small">' + jt_html.escape(str(extra)) + '</div></div>',
                    unsafe_allow_html=True,
                )


            def jt_safe_percent_difference(base, comparison):
                if base is None or comparison is None:
                    return None, None
                diff = comparison - base
                if base == 0:
                    return diff, (0.0 if comparison == 0 else None)
                return diff, 100 * diff / base


            def jt_reset_invalid_choice(widget_key, available):
                if widget_key in st.session_state and st.session_state[widget_key] not in available:
                    del st.session_state[widget_key]


            st.markdown("""
        <style>
        .jt-multi-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));
         gap:12px;margin:16px 0 18px;}
        .jt-multi-card{background:linear-gradient(120deg,#092541,#154166);border-radius:16px;
         padding:19px 18px;min-height:112px;color:#fff;box-shadow:0 9px 25px rgba(8,33,60,.17);
         border-left:1px solid #365d7e;border-right:1px solid #365d7e;border-bottom:1px solid #365d7e;}
        .jt-multi-label{font-size:10px;letter-spacing:1px;color:#a9d1e7;font-weight:800;}
        .jt-multi-period{font-size:11px;color:#d5eaf5;margin:9px 0 6px;line-height:1.35;}
        .jt-multi-value{font-size:27px;font-weight:850;letter-spacing:.1px;color:#f9fcff;}
        .jt-multi-sub{font-size:11px;font-weight:700;color:#77e8cf;margin-top:8px;}
        .jt-section-heading{margin:18px 0 10px;padding:12px 15px;border-left:4px solid #16bea9;
         background:#eaf3f9;color:#183e5f;font-weight:850;border-radius:0 9px 9px 0;}
        .jt-data-caption{font-size:12px;color:#637c95;margin:8px 0 12px;}
        </style>
        """, unsafe_allow_html=True)

            # ==========================================
            # MODE 1 - TAHUN JAMAK (YoY multi-series)
            # ==========================================
            with jt_mode_year:
                st.markdown("#### Year-on-Year • Perbandingan Multi-Tahun")
                st.caption("Pilih dua, tiga, atau seluruh tahun yang tersedia. Tahun acuan dapat dipilih bebas.")
                jt_year_defaults = jt_year_options[-2:] if len(jt_year_options) > 1 else jt_year_options[:]
                jt_year_selected = st.multiselect(
                    "Pilih tahun yang akan dibandingkan",
                    jt_year_options,
                    default=jt_year_defaults,
                    key="jt_year_multi_v3",
                    help="Boleh memilih 2, 3, 4, dan seterusnya; tidak dibatasi pada dua tahun.",
                )
                jt_year_selected = sorted(set(jt_year_selected))
                if not jt_year_selected:
                    st.info("Pilih setidaknya satu tahun untuk menampilkan data; pilih dua atau lebih untuk membandingkan.")
                else:
                    jt_reset_invalid_choice("jt_year_basis_v3", jt_year_selected)
                    jt_yc1, jt_yc2 = st.columns([1, 1.25])
                    with jt_yc1:
                        jt_year_basis = st.selectbox("Tahun acuan (basis)", jt_year_selected,
                                                      key="jt_year_basis_v3")
                    with jt_yc2:
                        jt_align_months = st.checkbox(
                            "Samakan horizon bulan (YTD)", value=True, key="jt_align_months",
                            help="Horizon perbandingan diambil dari bulan terakhir terpendek di antara tahun terpilih. "
                                 "Bulan tanpa data tetap kosong, bukan dianggap nol.",
                        )
                    jt_last_by_year = {
                        year: max(p.month for p in jt_period_options if p.year == year)
                        for year in jt_year_selected
                    }
                    jt_end_month = min(jt_last_by_year.values()) if jt_align_months else 12
                    jt_month_labels = list(JT_MONTH_SHORT[:jt_end_month])
                    jt_label_suffix = f"Jan–{JT_MONTH_SHORT[jt_end_month-1]}" if jt_align_months else "Jan–Des (tersedia)"
                    jt_year_series = {
                        year: jt_months_series(jt_counts, year, jt_end_month) for year in jt_year_selected
                    }
                    jt_year_totals = {year: jt_count_sum(jt_year_series[year]) for year in jt_year_selected}
                    jt_year_coverages = {
                        year: sum(x is not None for x in jt_year_series[year]) for year in jt_year_selected
                    }
                    jt_year_records = [
                        {"name": str(year), "label": f"{year} • {jt_label_suffix}", "total": jt_year_totals[year]}
                        for year in jt_year_selected
                    ]
                    jt_multi_cards(jt_year_records, str(jt_year_basis))

                    if len(jt_year_selected) == 1:
                        st.info("Hanya satu tahun yang dipilih. Tambahkan tahun lain untuk melihat perbandingan YoY.")
                    if len(set(jt_year_coverages.values())) > 1 or any(
                        count < jt_end_month for count in jt_year_coverages.values()
                    ):
                        st.warning(
                            "Cakupan data per tahun berbeda. Bulan yang belum ada dalam file tidak dihitung "
                            "sebagai nol transaksi. Tinjau coverage sebelum menarik kesimpulan pertumbuhan."
                        )
                    if not jt_align_months and len(set(jt_last_by_year.values())) > 1:
                        st.info("Periode tahunan belum tentu setara karena bulan terakhir berbeda. "
                                "Aktifkan YTD untuk membandingkan horizon bulan yang sama.")

                    jt_year_figure = jt_go.Figure()
                    for i, year in enumerate(jt_year_selected):
                        values = jt_year_series[year]
                        year_color = jt_year_color(year, i)
                        jt_year_figure.add_trace(jt_go.Bar(
                            x=jt_month_labels, y=values, name=str(year),
                            marker_color=year_color,
                            text=jt_text_labels(values),
                            textposition="outside",
                            textfont=dict(size=11, color="#F8FCFF"),
                            cliponaxis=False,
                            hovertemplate=f"Tahun {year}<br>%{{x}}: %{{y:,.0f}} transaksi<extra></extra>",
                        ))
                    jt_plot_style(jt_year_figure, "Distribusi Transaksi Bulanan • Multi-Tahun", height=445)
                    jt_year_figure.update_layout(legend_title_text="Tahun")
                    st.plotly_chart(jt_year_figure, use_container_width=True, key="jt_year_chart")

                    jt_year_cumulative = jt_go.Figure()
                    for i, year in enumerate(jt_year_selected):
                        running = 0
                        vals = []
                        for count in jt_year_series[year]:
                            if count is None:
                                vals.append(None)
                            else:
                                running += int(count)
                                vals.append(running)
                        year_color = jt_year_color(year, i)
                        jt_year_cumulative.add_trace(jt_go.Scatter(
                            x=jt_month_labels, y=vals, name=str(year),
                            mode="lines+markers+text", connectgaps=False,
                            line=dict(color=year_color, width=3),
                            marker=dict(size=8, color=year_color),
                            text=jt_text_labels(vals), textposition="top center",
                            textfont=dict(size=10, color="#F8FCFF"),
                            hovertemplate=f"{year} • %{{x}}<br>Akumulasi: %{{y:,.0f}}<extra></extra>",
                        ))
                    jt_plot_style(jt_year_cumulative, "Tren Akumulasi Transaksi per Tahun", "Akumulasi transaksi", 370)
                    jt_year_cumulative.update_layout(legend_title_text="Tahun")
                    st.plotly_chart(jt_year_cumulative, use_container_width=True, key="jt_year_accumulation_v3")
                    st.caption("Warna tahun dibuat konsisten agar lebih mudah dibaca pada legend. Nilai transaksi ditampilkan langsung pada batang dan titik grafik.")

                    jt_year_rows = []
                    for m in range(1, jt_end_month + 1):
                        row = {"Bulan": JT_MONTH_NAMES[m-1]}
                        basis_val = jt_year_series[jt_year_basis][m-1]
                        for year in jt_year_selected:
                            count = jt_year_series[year][m-1]
                            row[f"Tahun {year}"] = count
                            if year != jt_year_basis:
                                diff, growth = jt_delta_data(basis_val, count)
                                row[f"Selisih {year} vs {jt_year_basis}"] = diff
                                row[f"Growth {year} vs {jt_year_basis} (%)"] = (
                                    round(growth, 2) if growth is not None else None
                                )
                        jt_year_rows.append(row)
                    jt_year_table = pd.DataFrame(jt_year_rows)
                    st.markdown("<div class='jt-section-heading'>Matriks Perbandingan Bulanan Semua Tahun</div>",
                                unsafe_allow_html=True)
                    st.dataframe(jt_year_table, hide_index=True, use_container_width=True)
                    jt_year_summary = []
                    for year in jt_year_selected:
                        diff, growth = jt_delta_data(jt_year_totals[jt_year_basis], jt_year_totals[year])
                        jt_year_summary.append({
                            "Tahun": year,
                            "Status": "ACUAN" if year == jt_year_basis else "PEMBANDING",
                            "Horizon": jt_label_suffix,
                            "Total Transaksi": jt_year_totals[year],
                            "Bulan Memiliki Data": jt_year_coverages[year],
                            "Total Bulan Horizon": jt_end_month,
                            f"Selisih vs {jt_year_basis}": diff,
                            f"Growth vs {jt_year_basis} (%)": round(growth, 2) if growth is not None else None,
                        })
                    jt_year_summary_df = pd.DataFrame(jt_year_summary)
                    st.markdown("<div class='jt-section-heading'>Executive Comparison • Tahun Terpilih</div>",
                                unsafe_allow_html=True)
                    st.dataframe(jt_year_summary_df, use_container_width=True, hide_index=True)
                    jt_best_year = max(jt_year_selected, key=lambda yr: jt_year_totals[yr])
                    jt_multi_note(
                        f"Dari {len(jt_year_selected)} tahun terpilih, tahun {jt_best_year} memiliki volume "
                        f"terbesar dengan {jt_format_int(jt_year_totals[jt_best_year])} transaksi. "
                        f"Tahun acuan adalah {jt_year_basis}.",
                        "Pertumbuhan dihitung terhadap tahun acuan. Data kosong dipisahkan dari nol; "
                        "total yang cakupannya berbeda tidak langsung sebanding.",
                    )
                    jt_export_buttons(jt_year_table, "Antar_Tahun_Multi", jt_year_summary,
                                      extra_sheets={"Ringkasan Perbandingan": jt_year_summary_df})

            # ==========================================
            # MODE 2 - BULAN & TAHUN JAMAK
            # ==========================================
            with jt_mode_month:
                st.markdown("#### Month-to-Month • Perbandingan Multi-Bulan & Multi-Tahun")
                st.caption("Pilih beberapa bulan dari tahun yang sama ataupun tahun berbeda.")
                jt_month_defaults = jt_period_options[-2:] if len(jt_period_options) >= 2 else jt_period_options[:]
                jt_selected_months = st.multiselect(
                    "Pilih bulan-tahun untuk dibandingkan",
                    jt_period_options,
                    default=jt_month_defaults,
                    format_func=jt_month_text,
                    key="jt_month_multi_v3",
                    help="Contoh: Januari 2024, Januari 2025, Januari 2026 atau gabungan bulan bebas.",
                )
                jt_selected_months = sorted(set(jt_selected_months))
                if not jt_selected_months:
                    st.info("Pilih setidaknya satu bulan-tahun dari histori transaksi yang tersedia.")
                else:
                    jt_reset_invalid_choice("jt_month_basis_v3", jt_selected_months)
                    jt_month_basis = st.selectbox(
                        "Bulan-tahun acuan (basis)", jt_selected_months,
                        format_func=jt_month_text, key="jt_month_basis_v3",
                    )
                    jt_month_records = [
                        {"name": str(period), "label": jt_month_text(period), "total": jt_counts[period]}
                        for period in jt_selected_months
                    ]
                    jt_multi_cards(jt_month_records, str(jt_month_basis))
                    if len(jt_selected_months) == 1:
                        st.info("Tambahkan bulan lain agar dapat melihat selisih dan pertumbuhan antar bulan.")

                    jt_month_fig = jt_go.Figure()
                    jt_month_colors = [jt_year_color(p.year, i) for i, p in enumerate(jt_selected_months)]
                    jt_month_fig.add_trace(jt_go.Bar(
                        x=[jt_month_text(p) for p in jt_selected_months],
                        y=[jt_counts[p] for p in jt_selected_months],
                        marker_color=jt_month_colors,
                        text=[jt_format_int(jt_counts[p]) for p in jt_selected_months],
                        textposition="outside", textfont=dict(size=11, color="#F8FCFF"),
                        cliponaxis=False, showlegend=False,
                        hovertemplate="%{x}<br>%{y:,.0f} transaksi<extra></extra>",
                    ))
                    jt_plot_style(jt_month_fig, "Perbandingan Langsung Bulan-Tahun Terpilih", height=410)
                    jt_month_fig.update_xaxes(tickangle=-30)
                    st.plotly_chart(jt_month_fig, use_container_width=True, key="jt_month_duel_chart")

                    # Momentum 6 bulan sebelumnya: mempertahankan grafik existing, diperluas N seri.
                    jt_momentum_fig = jt_go.Figure()
                    jt_momentum_rows = []
                    for i, period in enumerate(jt_selected_months):
                        periods = pd.period_range(end=period, periods=6, freq="M")
                        vals = [jt_counts.get(x) for x in periods]
                        jt_momentum_fig.add_trace(jt_go.Scatter(
                            x=[f"T-{5-j}" if j < 5 else "T" for j in range(6)],
                            y=vals, name=jt_month_text(period), mode="lines+markers+text",
                            line=dict(color=jt_year_color(period.year, i), width=3), marker=dict(size=8),
                            text=jt_text_labels(vals), textposition="top center",
                            textfont=dict(size=10, color="#F8FCFF"),
                            customdata=[jt_month_text(x) for x in periods],
                            hovertemplate="%{customdata}<br>%{y:,.0f} transaksi<extra></extra>",
                            connectgaps=False,
                        ))
                        for j, (p, val) in enumerate(zip(periods, vals)):
                            jt_momentum_rows.append({
                                "Pilihan": jt_month_text(period),
                                "Posisi": f"T-{5-j}" if j < 5 else "T",
                                "Periode": jt_month_text(p),
                                "Jumlah Transaksi": val,
                            })
                    jt_plot_style(jt_momentum_fig,
                                  "Momentum 6 Bulan • Setiap Pilihan Bulan-Tahun", height=400)
                    st.plotly_chart(jt_momentum_fig, use_container_width=True, key="jt_month_momentum_chart")
                    st.caption("T = bulan yang dipilih, T-1 = satu bulan sebelumnya. "
                               "Bulan yang belum tercatat pada file tetap kosong, tidak dikonversi ke nol.")

                    jt_month_rows = []
                    jt_basis_volume = jt_counts[jt_month_basis]
                    previous_value = None
                    for period in jt_selected_months:
                        val = jt_counts[period]
                        diff_basis, growth_basis = jt_delta_data(jt_basis_volume, val)
                        diff_previous, growth_previous = jt_delta_data(previous_value, val)
                        jt_month_rows.append({
                            "Bulan & Tahun": jt_month_text(period),
                            "Status": "ACUAN" if period == jt_month_basis else "PEMBANDING",
                            "Jumlah Transaksi": val,
                            "Selisih vs Acuan": diff_basis,
                            "Growth vs Acuan (%)": round(growth_basis, 2) if growth_basis is not None else None,
                            "Selisih vs Pilihan Sebelumnya": diff_previous,
                            "Growth vs Pilihan Sebelumnya (%)": (
                                round(growth_previous, 2) if growth_previous is not None else None
                            ),
                        })
                        previous_value = val
                    jt_month_table = pd.DataFrame(jt_month_rows)
                    st.markdown("<div class='jt-section-heading'>Matriks Perbandingan Semua Bulan Terpilih</div>",
                                unsafe_allow_html=True)
                    st.dataframe(jt_month_table, use_container_width=True, hide_index=True)
                    jt_top_month = max(jt_selected_months, key=lambda period: jt_counts[period])
                    jt_multi_note(
                        f"Dari {len(jt_selected_months)} bulan-tahun yang dipilih, "
                        f"volume tertinggi terdapat pada {jt_month_text(jt_top_month)} "
                        f"sebanyak {jt_format_int(jt_counts[jt_top_month])} transaksi.",
                        f"Basis pembanding: {jt_month_text(jt_month_basis)}. "
                        "Selisih terhadap pilihan sebelumnya mengikuti urutan kronologis.",
                    )
                    jt_export_buttons(
                        pd.DataFrame(jt_momentum_rows), "Antar_Bulan_Multi", jt_month_rows,
                        extra_sheets={"Matriks Bulan": jt_month_table},
                    )

            # ==========================================
            # MODE 3 - RENTANG PERIODE JAMAK
            # ==========================================
            with jt_mode_range:
                st.markdown("#### Period-to-Period • Multi-Rentang Periode Bebas")
                st.caption("Tentukan jumlah rentang, lalu tetapkan awal–akhir masing-masing. "
                           "Dapat membandingkan 2, 3, 4, atau lebih rentang sekaligus.")
                jt_latest_year = jt_latest.year
                jt_previous_year = jt_latest_year - 1
                jt_curr_year_periods = [p for p in jt_period_options if p.year == jt_latest_year]
                jt_prev_year_periods = [p for p in jt_period_options if p.year == jt_previous_year]
                jt_default_b_start = jt_curr_year_periods[0] if jt_curr_year_periods else jt_period_options[0]
                jt_default_b_end = jt_latest
                jt_default_a_start = jt_prev_year_periods[0] if jt_prev_year_periods else jt_period_options[0]
                jt_previous_ytd = [p for p in jt_prev_year_periods if p.month <= jt_latest.month]
                jt_default_a_end = jt_previous_ytd[-1] if jt_previous_ytd else (
                    jt_prev_year_periods[-1] if jt_prev_year_periods else jt_period_options[-1]
                )

                # Tanpa hard limit untuk jumlah perbandingan. Pengguna bisa menambah kapan pun.
                jt_n_ranges = int(st.number_input(
                    "Jumlah rentang periode yang ingin dibandingkan",
                    min_value=2, value=2, step=1, key="jt_range_count_v3",
                    help="Mulai dua rentang, tambah menjadi tiga, empat, dan seterusnya.",
                ))
                if jt_n_ranges > 20:
                    st.info("Banyak rentang dipilih. Grafik serta tabel akan lebih lebar; "
                            "gunakan mode layar lebar untuk hasil terbaik.")

                jt_ranges = []
                jt_invalid_ranges = []
                for i in range(jt_n_ranges):
                    range_label = f"Rentang {i+1}"
                    st.markdown(f"**{range_label}**" + (" • Basis awal" if i == 0 else ""))
                    if i == 0:
                        default_start, default_end = jt_default_a_start, jt_default_a_end
                    elif i == 1:
                        default_start, default_end = jt_default_b_start, jt_default_b_end
                    else:
                        offset = i - 2
                        default_year_index = max(0, len(jt_year_options) - 1 - offset)
                        default_year = jt_year_options[default_year_index]
                        year_available = [p for p in jt_period_options if p.year == default_year]
                        default_start, default_end = year_available[0], year_available[-1]
                    jtr_c1, jtr_c2 = st.columns(2)
                    with jtr_c1:
                        start = st.selectbox(
                            f"Mulai {range_label.lower()}", jt_period_options,
                            index=jt_period_options.index(default_start),
                            format_func=jt_month_text, key=f"jt_range_start_v3_{i}",
                        )
                    with jtr_c2:
                        end = st.selectbox(
                            f"Sampai {range_label.lower()}", jt_period_options,
                            index=jt_period_options.index(default_end),
                            format_func=jt_month_text, key=f"jt_range_end_v3_{i}",
                        )
                    if start > end:
                        jt_invalid_ranges.append(range_label)
                        continue
                    periods = list(pd.period_range(start=start, end=end, freq="M"))
                    values = [jt_counts.get(period) for period in periods]
                    months_with_data = sum(value is not None for value in values)
                    total = jt_count_sum(values)
                    jt_ranges.append({
                        "name": range_label,
                        "label": f"{jt_month_text(start)} – {jt_month_text(end)}",
                        "total": total,
                        "months": len(periods),
                        "observed": months_with_data,
                        "avg": (total / months_with_data) if months_with_data else None,
                        "periods": periods, "values": values,
                        "start": start, "end": end,
                    })

                if jt_invalid_ranges:
                    st.warning("Periode mulai harus sebelum atau sama dengan periode akhir pada: "
                               + ", ".join(jt_invalid_ranges) + ". Sesuaikan pilihan untuk menampilkan perbandingan.")
                else:
                    jt_range_names = [record["name"] for record in jt_ranges]
                    jt_reset_invalid_choice("jt_range_basis_v3", jt_range_names)
                    jt_range_basis_name = st.selectbox(
                        "Rentang acuan (basis)", jt_range_names, key="jt_range_basis_v3",
                    )
                    jt_range_basis = next(r for r in jt_ranges if r["name"] == jt_range_basis_name)
                    jt_multi_cards(jt_ranges, jt_range_basis_name)

                    jt_durations = {r["months"] for r in jt_ranges}
                    if len(jt_durations) > 1:
                        st.warning("Durasi rentang tidak sama. Selisih total kurang sebanding; "
                                   "gunakan rata-rata per bulan berdata untuk perbandingan yang dinormalisasi.")
                    jt_gaps = [r for r in jt_ranges if r["observed"] < r["months"]]
                    if jt_gaps:
                        st.info("Ada rentang dengan bulan tanpa data: " + ", ".join(
                            f'{r["name"]} ({r["observed"]}/{r["months"]} bulan)' for r in jt_gaps
                        ) + ". Bulan kosong tidak dianggap nol dan rata-rata hanya dihitung dari bulan berdata.")
                    overlap_pairs = [
                        f'{r1["name"]}–{r2["name"]}'
                        for i, r1 in enumerate(jt_ranges)
                        for r2 in jt_ranges[i+1:]
                        if r1["start"] <= r2["end"] and r2["start"] <= r1["end"]
                    ]
                    if overlap_pairs:
                        st.info("Rentang saling tumpang tindih: " + ", ".join(overlap_pairs[:10])
                                + (" dan lainnya." if len(overlap_pairs) > 10 else ".")
                                + " Bulan tumpang tindih muncul di masing-masing rentang.")

                    jtr_m1, jtr_m2, jtr_m3, jtr_m4 = st.columns(4)
                    jtr_m1.metric("Jumlah Rentang", str(len(jt_ranges)))
                    jtr_m2.metric("Bulan Acuan", f'{jt_range_basis["months"]} bulan')
                    jtr_m3.metric("Data Bulan Acuan", f'{jt_range_basis["observed"]}/{jt_range_basis["months"]}')
                    jtr_m4.metric("Rata-rata Acuan / Bulan", (
                        f'{jt_range_basis["avg"]:,.1f}' if jt_range_basis["avg"] is not None else "—"
                    ))

                    jt_relative_fig = jt_go.Figure()
                    jt_cum_fig = jt_go.Figure()
                    jt_detail_rows = []
                    for i, record in enumerate(jt_ranges):
                        jt_color = jt_color_at(i)
                        indices = list(range(1, len(record["periods"]) + 1))
                        labels = [jt_month_text(period) for period in record["periods"]]
                        jt_relative_fig.add_trace(jt_go.Scatter(
                            x=indices, y=record["values"], name=record["name"],
                            mode="lines+markers+text", line=dict(color=jt_color, width=3),
                            marker=dict(size=8), text=jt_text_labels(record["values"]),
                            textposition="top center", textfont=dict(size=10, color="#F8FCFF"),
                            customdata=labels,
                            hovertemplate="Bulan ke-%{x}<br>%{customdata}<br>%{y:,.0f} transaksi<extra></extra>",
                            connectgaps=False,
                        ))
                        running = 0
                        accumulated = []
                        for period, value, month_index in zip(record["periods"], record["values"], indices):
                            if value is None:
                                accumulated.append(None)
                            else:
                                running += int(value)
                                accumulated.append(running)
                            jt_detail_rows.append({
                                "Rentang": record["name"], "Label": record["label"],
                                "Bulan ke-": month_index, "Periode": jt_month_text(period),
                                "Jumlah Transaksi": value, "Akumulasi": accumulated[-1],
                            })
                        jt_cum_fig.add_trace(jt_go.Scatter(
                            x=indices, y=accumulated, name=record["name"],
                            mode="lines+markers+text", line=dict(color=jt_color, width=3),
                            marker=dict(size=7), text=jt_text_labels(accumulated),
                            textposition="top center", textfont=dict(size=10, color="#F8FCFF"), customdata=labels,
                            fill="tozeroy" if len(jt_ranges) <= 2 else None,
                            hovertemplate="%{customdata}<br>Akumulasi: %{y:,.0f}<extra></extra>",
                            connectgaps=False,
                        ))
                    jt_plot_style(jt_relative_fig,
                                  "Volume Transaksi • Posisi Bulan dalam Setiap Rentang", height=450)
                    jt_relative_fig.update_xaxes(title="Bulan ke-")
                    st.plotly_chart(jt_relative_fig, use_container_width=True,
                                    key="jt_range_relative_chart")

                    jt_plot_style(jt_cum_fig,
                                  "Akumulasi Volume Transaksi • Multi-Rentang", "Akumulasi transaksi", 410)
                    jt_cum_fig.update_xaxes(title="Bulan ke-")
                    st.plotly_chart(jt_cum_fig, use_container_width=True, key="jt_range_cum_chart")

                    jt_range_summary = []
                    for record in jt_ranges:
                        diff, growth = jt_delta_data(jt_range_basis["total"], record["total"])
                        avg_diff, avg_growth = jt_safe_percent_difference(jt_range_basis["avg"], record["avg"])
                        jt_range_summary.append({
                            "Rentang": record["name"], "Periode": record["label"],
                            "Status": "ACUAN" if record["name"] == jt_range_basis_name else "PEMBANDING",
                            "Durasi Kalender (bulan)": record["months"],
                            "Bulan dengan Data": record["observed"],
                            "Total Transaksi": record["total"],
                            "Rata-rata per Bulan Berdata": round(record["avg"], 2) if record["avg"] is not None else None,
                            "Selisih Total vs Acuan": diff,
                            "Growth Total vs Acuan (%)": round(growth, 2) if growth is not None else None,
                            "Selisih Rata-rata vs Acuan": round(avg_diff, 2) if avg_diff is not None else None,
                            "Growth Rata-rata vs Acuan (%)": (
                                round(avg_growth, 2) if avg_growth is not None else None
                            ),
                        })
                    jt_range_summary_df = pd.DataFrame(jt_range_summary)
                    st.markdown("<div class='jt-section-heading'>Matriks Executive Comparison • Semua Rentang</div>",
                                unsafe_allow_html=True)
                    st.dataframe(jt_range_summary_df, use_container_width=True, hide_index=True)

                    jt_max_span = max(r["months"] for r in jt_ranges)
                    jt_range_matrix_rows = []
                    for month_index in range(jt_max_span):
                        row = {"Bulan ke-": month_index + 1}
                        for record in jt_ranges:
                            name = record["name"]
                            row[f"Periode {name}"] = (
                                jt_month_text(record["periods"][month_index])
                                if month_index < record["months"] else None
                            )
                            row[f"Transaksi {name}"] = (
                                record["values"][month_index]
                                if month_index < record["months"] else None
                            )
                        jt_range_matrix_rows.append(row)
                    jt_range_matrix_df = pd.DataFrame(jt_range_matrix_rows)
                    st.markdown("<div class='jt-section-heading'>Matriks Bulan ke-Bulan Semua Rentang</div>",
                                unsafe_allow_html=True)
                    st.dataframe(jt_range_matrix_df, hide_index=True, use_container_width=True)
                    with st.expander("🔎 Detail panjang untuk audit seluruh rentang", expanded=False):
                        st.dataframe(pd.DataFrame(jt_detail_rows), hide_index=True, use_container_width=True)

                    jt_highest = max(jt_ranges, key=lambda record: record["total"])
                    jt_multi_note(
                        f"Dari {len(jt_ranges)} rentang, {jt_highest['name']} memiliki total terbesar "
                        f"({jt_format_int(jt_highest['total'])} transaksi). "
                        f"Acuan perbandingan: {jt_range_basis_name}.",
                        "Perhatikan durasi & coverage data tiap rentang; "
                        "bila tidak sama, pertumbuhan rata-rata per bulan lebih relevan daripada pertumbuhan total.",
                    )
                    jt_export_buttons(
                        jt_range_matrix_df, "Rentang_Periode_Multi", jt_range_summary,
                        extra_sheets={"Detail Semua Rentang": pd.DataFrame(jt_detail_rows),
                                      "Matriks Executive": jt_range_summary_df},
                    )

# ==========================================================
#            FITUR BARU: \U0001f4e5 DOWNLOAD POSTER (A4)
# ==========================================================

# ==========================================================
#                       SLA App
# ==========================================================
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont
import requests, io

# ==========================================================
#                       Helper Functions
# ==========================================================
def seconds_to_sla_format(seconds):
    """Konversi detik ke format SLA: 'Xd Yh Zm'"""
    if seconds is None:
        return "0d 0h 0m"
    days = int(seconds // 86400)
    hours = int((seconds % 86400) // 3600)
    minutes = int((seconds % 3600) // 60)
    return f"{days}d {hours}h {minutes}m"

# ==============================
# \U0001f449 Tambahan: simpan teks periode untuk Poster (global scope)
periode_info_text = f"Periode dari {start_periode} sampai {end_periode}"

# ==========================================================
# Poster A4 Generator (Gradient BG + Glassmorphism Card)
# ==========================================================
def generate_poster_A4(
    sla_text_dict, rata_proses_seconds, df_proses,
    image_url, periode_range_text,
    df_filtered, periode_col, selected_periode
):
    W, H = 2480, 3508

    # ---------- Gradient Background (biru \u2192 putih) ----------
    bg = Image.new("RGB", (W, H))
    draw_bg = ImageDraw.Draw(bg)
    for y in range(H):
        r = int(255 - (y / H) * 55)   # putih \u2192 biru lembut
        g = int(255 - (y / H) * 100)
        b = int(255 - (y / H) * 155)
        draw_bg.line([(0, y), (W, y)], fill=(r, g, b))

    draw = ImageDraw.Draw(bg)

    # ---------- Logo ASDP ----------
    try:
        logo_path = os.path.join(os.path.dirname(__file__), "asdp_logo.png")
        logo_img = Image.open(logo_path).convert("RGBA")
        scale = (W * 0.15) / logo_img.width
        logo_img = logo_img.resize((int(logo_img.width*scale), int(logo_img.height*scale)), Image.Resampling.LANCZOS)
        bg.paste(logo_img, (2000, 80), logo_img)
    except:
        pass

    # ---------- Logo Danantara ----------
    try:
        logo_path = os.path.join(os.path.dirname(__file__), "Danantara.png")
        logo_img = Image.open(logo_path).convert("RGBA")
        scale = (W * 0.2) / logo_img.width
        logo_img = logo_img.resize((int(logo_img.width*scale), int(logo_img.height*scale)), Image.Resampling.LANCZOS)
        bg.paste(logo_img, (80, 80), logo_img)
    except:
        pass

    # ---------- Logo Transformation (atas kiri bawah) ----------
    try:
        logo_path = os.path.join(os.path.dirname(__file__), "Transformation.png")
        logo_img = Image.open(logo_path).convert("RGBA")
        scale = (W * 0.2) / logo_img.width
        logo_img = logo_img.resize((int(logo_img.width*scale), int(logo_img.height*scale)), Image.Resampling.LANCZOS)
        bg.paste(logo_img, (80, 3000), logo_img)
    except:
        pass

    # ---------- Judul ----------
    title_text = "SLA DOKUMEN PENAGIHAN"
    try:
        font_title = ImageFont.truetype("Anton-Regular.ttf", 200)
    except:
        font_title = ImageFont.load_default()
    bbox_title = draw.textbbox((0, 0), title_text, font=font_title)
    title_w = bbox_title[2] - bbox_title[0]
    title_h = bbox_title[3] - bbox_title[1]
    title_y = int(H * 0.10)
    draw.text(((W - title_w) // 2, title_y), title_text, fill="black", font=font_title)

    # ---------- Periode ----------
    max_width = int(W * 0.8)
    font_size = 140
    try:
        font_periode = ImageFont.truetype("Anton-Regular.ttf", font_size)
    except:
        font_periode = ImageFont.load_default()
    while True:
        bbox_periode = draw.textbbox((0, 0), periode_range_text, font=font_periode)
        periode_w = bbox_periode[2] - bbox_periode[0]
        periode_h = bbox_periode[3] - bbox_periode[1]
        if periode_w <= max_width or font_size <= 40:
            break
        font_size -= 10
        try:
            font_periode = ImageFont.truetype("Anton-Regular.ttf", font_size)
        except:
            font_periode = ImageFont.load_default()
    periode_y = title_y + title_h + int(H * 0.03)
    draw.text(((W - periode_w) // 2, periode_y), periode_range_text, fill="black", font=font_periode)

    # ---------- Garis Separator ----------
    line_y = periode_y + periode_h + 30
    margin_x = 150
    draw.line((margin_x, line_y, W - margin_x, line_y), fill="black", width=12)

    # ---------- Grafik SLA Proses ----------
    chart_img = None
    try:
        fig, ax = plt.subplots(figsize=(10, 4))
        values_hari = [rata_proses_seconds[col] / 86400 for col in rata_proses_seconds.index]
        ax.bar(rata_proses_seconds.index, values_hari, color='#75c8ff')
        ax.set_title("Rata-rata SLA per Proses (hari)")
        ax.set_ylabel("Hari")
        ax.grid(axis='y', linestyle='--', alpha=0.7)
        buf = io.BytesIO()
        fig.savefig(buf, format="PNG", dpi=300, bbox_inches="tight", transparent=True)
        buf.seek(0); plt.close(fig)
        chart_img = Image.open(buf).convert("RGBA")
        max_chart_width = int(W * 0.65)
        scale = max_chart_width / chart_img.width
        chart_img = chart_img.resize(
            (int(chart_img.width * scale), int(chart_img.height * scale)),
            Image.Resampling.LANCZOS
        )
    except Exception as e:
        print("Gagal render chart:", e)

    # ---------- Render Tabel SLA ----------
    table_img = None
    try:
        fig, ax = plt.subplots(figsize=(5, 4))
        ax.axis('off')
        tbl = ax.table(
            cellText=df_proses.values,
            colLabels=df_proses.columns,
            rowLabels=df_proses.index,
            loc='center'
        )
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(12)
        tbl.scale(1.3, 1.3)
        tbl.auto_set_column_width([0, 1])
        buf = io.BytesIO()
        fig.savefig(buf, format="PNG", dpi=300, bbox_inches="tight", transparent=True)
        buf.seek(0); plt.close(fig)
        table_img = Image.open(buf).convert("RGBA")
        max_tbl_width = int(W * 0.30)
        scale = max_tbl_width / table_img.width
        table_img = table_img.resize(
            (int(table_img.width * scale), int(table_img.height * scale)),
            Image.Resampling.LANCZOS
        )
    except Exception as e:
        print("Gagal render tabel SLA:", e)

    # ---------- Glassmorphism Card ----------
    card_margin_x = 80
    card_top = line_y + 20
    content_height = max(chart_img.height if chart_img else 0, table_img.height if table_img else 0)
    card_bottom = card_top + content_height + 80
    card_box = (card_margin_x, card_top, W - card_margin_x, card_bottom)

    # Blur background dalam area card
    region = bg.crop(card_box).filter(ImageFilter.GaussianBlur(20))
    bg.paste(region, card_box)

    # Semi transparan overlay
    card_overlay = Image.new("RGBA", bg.size, (255, 255, 255, 0))
    overlay_draw = ImageDraw.Draw(card_overlay)
    overlay_draw.rounded_rectangle(
        card_box,
        radius=40,
        outline=(255, 255, 255, 200),
        width=4,
        fill=(255, 255, 255, 100)
    )
    bg = Image.alpha_composite(bg.convert("RGBA"), card_overlay)
    draw = ImageDraw.Draw(bg)

    if chart_img:
        pos_x = card_margin_x + 50
        pos_y = card_top + 40
        bg.paste(chart_img, (pos_x, pos_y), chart_img)
    if table_img:
        pos_x = W - table_img.width - card_margin_x - 50
        pos_y = card_top + 40
        bg.paste(table_img, (pos_x, pos_y), table_img)    # ---------- Kemudi + On Target ----------
    try:
        kemudi_path = os.path.join(os.path.dirname(__file__), "Kemudi.png")
        kemudi_img = Image.open(kemudi_path).convert("RGBA")
        target_width = int(W * 0.18)
        scale = target_width / kemudi_img.width
        kemudi_img = kemudi_img.resize((target_width, int(kemudi_img.height * scale)), Image.Resampling.LANCZOS)
        pos_x = W - card_margin_x - kemudi_img.width - 50
        pos_y = card_top + table_img.height + 30
        bg.paste(kemudi_img, (pos_x, pos_y), kemudi_img)
        font_target = ImageFont.truetype(os.path.join(os.path.dirname(__file__), "Anton-Regular.ttf"), 120)
        text = "ON TARGET"
        bbox = draw.textbbox((0, 0), text, font=font_target)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        text_x = pos_x + (kemudi_img.width - tw) // 2
        text_y = pos_y + kemudi_img.height + 1
        draw.text((text_x, text_y), text, font=font_target, fill=(0, 150, 0))
    except Exception as e:
        print("Gagal render Kemudi/On Target:", e)

    # ---------- Footer + Garis Tengah + Grafik & Tabel Jumlah Transaksi ----------
    try:
        footer_path = os.path.join(os.path.dirname(__file__), "Footer.png")
        footer_img = Image.open(footer_path).convert("RGBA")
        scale = W / footer_img.width
        footer_img = footer_img.resize((W, int(footer_img.height * scale)), Image.Resampling.LANCZOS)
        footer_y = H - footer_img.height

        # 1. Garis tengah
        overlay = Image.new("RGBA", bg.size, (255, 255, 255, 0))
        overlay_draw = ImageDraw.Draw(overlay)
        center_x = W // 2
        overlay_draw.line((center_x, card_bottom, center_x, H), fill="black", width=15)
        bg = Image.alpha_composite(bg, overlay)

        # 2. Grafik jumlah transaksi
        trans_img = None
        pos_y_trans = card_bottom + 50
        try:
            jumlah_transaksi = df_filtered.groupby(df_filtered[periode_col].astype(str)).size().reset_index(name='Jumlah')
            jumlah_transaksi = jumlah_transaksi.sort_values(
                by=periode_col,
                key=lambda x: pd.Categorical(x, categories=selected_periode, ordered=True)
            )
            fig_trans, ax_trans = plt.subplots(figsize=(8, 5))
            colors = plt.cm.viridis(range(len(jumlah_transaksi)))
            ax_trans.bar(jumlah_transaksi[periode_col], jumlah_transaksi['Jumlah'], color=colors)
            ax_trans.set_title("Jumlah Transaksi per Periode", fontsize=28, weight="bold")
            ax_trans.set_xlabel("Periode")
            ax_trans.set_ylabel("Jumlah")
            ax_trans.grid(axis='y', linestyle='--', alpha=0.6)
            for label in ax_trans.get_xticklabels():
                label.set_rotation(45)
                label.set_ha('right')
            buf = io.BytesIO()
            fig_trans.savefig(buf, format="PNG", dpi=300, bbox_inches="tight", transparent=True)
            buf.seek(0); plt.close(fig_trans)
            trans_img = Image.open(buf).convert("RGBA")
            max_width = int(W * 0.40)
            max_height = H - card_bottom - footer_img.height - 400
            scale = min(max_width / trans_img.width, max_height / trans_img.height)
            trans_img = trans_img.resize((int(trans_img.width * scale), int(trans_img.height * scale)), Image.Resampling.LANCZOS)
            pos_x = 150
            bg.paste(trans_img, (pos_x, pos_y_trans), trans_img)
        except Exception as e:
            print("\u26a0\ufe0f Gagal render grafik jumlah transaksi:", e)

        # 2b. Tabel jumlah transaksi (lebih keren, dinaikkan sedikit)
        try:
            jumlah_transaksi = df_filtered.groupby(df_filtered[periode_col].astype(str)).size().reset_index(name='Jumlah')
            jumlah_transaksi = jumlah_transaksi.sort_values(
                by=periode_col,
                key=lambda x: pd.Categorical(x, categories=selected_periode, ordered=True)
            )
            total_row = pd.DataFrame({periode_col: ["TOTAL"], "Jumlah": [jumlah_transaksi["Jumlah"].sum()]})
            jumlah_transaksi = pd.concat([jumlah_transaksi, total_row], ignore_index=True)

            fig_tbl, ax_tbl = plt.subplots(figsize=(6, 4))
            ax_tbl.axis("off")
            table = ax_tbl.table(
                cellText=jumlah_transaksi.values,
                colLabels=jumlah_transaksi.columns,
                loc="center",
                cellLoc="center"
            )
            table.auto_set_font_size(False)
            table.set_fontsize(16)
            table.scale(1.5, 1.5)

            # Header style
            for j in range(len(jumlah_transaksi.columns)):
                cell = table[(0, j)]
                cell.set_fontsize(18)
                cell.set_text_props(weight="bold", color="white")
                cell.set_facecolor("#1f77b4")

            # Row styling
            for i in range(1, len(jumlah_transaksi) + 1):
                for j in range(len(jumlah_transaksi.columns)):
                    cell = table[(i, j)]
                    if i % 2 == 0:
                        cell.set_facecolor("#f2f2f2")
                    else:
                        cell.set_facecolor("#ffffff")
                    if jumlah_transaksi.iloc[i-1, 0] == "TOTAL":
                        cell.set_text_props(weight="bold", color="darkred")
                        cell.set_facecolor("#e6e6e6")

            buf = io.BytesIO()
            fig_tbl.savefig(buf, format="PNG", dpi=300, bbox_inches="tight", transparent=True)
            buf.seek(0); plt.close(fig_tbl)
            tbl_img = Image.open(buf).convert("RGBA")
            max_width = int(W * 0.40)
            scale = max_width / tbl_img.width
            tbl_img = tbl_img.resize((int(tbl_img.width * scale), int(tbl_img.height * scale)), Image.Resampling.LANCZOS)
            pos_x = 150
            if trans_img:
                pos_y = pos_y_trans + trans_img.height + 20  # lebih dekat ke grafik
            else:
                pos_y = pos_y_trans
            bg.paste(tbl_img, (pos_x, pos_y), tbl_img)
        except Exception as e:
            print("\u26a0\ufe0f Gagal render tabel jumlah transaksi:", e)

        # 3. Footer
        bg.paste(footer_img, (0, footer_y), footer_img)

        # 4. Captain Ferizy
        ferizy_path = os.path.join(os.path.dirname(__file__), "Captain Ferizy.png")
        ferizy_img = Image.open(ferizy_path).convert("RGBA")
        scale = (footer_img.height * 2) / ferizy_img.height
        ferizy_img = ferizy_img.resize((int(ferizy_img.width * scale), int(ferizy_img.height * scale)), Image.Resampling.LANCZOS)
        pos_x = W - ferizy_img.width
        pos_y = H - ferizy_img.height
        bg.paste(ferizy_img, (pos_x, pos_y), ferizy_img)

        # 5. Transformation (depan footer, kiri bawah)
        Transformation_path = os.path.join(os.path.dirname(__file__), "Transformation.png")
        Transformation_img = Image.open(Transformation_path).convert("RGBA")
        scale = (footer_img.height * 0.35) / Transformation_img.height
        Transformation_img = Transformation_img.resize((int(Transformation_img.width * scale), int(Transformation_img.height * scale)), Image.Resampling.LANCZOS)
        pos_x = 0
        pos_y = H - Transformation_img.height - 40
        bg.paste(Transformation_img, (pos_x, pos_y), Transformation_img)

    except Exception as e:
        print("\u26a0\ufe0f Gagal render Footer/Ferizy/Transformation:", e)

    out = io.BytesIO()
    bg.save(out, format="PNG")
    out.seek(0)
    return out


# ---------- Poster Hi-Tech (tambahan; generate_poster_A4 di atas tetap ada) ----------
def generate_poster_hitech(rata_proses_seconds, periode_range_text, df_filtered, periode_col, selected_periode,
                           rng=None):
    """Poster bergaya Hi-Tech. Captain Ferizy berbeda setiap kali dibuat. Mengembalikan (bytes_png, info)."""
    import sla_poster_hitech as _ph

    assets_dir = os.path.dirname(os.path.abspath(__file__))
    cats = [str(p) for p in selected_periode]
    per = df_filtered[periode_col].astype(str)
    counts = per.value_counts().reindex(cats).fillna(0)

    def _f(v):
        try:
            v = float(v)
            return None if v != v else v
        except Exception:
            return None

    avg_keu = None
    if "KEUANGAN" in df_filtered.columns:
        avg_keu = _f(df_filtered["KEUANGAN"].mean() / 86400.0)
    try:
        kpi = load_kpi()
        kpi = float(kpi) if kpi not in (None, "") else None
    except Exception:
        kpi = None

    data = {
        "period_text": str(periode_range_text or "-"),
        "total_trx": int(len(df_filtered)),
        "avg_keu_days": avg_keu,
        "kpi_days": kpi,
        "proc": {
            "names": [str(i) for i in rata_proses_seconds.index],
            "days": [_f(v / 86400.0) for v in rata_proses_seconds.values],
        },
        "trx": {"periods": cats, "counts": [int(v) for v in counts.values]},
    }
    return _ph.build_poster(data, assets_dir, rng)


# =========================================
# [ADD] Konfigurasi file khusus Nilai Transaksi
# =========================================
NILAI_DATA_PATH = os.path.join("data", "nilai_transaksi.xlsx")
NILAI_GITHUB_PATH = "data/nilai_transaksi.xlsx"  # bisa ubah kalau mau folder lain


def download_nilai_xlsx_from_github() -> bytes | None:
    """Ambil file nilai_transaksi.xlsx dari GitHub (kalau ada secrets)."""
    if not (GITHUB_TOKEN and GITHUB_REPO):
        return None
    info = github_get_file_info(NILAI_GITHUB_PATH)
    if not info or "content" not in info:
        return None
    try:
        return base64.b64decode(info["content"].encode())
    except Exception:
        return None


def upload_nilai_xlsx_to_github(file_bytes: bytes, message="Update Nilai Transaksi (via tab Nilai)") -> dict | None:
    """Upload/overwrite file nilai_transaksi.xlsx ke GitHub."""
    return upload_file_to_github(file_bytes, path=NILAI_GITHUB_PATH, message=message)


@st.cache_data(show_spinner=False)
def _read_nilai_excel_bytes(xlsx_bytes: bytes) -> pd.DataFrame:
    """Read excel dari bytes (cache)."""
    return pd.read_excel(BytesIO(xlsx_bytes))


@st.cache_data(show_spinner=False)
def _read_nilai_excel_path(path: str, size: int, mtime: float) -> pd.DataFrame:
    """Read excel dari path (cache)."""
    return pd.read_excel(path)


def load_nilai_df() -> pd.DataFrame | None:
    """Load data nilai: GitHub -> lokal -> None."""
    # 1) GitHub
    content = download_nilai_xlsx_from_github()
    if content:
        try:
            return _read_nilai_excel_bytes(content)
        except Exception:
            pass

    # 2) Lokal
    if os.path.exists(NILAI_DATA_PATH):
        try:
            stat = os.stat(NILAI_DATA_PATH)
            return _read_nilai_excel_path(NILAI_DATA_PATH, stat.st_size, stat.st_mtime)
        except Exception:
            return None

    return None


def _parse_rupiah_series(s: pd.Series) -> pd.Series:
    """
    Parse kolom NILAI dari:
    - angka
    - '192.250.000' / 'Rp 192.250.000'
    Menjadi float.
    """
    num = pd.to_numeric(s, errors="coerce")
    if num.notna().mean() >= 0.7:
        return num

    def one(v):
        if v is None:
            return float("nan")
        txt = str(v).strip()
        if txt == "" or txt.lower() in {"nan", "none", "-", "null"}:
            return float("nan")
        txt = txt.upper().replace("RP", "").replace("RUPIAH", "").strip()
        txt = re.sub(r"\s+", "", txt)
        # format Indonesia: 192.250.000 -> remove dots
        txt = txt.replace(".", "")
        # kalau ada koma sebagai desimal (jarang untuk rupiah), ubah ke titik
        txt = txt.replace(",", ".")
        return pd.to_numeric(txt, errors="coerce")

    return s.apply(one)


def _detect_col(df: pd.DataFrame, keywords: list[str]) -> str | None:
    cols = list(df.columns)
    for c in cols:
        cu = re.sub(r"\s+", " ", str(c).strip().upper())
        if all(k in cu for k in keywords):
            return c
    for c in cols:
        cu = re.sub(r"\s+", " ", str(c).strip().upper())
        if any(k in cu for k in keywords):
            return c
    return None


# =========================================
# [ADD] TAB NILAI TRANSAKSI (upload hanya di tab ini)
# =========================================
# ==============================
# TAB NILAI TRANSAKSI (FULL)
# ==============================
# ==============================
# TAB NILAI TRANSAKSI (FULL + SAVE BUCKET + FILTER PERIODE)
# ==============================
# ==============================
# TAB NILAI TRANSAKSI (EXEC DASH + COMPARE YEAR + FAST)
# ==============================
# ==============================
# FULL TAB NILAI TRANSAKSI (WOW + FAST + YOY BUCKETS DYNAMIC)
# ==============================
if (not _SLA_LAZY_TABS) or bool(getattr(tab_nilai, "open", False)):
    with tab_nilai:
        import os
        import re
        import json
        import math
        import base64
        from io import BytesIO
        from typing import Optional, List, Dict

        import pandas as pd
        import matplotlib.pyplot as plt
        import streamlit as st

        # =========================
        # CONFIG
        # =========================
        DATA_PATH = "data/nilai_transaksi.xlsx"
        DATA_GITHUB_PATH = "data/nilai_transaksi.xlsx"
        BUCKET_PATH = "data/nilai_bucket.json"
        BUCKET_GITHUB_PATH = "data/nilai_bucket.json"

        os.makedirs("data", exist_ok=True)

        st.subheader("\U0001f4b0 Nilai Transaksi \u2014 Direksi Dashboard")

        # =========================
        # FORMATTERS
        # =========================
        def fmt_int(n: float | int) -> str:
            try:
                return f"{int(n):,}".replace(",", ".")
            except Exception:
                return "-"

        def fmt_rp(x: float) -> str:
            if x is None or (isinstance(x, float) and math.isnan(x)):
                return "-"
            return "Rp " + f"{x:,.0f}".replace(",", ".")

        def fmt_pct(x: float) -> str:
            if x is None or (isinstance(x, float) and math.isnan(x)):
                return "-"
            return f"{x:.1f}%".replace(".", ",")

        def pct_delta(curr: float, prev: Optional[float]) -> Optional[str]:
            if prev is None or prev == 0 or (isinstance(prev, float) and math.isnan(prev)):
                return None
            p = (curr - prev) / prev * 100.0
            sign = "+" if p >= 0 else ""
            return f"{sign}{p:.1f}%".replace(".", ",")

        # =========================
        # GITHUB HELPERS (expects existing functions)
        # github_get_file_info(path)
        # upload_file_to_github(content_bytes, path=..., message=...)
        # =========================
        def github_get_bytes(path: str) -> Optional[bytes]:
            if not (GITHUB_TOKEN and GITHUB_REPO):
                return None
            try:
                info = github_get_file_info(path)
                if not info or "content" not in info:
                    return None
                return base64.b64decode(info["content"].encode())
            except Exception:
                return None

        def github_put_bytes(path: str, content: bytes, message: str) -> bool:
            if not (GITHUB_TOKEN and GITHUB_REPO):
                return False
            try:
                res = upload_file_to_github(content, path=path, message=message)
                return bool(res)
            except Exception:
                return False

        # =========================
        # FAST IO
        # =========================
        @st.cache_data(show_spinner=False)
        def read_excel_cached(path: str, size: int, mtime: float) -> pd.DataFrame:
            return pd.read_excel(path)

        @st.cache_data(show_spinner=False)
        def read_excel_bytes(b: bytes) -> pd.DataFrame:
            return pd.read_excel(BytesIO(b))

        def load_local_df() -> Optional[pd.DataFrame]:
            if not os.path.exists(DATA_PATH):
                return None
            try:
                stat = os.stat(DATA_PATH)
                return read_excel_cached(DATA_PATH, stat.st_size, stat.st_mtime)
            except Exception:
                return None

        # =========================
        # COLUMN DETECT + PARSING
        # =========================
        def detect_col(df: pd.DataFrame, keywords: List[str]) -> Optional[str]:
            cols = list(df.columns)
            for c in cols:
                cu = re.sub(r"\s+", " ", str(c).strip().upper())
                if all(k in cu for k in keywords):
                    return c
            for c in cols:
                cu = re.sub(r"\s+", " ", str(c).strip().upper())
                if any(k in cu for k in keywords):
                    return c
            return None

        def parse_rupiah_vectorized(s: pd.Series) -> pd.Series:
            num = pd.to_numeric(s, errors="coerce")
            if num.notna().mean() >= 0.7:
                return num
            txt = s.astype(str).str.upper().str.strip()
            txt = txt.replace({"NAN": "", "NONE": "", "NULL": "", "-": ""})
            txt = txt.str.replace("RUPIAH", "", regex=False)
            txt = txt.str.replace("RP", "", regex=False)
            txt = txt.str.replace(r"\s+", "", regex=True)
            txt = txt.str.replace(".", "", regex=False)
            txt = txt.str.replace(",", "", regex=False)
            txt = txt.str.replace(r"[^0-9\-]", "", regex=True)
            return pd.to_numeric(txt, errors="coerce")

        def extract_year(period_s: pd.Series) -> pd.Series:
            s = period_s.astype(str).str.strip()
            dt = pd.to_datetime(s, errors="coerce", dayfirst=True)
            year = dt.dt.year
            mask = year.isna()
            if mask.any():
                extracted = s[mask].str.extract(r"(\d{4})", expand=False)
                year.loc[mask] = pd.to_numeric(extracted, errors="coerce")
            return year

        @st.cache_data(show_spinner=False)
        def preprocess(df: pd.DataFrame, col_periode: str, col_nilai: str) -> pd.DataFrame:
            out = df.copy()
            out["__YEAR__"] = extract_year(out[col_periode])
            out["__NILAI_NUM__"] = parse_rupiah_vectorized(out[col_nilai])
            out = out.dropna(subset=["__YEAR__", "__NILAI_NUM__"]).copy()
            out["__YEAR__"] = out["__YEAR__"].astype(int)
            return out

        # =========================
        # BUCKETS (dynamic thresholds)
        # thresholds: [t1,t2,...] => 0\u2013t1, t1\u2013t2, ..., >tN
        # =========================
        def build_edges(thresholds: List[float]) -> List[float]:
            t = [float(x) for x in thresholds if x is not None and not math.isnan(float(x))]
            t = sorted(set([x for x in t if x > 0]))
            return [0.0] + t + [float("inf")]

        def build_labels(edges: List[float]) -> List[str]:
            labs: List[str] = []
            for i in range(len(edges) - 1):
                lo, hi = edges[i], edges[i + 1]
                if math.isinf(hi):
                    labs.append(f"> {lo:,.0f}".replace(",", "."))
                else:
                    labs.append(f"{lo:,.0f} \u2013 {hi:,.0f}".replace(",", "."))
            return labs

        def load_bucket_cfg() -> Dict:
            default = {"mode": "dynamic", "thresholds": [10e6, 50e6, 500e6]}
            if os.path.exists(BUCKET_PATH):
                try:
                    with open(BUCKET_PATH, "r", encoding="utf-8") as f:
                        cfg = json.load(f)
                        if isinstance(cfg, dict) and isinstance(cfg.get("thresholds"), list):
                            return cfg
                except Exception:
                    pass
            b = github_get_bytes(BUCKET_GITHUB_PATH)
            if b:
                try:
                    cfg = json.loads(b.decode("utf-8"))
                    if isinstance(cfg, dict) and isinstance(cfg.get("thresholds"), list):
                        with open(BUCKET_PATH, "w", encoding="utf-8") as f:
                            json.dump(cfg, f, ensure_ascii=False, indent=2)
                        return cfg
                except Exception:
                    pass
            return default

        def save_bucket_cfg(thresholds: List[float]) -> None:
            thresholds = sorted(set([float(x) for x in thresholds if x is not None and float(x) > 0]))
            edges = build_edges(thresholds)
            payload = {
                "mode": "dynamic",
                "thresholds": thresholds,
                "edges": [("inf" if math.isinf(x) else x) for x in edges],
                "labels": build_labels(edges),
            }
            with open(BUCKET_PATH, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            if GITHUB_TOKEN and GITHUB_REPO:
                github_put_bytes(
                    BUCKET_GITHUB_PATH,
                    json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"),
                    "Update Nilai Buckets (dynamic)",
                )

        # =========================
        # ADMIN UPLOAD + MANUAL SYNC
        # =========================
        left, right = st.columns([2, 1])
        with left:
            with st.expander("\U0001f4e4 Upload Data Nilai Transaksi (Admin Only)", expanded=is_admin):
                if not is_admin:
                    st.info("Hanya admin yang dapat upload.")
                    uploaded = None
                else:
                    uploaded = st.file_uploader("Upload Excel (.xlsx)", type=["xlsx"], key="nilai_upload_rewrite_v1")
                if is_admin and uploaded is not None:
                    b = uploaded.getvalue()
                    try:
                        df_now = read_excel_bytes(b)
                        st.session_state["nilai_raw_df"] = df_now
                        st.success(f"\u2705 Upload terbaca: {fmt_int(len(df_now))} baris")
                        st.dataframe(df_now.head(20), use_container_width=True)
                    except Exception as e:
                        st.error(f"Gagal baca Excel: {e}")
                        st.stop()

                    with open(DATA_PATH, "wb") as f:
                        f.write(b)

                    if GITHUB_TOKEN and GITHUB_REPO:
                        with st.spinner("Sync ke GitHub..."):
                            ok = github_put_bytes(DATA_GITHUB_PATH, b, "Update Nilai Transaksi (tab Nilai)")
                        if ok:
                            st.success("\u2705 Tersimpan lokal & tersinkron ke GitHub.")
                        else:
                            st.warning("\u26a0\ufe0f Tersimpan lokal, tapi gagal upload ke GitHub.")
                    else:
                        st.success("\u2705 Tersimpan lokal (GitHub tidak dikonfigurasi).")

                    st.cache_data.clear()
                    st.rerun()

        with right:
            st.caption("\u26a1 Fast mode: load local-first. GitHub sync manual.")
            if is_admin and (GITHUB_TOKEN and GITHUB_REPO):
                if st.button("\U0001f504 Sync dari GitHub", key="nilai_sync_rewrite_v1"):
                    with st.spinner("Mengambil file dari GitHub..."):
                        xlsx = github_get_bytes(DATA_GITHUB_PATH)
                        cfgb = github_get_bytes(BUCKET_GITHUB_PATH)

                    if xlsx:
                        df_now = read_excel_bytes(xlsx)
                        st.session_state["nilai_raw_df"] = df_now
                        with open(DATA_PATH, "wb") as f:
                            f.write(xlsx)

                    if cfgb:
                        try:
                            cfg = json.loads(cfgb.decode("utf-8"))
                            with open(BUCKET_PATH, "w", encoding="utf-8") as f:
                                json.dump(cfg, f, ensure_ascii=False, indent=2)
                        except Exception:
                            pass

                    st.cache_data.clear()
                    st.success("\u2705 Sync selesai.")
                    st.rerun()

        # =========================
        # LOAD DATA (SESSION -> LOCAL)
        # =========================
        df_raw = st.session_state.get("nilai_raw_df")
        if df_raw is None:
            df_raw = load_local_df()
        if df_raw is None or df_raw.empty:
            st.warning("Belum ada data Nilai Transaksi. Admin silakan upload di atas.")
            st.stop()

        st.caption(f"Loaded: {fmt_int(len(df_raw))} baris")

        # =========================
        # MAPPING KOLOM
        # =========================
        cols = list(df_raw.columns)
        auto_periode = detect_col(df_raw, ["PERIODE"]) or detect_col(df_raw, ["PERIOD"]) or cols[0]
        auto_nilai = (
            detect_col(df_raw, ["NILAI"])
            or detect_col(df_raw, ["AMOUNT"])
            or detect_col(df_raw, ["VALUE"])
            or detect_col(df_raw, ["NOMINAL"])
            or cols[0]
        )
        auto_vendor = detect_col(df_raw, ["VENDOR"]) or detect_col(df_raw, ["NAMA", "VENDOR"])
        auto_jenis = detect_col(df_raw, ["JENIS", "TRANSAKSI"]) or detect_col(df_raw, ["TRANSAKSI"])

        with st.expander("\u2699\ufe0f Mapping Kolom", expanded=False):
            col_periode = st.selectbox("Kolom PERIODE", cols, index=cols.index(auto_periode), key="map_periode_rewrite_v1")
            col_nilai = st.selectbox("Kolom NILAI", cols, index=cols.index(auto_nilai), key="map_nilai_rewrite_v1")
            col_vendor = st.selectbox(
                "Kolom VENDOR (opsional)",
                ["(none)"] + cols,
                index=(["(none)"] + cols).index(auto_vendor) if auto_vendor in cols else 0,
                key="map_vendor_rewrite_v1",
            )
            col_jenis = st.selectbox(
                "Kolom JENIS TRANSAKSI (opsional)",
                ["(none)"] + cols,
                index=(["(none)"] + cols).index(auto_jenis) if auto_jenis in cols else 0,
                key="map_jenis_rewrite_v1",
            )

        # =========================
        # PREPROCESS (CACHED)
        # =========================
        df = preprocess(df_raw, col_periode=col_periode, col_nilai=col_nilai)
        if df.empty:
            st.error("Tidak ada data valid setelah parsing YEAR/NILAI. Cek mapping & format data.")
            st.dataframe(df_raw.head(30), use_container_width=True)
            st.stop()

        years_all = sorted(df["__YEAR__"].unique().tolist())

        # =========================
        # GLOBAL FILTERS (apply to all)
        # =========================
        st.markdown("### \U0001f50e Filter Global (berlaku untuk semua tab)")
        gf1, gf2 = st.columns([1.2, 2.0])

        with gf1:
            years_global = st.multiselect(
                "Tahun",
                options=years_all,
                default=years_all[-3:] if len(years_all) >= 3 else years_all,
                key="global_years_rewrite_v1",
            )
        if not years_global:
            st.warning("Pilih minimal 1 tahun.")
            st.stop()

        df_global = df[df["__YEAR__"].isin([int(y) for y in years_global])].copy()

        with gf2:
            if col_jenis != "(none)" and col_jenis in df_global.columns:
                jenis_opts = sorted(df_global[col_jenis].dropna().astype(str).unique().tolist())
                jenis_selected = st.multiselect(
                    "Jenis Transaksi (multi)",
                    options=jenis_opts,
                    default=jenis_opts,
                    key="global_jenis_rewrite_v1",
                )
                if not jenis_selected:
                    st.warning("Pilih minimal 1 jenis transaksi.")
                    st.stop()
                df_global = df_global[df_global[col_jenis].astype(str).isin(jenis_selected)].copy()
            else:
                jenis_selected = None
                st.caption("Filter jenis transaksi nonaktif (mapping jenis belum dipilih).")

        if df_global.empty:
            st.warning("Tidak ada data untuk kombinasi filter global.")
            st.stop()

        # =========================
        # SUB-TABS
        # =========================
        tab_nilai_exec, tab_nilai_yoy, tab_nilai_vendor = st.tabs(
            ["\U0001f3c1 Executive Summary", "\U0001f4ca YoY Buckets & Analysis", "\U0001f3f7\ufe0f Vendor & Drilldown"]
        )

        # =====================================================
        # TAB 1: EXECUTIVE SUMMARY (Bucket multi OR Custom Range multi)
        # =====================================================
        with tab_nilai_exec:
            st.markdown("### \U0001f3af Executive Snapshot")

            cfg0 = load_bucket_cfg()
            thresholds0 = cfg0.get("thresholds", [10e6, 50e6, 500e6])
            edges0 = build_edges(thresholds0)
            labs0 = build_labels(edges0)

            dfx = df_global.copy()
            dfx["Bucket"] = pd.cut(dfx["__NILAI_NUM__"], bins=edges0, labels=labs0, right=False, include_lowest=True)

            c1, c2, c3 = st.columns([1.6, 1.6, 1.2])
            with c1:
                focus_mode = st.radio(
                    "Mode sorot",
                    options=["Bucket", "Custom Range (Rp)"],
                    horizontal=True,
                    key="exec_focus_mode_rewrite_v1",
                )
            with c2:
                quick_focus = st.selectbox(
                    "Quick focus",
                    options=["(none)", ">= 100 juta", ">= 250 juta", ">= 500 juta", ">= 1 Miliar"],
                    index=0,
                    key="exec_quick_focus_rewrite_v1",
                )
            with c3:
                show_insight = st.toggle("Insight otomatis", value=True, key="exec_insight_rewrite_v1")

            # ---- custom range multi helpers
            def _ensure_ranges_session(key: str, defaults: list[dict]) -> None:
                if key not in st.session_state:
                    st.session_state[key] = defaults

            def _clamp_nonneg(x: float) -> float:
                try:
                    return max(0.0, float(x))
                except Exception:
                    return 0.0

            focus_df = dfx.copy()
            focus_title = ""

            if focus_mode == "Bucket":
                focus_buckets = st.multiselect(
                    "Sorot bucket (multi)",
                    options=labs0,
                    default=[labs0[min(2, len(labs0) - 1)]],
                    key="exec_focus_buckets_rewrite_v1",
                )
                if not focus_buckets:
                    st.warning("Pilih minimal 1 bucket untuk sorotan.")
                    st.stop()
                focus_df = dfx[dfx["Bucket"].astype(str).isin([str(x) for x in focus_buckets])].copy()
                focus_title = " + ".join([str(x) for x in focus_buckets])

            else:
                st.markdown("#### \U0001f39a\ufe0f Sorot Range Custom (multi)")
                st.caption("Isi min\u2013max sendiri. Jika max \u221e \u2192 tanpa batas atas.")

                _default_ranges = [
                    {"min": 0.0, "max": 10_000_000.0},
                    {"min": 10_000_000.0, "max": 50_000_000.0},
                    {"min": 50_000_000.0, "max": 500_000_000.0},
                    {"min": 500_000_000.0, "max": None},
                ]
                _ensure_ranges_session("exec_custom_ranges_rewrite_v1", _default_ranges)

                r1, r2, r3 = st.columns([1, 1, 2])
                with r1:
                    if st.button("\u2795 Tambah range", key="exec_add_range_rewrite_v1"):
                        st.session_state["exec_custom_ranges_rewrite_v1"].append({"min": 0.0, "max": None})
                with r2:
                    if st.button("\u2796 Hapus terakhir", key="exec_del_range_rewrite_v1"):
                        if st.session_state["exec_custom_ranges_rewrite_v1"]:
                            st.session_state["exec_custom_ranges_rewrite_v1"] = st.session_state["exec_custom_ranges_rewrite_v1"][:-1]
                with r3:
                    if quick_focus != "(none)":
                        if quick_focus == ">= 100 juta":
                            st.session_state["exec_custom_ranges_rewrite_v1"] = [{"min": 100_000_000.0, "max": None}]
                        elif quick_focus == ">= 250 juta":
                            st.session_state["exec_custom_ranges_rewrite_v1"] = [{"min": 250_000_000.0, "max": None}]
                        elif quick_focus == ">= 500 juta":
                            st.session_state["exec_custom_ranges_rewrite_v1"] = [{"min": 500_000_000.0, "max": None}]
                        elif quick_focus == ">= 1 Miliar":
                            st.session_state["exec_custom_ranges_rewrite_v1"] = [{"min": 1_000_000_000.0, "max": None}]

                ranges_ui: list[dict] = []
                for i, rr in enumerate(st.session_state["exec_custom_ranges_rewrite_v1"], start=1):
                    cmin, cmax, cen = st.columns([1, 1, 1.1])
                    with cmin:
                        vmin = st.number_input(
                            f"Range {i} \u2014 Min (Rp)",
                            min_value=0.0,
                            value=float(rr.get("min") or 0.0),
                            step=1e6,
                            key=f"exec_rmin_rewrite_{i}_v1",
                        )
                    with cmax:
                        inf = st.checkbox("\u221e (tanpa max)", value=(rr.get("max") is None), key=f"exec_rinf_rewrite_{i}_v1")
                        if inf:
                            vmax = None
                        else:
                            vmax = st.number_input(
                                f"Range {i} \u2014 Max (Rp)",
                                min_value=0.0,
                                value=float(rr.get("max") or 0.0),
                                step=1e6,
                                key=f"exec_rmax_rewrite_{i}_v1",
                            )
                    with cen:
                        enabled = st.checkbox("Aktif", value=True, key=f"exec_ren_rewrite_{i}_v1")

                    ranges_ui.append(
                        {"min": _clamp_nonneg(vmin), "max": None if vmax is None else _clamp_nonneg(vmax), "enabled": bool(enabled)}
                    )

                ranges_active = []
                for rr in ranges_ui:
                    if not rr["enabled"]:
                        continue
                    lo = float(rr["min"])
                    hi = rr["max"]
                    if hi is not None and hi < lo:
                        lo, hi = hi, lo
                    ranges_active.append({"min": lo, "max": hi})

                if not ranges_active:
                    st.warning("Aktifkan minimal 1 range.")
                    st.stop()

                mask = pd.Series(False, index=focus_df.index)
                for rr in ranges_active:
                    lo, hi = rr["min"], rr["max"]
                    if hi is None:
                        mask = mask | (focus_df["__NILAI_NUM__"] >= lo)
                    else:
                        mask = mask | ((focus_df["__NILAI_NUM__"] >= lo) & (focus_df["__NILAI_NUM__"] <= hi))

                focus_df = focus_df[mask].copy()

                parts = []
                for rr in ranges_active:
                    lo, hi = rr["min"], rr["max"]
                    if hi is None:
                        parts.append(f">= {fmt_rp(lo)}")
                    else:
                        parts.append(f"{fmt_rp(lo)} \u2014 {fmt_rp(hi)}")
                focus_title = " + ".join(parts)

            st.markdown(f"**Sorotan aktif:** {focus_title}")

            # ---- overall KPI YoY (All)
            overall = (
                dfx.groupby("__YEAR__")["__NILAI_NUM__"]
                .agg(Transaksi="size", Total="sum", Rata2="mean")
                .reset_index()
                .rename(columns={"__YEAR__": "Tahun"})
                .sort_values("Tahun")
            )
            last_year = int(overall["Tahun"].max())
            prev_year = int(sorted(overall["Tahun"].unique())[-2]) if len(overall["Tahun"].unique()) >= 2 else None
            ov = overall.set_index("Tahun")

            cur_tx = float(ov.loc[last_year, "Transaksi"])
            cur_total = float(ov.loc[last_year, "Total"])
            cur_avg = float(ov.loc[last_year, "Rata2"])

            prev_tx = float(ov.loc[prev_year, "Transaksi"]) if (prev_year in ov.index) else None
            prev_total = float(ov.loc[prev_year, "Total"]) if (prev_year in ov.index) else None
            prev_avg = float(ov.loc[prev_year, "Rata2"]) if (prev_year in ov.index) else None

            st.markdown("#### \U0001f9fe KPI Utama (All Transactions)")
            k1, k2, k3 = st.columns(3)
            k1.metric(f"Jumlah Transaksi ({last_year})", fmt_int(cur_tx), delta=pct_delta(cur_tx, prev_tx))
            k2.metric(f"Total Nilai ({last_year})", fmt_rp(cur_total), delta=pct_delta(cur_total, prev_total))
            k3.metric(f"Rata-rata ({last_year})", fmt_rp(cur_avg), delta=pct_delta(cur_avg, prev_avg))

            st.markdown(f"#### \U0001f525 KPI Sorotan: **{focus_title}**")
            if focus_df.empty:
                st.info("Tidak ada data pada sorotan untuk filter global saat ini.")
            else:
                focus_kpi = (
                    focus_df.groupby("__YEAR__")["__NILAI_NUM__"]
                    .agg(Transaksi="size", Total="sum", Rata2="mean")
                    .reset_index()
                    .rename(columns={"__YEAR__": "Tahun"})
                    .sort_values("Tahun")
                )
                fk = focus_kpi.set_index("Tahun")

                cur_f_tx = float(fk.loc[last_year, "Transaksi"]) if (last_year in fk.index) else 0.0
                cur_f_total = float(fk.loc[last_year, "Total"]) if (last_year in fk.index) else 0.0
                cur_f_avg = float(fk.loc[last_year, "Rata2"]) if (last_year in fk.index) else float("nan")

                prev_f_tx = float(fk.loc[prev_year, "Transaksi"]) if (prev_year in fk.index) else None
                prev_f_total = float(fk.loc[prev_year, "Total"]) if (prev_year in fk.index) else None
                prev_f_avg = float(fk.loc[prev_year, "Rata2"]) if (prev_year in fk.index) else None

                b1, b2, b3, b4 = st.columns(4)
                b1.metric("Transaksi (sorotan)", fmt_int(cur_f_tx), delta=pct_delta(cur_f_tx, prev_f_tx))
                b2.metric("Total Nilai (sorotan)", fmt_rp(cur_f_total), delta=pct_delta(cur_f_total, prev_f_total))
                b3.metric("Rata-rata (sorotan)", fmt_rp(cur_f_avg) if not pd.isna(cur_f_avg) else "-", delta=pct_delta(cur_f_avg, prev_f_avg))
                b4.metric("% share transaksi", fmt_pct((cur_f_tx / cur_tx * 100.0) if cur_tx else float("nan")))

                with st.expander("\U0001f4cb Tabel KPI Sorotan (YoY)", expanded=False):
                    show_focus = focus_kpi.copy()
                    show_focus["Total"] = show_focus["Total"].apply(lambda x: fmt_rp(float(x)))
                    show_focus["Rata2"] = show_focus["Rata2"].apply(lambda x: fmt_rp(float(x)) if not pd.isna(x) else "-")
                    st.dataframe(show_focus, use_container_width=True)

            st.markdown("#### \U0001f4c8 Tren YoY")
            fig1, ax1 = plt.subplots(figsize=(10, 4))
            ax1.plot(overall["Tahun"].astype(str), overall["Total"], marker="o")
            ax1.set_title("Total Nilai per Tahun")
            ax1.set_xlabel("Tahun")
            ax1.set_ylabel("Total Nilai (Rp)")
            ax1.grid(axis="y", linestyle="--", alpha=0.35)
            st.pyplot(fig1)

            fig2, ax2 = plt.subplots(figsize=(10, 4))
            ax2.bar(overall["Tahun"].astype(str), overall["Transaksi"])
            ax2.set_title("Jumlah Transaksi per Tahun")
            ax2.set_xlabel("Tahun")
            ax2.set_ylabel("Jumlah")
            ax2.grid(axis="y", linestyle="--", alpha=0.35)
            st.pyplot(fig2)

            if show_insight and len(overall) >= 2:
                st.markdown("#### \U0001f9e0 Insight Otomatis")
                top_year = overall.sort_values("Total", ascending=False).iloc[0]
                st.write(
                    f"- Tahun tertinggi (Total Nilai): **{int(top_year['Tahun'])}** ({fmt_rp(float(top_year['Total']))}).\n"
                    f"- Tahun terakhir **{last_year}**: Total {pct_delta(cur_total, prev_total) or 'n/a'} | Qty {pct_delta(cur_tx, prev_tx) or 'n/a'}."
                )

            with st.expander("\U0001f4cb Tabel KPI YoY (All)", expanded=False):
                show_overall = overall.copy()
                show_overall["Total"] = show_overall["Total"].apply(lambda x: fmt_rp(float(x)))
                show_overall["Rata2"] = show_overall["Rata2"].apply(lambda x: fmt_rp(float(x)))
                st.dataframe(show_overall, use_container_width=True)

        # =====================================================
        # TAB 2: YOY BUCKETS & ANALYSIS (uses global filters too)
        # =====================================================
        with tab_nilai_yoy:
            st.markdown("### \U0001f4ca Analisis YoY per Range Nilai (Custom)")

            cfg = load_bucket_cfg()
            base_thresholds = cfg.get("thresholds", [10e6, 50e6, 500e6])

            if "dyn_thresholds_yoy_rewrite_v1" not in st.session_state:
                st.session_state["dyn_thresholds_yoy_rewrite_v1"] = [float(x) for x in base_thresholds]

            with st.expander("\U0001f9e9 Editor Range (Tambah/Kurangi) + Simpan", expanded=True):
                st.caption("Threshold membentuk bucket: 0\u2013t1, t1\u2013t2, ..., >tN.")

                a1, a2, a3, a4 = st.columns([1, 1, 1.2, 1.8])
                if a1.button("\u2795 Tambah threshold", key="yoy_add_thr_rewrite_v1"):
                    last = st.session_state["dyn_thresholds_yoy_rewrite_v1"][-1] if st.session_state["dyn_thresholds_yoy_rewrite_v1"] else 10e6
                    st.session_state["dyn_thresholds_yoy_rewrite_v1"].append(float(last * 2))

                if a2.button("\u2796 Hapus terakhir", key="yoy_del_thr_rewrite_v1"):
                    if st.session_state["dyn_thresholds_yoy_rewrite_v1"]:
                        st.session_state["dyn_thresholds_yoy_rewrite_v1"] = st.session_state["dyn_thresholds_yoy_rewrite_v1"][:-1]

                if a3.button("\u21a9 Reset default", key="yoy_reset_thr_rewrite_v1"):
                    st.session_state["dyn_thresholds_yoy_rewrite_v1"] = [float(x) for x in base_thresholds]

                thresholds_ui: List[float] = []
                for i, v in enumerate(st.session_state["dyn_thresholds_yoy_rewrite_v1"], start=1):
                    thresholds_ui.append(
                        st.number_input(
                            f"Threshold {i} (Rp)",
                            min_value=0.0,
                            value=float(v),
                            step=1e6,
                            key=f"yoy_thr_input_rewrite_{i}_v1",
                        )
                    )

                thresholds_norm = sorted(set([float(x) for x in thresholds_ui if x is not None and float(x) > 0]))
                edges = build_edges(thresholds_norm)
                labs = build_labels(edges)

                st.write("Preview bucket:")
                st.write(labs)

                if is_admin:
                    if a4.button("\U0001f4be Simpan Bucket (Persisten)", key="yoy_save_thr_rewrite_v1"):
                        save_bucket_cfg(thresholds_norm)
                        st.session_state["dyn_thresholds_yoy_rewrite_v1"] = thresholds_norm
                        st.success("\u2705 Bucket tersimpan.")
                else:
                    st.info("Hanya admin yang bisa menyimpan. Anda tetap bisa mencoba sementara.")

            dfy = df_global.copy()
            dfy["Bucket"] = pd.cut(dfy["__NILAI_NUM__"], bins=edges, labels=labs, right=False, include_lowest=True)

            grp = (
                dfy.dropna(subset=["Bucket"])
                .groupby(["__YEAR__", "Bucket"])["__NILAI_NUM__"]
                .agg(Jumlah="size", Total="sum")
                .reset_index()
                .rename(columns={"__YEAR__": "Tahun"})
            )

            pivot_cnt = grp.pivot_table(index="Bucket", columns="Tahun", values="Jumlah", fill_value=0).reindex(labs)
            pivot_total = grp.pivot_table(index="Bucket", columns="Tahun", values="Total", fill_value=0.0).reindex(labs)

            st.markdown("#### \u2705 Jumlah Transaksi per Range (per Tahun)")
            st.dataframe(pivot_cnt, use_container_width=True)

            st.markdown("#### \u2705 Total Nilai per Range (per Tahun)")
            pivot_total_fmt = pivot_total.copy()
            for c in pivot_total_fmt.columns:
                pivot_total_fmt[c] = pivot_total_fmt[c].apply(lambda x: fmt_rp(float(x)))
            st.dataframe(pivot_total_fmt, use_container_width=True)

            st.markdown("#### \U0001f4cc % Share Quantity (per Range, per Tahun)")
            qty_share = pivot_cnt.div(pivot_cnt.sum(axis=0).replace(0, float("nan")), axis=1) * 100.0
            qty_share_fmt = qty_share.copy()
            for c in qty_share_fmt.columns:
                qty_share_fmt[c] = qty_share_fmt[c].apply(lambda x: fmt_pct(float(x)) if not pd.isna(x) else "-")
            st.dataframe(qty_share_fmt, use_container_width=True)

            st.markdown("#### \U0001f4cc % Share Nilai (per Range, per Tahun)")
            val_share = pivot_total.div(pivot_total.sum(axis=0).replace(0, float("nan")), axis=1) * 100.0
            val_share_fmt = val_share.copy()
            for c in val_share_fmt.columns:
                val_share_fmt[c] = val_share_fmt[c].apply(lambda x: fmt_pct(float(x)) if not pd.isna(x) else "-")
            st.dataframe(val_share_fmt, use_container_width=True)

            years_sorted = sorted(pivot_cnt.columns.tolist())
            x = list(range(len(years_sorted)))

            st.markdown("#### \U0001f4ca 100% Stacked \u2014 Komposisi Quantity")
            label_pct_qty = st.toggle("Tampilkan label % (Quantity)", value=False, key="yoy_label_qty_rewrite_v1")

            figq, axq = plt.subplots(figsize=(10, 5))
            bottom = [0.0] * len(years_sorted)
            for bucket in labs:
                vals = []
                for y in years_sorted:
                    v = float(qty_share.loc[bucket, y]) if (bucket in qty_share.index and y in qty_share.columns) else 0.0
                    vals.append(0.0 if math.isnan(v) else v)
                axq.bar(x, vals, bottom=bottom, label=str(bucket))
                if label_pct_qty:
                    for i, p in enumerate(vals):
                        if p >= 6.0:
                            axq.text(i, bottom[i] + p / 2, f"{p:.0f}%", ha="center", va="center", fontsize=8)
                bottom = [bottom[i] + vals[i] for i in range(len(vals))]

            axq.set_title("Komposisi % Jumlah Transaksi per Tahun (100% Stacked)")
            axq.set_xlabel("Tahun")
            axq.set_ylabel("% Quantity")
            axq.set_xticks(x)
            axq.set_xticklabels([str(y) for y in years_sorted])
            axq.set_ylim(0, 100)
            axq.grid(axis="y", linestyle="--", alpha=0.35)
            axq.legend(title="Bucket", bbox_to_anchor=(1.02, 1), loc="upper left")
            st.pyplot(figq)

            st.markdown("#### \U0001f4b0 100% Stacked \u2014 Komposisi Nilai")
            label_pct_val = st.toggle("Tampilkan label % (Nilai)", value=False, key="yoy_label_val_rewrite_v1")

            figv, axv = plt.subplots(figsize=(10, 5))
            bottom = [0.0] * len(years_sorted)
            for bucket in labs:
                vals = []
                for y in years_sorted:
                    v = float(val_share.loc[bucket, y]) if (bucket in val_share.index and y in val_share.columns) else 0.0
                    vals.append(0.0 if math.isnan(v) else v)
                axv.bar(x, vals, bottom=bottom, label=str(bucket))
                if label_pct_val:
                    for i, p in enumerate(vals):
                        if p >= 6.0:
                            axv.text(i, bottom[i] + p / 2, f"{p:.0f}%", ha="center", va="center", fontsize=8)
                bottom = [bottom[i] + vals[i] for i in range(len(vals))]

            axv.set_title("Komposisi % Total Nilai per Tahun (100% Stacked)")
            axv.set_xlabel("Tahun")
            axv.set_ylabel("% Nilai")
            axv.set_xticks(x)
            axv.set_xticklabels([str(y) for y in years_sorted])
            axv.set_ylim(0, 100)
            axv.grid(axis="y", linestyle="--", alpha=0.35)
            axv.legend(title="Bucket", bbox_to_anchor=(1.02, 1), loc="upper left")
            st.pyplot(figv)

            st.markdown("#### \U0001f9e0 Insight Bucket (ringkas)")
            try:
                last_y = max(years_sorted)
                top_qty_bucket = pivot_cnt[last_y].idxmax()
                top_val_bucket = pivot_total[last_y].idxmax()
                st.write(
                    f"- Tahun **{last_y}**: bucket **qty terbesar** = **{top_qty_bucket}** "
                    f"({fmt_int(int(pivot_cnt.loc[top_qty_bucket, last_y]))} transaksi; {fmt_pct(float(qty_share.loc[top_qty_bucket, last_y]))})."
                )
                st.write(
                    f"- Tahun **{last_y}**: bucket **nilai terbesar** = **{top_val_bucket}** "
                    f"({fmt_rp(float(pivot_total.loc[top_val_bucket, last_y]))}; {fmt_pct(float(val_share.loc[top_val_bucket, last_y]))})."
                )
            except Exception:
                pass

            with st.expander("\U0001f50e Detail groupby (opsional)", expanded=False):
                st.dataframe(grp.sort_values(["Tahun", "Bucket"]), use_container_width=True)

        # =====================================================
        # TAB 3: VENDOR (also uses global filters)
        # =====================================================
        with tab_nilai_vendor:
            st.markdown("### \U0001f3f7\ufe0f Vendor Spotlight")

            if col_vendor == "(none)":
                st.info("Pilih kolom vendor di Mapping Kolom untuk membuka analisis vendor.")
                st.stop()

            cfg = load_bucket_cfg()
            thresholds = cfg.get("thresholds", [10e6, 50e6, 500e6])
            edges = build_edges(thresholds)
            labs = build_labels(edges)

            dfv = df_global.copy()
            dfv["Bucket"] = pd.cut(dfv["__NILAI_NUM__"], bins=edges, labels=labs, right=False, include_lowest=True)

            c1, c2, c3 = st.columns([1.3, 1.0, 1.7])
            with c1:
                bucket_pick = st.selectbox("Bucket fokus", options=labs, index=min(2, len(labs) - 1), key="vendor_bucket_rewrite_v1")
            with c2:
                topn = st.number_input("Top N", min_value=5, max_value=50, value=10, step=5, key="vendor_topn_rewrite_v1")
            with c3:
                show_detail = st.toggle("Tampilkan detail baris (lebih berat)", value=False, key="vendor_detail_rewrite_v1")

            dv = dfv[dfv["Bucket"].astype(str) == str(bucket_pick)].copy()
            if dv.empty:
                st.warning("Tidak ada data untuk filter ini.")
                st.stop()

            top_vendor = (
                dv.groupby(dv[col_vendor].astype(str))["__NILAI_NUM__"]
                .agg(Total="sum", Transaksi="size")
                .reset_index()
                .sort_values("Total", ascending=False)
                .head(int(topn))
            )

            fig, ax = plt.subplots(figsize=(10, 4))
            ax.bar(top_vendor[col_vendor].astype(str), top_vendor["Transaksi"])
            ax.set_title(f"Top Vendor \u2014 Jumlah Transaksi (Bucket {bucket_pick})")
            ax.set_xlabel("Vendor")
            ax.set_ylabel("Jumlah")
            ax.grid(axis="y", linestyle="--", alpha=0.35)
            for lab in ax.get_xticklabels():
                lab.set_rotation(25)
                lab.set_ha("right")
            st.pyplot(fig)

            show_vendor = top_vendor.copy()
            show_vendor["Total"] = show_vendor["Total"].apply(lambda x: fmt_rp(float(x)))
            st.dataframe(show_vendor, use_container_width=True)

            if show_detail:
                st.markdown("#### \U0001f50e Detail Baris (Filtered)")
                detail_cols = [c for c in [col_periode, col_vendor, col_nilai] if c in dv.columns]
                if col_jenis != "(none)" and col_jenis in dv.columns:
                    detail_cols.insert(1, col_jenis)
                detail_cols += ["__YEAR__", "__NILAI_NUM__", "Bucket"]
                st.dataframe(dv[detail_cols].sort_values("__NILAI_NUM__", ascending=False), use_container_width=True)
    

# ==========================================================
# Tab Report (Poster & PDF)
# ==========================================================
with tab_report:
    if _SLA_LAZY_TABS:
        tab_poster, tab_pdf = st.tabs(["\U0001f3a8 Poster", "\U0001f4c4 PDF"], on_change="rerun", key="sla_active_report_subtab")
    else:
        tab_poster, tab_pdf = st.tabs(["\U0001f3a8 Poster", "\U0001f4c4 PDF"])

if (not _SLA_LAZY_TABS) or (bool(getattr(tab_report, "open", False)) and bool(getattr(tab_poster, "open", False))):
    with tab_poster:
        st.subheader("\U0001f4e5 Download Poster")

        _poster_hitech_on = st.checkbox(
            "Tampilan Hi-Tech (Captain Ferizy berganti gaya setiap poster)",
            value=True,
            key="poster_hitech_on",
        )

        if st.button("\U0001f3a8 Generate Poster A4"):
            rata_proses_seconds = df_filtered[proses_grafik_cols].mean()

            df_proses = pd.DataFrame({
                "Rata-rata SLA": [
                    format_duration(rata_proses_seconds[col]) for col in rata_proses_seconds.index
                ]
            }, index=rata_proses_seconds.index)

            poster_buf = None
            if _poster_hitech_on:
                try:
                    poster_buf, _fer_info = generate_poster_hitech(
                        rata_proses_seconds, periode_info_text, df_filtered, periode_col, selected_periode
                    )
                    if _fer_info:
                        st.caption(f"Captain Ferizy kali ini: gaya {_fer_info.get('style', 'stiker')}, "
                                   f"jubah {_fer_info['costume']}.")
                except Exception as _ph_err:
                    import traceback
                    traceback.print_exc()
                    st.warning(f"Tampilan Hi-Tech belum bisa dibuat ({type(_ph_err).__name__}: {_ph_err}). "
                               "Memakai poster klasik.")
                    poster_buf = None

            if poster_buf is None:
                poster_buf = generate_poster_A4(
                {},
                rata_proses_seconds,
                df_proses,
                "Captain Ferizy.png",
                periode_info_text,
                df_filtered,
                periode_col,
                selected_periode
                )

            # Simpan sebagai bytes agar stabil di session_state pada rerun Streamlit.
            # Bytes dapat dipakai langsung baik oleh st.image maupun st.download_button.
            if hasattr(poster_buf, "getvalue"):
                poster_bytes = poster_buf.getvalue()
            elif isinstance(poster_buf, (bytes, bytearray)):
                poster_bytes = bytes(poster_buf)
            else:
                raise TypeError(
                    f"Format hasil poster tidak didukung: {type(poster_buf).__name__}"
                )

            st.session_state.poster_buf = poster_bytes
    
        if "poster_buf" in st.session_state:
            # Streamlit 2026 menghapus parameter deprecated `use_column_width`.
            # `width="stretch"` memberikan perilaku visual yang sama: preview
            # mengikuti lebar container tanpa mengubah isi/generator poster.
            st.image(
                st.session_state.poster_buf,
                caption="Preview Poster A4",
                width="stretch",
            )
            st.download_button(
                "\U0001f4be Download Poster (PNG, A4 - 300 DPI)",
                data=st.session_state.poster_buf,
                file_name="Poster_SLA_A4.png",
                mime="image/png"
            )

# =========================
# TAB ANALISIS DATA (BARU)
# =========================
def render_tab_analisis_data_v1(df_source: pd.DataFrame, periode_col="PERIODE_DATETIME", sla_col="SLA"):
    import numpy as np
    import pandas as pd
    import streamlit as st

    def safe_pct(a, b):
        if a is None or pd.isna(a) or a == 0:
            return np.nan
        return (b - a) / a * 100

    def filter_range(df, start_dt, end_dt):
        m = (df[periode_col] >= start_dt) & (df[periode_col] <= end_dt)
        return df.loc[m].copy()

    def ensure_sla_seconds_local(df):
        # kolom aman: tidak bentrok dengan tab lain
        col = "__SLA_SECONDS_ANALYSIS__"
        if col not in df.columns:
            df[col] = df[sla_col].apply(parse_sla)
        return df, col

    st.subheader("\U0001f4ca Analisis Data (Perbandingan 2 Periode)")

    if df_source is None or df_source.empty:
        st.warning("Data kosong.")
        return

    if periode_col not in df_source.columns:
        st.error(f"Kolom {periode_col} tidak ditemukan.")
        return

    df_base = df_source.dropna(subset=[periode_col]).copy()
    if df_base.empty:
        st.warning("Data periode kosong.")
        return

    labels = sorted(df_base[periode_col].dt.to_period("M").astype(str).unique().tolist())
    if not labels:
        st.warning("Tidak ada periode yang bisa dipilih.")
        return

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Periode A (Baseline)**")
        startA = st.selectbox("Mulai A", labels, index=0, key="ana_startA")
        endA   = st.selectbox("Sampai A", labels, index=len(labels)-1, key="ana_endA")
    with c2:
        st.markdown("**Periode B (Pembanding)**")
        startB = st.selectbox("Mulai B", labels, index=0, key="ana_startB")
        endB   = st.selectbox("Sampai B", labels, index=len(labels)-1, key="ana_endB")

    startA_dt = pd.Period(startA).to_timestamp()
    endA_dt   = pd.Period(endA).to_timestamp() + pd.offsets.MonthEnd(0)
    startB_dt = pd.Period(startB).to_timestamp()
    endB_dt   = pd.Period(endB).to_timestamp() + pd.offsets.MonthEnd(0)

    if startA_dt > endA_dt or startB_dt > endB_dt:
        st.error("Rentang periode tidak valid.")
        return

    dfA = filter_range(df_base, startA_dt, endA_dt)
    dfB = filter_range(df_base, startB_dt, endB_dt)

    # ===== VOLUME TRANSAKSI =====
    totalA, totalB = len(dfA), len(dfB)
    d_total = totalB - totalA
    p_total = safe_pct(totalA, totalB)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Transaksi (A)", f"{totalA:,}")
    m2.metric(
        "Total Transaksi (B)",
        f"{totalB:,}",
        delta=f"{d_total:+,}" + ("" if np.isnan(p_total) else f" ({p_total:+.1f}%)")
    )

    # ===== SLA COMPARISON =====
    if sla_col not in df_base.columns:
        st.info(f"Kolom SLA '{sla_col}' tidak ada \u2192 analisis SLA tidak ditampilkan (hanya volume transaksi).")
        return

    dfA, sla_sec_col = ensure_sla_seconds_local(dfA)
    dfB, _ = ensure_sla_seconds_local(dfB)

    sA = dfA[sla_sec_col].dropna()
    sB = dfB[sla_sec_col].dropna()

    meanA = float(sA.mean()) if len(sA) else np.nan
    meanB = float(sB.mean()) if len(sB) else np.nan
    d_mean = meanB - meanA if np.isfinite(meanA) and np.isfinite(meanB) else np.nan
    p_mean = safe_pct(meanA, meanB) if np.isfinite(meanA) and np.isfinite(meanB) else np.nan

    m3.metric("Rata-rata SLA (A)", "-" if np.isnan(meanA) else seconds_to_sla_format(meanA))
    m4.metric(
        "Rata-rata SLA (B)",
        "-" if np.isnan(meanB) else seconds_to_sla_format(meanB),
        delta="-" if np.isnan(d_mean) else f"{seconds_to_sla_format(d_mean)}" + ("" if np.isnan(p_mean) else f" ({p_mean:+.1f}%)")
    )

    st.markdown("### Ringkasan (Nominal & %)")
    summary = pd.DataFrame([
        ["Transaksi", totalA, totalB, d_total, p_total],
        ["Mean SLA (detik)", meanA, meanB, d_mean, p_mean],
    ], columns=["Metrik", "A", "B", "\u0394 (B-A)", "\u0394 %"])

    st.dataframe(summary, use_container_width=True)

# =========================
# TAB ANALISIS DATA \u2014 FAST + EXECUTIVE DASHBOARD (Direksi)
# Update:
# - Warna font lebih kontras (lebih "kelihatan")
# - SLA ringkas: 2 desimal -> "3,22 hari"
# - KPI card & badge tetap aman (tidak ganggu fitur tab lain)
# =========================
# ============================================================
# FULL COPY-PASTE PACKAGE
# 1) HELPER FUNCTIONS (tempel di atas: with tab_analisis:)
# 2) TAB_ANALISIS (full)
# 3) BLOK POSTER EXECUTIVE SUMMARY (sudah include di tab_analisis)
#
# FIX UTAMA:
# - Layout poster dirapikan agar TIDAK TIMPANG TINDIH
# - Logo kiri/kanan aman (auto-fit)
# - Judul/subjudul/period/timestamp diposisikan ulang
# - Badge delta dipindah ke area yang aman
# - Chart diberi ruang lebih, label bulan diputar & diperkecil
# ============================================================

import io, os, re
import numpy as np
import pandas as pd
from datetime import datetime

# Logo (sesuai koreksi)
LOGO_LEFT_URL  = "https://raw.githubusercontent.com/firmanaditya90/SLA/main/Danantara.png"   # Danantara (kiri atas)
LOGO_RIGHT_URL = "https://raw.githubusercontent.com/firmanaditya90/SLA/main/asdp_logo.png"   # ASDP (kanan atas)

@st.cache_data(show_spinner=False)
def _fetch_image_bytes(url: str) -> bytes | None:
    """Download bytes gambar dari URL (cache biar cepat)."""
    try:
        import requests
        r = requests.get(url, timeout=12)
        r.raise_for_status()
        return r.content
    except Exception:
        return None

def _id_num(x, nd=2, suffix=""):
    """Format angka Indonesia: 1234.56 -> 1.234,56"""
    try:
        if x is None or (isinstance(x, float) and np.isnan(x)):
            return "-"
        s = f"{float(x):,.{nd}f}"
        s = s.replace(",", "X").replace(".", ",").replace("X", ".")
        if nd == 0:
            s = s.split(",")[0]
        return s + suffix
    except Exception:
        return "-"

def _id_int(x):
    """Format integer Indonesia: 46530 -> 46.530"""
    try:
        if x is None or (isinstance(x, float) and np.isnan(x)):
            return "-"
        return f"{int(x):,}".replace(",", ".")
    except Exception:
        return "-"

def _sla_short_days(seconds, nd=2):
    """Ringkas: '3,22 hari'"""
    if seconds is None or (isinstance(seconds, float) and np.isnan(seconds)):
        return "-"
    return _id_num(float(seconds) / 86400.0, nd=nd, suffix=" hari")

def _sla_long_id(seconds):
    """Detail: '3 hari 17 jam 41 menit'"""
    if seconds is None or (isinstance(seconds, float) and np.isnan(seconds)):
        return "-"
    sec = float(seconds)
    neg = sec < 0
    sec = abs(sec)
    d = int(sec // 86400)
    h = int((sec % 86400) // 3600)
    m = int((sec % 3600) // 60)
    parts = []
    if d: parts.append(f"{d} hari")
    if h: parts.append(f"{h} jam")
    if m or not parts: parts.append(f"{m} menit")
    s = " ".join(parts)
    return f"-{s}" if neg else s

def pct_change(a, b):
    if a is None or pd.isna(a) or a == 0:
        return np.nan
    return (b - a) / a * 100

def year_or_label(sel_periods, fallback):
    yrs = sorted({int(p.year) for p in sel_periods}) if sel_periods else []
    return str(yrs[0]) if len(yrs) == 1 else fallback

def build_auto_headline(totalA, totalB, meanA, meanB, p_total, d_total):
    """Headline otomatis untuk Direksi."""
    vol_dir = "naik" if d_total > 0 else ("turun" if d_total < 0 else "stabil")
    vol_part = f"Volume {vol_dir} {_id_num(abs(p_total),2,'%')}" if np.isfinite(p_total) else f"Volume {vol_dir}"

    if not (np.isfinite(meanA) and np.isfinite(meanB)):
        sla_part = "SLA: data belum lengkap"
    else:
        d = meanB - meanA
        sla_dir = "membaik" if d < 0 else ("memburuk" if d > 0 else "stabil")
        imp = (meanA - meanB) / meanA * 100 if meanA else np.nan
        sla_part = f"SLA {sla_dir} {_id_num(abs(imp),2,'%')}" if np.isfinite(imp) else f"SLA {sla_dir}"

    return f"{sla_part} \u2022 {vol_part}"

def make_exec_poster_png_v3(
    *,
    labelA, labelB,
    seriesA, seriesB,
    totalA, totalB, p_total, d_total,
    meanA, meanB,
    kpi_days, complianceB, coverageB,
    d_comp, d_cov,
    vol_month_df=None,   # columns: Bulan, seriesA, seriesB
    sla_month_df=None,   # columns: Bulan, seriesA, seriesB (hari)
    headline="",
    logo_left_bytes=None,    # Danantara (kiri atas)
    logo_right_bytes=None,   # ASDP (kanan atas)
    title="EXECUTIVE SUMMARY",
    subtitle="Analisis SLA & Transaksi",
):
    """
    POSTER FIXED LAYOUT (NO OVERLAP):
    - Header 3 baris: title/subtitle + timestamp/period
    - Logo kiri & kanan auto-fit dan tidak menimpa teks
    - Card grid rapi (4 + 4)
    - Chart grid rapi (2) dengan label bulan rotate supaya tidak bertabrakan
    """
    import matplotlib.pyplot as plt
    from PIL import Image
    import textwrap

    dpi = 200
    W, H = int(11.69 * dpi), int(8.27 * dpi)   # A4 landscape @200dpi \u2248 2338x1654
    fig = plt.figure(figsize=(W/dpi, H/dpi), dpi=dpi)
    fig.patch.set_facecolor("white")

    # =======================
    # BACKGROUND (gradient + accent)
    # =======================
    ax_bg = fig.add_axes([0, 0, 1, 1])
    ax_bg.axis("off")
    grad = np.linspace(0, 1, H).reshape(H, 1)
    top = np.array([18, 34, 84]) / 255.0        # navy
    bottom = np.array([255, 255, 255]) / 255.0  # white
    bg = bottom + (top - bottom) * (1 - grad)
    bg = np.repeat(bg, W, axis=1)
    ax_bg.imshow(bg, aspect="auto", extent=[0, 1, 0, 1])

    # Accent bars
    ax_bg.add_patch(plt.Rectangle((0.00, 0.92), 1.0, 0.08, color=(0.10,0.55,0.85,0.26), ec=(0,0,0,0)))
    ax_bg.add_patch(plt.Rectangle((0.00, 0.00), 1.0, 0.06, color=(0.00,0.70,0.55,0.18), ec=(0,0,0,0)))
    ax_bg.add_patch(plt.Circle((0.12, 0.52), 0.20, color=(1.0,0.55,0.0,0.07), ec=(0,0,0,0)))
    ax_bg.add_patch(plt.Circle((0.92, 0.46), 0.25, color=(0.00,0.70,0.55,0.10), ec=(0,0,0,0)))

    # =======================
    # LOGOS (dedicated safe zone)
    # =======================
    def _logo_ax(bytes_, x, y, w, h):
        if not bytes_:
            return
        try:
            im = Image.open(io.BytesIO(bytes_)).convert("RGBA")
            ax = fig.add_axes([x, y, w, h])
            ax.axis("off")
            ax.imshow(im)
        except Exception:
            pass

    # Left logo (Danantara) and right logo (ASDP)
    _logo_ax(logo_left_bytes,  0.02, 0.915, 0.10, 0.07)
    _logo_ax(logo_right_bytes, 0.88, 0.915, 0.10, 0.07)

    # =======================
    # HEADER TEXT (safe zone middle, no overlap with logos)
    # =======================
    axH = fig.add_axes([0.14, 0.915, 0.72, 0.07])
    axH.axis("off")
    axH.text(0.00, 0.72, title, fontsize=24, fontweight="bold", color=(1,1,1,0.96), va="center")
    axH.text(0.00, 0.22, subtitle, fontsize=10, fontweight="bold", color=(1,1,1,0.90), va="center")

    axHP = fig.add_axes([0.14, 0.875, 0.84, 0.04])
    axHP.axis("off")
    axHP.text(1.00, 0.50, datetime.now().strftime("%d %b %Y %H:%M"),
              ha="right", fontsize=8, color=(1,1,1,0.88), fontweight="bold")
    axHP.text(0.00, 0.50, f"Periode: {labelA} vs {labelB}",
              ha="left", fontsize=10, color=(1,1,1,0.92), fontweight="bold")

    # =======================
    # HEADLINE STRIP (wrap to avoid overflow)
    # =======================
    axHL = fig.add_axes([0.03, 0.83, 0.94, 0.055]); axHL.axis("off")
    axHL.add_patch(plt.Rectangle((0,0),1,1, facecolor=(1,1,1,0.86), edgecolor=(0,0,0,0.10)))
    htxt = headline if headline else "-"
    htxt = "\n".join(textwrap.wrap(htxt, width=70))
    axHL.text(0.02, 0.50, htxt, va="center", fontsize=14, fontweight="bold", color=(0.05,0.10,0.20,0.98))

    # =======================
    # CARD HELPER (fixed internal layout)
    # =======================
    def card(axpos, title, value, sub, badge=None, good=True):
        ax = fig.add_axes(axpos); ax.axis("off")
        ax.add_patch(plt.Rectangle((0,0),1,1, facecolor=(1,1,1,0.94), edgecolor=(0,0,0,0.13), linewidth=1.0))
        ax.text(0.05, 0.80, title, fontsize=8, fontweight="bold", color=(0.08,0.12,0.20,0.92))
        ax.text(0.05, 0.42, value, fontsize=12, fontweight="bold", color=(0.02,0.08,0.16,0.98))
        ax.text(0.05, 0.14, sub, fontsize=8, color=(0.08,0.12,0.20,0.72), fontweight="bold")

        if badge:
            fc = (0.05, 0.65, 0.50, 0.18) if good else (0.85, 0.20, 0.20, 0.16)
            tc = (0.02, 0.45, 0.34, 0.95) if good else (0.55, 0.10, 0.10, 0.95)
            # badge always top-right inside card
            ax.add_patch(plt.Rectangle((0.67, 0.70), 0.30, 0.22, facecolor=fc, edgecolor=(0,0,0,0.10)))
            ax.text(0.82, 0.81, badge, ha="center", va="center", fontsize=8, fontweight="bold", color=tc)

    # =======================
    # KPI VALUES
    # =======================
    vol_badge = f"{_id_int(d_total)} ({_id_num(p_total,2,'%')})" if np.isfinite(p_total) else _id_int(d_total)
    d_sla = (meanB - meanA) if (np.isfinite(meanA) and np.isfinite(meanB)) else np.nan
    d_sla_badge = (("\u2212" if d_sla < 0 else "+") + _sla_short_days(abs(d_sla),2)) if np.isfinite(d_sla) else "-"
    good_sla = True if (not np.isfinite(d_sla)) else (d_sla < 0)

    comp_val = _id_num(complianceB,2,"%") if np.isfinite(complianceB) else "-"
    cov_val  = _id_num(coverageB,2,"%") if np.isfinite(coverageB) else "-"
    comp_badge = _id_num(d_comp,2," poin") if np.isfinite(d_comp) else "-"
    cov_badge  = _id_num(d_cov,2," poin") if np.isfinite(d_cov) else "-"

    sla_word = "membaik" if (np.isfinite(d_sla) and d_sla < 0) else ("memburuk" if (np.isfinite(d_sla) and d_sla > 0) else "stabil")

    # =======================
    # CARD GRID POSITIONS (NO OVERLAP)
    # =======================
    # Row 1 (Ringkasan Utama)
    y1 = 0.69
    h1 = 0.12
    w = 0.225
    gap = 0.015
    xs = [0.03, 0.03+w+gap, 0.03+2*(w+gap), 0.03+3*(w+gap)]
    card([xs[0], y1, w, h1], f"Total Transaksi ({seriesA})", _id_int(totalA), "Baseline")
    card([xs[1], y1, w, h1], f"Total Transaksi ({seriesB})", _id_int(totalB), "Perubahan vs A", vol_badge, good=(d_total>=0))
    card([xs[2], y1, w, h1], f"Avg SLA ({seriesA})", _sla_short_days(meanA,2), _sla_long_id(meanA))
    card([xs[3], y1, w, h1], f"Avg SLA ({seriesB})", _sla_short_days(meanB,2), _sla_long_id(meanB), d_sla_badge, good=good_sla)

    # Executive Score label (separate line)
    axES = fig.add_axes([0.03, 0.63, 0.94, 0.05]); axES.axis("off")
    axES.text(0.00, 0.70, "Executive Score", fontsize=12, fontweight="bold", color=(0.02,0.08,0.16,0.95))
    axES.text(0.00, 0.35, f"Target KPI SLA: {_id_num(kpi_days,2,' hari')}", fontsize=10, color=(0.02,0.08,0.16,0.70), fontweight="bold")

    # Row 2 (Executive Score cards)
    y2 = 0.52
    h2 = 0.12
    card([xs[0], y2, w, h2], "Growth Volume", _id_num(p_total,2,"%") if np.isfinite(p_total) else "-", "\u0394 transaksi vs A", f"{_id_int(d_total)} trx", good=(d_total>=0))
    card([xs[1], y2, w, h2], "Perubahan SLA", sla_word, "Ringkas (hari)", d_sla_badge, good=good_sla)
    card([xs[2], y2, w, h2], f"KPI Compliance \u2264 {_id_num(kpi_days,2,' hari')}", comp_val, "\u0394 poin vs A", comp_badge, good=(d_comp>=0 if np.isfinite(d_comp) else True))
    card([xs[3], y2, w, h2], "Coverage SLA", cov_val, "Kualitas data SLA", cov_badge, good=(d_cov>=0 if np.isfinite(d_cov) else True))

    # =======================
    # CHARTS (bigger bottom margin, rotated labels)
    # =======================
    # Volume chart
    axV = fig.add_axes([0.05, 0.10, 0.44, 0.36])
    axV.set_title("Tren Volume (bulan)", fontsize=16, fontweight="bold", loc="left", color=(0.02,0.08,0.16,0.95))
    if isinstance(vol_month_df, pd.DataFrame) and "Bulan" in vol_month_df.columns and seriesA in vol_month_df.columns and seriesB in vol_month_df.columns:
        x = list(range(len(vol_month_df["Bulan"])))
        axV.plot(x, vol_month_df[seriesA].values, marker="o", linewidth=2.8, label=str(seriesA))
        axV.plot(x, vol_month_df[seriesB].values, marker="o", linewidth=2.8, label=str(seriesB))
        axV.set_xticks(x)
        axV.set_xticklabels(vol_month_df["Bulan"].tolist(), fontsize=9, rotation=35, ha="right")
        axV.grid(True, alpha=0.22)
        axV.legend(frameon=True, fontsize=11, loc="upper left")
    else:
        axV.text(0.5, 0.5, "Data tren volume tidak tersedia", ha="center", va="center", alpha=0.7)
        axV.axis("off")

    # SLA chart
    axT = fig.add_axes([0.53, 0.10, 0.44, 0.36])
    axT.set_title("Tren SLA (hari, bulan)", fontsize=16, fontweight="bold", loc="left", color=(0.02,0.08,0.16,0.95))
    if isinstance(sla_month_df, pd.DataFrame) and "Bulan" in sla_month_df.columns and seriesA in sla_month_df.columns and seriesB in sla_month_df.columns:
        x = list(range(len(sla_month_df["Bulan"])))
        axT.plot(x, sla_month_df[seriesA].values, marker="o", linewidth=2.8, label=str(seriesA))
        axT.plot(x, sla_month_df[seriesB].values, marker="o", linewidth=2.8, label=str(seriesB))
        axT.set_xticks(x)
        axT.set_xticklabels(sla_month_df["Bulan"].tolist(), fontsize=10, rotation=25, ha="right")
        axT.grid(True, alpha=0.22)
        axT.legend(frameon=True, fontsize=11, loc="upper right")
    else:
        axT.text(0.5, 0.5, "Data tren SLA tidak tersedia", ha="center", va="center", alpha=0.7)
        axT.axis("off")

    # =======================
    # FOOTER (safe zone)
    # =======================
    axF = fig.add_axes([0.03, 0.02, 0.94, 0.05]); axF.axis("off")
    axF.text(0.00, 0.50, "",
             fontsize=8, alpha=0.80, color=(0.02,0.08,0.16,0.80), fontweight="bold")
    axF.text(1.00, 0.20, "Sumber: Tab Analisis (hasil filter aktif)",
             fontsize=10, alpha=0.80, ha="right", color=(0.02,0.08,0.16,0.80), fontweight="bold")

    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.10)
    plt.close(fig)
    return buf.getvalue()

def make_exec_poster_pdf_from_png(png_bytes):
    """Convert PNG poster ke 1 halaman PDF (A4 landscape)."""
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.utils import ImageReader

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=landscape(A4))
    W, H = landscape(A4)
    margin = 18
    img = ImageReader(io.BytesIO(png_bytes))
    c.drawImage(img, margin, margin, width=W-2*margin, height=H-2*margin, preserveAspectRatio=True, anchor="c")
    c.showPage()
    c.save()
    return buf.getvalue()


# ============================================================
# TAB ANALISIS \u2014 FULL (tempel di: with tab_analisis:)
# ============================================================

if (not _SLA_LAZY_TABS) or bool(getattr(tab_analisis, "open", False)):
    with tab_analisis:
        import plotly.express as px

        st.markdown("## \U0001f4ca Analisis Data \u2014 Executive Dashboard")
        st.caption("Bandingkan **A vs B** (Tahun vs Tahun, Bulan vs Bulan, atau Rentang vs Rentang). Angka di sini mengikuti filter tab_analisis.")

        # Guard
        if "df_raw" not in locals() or df_raw is None or df_raw.empty:
            st.warning("Data kosong.")
            st.stop()
        if "periode_col" not in locals() or periode_col is None or periode_col not in df_raw.columns:
            st.error("Kolom periode (periode_col) tidak ditemukan.")
            st.stop()

        # Toggle filter scope
        use_sidebar_filter = st.toggle("Gunakan filter sidebar (df_filtered)", value=True, key="ana_usefilter_all_v3")
        df_base = df_filtered.copy() if (use_sidebar_filter and "df_filtered" in locals()) else df_raw.copy()
        if df_base is None or df_base.empty:
            st.warning("Data kosong (setelah filter).")
            st.stop()

        # -------------------------
        # Filter tambahan: Jenis Transaksi (multi-select) - ALL / 1 / banyak
        # -------------------------
        trx_col = None
        for _c in df_base.columns:
            _cu = re.sub(r"\s+", " ", str(_c).strip().upper())
            if _cu in {"JENIS TRANSAKSI", "JENIS_TRANSAKSI", "TRANSAKSI", "NAMA TRANSAKSI", "TYPE TRANSAKSI", "TIPE TRANSAKSI"}:
                trx_col = _c
                break
            if ("JENIS" in _cu and "TRANSAK" in _cu) or (_cu.endswith("TRANSAKSI")):
                trx_col = _c
                break

        if trx_col:
            trx_options = sorted([x for x in df_base[trx_col].dropna().astype(str).unique().tolist() if str(x).strip() != ""])
            trx_pick = st.multiselect(
                "Filter transaksi (pilih 1/lebih, atau ALL)",
                options=["ALL"] + trx_options,
                default=["ALL"],
                key="ana_trx_filter_v1"
            )
            if trx_pick and "ALL" not in trx_pick:
                df_base = df_base[df_base[trx_col].astype(str).isin(trx_pick)].copy()

        if df_base.empty:
            st.warning("Data kosong setelah filter transaksi.")
            st.stop()

        # Month names
        month_id = {
            1: "Januari", 2: "Februari", 3: "Maret", 4: "April", 5: "Mei", 6: "Juni",
            7: "Juli", 8: "Agustus", 9: "September", 10: "Oktober", 11: "November", 12: "Desember"
        }
        id_month = {v.lower(): k for k, v in month_id.items()}

        # CSS cards (kontras)
        st.markdown("""
<style>
.kpi-wrap{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:10px}
.kpi-card{
  border:1px solid rgba(49,51,63,.15);
  border-radius:16px;
  padding:14px 14px 12px;
  background:white;
  box-shadow:0 10px 22px rgba(0,0,0,.08);
}
.kpi-title{font-size:13px;color:rgba(15,23,42,.78);margin:0 0 6px 0;font-weight:700;text-align:center}
.kpi-value{font-size:38px;font-weight:900;line-height:1.1;margin:0;color:rgb(15,23,42);text-align:center}
.kpi-sub{font-size:12px;color:rgba(15,23,42,.70);margin-top:6px;font-weight:700;text-align:center}
.badge{
  display:inline-block;padding:5px 11px;border-radius:999px;
  font-size:12px;font-weight:900;margin-top:10px
}
.badge-up{background:rgba(16,185,129,.15);color:rgb(4,120,87)}
.badge-down{background:rgba(239,68,68,.15);color:rgb(153,27,27)}
.badge-flat{background:rgba(100,116,139,.16);color:rgb(30,41,59)}
.hero{
  border-radius:16px;padding:14px 16px;
  background:rgba(34,197,94,.10);
  border:1px solid rgba(34,197,94,.28);
  margin-top:12px;
  color:rgb(15,23,42);
  font-weight:750;
}
.hero b{font-weight:950}
.small-cap{color:rgba(15,23,42,.72);font-weight:750}
@media(max-width:1100px){
  .kpi-wrap{grid-template-columns:1fr}
}
</style>
""", unsafe_allow_html=True)

        def badge_class(delta):
            try:
                if delta is None or (isinstance(delta, float) and np.isnan(delta)):
                    return "badge-flat"
                if delta > 0:
                    return "badge-up"
                if delta < 0:
                    return "badge-down"
                return "badge-flat"
            except Exception:
                return "badge-flat"

        def safe_pct(a, b):
            if a is None or pd.isna(a) or a == 0:
                return np.nan
            return (b - a) / a * 100

        # -------------------------
        # Periode parsing -> PERIOD_M (Period[M])
        # -------------------------
        def to_period_month(x):
            if pd.isna(x):
                return pd.NaT
            if isinstance(x, pd.Period):
                return x.asfreq("M")
            if isinstance(x, (pd.Timestamp,)):
                return x.to_period("M")
            s = str(x).strip()
            if not s:
                return pd.NaT

            dt = pd.to_datetime(s, errors="coerce")
            if pd.notna(dt):
                return dt.to_period("M")

            m = re.search(r"(\d{4})[-/](\d{1,2})", s)
            if m:
                y = int(m.group(1)); mo = int(m.group(2))
                if 1 <= mo <= 12:
                    return pd.Period(f"{y}-{mo:02d}", freq="M")

            s_low = s.lower()
            for nama, mo in id_month.items():
                if nama in s_low:
                    y_m = re.search(r"(\d{4})", s_low)
                    if y_m:
                        y = int(y_m.group(1))
                        return pd.Period(f"{y}-{mo:02d}", freq="M")
            return pd.NaT

        if "PERIOD_M" not in df_base.columns:
            df_base["PERIOD_M"] = df_base[periode_col].apply(to_period_month)

        df_base = df_base.dropna(subset=["PERIOD_M"]).copy()
        if df_base.empty:
            st.warning("Data periode kosong.")
            st.stop()

        periods = sorted(df_base["PERIOD_M"].unique().tolist())
        years = sorted({int(p.year) for p in periods})

        def period_label(p: pd.Period):
            return f"{month_id[int(p.month)]} {int(p.year)}"

        period_labels = [period_label(p) for p in periods]
        label_to_period = {period_label(p): p for p in periods}

        # -------------------------
        # Mode Perbandingan
        # -------------------------
        st.markdown("### \u2699\ufe0f Mode Perbandingan")
        mode = st.radio(
            "Pilih mode",
            ["Tahun vs Tahun", "Bulan vs Bulan (tahun bebas)", "Rentang (A) vs Rentang (B)"],
            horizontal=True,
            key="ana_mode_all_v5"
        )

        colA, colB, colS = st.columns([1, 1, 1])
        with colS:
            st.markdown("**Metrik SLA**")

            # pilih kolom SLA (pakai daftar helper kalau ada)
            sla_candidates = []
            if "available_sla_cols" in globals() and isinstance(available_sla_cols, list):
                sla_candidates += [c for c in available_sla_cols if c in df_base.columns]

            # fallback kolom populer
            for c in ["KEUANGAN", "TOTAL WAKTU", "TOTAL_WAKTU", "SLA", "SLA (DETIK)", "SLA_DETIK", "SLA_HARI", "SLA HARI"]:
                if c in df_base.columns and c not in sla_candidates:
                    sla_candidates.append(c)

            sla_options = [c for c in sla_candidates if c in df_base.columns]
            if sla_options:
                default_idx = 0
                for prefer in ["KEUANGAN", "TOTAL WAKTU", "TOTAL_WAKTU", "SLA", "SLA (DETIK)", "SLA_DETIK"]:
                    if prefer in sla_options:
                        default_idx = sla_options.index(prefer)
                        break
                sla_pick = st.selectbox("Kolom SLA", sla_options, index=default_idx, key="ana_sla_pick_v5")
            else:
                sla_pick = None
                st.info("Kolom SLA tidak terdeteksi (SLA card & chart akan mengikuti kondisi data).")

        labelA = labelB = ""
        selA = []
        selB = []

        if mode == "Tahun vs Tahun":
            with colA:
                yearA = st.selectbox("Periode A \u2014 Tahun", years, index=0, key="ana_yearA_v5")
            with colB:
                yearB = st.selectbox("Periode B \u2014 Tahun", years, index=min(1, len(years) - 1), key="ana_yearB_v5")

            selA = [p for p in periods if int(p.year) == int(yearA)]
            selB = [p for p in periods if int(p.year) == int(yearB)]
            labelA, labelB = f"Tahun {yearA}", f"Tahun {yearB}"

        elif mode == "Bulan vs Bulan (tahun bebas)":
            with colA:
                mA = st.selectbox("Periode A \u2014 Bulan", period_labels, index=0, key="ana_monthA_v5")
            with colB:
                mB = st.selectbox("Periode B \u2014 Bulan", period_labels, index=min(1, len(period_labels) - 1), key="ana_monthB_v5")

            selA = [label_to_period[mA]]
            selB = [label_to_period[mB]]
            labelA, labelB = mA, mB

        else:  # range
            with colA:
                startA = st.selectbox("Periode A \u2014 Mulai", period_labels, index=0, key="ana_startA_v5")
                endA   = st.selectbox("Periode A \u2014 Sampai", period_labels, index=len(period_labels)-1, key="ana_endA_v5")
            with colB:
                startB = st.selectbox("Periode B \u2014 Mulai", period_labels, index=0, key="ana_startB_v5")
                endB   = st.selectbox("Periode B \u2014 Sampai", period_labels, index=len(period_labels)-1, key="ana_endB_v5")

            pA0 = label_to_period[startA]; pA1 = label_to_period[endA]
            pB0 = label_to_period[startB]; pB1 = label_to_period[endB]

            if pA0 > pA1: pA0, pA1 = pA1, pA0
            if pB0 > pB1: pB0, pB1 = pB1, pB0

            selA = [p for p in periods if pA0 <= p <= pA1]
            selB = [p for p in periods if pB0 <= p <= pB1]
            labelA = f"{period_label(selA[0])} \u2013 {period_label(selA[-1])}" if selA else "Periode A"
            labelB = f"{period_label(selB[0])} \u2013 {period_label(selB[-1])}" if selB else "Periode B"

        if not selA or not selB:
            st.warning("Pilihan periode A/B kosong. Silakan ubah pilihan.")
            st.stop()

        dfA = df_base[df_base["PERIOD_M"].isin(selA)].copy()
        dfB = df_base[df_base["PERIOD_M"].isin(selB)].copy()

        # -------------------------
        # KPI Target (ambil dari Tab Overview)
        # -------------------------
        try:
            kpi_days = load_kpi()
        except Exception:
            kpi_days = None
        kpi_sec = float(kpi_days) * 86400.0 if (kpi_days is not None and not pd.isna(kpi_days)) else None

        # -------------------------
        # SLA seconds: FIXED parsing (numeric dulu, baru parse_sla)
        # -------------------------
        has_sla = bool(sla_pick) and (sla_pick in df_base.columns)

        def ensure_sla_seconds_local(df):
            out_col = "__SLA_SECONDS_ANALYSIS__"
            if out_col in df.columns:
                return df, out_col

            if (not has_sla) or (sla_pick not in df.columns):
                df[out_col] = np.nan
                return df, out_col

            s = df[sla_pick]

            # 1) numeric langsung (kalau SLA sudah detik)
            num = pd.to_numeric(s, errors="coerce")

            # 2) non-numeric -> parse_sla (format teks)
            if "parse_sla" in globals():
                def _parse_if_needed(v, n):
                    if pd.notna(n):
                        return float(n)

                    if v is None:
                        return np.nan
                    vs = str(v).strip().lower()
                    if vs in {"", "nan", "none", "-", "null"}:
                        return np.nan

                    try:
                        sec = parse_sla(v)
                    except Exception:
                        sec = np.nan

                    # parse gagal -> NaN (hindari garis 0)
                    try:
                        if (sec == 0 or sec == 0.0) and vs not in {"0", "0.0"}:
                            return np.nan
                    except Exception:
                        pass

                    return float(sec) if pd.notna(sec) else np.nan

                df[out_col] = [_parse_if_needed(v, n) for v, n in zip(s.tolist(), num.tolist())]
            else:
                df[out_col] = num

            return df, out_col

        meanA = meanB = np.nan
        coverageA = coverageB = np.nan
        complianceA = complianceB = np.nan

        if has_sla:
            dfA, sla_sec_col = ensure_sla_seconds_local(dfA)
            dfB, _ = ensure_sla_seconds_local(dfB)

            sA_all = dfA[sla_sec_col]
            sB_all = dfB[sla_sec_col]
            validA = sA_all.dropna()
            validB = sB_all.dropna()

            meanA = float(validA.mean()) if len(validA) else np.nan
            meanB = float(validB.mean()) if len(validB) else np.nan

            coverageA = float(sA_all.notna().mean() * 100) if len(dfA) else np.nan
            coverageB = float(sB_all.notna().mean() * 100) if len(dfB) else np.nan

            if kpi_sec is not None:
                complianceA = float((validA <= kpi_sec).mean() * 100) if len(validA) else np.nan
                complianceB = float((validB <= kpi_sec).mean() * 100) if len(validB) else np.nan

        d_cov = coverageB - coverageA if (np.isfinite(coverageA) and np.isfinite(coverageB)) else np.nan

        # -------------------------
        # KPI Cards (Total Nilai dihapus)
        # -------------------------
        totalA, totalB = len(dfA), len(dfB)
        d_total = totalB - totalA
        p_total = safe_pct(totalA, totalB)

        d_sla = meanB - meanA if (np.isfinite(meanA) and np.isfinite(meanB)) else np.nan
        p_sla = safe_pct(meanA, meanB) if (np.isfinite(meanA) and np.isfinite(meanB)) else np.nan

        d_comp = complianceB - complianceA if (np.isfinite(complianceA) and np.isfinite(complianceB)) else np.nan
        p_comp = safe_pct(complianceA, complianceB) if (np.isfinite(complianceA) and np.isfinite(complianceB)) else np.nan

        badge_vol = f"{_id_int(d_total)} ({_id_num(p_total,2,'%')})" if np.isfinite(p_total) else _id_int(d_total)
        badge_sla = (("\u2212" if d_sla < 0 else "+") + _sla_short_days(abs(d_sla), 2) + (f" ({p_sla:+.1f}%)" if np.isfinite(p_sla) else "")) if np.isfinite(d_sla) else "-"
        badge_comp = (f"{d_comp:+.1f} pts" + (f" ({p_comp:+.1f}%)" if np.isfinite(p_comp) else "")) if np.isfinite(d_comp) else "-"

        trx_sub = f"{labelA}: {_id_int(totalA)} \u2022 {labelB}: {_id_int(totalB)}"
        if np.isfinite(p_total):
            trx_sub += f" \u2022 \u0394: {badge_vol}"

        if has_sla and np.isfinite(meanA) and np.isfinite(meanB):
            sla_sub = (
                f"{labelA}: {_sla_short_days(meanA,2)} | {seconds_to_sla_format(meanA)}<br/>"
                f"{labelB}: {_sla_short_days(meanB,2)} | {seconds_to_sla_format(meanB)}"
            )
        else:
            sla_sub = "Data SLA tidak tersedia / belum terbaca (cek pilihan kolom SLA)."

        if kpi_days is not None and has_sla and np.isfinite(complianceB):
            comp_sub = f"Target KPI {float(kpi_days):.2f} hari \u2022 {labelA}: {complianceA:.1f}% \u2022 {labelB}: {complianceB:.1f}%"
        elif kpi_days is not None:
            comp_sub = f"Target KPI {float(kpi_days):.2f} hari"
        else:
            comp_sub = "Target KPI belum diatur di Tab Overview."

        html_cards = f"""
    <div class="kpi-wrap">
      <div class="kpi-card">
        <p class="kpi-title">Jumlah Transaksi (A vs B)</p>
        <p class="kpi-value">{_id_int(totalB)}</p>
        <span class="badge {badge_class(d_total)}">{badge_vol}</span>
        <div class="kpi-sub">{trx_sub}</div>
      </div>

      <div class="kpi-card">
        <p class="kpi-title">Rata-rata SLA (A vs B)</p>
        <p class="kpi-value">{_sla_short_days(meanB,2) if (has_sla and np.isfinite(meanB)) else "-"}</p>
        <span class="badge {badge_class(-1 if (np.isfinite(d_sla) and d_sla<0) else (1 if (np.isfinite(d_sla) and d_sla>0) else 0))}">{badge_sla}</span>
        <div class="kpi-sub">{sla_sub}</div>
      </div>

      <div class="kpi-card">
        <p class="kpi-title">Success Rate vs Target KPI</p>
        <p class="kpi-value">{(f"{complianceB:.1f}%") if (has_sla and np.isfinite(complianceB)) else "-"}</p>
        <span class="badge {badge_class(d_comp)}">{badge_comp}</span>
        <div class="kpi-sub">{comp_sub}</div>
      </div>
    </div>
    """
        st.markdown(html_cards, unsafe_allow_html=True)

        # Highlight ringkas
        vol_dir = "naik" if d_total > 0 else ("turun" if d_total < 0 else "stabil")
        spot = f"\u2022 Volume transaksi <b>{vol_dir}</b>: {_id_int(totalA)} \u2192 {_id_int(totalB)} (\u0394 {badge_vol})."
        if has_sla and np.isfinite(d_sla):
            sla_dir = "membaik" if d_sla < 0 else ("memburuk" if d_sla > 0 else "stabil")
            spot += f" \u2022 SLA <b>{sla_dir}</b>: <b>{_sla_short_days(meanA,2)}</b> \u2192 <b>{_sla_short_days(meanB,2)}</b> (\u0394 {badge_sla})."
        if kpi_days is not None and has_sla and np.isfinite(complianceB):
            spot += f" \u2022 Dengan target KPI <b>{float(kpi_days):.2f} hari</b>, {labelB} memenuhi target sebesar <b>{complianceB:.1f}%</b>."
        st.markdown(f"<div class='hero'>{spot}</div>", unsafe_allow_html=True)

        # (opsional) debug SLA
        with st.expander("\U0001f9ea Debug SLA (cek pembacaan detik)", expanded=False):
            st.write("Kolom SLA dipilih:", sla_pick)
            if "__SLA_SECONDS_ANALYSIS__" in dfA.columns:
                st.write("Sample A (seconds):", dfA["__SLA_SECONDS_ANALYSIS__"].dropna().head(10).tolist())
            if "__SLA_SECONDS_ANALYSIS__" in dfB.columns:
                st.write("Sample B (seconds):", dfB["__SLA_SECONDS_ANALYSIS__"].dropna().head(10).tolist())

        # -------------------------
        # Diagram 1 & 2 (per bulan, sumbu X Jan\u2013Des, warna = periode A vs B)
        # -------------------------
        st.markdown("### \U0001f4c8 Grafik Perbandingan (per Bulan)")

        def year_or_label(sel_periods, fallback_tag):
            ys = sorted({int(p.year) for p in sel_periods})
            if len(ys) == 1:
                return f"Tahun {ys[0]}"
            return fallback_tag

        seriesA = year_or_label(selA, "A")
        seriesB = year_or_label(selB, "B")

        month_order = [month_id[m] for m in range(1, 13)]

        # Diagram 1: jumlah transaksi per bulan
        def trx_by_monthnum(df):
            if df.empty:
                return {}
            g = df.groupby("PERIOD_M").size().reset_index(name="trx")
            g["m"] = g["PERIOD_M"].apply(lambda p: int(p.month))
            return g.groupby("m")["trx"].sum().to_dict()

        A_trx = trx_by_monthnum(dfA)
        B_trx = trx_by_monthnum(dfB)

        vol_month = pd.DataFrame({
            "Bulan": month_order,
            seriesA: [float(A_trx.get(m, 0)) for m in range(1, 13)],
            seriesB: [float(B_trx.get(m, 0)) for m in range(1, 13)],
        })

        vol_long = vol_month.melt(id_vars=["Bulan"], var_name="Periode", value_name="Jumlah Transaksi")
        fig_trx = px.bar(
            vol_long,
            x="Bulan",
            y="Jumlah Transaksi",
            color="Periode",
            barmode="group",
            category_orders={"Bulan": month_order},
            title=f"Diagram 1 \u2014 Jumlah Transaksi per Bulan ({seriesA} vs {seriesB})"
        )
        fig_trx.update_layout(xaxis_title=None, yaxis_title="Jumlah Transaksi", legend_title=None, height=430)
        st.plotly_chart(fig_trx, use_container_width=True)

        # Diagram 2: rata-rata SLA per bulan (hari)
        sla_month = pd.DataFrame({"Bulan": month_order})
        if has_sla and "__SLA_SECONDS_ANALYSIS__" in dfA.columns and "__SLA_SECONDS_ANALYSIS__" in dfB.columns:
            def mean_sla_days_by_month(df, sec_col):
                if df.empty:
                    return {}
                d = df.copy()
                d = d[d[sec_col].notna()].copy()
                if d.empty:
                    return {}
                g = d.groupby("PERIOD_M")[sec_col].mean().reset_index(name="sec")
                g["m"] = g["PERIOD_M"].apply(lambda p: int(p.month))
                g["days"] = g["sec"] / 86400.0
                return g.groupby("m")["days"].mean().to_dict()

            A_days = mean_sla_days_by_month(dfA, "__SLA_SECONDS_ANALYSIS__")
            B_days = mean_sla_days_by_month(dfB, "__SLA_SECONDS_ANALYSIS__")

            sla_month[seriesA] = [float(A_days.get(m, np.nan)) for m in range(1, 13)]
            sla_month[seriesB] = [float(B_days.get(m, np.nan)) for m in range(1, 13)]

            sla_long = sla_month.melt(id_vars=["Bulan"], var_name="Periode", value_name="Rata-rata SLA (hari)")
            fig_sla = px.line(
                sla_long,
                x="Bulan",
                y="Rata-rata SLA (hari)",
                color="Periode",
                markers=True,
                category_orders={"Bulan": month_order},
                title=f"Diagram 2 \u2014 Rata-rata SLA per Bulan ({seriesA} vs {seriesB})"
            )
            fig_sla.update_layout(xaxis_title=None, yaxis_title="Rata-rata SLA (hari)", legend_title=None, height=430)
            st.plotly_chart(fig_sla, use_container_width=True)
        else:
            st.info("Diagram 2 (SLA) tidak ditampilkan karena kolom SLA belum tersedia/terdeteksi atau nilainya tidak terbaca.")
            sla_month[seriesA] = [np.nan] * 12
            sla_month[seriesB] = [np.nan] * 12

        # ============================================================
        # BLOK POSTER EXECUTIVE SUMMARY \u2014 FIXED LAYOUT (NO OVERLAP)
        # ============================================================
        st.markdown("---")
        st.markdown("### \U0001f5bc\ufe0f Poster Executive Summary (Analisis)")

        # (opsional) animasi di UI saja
        gif_url = "https://media.giphy.com/media/l0MYt5jPR6QX5pnqM/giphy.gif"
        gif_bytes = _fetch_image_bytes(gif_url)
        if gif_bytes:
            st.image(gif_bytes, width=220)

        # Logo (kiri/kanan)
        logo_left_bytes = _fetch_image_bytes(LOGO_LEFT_URL) if "LOGO_LEFT_URL" in globals() else None
        logo_right_bytes = _fetch_image_bytes(LOGO_RIGHT_URL) if "LOGO_RIGHT_URL" in globals() else None

        c1, c2 = st.columns([1, 1])
        with c1:
            poster_title = st.text_input("Judul Poster", value="EXECUTIVE SUMMARY", key="ana_poster_title_v3")
        with c2:
            poster_subtitle = st.text_input("Sub Judul", value="Analisis SLA & Transaksi", key="ana_poster_subtitle_v3")

        headline = build_auto_headline(totalA, totalB, meanA, meanB, p_total, d_total) if "build_auto_headline" in globals() else ""

        @st.cache_data(show_spinner=False)
        def _gen_exec_poster_cached(payload: dict):
            png = make_exec_poster_png_v3(**payload)
            pdf = make_exec_poster_pdf_from_png(png)
            return png, pdf

        payload = dict(
            labelA=labelA, labelB=labelB,
            seriesA=seriesA, seriesB=seriesB,
            totalA=totalA, totalB=totalB, p_total=p_total, d_total=d_total,
            meanA=meanA, meanB=meanB,
            kpi_days=kpi_days, complianceB=complianceB, coverageB=coverageB,
            d_comp=d_comp, d_cov=d_cov,
            vol_month_df=vol_month,
            sla_month_df=sla_month,
            headline=headline,
            logo_left_bytes=logo_left_bytes,
            logo_right_bytes=logo_right_bytes,
            title=poster_title,
            subtitle=poster_subtitle,
        )

        png_bytes, pdf_bytes = _gen_exec_poster_cached(payload)

        st.image(png_bytes, caption="Preview Poster Executive Summary (layout sudah rapih & tidak overlap)", use_container_width=True)

        d1, d2 = st.columns(2)
        with d1:
            st.download_button(
                "\u2b07\ufe0f Download Poster PNG (WA)",
                data=png_bytes,
                file_name="Poster_Executive_Summary_Analisis.png",
                mime="image/png",
                use_container_width=True
            )
        with d2:
            st.download_button(
                "\u2b07\ufe0f Download Poster PDF (Email/Arsip)",
                data=pdf_bytes,
                file_name="Poster_Executive_Summary_Analisis.pdf",
                mime="application/pdf",
                use_container_width=True
            )


# =====================[ HELPERS PDF ]=====================
# ====================== IMPORTS ======================
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    Image as RLImage, PageBreak
)
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
import io, matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

# ====================== LOGO ASSET PDF (LOCAL) ======================
# Logo PDF dibaca langsung dari folder yang sama dengan app.py.
# Resolver juga memeriksa current working directory dan nama file secara
# case-insensitive agar tetap stabil saat dijalankan lokal maupun Streamlit Cloud.
try:
    PDF_APP_DIR = os.path.dirname(os.path.abspath(__file__))
except Exception:
    PDF_APP_DIR = os.getcwd()

PDF_LOGO_DANANTARA_NAME = "danantara.png"
PDF_LOGO_ASDP_NAME = "asdp_logo.png"


def _resolve_pdf_asset(filename):
    """Cari file aset PDF secara aman dan kembalikan absolute path-nya."""
    search_dirs = []
    for directory in (PDF_APP_DIR, os.getcwd()):
        directory = os.path.abspath(directory)
        if directory not in search_dirs:
            search_dirs.append(directory)

    # Pencarian nama persis terlebih dahulu.
    for directory in search_dirs:
        candidate = os.path.join(directory, filename)
        if os.path.isfile(candidate):
            return candidate

    # Fallback case-insensitive untuk Linux/Streamlit Cloud.
    target_lower = filename.lower()
    for directory in search_dirs:
        try:
            for entry in os.listdir(directory):
                if entry.lower() == target_lower:
                    candidate = os.path.join(directory, entry)
                    if os.path.isfile(candidate):
                        return candidate
        except OSError:
            continue

    searched = ", ".join(search_dirs)
    raise FileNotFoundError(
        f"Aset PDF '{filename}' tidak ditemukan. Folder yang diperiksa: {searched}"
    )


def _validate_pdf_logo_assets():
    """Pastikan kedua logo tersedia sebelum laporan PDF dibuat."""
    return {
        "danantara": _resolve_pdf_asset(PDF_LOGO_DANANTARA_NAME),
        "asdp": _resolve_pdf_asset(PDF_LOGO_ASDP_NAME),
    }

# ====================== STYLES ======================
_styles = getSampleStyleSheet()
_styles.add(ParagraphStyle(name="CoverTitle", fontName="Helvetica-Bold", fontSize=30, leading=34, alignment=1, spaceAfter=12))
_styles.add(ParagraphStyle(name="CoverSub",   fontName="Helvetica-Bold", fontSize=16, leading=20, alignment=1, spaceAfter=20))
_styles.add(ParagraphStyle(name="HeadingCenter", fontName="Helvetica-Bold", fontSize=20, leading=24, alignment=1, spaceAfter=12, textColor=colors.HexColor("#0f172a")))
_styles.add(ParagraphStyle(name="TOCItem", fontName="Helvetica", fontSize=13, leading=18, alignment=0, leftIndent=0))
_styles.add(ParagraphStyle(name="Narr", fontName="Helvetica", fontSize=11, leading=15, alignment=1, spaceBefore=8, spaceAfter=8))
_styles.add(ParagraphStyle(name="KPI", fontName="Helvetica-Bold", fontSize=12, leading=15, alignment=1, spaceAfter=10))
_styles.add(ParagraphStyle(name="SmallRight", fontName="Helvetica", fontSize=9, alignment=2))

# ====================== HELPERS ======================
def _img_reader(image_source):
    """Buat ImageReader ReportLab dari local path/bytes tanpa menelan error."""
    if isinstance(image_source, (bytes, bytearray)):
        return ImageReader(io.BytesIO(image_source))
    return ImageReader(str(image_source))


def _draw_pdf_logo(canvas, image_path, x, y, width, height, label="Logo"):
    """Gambar logo dengan aspect ratio terjaga dan error yang informatif."""
    try:
        canvas.drawImage(
            _img_reader(image_path),
            x,
            y,
            width=width,
            height=height,
            preserveAspectRatio=True,
            anchor="c",
            mask="auto",
        )
        return True
    except Exception as exc:
        print(
            f"[PDF LOGO ERROR] {label} gagal dimuat dari '{image_path}': "
            f"{type(exc).__name__}: {exc}"
        )
        return False

def _plot_to_rlimage(fig, w_cm=11, h_cm=6, dpi=150):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", dpi=dpi)
    plt.close(fig)
    buf.seek(0)
    return RLImage(buf, width=w_cm*cm, height=h_cm*cm)

def _nice_table(data, colWidths=None, header_bg="#0ea5e9", align="CENTER"):
    tbl = Table(data, colWidths=colWidths, hAlign=align)
    tbl.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,0),colors.HexColor(header_bg)),
        ("TEXTCOLOR",(0,0),(-1,0),colors.white),
        ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),
        ("FONTSIZE",(0,0),(-1,0),11),
        ("ALIGN",(0,0),(-1,0),"CENTER"),
        ("GRID",(0,0),(-1,-1),0.5,colors.HexColor("#d1d5db")),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f8fafc")]),
        ("FONTSIZE",(0,1),(-1,-1),10),
        ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("TOPPADDING",(0,0),(-1,-1),6),
        ("BOTTOMPADDING",(0,0),(-1,-1),6),
    ]))
    return tbl

def _toc_row(title, page, dots_len=80):
    dots = "." * dots_len
    tbl = Table(
        [[Paragraph(title, _styles["TOCItem"]),
          Paragraph(dots, _styles["TOCItem"]),
          Paragraph(page, _styles["TOCItem"])]],
        colWidths=[12*cm, 11*cm, 1.5*cm],
        hAlign="CENTER"
    )
    tbl.setStyle(TableStyle([
        ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("LEFTPADDING",(0,0),(-1,-1),0),
        ("RIGHTPADDING",(0,0),(-1,-1),0),
        ("FONTSIZE",(0,0),(-1,-1),12),
    ]))
    return tbl

# ====================== NARRASI HELPERS ======================
def _narasi_overview(avg_days, kpi_target_days):
    if avg_days is None: return "Data KEUANGAN tidak tersedia."
    if kpi_target_days is None: return f"Rata-rata SLA KEUANGAN {avg_days:.2f} hari."
    status = "di bawah" if avg_days <= kpi_target_days else "di atas"
    return f"Rata-rata SLA KEUANGAN {avg_days:.2f} hari, {status} target KPI {kpi_target_days:.2f} hari."

def _narasi_top_bottom(series_days):
    if series_days is None or len(series_days)==0: return "Tidak ada data."
    s = pd.Series(series_days).dropna().sort_values()
    if s.empty: return "Tidak ada data."
    lo, hi = s.index[0], s.index[-1]
    return f"Proses tercepat: {lo} ({s.iloc[0]:.2f} hari). Terlama: {hi} ({s.iloc[-1]:.2f} hari)."

def _narasi_tren(df_days):
    desc=[]
    for col in df_days.columns:
        s = df_days[col].dropna()
        if len(s)>=2:
            delta = s.iloc[-1]-s.iloc[0]
            arah = "naik" if delta>0 else ("turun" if delta<0 else "stabil")
            desc.append(f"{col}: {arah} {abs(delta):.2f} hari")
    return "Ringkasan tren: " + "; ".join(desc) if desc else "Tren belum dapat dianalisis."

def _narasi_transaksi(trans_df):
    if trans_df.empty: return "Tidak ada data transaksi."
    peak = trans_df.loc[trans_df["Jumlah"].idxmax()]
    low  = trans_df.loc[trans_df["Jumlah"].idxmin()]
    mean = trans_df["Jumlah"].mean()
    return f"Rata-rata transaksi {mean:.1f}. Tertinggi {peak['Periode']} ({int(peak['Jumlah'])}), terendah {low['Periode']} ({int(low['Jumlah'])})."

# ====================== HEADER & FOOTER ======================
def _first_page(canvas, doc):
    """Logo cover PDF: Danantara kiri, ASDP kanan, dan ASDP utama di tengah."""
    canvas.saveState()
    pw, ph = landscape(A4)

    try:
        logos = _validate_pdf_logo_assets()

        _draw_pdf_logo(
            canvas,
            logos["danantara"],
            1.5 * cm,
            ph - 3.45 * cm,
            4.8 * cm,
            1.55 * cm,
            "Danantara - Cover",
        )

        _draw_pdf_logo(
            canvas,
            logos["asdp"],
            pw - 5.0 * cm,
            ph - 3.65 * cm,
            3.2 * cm,
            2.15 * cm,
            "ASDP - Cover Header",
        )

        _draw_pdf_logo(
            canvas,
            logos["asdp"],
            (pw - 5.4 * cm) / 2,
            ph - 9.35 * cm,
            5.4 * cm,
            4.0 * cm,
            "ASDP - Cover Center",
        )
    finally:
        canvas.restoreState()


def _later_pages(canvas, doc):
    """Logo header dan nomor halaman untuk seluruh halaman setelah cover."""
    canvas.saveState()
    pw, ph = landscape(A4)

    try:
        logos = _validate_pdf_logo_assets()

        _draw_pdf_logo(
            canvas,
            logos["danantara"],
            1.5 * cm,
            ph - 3.45 * cm,
            4.8 * cm,
            1.55 * cm,
            "Danantara - Header",
        )

        _draw_pdf_logo(
            canvas,
            logos["asdp"],
            pw - 5.0 * cm,
            ph - 3.65 * cm,
            3.2 * cm,
            2.15 * cm,
            "ASDP - Header",
        )

        canvas.setFont("Helvetica", 9)
        canvas.setFillColor(colors.HexColor("#475569"))
        canvas.drawRightString(
            pw - 1.6 * cm,
            1.05 * cm,
            f"Halaman {doc.page}",
        )
    finally:
        canvas.restoreState()

# ====================== MAIN FUNCTION ======================
def generate_pdf_report_v6(df_ord, selected_periode, periode_col, available_sla_cols, proses_cols, kpi_target_days=None):
    # Fail-fast dengan pesan jelas jika file logo belum ikut ter-deploy.
    _validate_pdf_logo_assets()

    df = df_ord.copy()
    df[periode_col] = df[periode_col].astype(str)
    categories = [str(p) for p in selected_periode]
    df[periode_col] = pd.Categorical(df[periode_col], categories=categories, ordered=True)
    df_filt = df[df[periode_col].notna()].sort_values(periode_col)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4),
                            leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=3.6*cm, bottomMargin=2*cm)
    story = []

    # === Cover
    story.append(Spacer(1, 7*cm))
    story.append(Paragraph("LAPORAN SLA VERIFIKASI DOKUMEN PENAGIHAN PT ASDP INDONESIA FERRY (PERSERO)", _styles["CoverTitle"]))
    if selected_periode:
        story.append(Paragraph(f"PERIODE: {str(selected_periode[0]).upper()} \u2013 {str(selected_periode[-1]).upper()}", _styles["CoverSub"]))
    story.append(PageBreak())

    # === TOC
    story.append(Paragraph("DAFTAR ISI", _styles["HeadingCenter"]))
    story.append(Spacer(1,0.6*cm))
    toc_map=[("OVERVIEW","3"),("SLA PER PROSES","4"),("SLA PER JENIS TRANSAKSI","5"),
             ("TREN SLA","6"),("JUMLAH TRANSAKSI","8"),("KESIMPULAN","9")]
    for t,p in toc_map:
        story.append(_toc_row(t,p,dots_len=70))
        story.append(Spacer(1,0.2*cm))
    story.append(PageBreak())

    # === Page 3: Overview
    story.append(Paragraph("OVERVIEW", _styles["HeadingCenter"]))
    total_trans = len(df_filt)
    avg_keu_days = None
    if "KEUANGAN" in df_filt.columns:
        avg_keu_days = float((df_filt["KEUANGAN"].mean()/86400.0).round(2))
    kpi_lines = [f"<b>JUMLAH TRANSAKSI</b>: {total_trans:,}"]
    if avg_keu_days: kpi_lines.append(f"<b>RATA-RATA SLA KEUANGAN</b>: {avg_keu_days:.2f} HARI")
    if kpi_target_days: kpi_lines.append(f"<b>TARGET KPI</b>: {kpi_target_days:.2f} HARI")
    story.append(Paragraph("<br/>".join(kpi_lines), _styles["KPI"]))
    if "KEUANGAN" in df_filt.columns:
        df_keu=df_filt.groupby(periode_col)["KEUANGAN"].mean().reindex(categories).reset_index()
        df_keu["SLA (hari)"]=(df_keu["KEUANGAN"]/86400.0).round(2)
        df_keu.rename(columns={periode_col:"Periode"}, inplace=True)
        tbl=_nice_table([["Periode","SLA (hari)"]]+df_keu[["Periode","SLA (hari)"]].astype(str).values.tolist(), colWidths=[4*cm,4*cm])
        fig,ax=plt.subplots(figsize=(7,4))
        ax.plot(df_keu["Periode"],df_keu["SLA (hari)"],marker="o",color="#0ea5e9")
        ax.tick_params(axis="x",rotation=45)
        if kpi_target_days: ax.axhline(y=kpi_target_days,ls="--",c="r")
        chart=_plot_to_rlimage(fig,w_cm=13,h_cm=7)
        pair=Table([[chart,tbl]],colWidths=[13*cm,8*cm],hAlign="CENTER")
        pair.setStyle([("LEFTPADDING",(0,0),(-1,-1),0),("RIGHTPADDING",(0,0),(-1,-1),0)])
        story.append(pair)
        story.append(Spacer(1,0.5*cm))
    story.append(PageBreak())
    
    # === Page 4: SLA PER PROSES
    story.append(Paragraph("SLA PER PROSES", _styles["HeadingCenter"]))
    valid_proc=[c for c in (proses_cols or []) if c in df_filt.columns]
    if valid_proc:
        dfp=(df_filt[valid_proc].mean()/86400.0).round(2)
        tbl=_nice_table([["Proses","SLA (hari)"]]+[[i,f"{v:.2f}"] for i,v in dfp.items()])
        fig,ax=plt.subplots(figsize=(7,4))
        ax.bar(dfp.index,dfp.values,color="#0ea5e9")
        ax.tick_params(axis="x",rotation=45)
        chart=_plot_to_rlimage(fig,w_cm=13,h_cm=7)

        # Layout \u2192 Grafik kiri, tabel kanan, sejajar atas
        pair=Table([[chart,tbl]],colWidths=[13*cm,8*cm],hAlign="CENTER")
        pair.setStyle([
            ("LEFTPADDING",(0,0),(-1,-1),0),
            ("RIGHTPADDING",(0,0),(-1,-1),0),
            ("VALIGN",(0,0),(-1,-1),"TOP"),   # <<< ini penting: sejajarkan ke atas
        ])
        story.append(pair)

        story.append(Spacer(1,0.5*cm))
        narasi_tbl=Table(
            [[Paragraph(_narasi_top_bottom(dfp),_styles["Narr"])]],
            colWidths=[21*cm],
            hAlign="CENTER"
        )
        story.append(narasi_tbl)
    story.append(PageBreak())

    # === Page 5: SLA PER JENIS TRANSAKSI
    story.append(Paragraph("SLA PER JENIS TRANSAKSI", _styles["HeadingCenter"]))
    jns_candidates=["JENIS_TRANSAKSI","JENIS TRANSAKSI","Jenis Transaksi","Jenis_Transaksi","jenis_transaksi"]
    jns_col=next((c for c in jns_candidates if c in df_filt.columns),None)
    main_sla="KEUANGAN" if "KEUANGAN" in df_filt.columns else (available_sla_cols[0] if available_sla_cols else None)
    if jns_col and main_sla:
        dfj=df_filt.groupby(jns_col)[main_sla].agg(["count","mean"]).reset_index()
        dfj["SLA (hari)"]=(dfj["mean"]/86400.0).round(2)
        dfj=dfj.sort_values("SLA (hari)",ascending=False)
        tbl=_nice_table([["Jenis Transaksi","Jumlah","SLA (hari)"]]+dfj[[jns_col,"count","SLA (hari)"]].astype(str).values.tolist())
        story.append(tbl)
        story.append(Spacer(1,0.5*cm))
        story.append(Paragraph(_narasi_top_bottom(pd.Series(dfj["SLA (hari)"].values,index=dfj[jns_col].values)),_styles["Narr"]))
    story.append(PageBreak())

    # === Page 6: TREN SLA (adaptif)
    story.append(Paragraph("TREN SLA", _styles["HeadingCenter"]))
    valid_sla=[c for c in (available_sla_cols or []) if c in df_filt.columns]
    if valid_sla:
        trend=df_filt.groupby(periode_col)[valid_sla].mean().reindex(categories)
        trend_days=(trend/86400.0).round(2)

        if len(valid_sla) <= 3:
            # --- Layout A: grafik kiri, tabel kanan ---
            data=[["Periode"]+valid_sla]+trend_days.reset_index().astype(str).values.tolist()
            tbl=_nice_table(data, colWidths=[4*cm]+[4*cm]*len(valid_sla))
            fig,ax=plt.subplots(figsize=(7,4))
            for c in valid_sla:
                ax.plot(trend_days.index.astype(str),trend_days[c],marker="o",label=c)
            ax.legend(fontsize=8)
            ax.tick_params(axis="x",rotation=45)
            chart=_plot_to_rlimage(fig,w_cm=13,h_cm=7)
            pair=Table([[chart,tbl]],colWidths=[13*cm,8*cm],hAlign="CENTER")
            pair.setStyle([
                ("LEFTPADDING",(0,0),(-1,-1),0),
                ("RIGHTPADDING",(0,0),(-1,-1),0),
                ("VALIGN",(0,0),(-1,-1),"TOP"),
            ])
            story.append(pair)

        else:
            # --- Layout B: grafik atas, tabel bawah ---
            fig,ax=plt.subplots(figsize=(10,4))
            for c in valid_sla:
                ax.plot(trend_days.index.astype(str),trend_days[c],marker="o",label=c)
            ax.legend(fontsize=8,ncol=2)
            ax.tick_params(axis="x",rotation=45)
            story.append(_plot_to_rlimage(fig,w_cm=21,h_cm=8))
            story.append(Spacer(1,0.4*cm))

            data=[["Periode"]+valid_sla]+trend_days.reset_index().astype(str).values.tolist()
            col_w=[4*cm]+[ (21-4)/len(valid_sla)*cm ]*len(valid_sla)
            tbl=_nice_table(data, colWidths=col_w)
            tbl.setStyle([
                ("FONTSIZE",(0,0),(-1,-1),9),
                ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
            ])
            story.append(tbl)

        # --- Narasi ---
        story.append(Spacer(1,0.5*cm))
        narasi_tbl=Table([[Paragraph(_narasi_tren(trend_days),_styles["Narr"])]],
                         colWidths=[21*cm], hAlign="CENTER")
        story.append(narasi_tbl)

    story.append(PageBreak())

    # === Page 7: JUMLAH TRANSAKSI
    story.append(Paragraph("JUMLAH TRANSAKSI", _styles["HeadingCenter"]))
    trans=df_filt.groupby(periode_col).size().reindex(categories).reset_index(name="Jumlah").rename(columns={periode_col:"Periode"})
    tbl=_nice_table([["Periode","Jumlah"]]+trans.astype(str).values.tolist())
    fig,ax=plt.subplots(figsize=(7,4))
    ax.bar(trans["Periode"],trans["Jumlah"],color="#14b8a6"); ax.tick_params(axis="x",rotation=45)
    chart=_plot_to_rlimage(fig,w_cm=13,h_cm=7)
    pair=Table([[chart,tbl]],colWidths=[13*cm,8*cm],hAlign="CENTER")
    pair.setStyle([("LEFTPADDING",(0,0),(-1,-1),0),("RIGHTPADDING",(0,0),(-1,-1),0)])
    story.append(pair)
    story.append(Spacer(1,0.5*cm))
    narasi_tbl=Table([[Paragraph(_narasi_transaksi(trans),_styles["Narr"])]],colWidths=[21*cm],hAlign="CENTER")
    story.append(narasi_tbl)
    story.append(PageBreak())

    # === Page 8: KESIMPULAN
    story.append(Paragraph("KESIMPULAN", _styles["HeadingCenter"]))

    # rangkum otomatis dari halaman-halaman sebelumnya
    summary_parts = []
    if "KEUANGAN" in df_filt.columns:
        summary_parts.append(_narasi_overview(avg_keu_days, kpi_target_days))
    if 'valid_proc' in locals() and valid_proc:
        dfp_days = (df_filt[valid_proc].mean()/86400.0).round(2)
        summary_parts.append(_narasi_top_bottom(dfp_days))
    if 'valid_sla' in locals() and valid_sla:
        trend_days_all = (df_filt.groupby(periode_col)[valid_sla].mean()/86400.0).round(2).reindex(categories)
        summary_parts.append(_narasi_tren(trend_days_all))
    # transaksi
    summary_parts.append(_narasi_transaksi(trans.copy()))

    story.append(Paragraph(" ".join(summary_parts), _styles["Narr"]))

    # rekomendasi eye-catching (blok lebar)
    recs = [
        "Pertahankan proses yang sudah efisien.",
        "Prioritaskan perbaikan pada SLA terlama.",
        "Analisis akar masalah pada periode outlier.",
        "Optimalkan SDM saat puncak transaksi.",
        "Perkuat monitoring KPI (real-time alert).",
        "Evaluasi otomasi pada aktivitas manual."
    ]
    rec_tbl = _nice_table(
        [["REKOMENDASI PRIORITAS"]] + [[f"\u2022 {r}"] for r in recs],
        colWidths=[25.5*cm],
        header_bg="#0ea5e9",
        align="CENTER"
    )
    story.append(Spacer(1, 0.6*cm))
    story.append(rec_tbl)

    story.append(Spacer(1, 0.6*cm))
    story.append(Paragraph("Laporan ini dihasilkan otomatis oleh SLA Dashboard.", _styles["SmallRight"]))

    # Build PDF
    doc.build(story, onFirstPage=_first_page, onLaterPages=_later_pages)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes

# ====================== PDF HI-TECH (tambahan, laporan klasik tetap ada) ======================
def generate_pdf_report_hitech(df_ord, selected_periode, periode_col, available_sla_cols, proses_cols,
                               kpi_target_days=None):
    """Laporan bergaya Hi-Tech. Perhitungan sama dengan generate_pdf_report_v6."""
    import sla_pdf_hitech as _hi

    logos = _validate_pdf_logo_assets()
    try:
        font_path = _resolve_pdf_asset("Anton-Regular.ttf")
    except Exception:
        font_path = None

    df = df_ord.copy()
    df[periode_col] = df[periode_col].astype(str)
    categories = [str(p) for p in selected_periode]
    df[periode_col] = pd.Categorical(df[periode_col], categories=categories, ordered=True)
    df_filt = df[df[periode_col].notna()].sort_values(periode_col)

    def _f(v):
        try:
            v = float(v)
            return None if v != v else v
        except Exception:
            return None

    total_trans = int(len(df_filt))
    avg_keu = None
    keu_series = [None] * len(categories)
    if "KEUANGAN" in df_filt.columns:
        avg_keu = _f(df_filt["KEUANGAN"].mean() / 86400.0)
        s = df_filt.groupby(periode_col, observed=False)["KEUANGAN"].mean().reindex(categories) / 86400.0
        keu_series = [_f(v) for v in s.values]

    # proses
    valid_proc = [c for c in (proses_cols or []) if c in df_filt.columns]
    proc = {"names": [], "days": []}
    dfp = None
    if valid_proc:
        dfp = (df_filt[valid_proc].mean() / 86400.0).round(2)
        proc = {"names": [str(i) for i in dfp.index], "days": [_f(v) for v in dfp.values]}

    # jenis transaksi
    jenis = []
    dfj = None
    jns_col = next((c for c in ["JENIS_TRANSAKSI", "JENIS TRANSAKSI", "Jenis Transaksi", "Jenis_Transaksi",
                                "jenis_transaksi"] if c in df_filt.columns), None)
    main_sla = "KEUANGAN" if "KEUANGAN" in df_filt.columns else (available_sla_cols[0] if available_sla_cols else None)
    if jns_col and main_sla:
        dfj = df_filt.groupby(jns_col, observed=False)[main_sla].agg(["count", "mean"]).reset_index()
        dfj = dfj[dfj["count"] > 0]
        dfj["hari"] = (dfj["mean"] / 86400.0).round(2)
        dfj = dfj.sort_values("hari", ascending=False)
        jenis = [(str(r[jns_col]), int(r["count"]), _f(r["hari"])) for _, r in dfj.iterrows()]

    # tren
    valid_sla = [c for c in (available_sla_cols or []) if c in df_filt.columns]
    trend = {"periods": categories, "series": {}}
    trend_days = None
    if valid_sla:
        trend_days = (df_filt.groupby(periode_col, observed=False)[valid_sla].mean().reindex(categories) / 86400.0).round(2)
        trend["series"] = {str(c): [_f(v) for v in trend_days[c].values] for c in valid_sla}

    # jumlah transaksi
    trans = df_filt.groupby(periode_col, observed=False).size().reindex(categories).reset_index(name="Jumlah")
    trans = trans.rename(columns={periode_col: "Periode"})
    trans["Jumlah"] = trans["Jumlah"].fillna(0)
    trx_counts = [int(v) for v in trans["Jumlah"].values]

    narr = {
        "overview": _narasi_overview(avg_keu, kpi_target_days),
        "proses": _narasi_top_bottom(dfp) if dfp is not None else "Data proses tidak tersedia.",
        "jenis": _narasi_top_bottom(pd.Series(dfj["hari"].values, index=dfj[jns_col].values)) if dfj is not None and len(dfj) else "",
        "tren": _narasi_tren(trend_days) if trend_days is not None else "Tren belum dapat dianalisis.",
        "trx": _narasi_transaksi(trans.copy()) if len(trans) else "Tidak ada data transaksi.",
    }
    summary = " ".join(v for v in (narr["overview"], narr["proses"], narr["tren"], narr["trx"]) if v)
    recs = [
        "Pertahankan proses yang sudah efisien.",
        "Prioritaskan perbaikan pada SLA terlama.",
        "Analisis akar masalah pada periode outlier.",
        "Optimalkan SDM saat puncak transaksi.",
        "Perkuat monitoring KPI (real-time alert).",
        "Evaluasi otomasi pada aktivitas manual.",
    ]
    period_label = ""
    if selected_periode:
        period_label = f"{str(selected_periode[0]).upper()} \u2013 {str(selected_periode[-1]).upper()}"

    data = {
        "period_label": period_label, "total_trx": total_trans, "avg_keu_days": avg_keu,
        "kpi_days": _f(kpi_target_days), "periods": categories, "keu_series": keu_series,
        "proc": proc, "jenis": jenis, "trend": trend, "trx_counts": trx_counts,
        "narr": narr, "summary": summary, "recs": recs,
    }
    return _hi.build_report(data, logos["danantara"], logos["asdp"], font_path)


# ====================== STREAMLIT TAB: PDF v6 ======================
@st.cache_data(show_spinner=False, max_entries=6)
def _pdf_hitech_cached(source_version: str, periods: tuple, kpi_value, nonce: int, _filtered_df,
                       _period_col, _available_sla, _process_cols):
    """Hi-Tech PDF. 'nonce' ikut kunci cache agar kutipan penutup bisa diacak ulang."""
    return generate_pdf_report_hitech(
        df_ord=_filtered_df,
        selected_periode=list(periods),
        periode_col=_period_col,
        available_sla_cols=list(_available_sla),
        proses_cols=list(_process_cols),
        kpi_target_days=kpi_value,
    )


@st.cache_data(show_spinner=False, max_entries=6)
def _pdf_report_cached(source_version: str, periods: tuple, kpi_value, _filtered_df,
                       _period_col, _available_sla, _process_cols):
    """Generate full PDF only when report tab opens; same inputs reuse bytes."""
    return generate_pdf_report_v6(
        df_ord=_filtered_df,
        selected_periode=list(periods),
        periode_col=_period_col,
        available_sla_cols=list(_available_sla),
        proses_cols=list(_process_cols),
        kpi_target_days=kpi_value,
    )


if (not _SLA_LAZY_TABS) or (bool(getattr(tab_report, "open", False)) and bool(getattr(tab_pdf, "open", False))):
    with tab_pdf:
        st.subheader("\U0001f4d1 Laporan SLA")

        try:
            import random as _pdf_rnd
            try:
                _kpi_for_pdf = load_kpi()
                _kpi_for_pdf = float(_kpi_for_pdf) if _kpi_for_pdf not in (None, "") else None
            except Exception:
                _kpi_for_pdf = None
            if "pdf_quote_nonce" not in st.session_state:
                st.session_state["pdf_quote_nonce"] = _pdf_rnd.SystemRandom().randrange(1, 10**9)

            def _renew_pdf_quote():
                st.session_state["pdf_quote_nonce"] = _pdf_rnd.SystemRandom().randrange(1, 10**9)

            pdf_bytes = None
            try:
                pdf_bytes = _pdf_hitech_cached(
                    _sla_source_version,
                    tuple(selected_periode),
                    _kpi_for_pdf,
                    st.session_state["pdf_quote_nonce"],
                    df_filtered,
                    periode_col,
                    tuple(available_sla_cols),
                    tuple(proses_grafik_cols),
                )
                st.caption("Tampilan Hi-Tech: sampul, daftar isi, grafik neon, dan kutipan penyemangat acak di halaman penutup.")
                st.download_button(
                    "\u2b07\ufe0f Download Laporan PDF (Hi-Tech)",
                    data=pdf_bytes,
                    file_name="LAPORAN_SLA_VERIFIKASI_DOKUMEN_PENAGIHAN.pdf",
                    mime="application/pdf",
                    on_click=_renew_pdf_quote,
                )
                st.button("\U0001f504 Buat ulang dengan kutipan baru", on_click=_renew_pdf_quote)
                st.success("PDF siap diunduh \u2705")
            except Exception as _hi_err:
                import traceback
                traceback.print_exc()
                st.warning(f"Tampilan Hi-Tech belum bisa dibuat ({type(_hi_err).__name__}: {_hi_err}). "
                           "Memakai laporan klasik.")
                pdf_bytes = None

            # Laporan klasik tetap tersedia (cadangan dan pilihan).
            _classic_args = (
                _sla_source_version,
                tuple(selected_periode),
                _kpi_for_pdf,
                df_filtered,
                periode_col,
                tuple(available_sla_cols),
                tuple(proses_grafik_cols),
            )
            _classic_bytes = _pdf_report_cached(*_classic_args) if pdf_bytes is None else None
            if pdf_bytes is None:
                st.download_button(
                    "\u2b07\ufe0f Download Laporan PDF",
                    data=_classic_bytes,
                    file_name="LAPORAN_SLA_VERIFIKASI_DOKUMEN_PENAGIHAN.pdf",
                    mime="application/pdf"
                )
                st.success("PDF siap diunduh \u2705")
            else:
                with st.expander("Laporan versi klasik"):
                    if st.checkbox("Siapkan versi klasik", key="pdf_classic_on"):
                        st.download_button(
                            "\u2b07\ufe0f Download Laporan PDF (klasik)",
                            data=_pdf_report_cached(*_classic_args),
                            file_name="LAPORAN_SLA_KLASIK.pdf",
                            mime="application/pdf",
                            key="dl_pdf_classic",
                        )
        except Exception as e:
            import traceback
            st.error(f"Gagal membuat PDF: {type(e).__name__}: {e}")
            traceback.print_exc()

# ==========================================================
#  SELA v11 Core Intelligence (v10 voice & avatar preserved)
#  - Avatar wanita natural (ringan, CSS/SVG)
#  - Voice input via Web Speech API
#  - Voice output via Speech Synthesis
#  - Jawaban natural berbasis data aktif dashboard
# ==========================================================
import streamlit.components.v1 as components
import json
import pandas as pd
import numpy as np
import re


def _format_num_id(val):
    try:
        v = float(val)
        if abs(v) >= 1000:
            return f"{v:,.0f}".replace(",", ".")
        if float(v).is_integer():
            return str(int(v))
        return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return str(val)


def _format_days_text(days):
    try:
        d = float(days)
    except Exception:
        return "0 hari"
    if d < 0:
        d = 0
    total_seconds = int(round(d * 86400))
    dd = total_seconds // 86400
    hh = (total_seconds % 86400) // 3600
    mm = (total_seconds % 3600) // 60
    if dd > 0:
        return f"{dd} hari {hh} jam {mm} menit"
    if hh > 0:
        return f"{hh} jam {mm} menit"
    return f"{mm} menit"


def _safe_mode(series):
    try:
        mode = series.mode(dropna=True)
        return None if mode.empty else str(mode.iloc[0])
    except Exception:
        return None


def _choose_col(cols, candidates):
    norm = {str(c).strip().upper(): c for c in cols}
    for cand in candidates:
        if cand.upper() in norm:
            return norm[cand.upper()]
    for c in cols:
        cu = str(c).strip().upper()
        if any(k.upper() in cu for k in candidates):
            return c
    return None


def _sela_month_year_from_period(value):
    """Same canonical month/year as the global filter, including Indonesian labels."""
    parsed = parse_period_label_to_timestamp(value)
    empty = {"year": None, "month": None, "month_name": None, "month_key": None}
    if pd.isna(parsed):
        return empty
    months = ("Januari", "Februari", "Maret", "April", "Mei", "Juni",
              "Juli", "Agustus", "September", "Oktober", "November", "Desember")
    year, month = int(parsed.year), int(parsed.month)
    return {
        "year": str(year), "month": month, "month_name": months[month - 1],
        "month_key": f"{year:04d}-{month:02d}",
    }


def _sela_valid_average_days(values):
    """Return null for no valid SLA; never imply zero duration for missing values."""
    series = pd.to_numeric(values, errors="coerce")
    if not series.notna().any():
        return None
    return round(float(series.mean()) / 86400.0, 10)


@st.cache_data(show_spinner=False, max_entries=6)
def _sela_history_summary_cached(source_version: str, period_col: str, _raw_df: pd.DataFrame):
    """Monthly/annual historical aggregates; only runs when SELA is opened.

    Caching is keyed on the same file-version used by the dashboard. The raw frame
    is excluded from the cache hash since the source version invalidates it.
    No vendor names or transaction-level records are added to this cache output.
    """
    empty = {"history_month_stats": [], "history_year_stats": [], "total_rows": 0}
    if _raw_df is None or _raw_df.empty or period_col not in _raw_df.columns:
        return empty

    if "PERIODE_DATETIME" in _raw_df.columns:
        timestamps = pd.to_datetime(_raw_df["PERIODE_DATETIME"], errors="coerce")
    else:
        raw_labels = _raw_df[period_col].astype(str)
        lookup = {name: parse_period_label_to_timestamp(name) for name in raw_labels.unique()}
        timestamps = pd.to_datetime(raw_labels.map(lookup), errors="coerce")

    valid = timestamps.notna()
    if not bool(valid.any()):
        return empty

    months = timestamps.loc[valid].dt.strftime("%Y-%m")
    data = pd.DataFrame({"month_key": months.to_numpy()}, index=_raw_df.index[valid])
    stage_columns = [c for c in ("FUNGSIONAL", "VENDOR", "KEUANGAN", "PERBENDAHARAAN", "TOTAL WAKTU")
                     if c in _raw_df.columns]
    for stage in stage_columns:
        # Reuse the same parser as the dashboard, so SLA numbers do not diverge.
        data[stage] = pd.to_numeric(_raw_df.loc[valid, stage].map(parse_sla), errors="coerce")

    month_rows = []
    for month_key, group in data.groupby("month_key", sort=True):
        row = {"month_key": str(month_key), "year": str(month_key)[:4],
               "month": int(str(month_key)[5:7]), "count": int(len(group))}
        for stage in stage_columns:
            good = group[stage].dropna()
            row[stage] = round(float(good.mean()) / 86400.0, 10) if len(good) else None
            row[f"{stage}_valid"] = int(len(good))
            row[f"{stage}_sum_seconds"] = float(good.sum())
        month_rows.append(row)

    # Aggregate from unrounded seconds, never average month averages.
    year_rows = []
    for year, group in data.groupby(data["month_key"].str[:4], sort=True):
        present_months = sorted(int(month[5:7]) for month in group["month_key"].unique())
        row = {"year": str(year), "count": int(len(group)),
               "months_present": present_months, "latest_month": max(present_months),
               "month_count": len(present_months)}
        for stage in stage_columns:
            good = group[stage].dropna()
            row[stage] = round(float(good.mean()) / 86400.0, 10) if len(good) else None
            row[f"{stage}_valid"] = int(len(good))
        year_rows.append(row)
    return {"history_month_stats": month_rows,
            "history_year_stats": year_rows,
            "total_rows": int(len(data))}


def _sela_rank_groups(df, name_col, limit=15):
    """Vectorized top groups: avoids Python iteration over 90k unique requests."""
    if name_col is None or name_col not in df.columns or df.empty:
        return []
    if "TOTAL WAKTU" in df.columns:
        aggregate = df.groupby(name_col, dropna=False, sort=False)["TOTAL WAKTU"].agg(
            ["size", "mean"]
        ).reset_index()
        aggregate["_avg"] = aggregate["mean"] / 86400.0
        aggregate = aggregate.sort_values(["_avg", "size"], ascending=[False, False],
                                          kind="stable", na_position="last").head(limit)
    else:
        aggregate = df.groupby(name_col, dropna=False, sort=False).size().reset_index(name="size")
        aggregate = aggregate.sort_values("size", ascending=False, kind="stable").head(limit)
    results = []
    for row in aggregate.to_dict("records"):
        entry = {"name": str(row[name_col]), "count": int(row["size"])}
        if "_avg" in row:
            entry["avg_sla_days"] = round(float(row["_avg"]), 10) if pd.notna(row["_avg"]) else None
        results.append(entry)
    return results


def _sela_grouped_process_snapshot(df, period_key, name_col, sla_cols, limit):
    """Materialize only the highest-volume group summaries via vectorized groupby."""
    if period_key not in df.columns or name_col not in df.columns:
        return []
    relevant = df.dropna(subset=[period_key])
    if relevant.empty:
        return []
    keys = [period_key, name_col]
    grouped = relevant.groupby(keys, dropna=False, sort=False)
    amounts = grouped.size().rename("_count").to_frame()
    if sla_cols:
        means = grouped[sla_cols].mean()
        amounts = amounts.join(means)
    amounts = amounts.sort_values("_count", ascending=False, kind="stable").head(limit).reset_index()
    results = []
    for row in amounts.to_dict("records"):
        item = {"name": str(row[name_col]), "count": int(row["_count"])}
        if period_key == "_year_sela":
            item["year"] = str(row[period_key])
        else:
            item["month_key"] = str(row[period_key])
            item.update(_sela_month_year_from_period(row[period_key]))
        for c in sla_cols:
            v = row.get(c)
            item[c] = round(float(v) / 86400.0, 10) if v is not None and pd.notna(v) else None
        results.append(item)
    return results


def build_sela_payload(df_filtered, periode_col: str):
    payload = {
        "meta": {
            "assistant_name": "SELA",
            "version": "v19-branch-intelligence",
        },
        "metrics": {},
        "period_stats": [],
        "year_stats": [],
        "transaction_stats": [],
        "vendor_stats": [],
        "nomor_stats": [],
        "proses_stats": [],
        "process_year_stats": [],
        "process_month_stats": [],
        "process_period_stats": [],
        "process_transaction_year_stats": [],
        "process_transaction_month_stats": [],
        "process_vendor_year_stats": [],
        "process_vendor_month_stats": [],
        "sample_records": [],
        "history_month_stats": [],
        "history_year_stats": [],
        "history_total_rows": 0,
    }

    if df_filtered is None or not isinstance(df_filtered, pd.DataFrame) or df_filtered.empty:
        payload["meta"]["status"] = "empty"
        return payload

    df = df_filtered.copy()
    cols = list(df.columns)
    trx_col = _choose_col(cols, ["JENIS TRANSAKSI", "JENIS_TRANSAKSI", "TRANSAKSI"])
    vendor_col = _choose_col(cols, ["NAMA VENDOR", "VENDOR", "NAMA CABANG", "CABANG"])
    nomor_col = _choose_col(cols, ["NOMOR PERMOHONAN", "NO PERMOHONAN", "NO. PERMOHONAN", "NOMOR REQUEST", "REQUEST NUMBER"])
    nilai_col = _choose_col(cols, ["NILAI TRANSAKSI", "NILAI", "AMOUNT", "TOTAL NILAI"])

    sla_candidates = ["FUNGSIONAL", "VENDOR", "KEUANGAN", "PERBENDAHARAAN", "TOTAL WAKTU"]
    sla_cols = [c for c in sla_candidates if c in df.columns]

    for c in sla_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    # convert SLA to days helper series
    days_map = {}
    for c in sla_cols:
        days_map[c] = df[c] / 86400.0

    total_rows = int(len(df))
    total_sla_average = days_map.get("TOTAL WAKTU", pd.Series(dtype=float)).mean()
    total_sla_days = float(total_sla_average) if pd.notna(total_sla_average) else None
    period_values = df[periode_col].dropna().astype(str).tolist() if periode_col in df.columns else []
    period_first = period_values[0] if period_values else "-"
    period_last = period_values[-1] if period_values else "-"
    period_mode = _safe_mode(df[periode_col].astype(str)) if periode_col in df.columns else None

    # period stats
    if periode_col in df.columns:
        grp_p = df.groupby(periode_col, dropna=False)
        period_rows = []
        for p, g in grp_p:
            row = {
                "periode": str(p),
                "count": int(len(g)),
            }
            _my = _sela_month_year_from_period(p)
            row.update(_my)
            if "TOTAL WAKTU" in g.columns:
                row["avg_sla_days"] = round(float(pd.to_numeric(g["TOTAL WAKTU"], errors="coerce").mean() / 86400.0), 10) if len(g) else 0
            period_rows.append(row)
        # Chronological ordering is required for accurate growth and last period.
        period_rows.sort(key=lambda item: (item.get("month_key") or "9999-99", item["periode"]))
        payload["period_stats"] = period_rows

        # derive years
        year_map = {}
        for r in period_rows:
            m = re.search(r"(20\d{2})", r["periode"])
            if m:
                y = m.group(1)
                year_map.setdefault(y, {"year": y, "count": 0, "sum_sla": 0.0, "n_sla": 0})
                year_map[y]["count"] += r["count"]
        if year_map:
            # use raw df for better avg
            tmp = df.copy()
            tmp["_year_sela"] = tmp[periode_col].astype(str).str.extract(r"(20\d{2})")
            for y, g in tmp.dropna(subset=["_year_sela"]).groupby("_year_sela"):
                item = year_map.setdefault(str(y), {"year": str(y), "count": 0, "sum_sla": 0.0, "n_sla": 0})
                item["count"] = int(len(g))
                if "TOTAL WAKTU" in g.columns:
                    item["avg_sla_days"] = round(float(pd.to_numeric(g["TOTAL WAKTU"], errors="coerce").mean() / 86400.0), 10)
            payload["year_stats"] = sorted(year_map.values(), key=lambda x: x["year"])

        # intelligent process aggregates for SELA natural filtering.
        def _sela_process_avg_row(g):
            item = {"count": int(len(g))}
            for c in sla_cols:
                if c in g.columns:
                    s = pd.to_numeric(g[c], errors="coerce")
                    item[c] = round(float(s.mean() / 86400.0), 10) if s.notna().any() else None
            return item

        tmp_proc = df.copy()
        tmp_proc["_year_sela"] = tmp_proc[periode_col].astype(str).str.extract(r"(20\d{2})")
        # Fast vectorized lookup: parse each distinct label once, not each Excel row.
        _labels_sela = tmp_proc[periode_col].astype(str)
        _period_lookup_sela = {
            label: _sela_month_year_from_period(label) for label in _labels_sela.unique()
        }
        tmp_proc["_month_key_sela"] = _labels_sela.map(
            {k: v["month_key"] for k, v in _period_lookup_sela.items()}
        )
        tmp_proc["_month_name_sela"] = _labels_sela.map(
            {k: v["month_name"] for k, v in _period_lookup_sela.items()}
        )
        tmp_proc["_month_num_sela"] = _labels_sela.map(
            {k: v["month"] for k, v in _period_lookup_sela.items()}
        )

        process_year_rows = []
        for y, g in tmp_proc.dropna(subset=["_year_sela"]).groupby("_year_sela"):
            item = {"year": str(y)}
            item.update(_sela_process_avg_row(g))
            process_year_rows.append(item)
        payload["process_year_stats"] = sorted(process_year_rows, key=lambda x: x["year"])

        process_period_rows = []
        for p, g in df.groupby(periode_col, dropna=False):
            item = {"periode": str(p)}
            item.update(_sela_month_year_from_period(p))
            item.update(_sela_process_avg_row(g))
            process_period_rows.append(item)
        payload["process_period_stats"] = sorted(
            process_period_rows, key=lambda item: (item.get("month_key") or "9999-99", item["periode"])
        )

        process_month_rows = []
        month_ready = tmp_proc.dropna(subset=["_month_key_sela"]).copy()
        if not month_ready.empty:
            for mk, g in month_ready.groupby("_month_key_sela", dropna=False):
                item = {
                    "month_key": str(mk),
                    "year": str(g["_year_sela"].dropna().iloc[0]) if g["_year_sela"].notna().any() else None,
                    "month": int(g["_month_num_sela"].dropna().iloc[0]) if g["_month_num_sela"].notna().any() else None,
                    "month_name": str(g["_month_name_sela"].dropna().iloc[0]) if g["_month_name_sela"].notna().any() else None,
                    "periode": str(g[periode_col].dropna().astype(str).iloc[0]) if g[periode_col].notna().any() else str(mk),
                }
                item.update(_sela_process_avg_row(g))
                process_month_rows.append(item)
        payload["process_month_stats"] = sorted(process_month_rows, key=lambda x: x.get("month_key") or "")

        if trx_col and trx_col in tmp_proc.columns:
            payload["process_transaction_year_stats"] = _sela_grouped_process_snapshot(
                tmp_proc, "_year_sela", trx_col, sla_cols, limit=500)
            payload["process_transaction_month_stats"] = _sela_grouped_process_snapshot(
                tmp_proc, "_month_key_sela", trx_col, sla_cols, limit=800)

        if vendor_col and vendor_col in tmp_proc.columns:
            payload["process_vendor_year_stats"] = _sela_grouped_process_snapshot(
                tmp_proc, "_year_sela", vendor_col, sla_cols, limit=500)
            payload["process_vendor_month_stats"] = _sela_grouped_process_snapshot(
                tmp_proc, "_month_key_sela", vendor_col, sla_cols, limit=800)

    # Top lists maintain their existing 15-item maximum, now using vectorized aggregation.
    payload["transaction_stats"] = _sela_rank_groups(df, trx_col, limit=15)
    payload["vendor_stats"] = _sela_rank_groups(df, vendor_col, limit=15)
    payload["nomor_stats"] = _sela_rank_groups(df, nomor_col, limit=15)

    # Bottleneck ranks operational stages only; TOTAL WAKTU remains accessible
    # for queries but is never itself called a workflow bottleneck.
    proses = []
    operational_stages = {"FUNGSIONAL", "VENDOR", "KEUANGAN", "PERBENDAHARAAN"}
    for c in ["FUNGSIONAL", "VENDOR", "KEUANGAN", "PERBENDAHARAAN", "TOTAL WAKTU"]:
        if c in df.columns:
            average = _sela_valid_average_days(df[c])
            valid_rows = int(pd.to_numeric(df[c], errors="coerce").notna().sum())
            proses.append({"name": c, "avg_sla_days": average,
                           "valid_count": valid_rows, "is_stage": c in operational_stages})
    proses.sort(key=lambda item: (item["avg_sla_days"] is None,
                                 -(item["avg_sla_days"] or 0)))
    payload["proses_stats"] = proses

    # sample records \u06a9\u0648\u0686\u06a9
    sample_cols = [c for c in [periode_col, nomor_col, trx_col, vendor_col, "FUNGSIONAL", "VENDOR", "KEUANGAN", "PERBENDAHARAAN", "TOTAL WAKTU", nilai_col] if c]
    sample_cols = [c for c in sample_cols if c in df.columns]
    if sample_cols:
        sdf = df[sample_cols].head(80).copy()
        for c in sla_cols:
            if c in sdf.columns:
                sdf[c] = pd.to_numeric(sdf[c], errors="coerce").fillna(0).div(86400).round(2)
        payload["sample_records"] = json.loads(sdf.to_json(orient="records", force_ascii=False))

    last_count = payload["period_stats"][-1]["count"] if payload["period_stats"] else total_rows
    prev_count = payload["period_stats"][-2]["count"] if len(payload["period_stats"]) > 1 else None
    growth = None
    if prev_count and prev_count != 0:
        growth = round(((last_count - prev_count) / prev_count) * 100, 2)

    top_trx = payload["transaction_stats"][0] if payload["transaction_stats"] else None
    top_vendor = payload["vendor_stats"][0] if payload["vendor_stats"] else None
    top_nomor = payload["nomor_stats"][0] if payload["nomor_stats"] else None
    bottleneck = next((row for row in payload["proses_stats"]
                       if row.get("is_stage") and row.get("valid_count", 0) > 0
                       and row["avg_sla_days"] is not None), None)
    total_nilai = None
    if nilai_col and nilai_col in df.columns:
        try:
            total_nilai = float(pd.to_numeric(df[nilai_col], errors="coerce").sum())
        except Exception:
            total_nilai = None

    payload["metrics"] = {
        "transaction_count": total_rows,
        "avg_sla_days": round(total_sla_days, 10) if total_sla_days is not None else None,
        "period_first": str(period_rows[0]["periode"]) if payload["period_stats"] else (period_first or "-"),
        "period_last": str(period_rows[-1]["periode"]) if payload["period_stats"] else (period_last or "-"),
        "period_mode": period_mode or "-",
        "latest_growth_pct": growth,
        "latest_count": last_count,
        "prev_count": prev_count,
        "top_transaction": top_trx,
        "top_vendor": top_vendor,
        "top_nomor": top_nomor,
        "bottleneck": bottleneck,
        "total_nilai": total_nilai,
        "currency_label": "Rp" if total_nilai is not None else None,
    }
    payload["meta"].update({
        "trx_col": trx_col,
        "vendor_col": vendor_col,
        "nomor_col": nomor_col,
        "periode_col": periode_col,
        "nilai_col": nilai_col,
        "status": "ok",
    })
    return payload



@st.cache_data(show_spinner=False, max_entries=8)
def _sela_active_payload_cached(source_version: str, selected_keys: tuple,
                                period_col: str, _active_df: pd.DataFrame):
    """Re-use SELA v11 aggregates on repeated tab toggles and widget changes."""
    active = build_sela_payload(_active_df, period_col)
    active.update(_sela_branch_year_stats_from_parsed(_active_df, period_col))
    return active


def _sela_history_from_parsed(_parsed: pd.DataFrame, period_col: str):
    """Historical counts/weighted SLA derived from the *already parsed* full upload.

    This avoids parsing 5 SLA columns again for SELA year/month comparisons.
    """
    empty = {"history_month_stats": [], "history_year_stats": [], "total_rows": 0}
    if _parsed is None or _parsed.empty or period_col not in _parsed.columns:
        return empty
    if "PERIODE_DATETIME" in _parsed.columns:
        timestamps = pd.to_datetime(_parsed["PERIODE_DATETIME"], errors="coerce")
    else:
        labels = _parsed[period_col].astype(str)
        mapping = {value: parse_period_label_to_timestamp(value) for value in labels.unique()}
        timestamps = pd.to_datetime(labels.map(mapping), errors="coerce")
    valid = timestamps.notna()
    if not bool(valid.any()):
        return empty
    data = pd.DataFrame({"month_key": timestamps.loc[valid].dt.strftime("%Y-%m")},
                        index=_parsed.index[valid])
    stages = [c for c in ("FUNGSIONAL", "VENDOR", "KEUANGAN", "PERBENDAHARAAN", "TOTAL WAKTU")
              if c in _parsed.columns]
    for c in stages:
        data[c] = pd.to_numeric(_parsed.loc[valid, c], errors="coerce")
    monthly = []
    for key, group in data.groupby("month_key", sort=True):
        row = {"month_key": str(key), "year": str(key)[:4],
               "month": int(str(key)[5:7]), "count": int(len(group))}
        for c in stages:
            values = group[c].dropna()
            row[c] = round(float(values.mean()) / 86400.0, 10) if len(values) else None
            row[f"{c}_valid"] = int(len(values))
            row[f"{c}_sum_seconds"] = float(values.sum())
        monthly.append(row)
    yearly = []
    for yr, group in data.groupby(data["month_key"].str[:4], sort=True):
        available = sorted(int(k[5:7]) for k in group["month_key"].unique())
        row = {"year": str(yr), "count": int(len(group)), "months_present": available,
               "latest_month": max(available), "month_count": len(available)}
        for c in stages:
            values = group[c].dropna()
            row[c] = round(float(values.mean()) / 86400.0, 10) if len(values) else None
            row[f"{c}_valid"] = int(len(values))
        yearly.append(row)
    # SELA annual intelligence: exact category volumes per calendar year. This
    # runs once per source-version (same cache as the existing historical stats).
    # Do not infer the most common type from SLA-sorted leaderboards.
    year_transaction_top = []
    transaction_col = _choose_col(list(_parsed.columns),
                                  ["JENIS TRANSAKSI", "JENIS_TRANSAKSI", "TRANSAKSI"])
    if transaction_col:
        years = data["month_key"].str.slice(0, 4)
        types = _parsed.loc[valid, transaction_col].fillna("").astype(str).str.strip()
        groups = pd.DataFrame({"year": years.to_numpy(),
                               "name": types.to_numpy()})
        groups = groups[groups["name"].ne("") & groups["name"].ne("nan")]
        if not groups.empty:
            counted = (groups.groupby(["year", "name"], sort=False)
                      .size().rename("count").reset_index())
            counted = counted.sort_values(["year", "count", "name"],
                                          ascending=[True, False, True],
                                          kind="stable")
            year_transaction_top = [
                {"year": str(row["year"]), "name": str(row["name"]),
                 "count": int(row["count"])}
                for row in counted.groupby("year", sort=True).head(10).to_dict("records")
            ]
    return {"history_month_stats": monthly, "history_year_stats": yearly,
            "history_year_transaction_top": year_transaction_top,
            "total_rows": int(len(data))}


def _sela_branch_year_stats_from_parsed(parsed_df: pd.DataFrame, period_col: str,
                                        raw_sla_series=None):
    """Deterministic annual branch SLA ranking, consistent with Tab Vendor rules.

    Cabang are identified by a dedicated branch column when available, or from
    NAMA VENDOR containing 'GM CABANG' as the existing Tab Vendor does. For
    branches, the existing dashboard's duration is FUNGSIONAL (seconds), not
    VENDOR or TOTAL WAKTU. Only valid non-negative durations enter the mean.
    """
    empty = {"branch_year_stats": [], "branch_year_meta": {
        "label_column": None, "sla_column": "FUNGSIONAL", "unit": "hari",
        "definition": "Cabang: nama cabang atau NAMA VENDOR berisi GM CABANG. SLA: FUNGSIONAL.",
    }}
    if (parsed_df is None or parsed_df.empty or period_col not in parsed_df.columns
            or "FUNGSIONAL" not in parsed_df.columns):
        return empty

    cols = list(parsed_df.columns)
    branch_col = _choose_col(cols, ["NAMA CABANG", "CABANG ASAL", "UNIT CABANG"])
    vendor_col = _choose_col(cols, ["NAMA VENDOR"])
    if branch_col:
        names = parsed_df[branch_col].fillna("").astype(str).str.strip()
        is_branch = (names.ne("") & ~names.str.lower().isin(["nan", "none", "null", "-"]))
    elif vendor_col:
        names = parsed_df[vendor_col].fillna("").astype(str).str.strip()
        is_branch = names.str.contains("GM CABANG", case=False, regex=False, na=False)
        branch_col = vendor_col
    else:
        return empty

    if "PERIODE_DATETIME" in parsed_df.columns:
        periods = pd.to_datetime(parsed_df["PERIODE_DATETIME"], errors="coerce")
    else:
        labels = parsed_df[period_col].astype(str)
        lookup = {value: parse_period_label_to_timestamp(value) for value in labels.unique()}
        periods = pd.to_datetime(labels.map(lookup), errors="coerce")
    valid_rows = is_branch & periods.notna()
    if not bool(valid_rows.any()):
        empty["branch_year_meta"]["label_column"] = branch_col
        return empty

    # Parsed input has native seconds. Never re-run document OCR or SLA parsing.
    durations = pd.to_numeric(parsed_df.loc[valid_rows, "FUNGSIONAL"], errors="coerce")
    durations = durations.where(durations.ge(0))
    if raw_sla_series is not None:
        # Existing parse_sla returns zero even for unrecognized free text.
        # Do not let e.g. '-' or 'N/A' win the fastest-branch ranking as 0 days.
        original = pd.Series(raw_sla_series, index=parsed_df.index).loc[valid_rows]
        recognized = original.fillna("").astype(str).str.contains(
            r"\d+\s*DAY\b|\d{1,2}:\d{2}", case=False, regex=True)
        durations = durations.where(recognized)
    groups = pd.DataFrame({
        "year": periods.loc[valid_rows].dt.year.astype(int).astype(str).to_numpy(),
        "branch": names.loc[valid_rows].to_numpy(),
        "seconds": durations.to_numpy(),
    })
    grouped = (groups.groupby(["year", "branch"], sort=False)
               .agg(total_transactions=("seconds", "size"),
                    valid_transactions=("seconds", "count"),
                    mean_seconds=("seconds", "mean"))
               .reset_index())
    grouped = grouped.sort_values(
        ["year", "mean_seconds", "valid_transactions", "branch"],
        ascending=[True, True, False, True],
        na_position="last", kind="stable")
    results = []
    for item in grouped.to_dict("records"):
        mean_seconds = item["mean_seconds"]
        results.append({
            "year": str(item["year"]), "name": str(item["branch"]),
            "count": int(item["total_transactions"]),
            "valid_count": int(item["valid_transactions"]),
            "avg_sla_days": (round(float(mean_seconds) / 86400.0, 10)
                             if pd.notna(mean_seconds) else None),
        })
    return {
        "branch_year_stats": results,
        "branch_year_meta": {
            "label_column": str(branch_col), "sla_column": "FUNGSIONAL",
            "unit": "hari",
            "definition": ("Kelompok cabang berdasarkan 'GM CABANG' pada NAMA VENDOR; "
                           "SLA Fungsional, sesuai Tab Vendor."
                           if branch_col == vendor_col else
                           "Kelompok berdasarkan kolom cabang; SLA Fungsional."),
        },
    }


@st.cache_data(show_spinner=False, max_entries=4)
def _sela_full_upload_payload_cached(source_version: str, period_col: str,
                                     _raw_upload: pd.DataFrame):
    """Single cached intelligence source for ALL uploaded periods and transactions.

    Dashboard filters remain independent; parsing uses the exact existing SLA parser.
    The full dataset is never transferred to the browser, only bounded aggregates.
    """
    if _raw_upload is None or _raw_upload.empty:
        return build_sela_payload(pd.DataFrame(), period_col)
    df = _raw_upload.copy()
    for col in ("FUNGSIONAL", "VENDOR", "KEUANGAN", "PERBENDAHARAAN", "TOTAL WAKTU"):
        if col in df.columns:
            # The raw upload has text SLA values. Parse before aggregation; raw seconds
            # must NOT be silently coerced from human-readable text by pandas.
            df[col] = df[col].map(parse_sla)
    full = build_sela_payload(df, period_col)
    historical = _sela_history_from_parsed(df, period_col)
    full.update(historical)
    full.update(_sela_branch_year_stats_from_parsed(
        df, period_col, raw_sla_series=_raw_upload.get("FUNGSIONAL")))
    full["history_total_rows"] = full.pop("total_rows", int(len(df)))
    full["meta"].update({"scope": "all_uploaded", "source_version": str(source_version)[:20]})
    return full


def render_sela_widget(df_filtered, periode_col: str,
                       source_version: str = "", period_keys: tuple = (),
                       raw_history: pd.DataFrame | None = None):
    # The default SELA scope is the ENTIRE uploaded file, regardless of sidebar filters.
    # Keep the active dashboard slice separately, so "filter aktif" remains possible.
    if raw_history is not None and isinstance(raw_history, pd.DataFrame) and not raw_history.empty:
        payload = _sela_full_upload_payload_cached(source_version or "local-full", periode_col,
                                                  raw_history)
        active = (_sela_active_payload_cached(source_version, tuple(period_keys),
                                              periode_col, df_filtered)
                  if source_version else build_sela_payload(df_filtered, periode_col))
        payload["active_scope"] = {key: active.get(key) for key in (
            "metrics", "period_stats", "year_stats", "transaction_stats", "vendor_stats",
            "nomor_stats", "proses_stats", "process_year_stats", "process_month_stats",
            "process_period_stats", "process_transaction_year_stats",
            "process_transaction_month_stats", "process_vendor_year_stats",
            "process_vendor_month_stats", "sample_records", "meta",
            "branch_year_stats", "branch_year_meta")}
    else:
        payload = (_sela_active_payload_cached(source_version, tuple(period_keys),
                                               periode_col, df_filtered)
                   if source_version else build_sela_payload(df_filtered, periode_col))
        payload["meta"]["scope"] = "active_only_fallback"

    # Prevent Excel-derived strings from terminating the inline <script> element.
    # Text is also rendered using DOM textContent in addMsg, never as HTML.
    data_json = json.dumps(payload, ensure_ascii=False)
    data_json = (data_json.replace("<", "\\u003c")
                         .replace(">", "\\u003e")
                         .replace("&", "\\u0026")
                         .replace("\u2028", "\\u2028")
                         .replace("\u2029", "\\u2029"))

    html = """
<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <style>
    :root{
      --bg1:#07111f;
      --bg2:#0b2034;
      --bg3:#17314a;
      --card:rgba(255,255,255,.08);
      --line:rgba(255,255,255,.14);
      --text:#eef6ff;
      --muted:#a8bdd2;
      --accent:#34d399;
      --accent2:#60a5fa;
      --pink:#f472b6;
      --warning:#fbbf24;
    }
    *{box-sizing:border-box}
    body{margin:0;background:transparent;font-family:Inter,system-ui,-apple-system,Segoe UI,sans-serif;color:var(--text)}
    .sela-root{
      width:100%;
      min-height:1240px;
      border-radius:28px;
      border:1px solid rgba(255,255,255,.08);
      background:
        radial-gradient(circle at top left, rgba(96,165,250,.18), transparent 30%),
        radial-gradient(circle at bottom right, rgba(52,211,153,.18), transparent 28%),
        linear-gradient(145deg,var(--bg2),var(--bg1) 56%,#081321 100%);
      box-shadow:0 24px 64px rgba(0,0,0,.45);
      overflow:hidden;
    }
    .head{display:flex;justify-content:space-between;align-items:flex-start;padding:22px 24px 16px 24px;border-bottom:1px solid var(--line);gap:16px;flex-wrap:wrap}
    .brand{display:flex;gap:14px;align-items:center;min-width:0}
    .logo{
      width:56px;height:56px;border-radius:18px;background:linear-gradient(135deg,#60a5fa,#34d399);display:flex;align-items:center;justify-content:center;
      font-weight:800;font-size:26px;color:#fff;box-shadow:0 12px 24px rgba(52,211,153,.28)
    }
    .title{font-size:28px;font-weight:800;line-height:1.1;margin:0}
    .subtitle{color:var(--muted);font-size:15px;max-width:720px;margin-top:6px}
    .head-tags{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
    .tag{padding:10px 16px;border:1px solid rgba(96,165,250,.4);border-radius:999px;background:rgba(9,31,51,.72);font-size:12px;font-weight:700;color:#d7ebff;letter-spacing:.03em}
    .content{padding:22px;display:grid;grid-template-columns:minmax(300px,340px) minmax(0,1fr);gap:20px;align-items:start}
    .panel{background:var(--card);border:1px solid var(--line);border-radius:24px;backdrop-filter:blur(10px)}
    .avatar-panel{padding:18px;display:flex;flex-direction:column;gap:14px;min-height:960px}
    .hero-stage{position:relative;flex:1;min-height:500px;border-radius:24px;background:linear-gradient(180deg,rgba(96,165,250,.12),rgba(255,255,255,.02));overflow:hidden;border:1px solid rgba(255,255,255,.08)}
    .hero-stage::before{content:"";position:absolute;inset:0;background:radial-gradient(circle at 50% 28%, rgba(96,165,250,.18), transparent 42%),radial-gradient(circle at 50% 80%, rgba(52,211,153,.15), transparent 30%);pointer-events:none}
    .hero-stage::after{content:"";position:absolute;inset:14px;border-radius:22px;border:1px solid rgba(255,255,255,.06);pointer-events:none}
    .avatar-wrap{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;padding:20px}
    .female-avatar{position:relative;width:min(100%,290px);height:min(100%,430px);display:flex;align-items:center;justify-content:center;transition:transform .18s ease, filter .18s ease}
    .avatar-halo{position:absolute;inset:auto 50% 12px auto;transform:translateX(50%);width:230px;height:230px;border-radius:50%;background:radial-gradient(circle, rgba(52,211,153,.16), transparent 68%);filter:blur(10px);animation:pulse 3.8s ease-in-out infinite}
    .avatar-card{position:relative;width:100%;height:100%;border-radius:28px;overflow:hidden;background:linear-gradient(180deg, rgba(7,17,31,.85), rgba(9,20,37,.98));box-shadow:0 18px 50px rgba(0,0,0,.35);border:1px solid rgba(255,255,255,.08)}
    .avatar-photo{width:100%;height:100%;object-fit:cover;display:block;filter:saturate(1.05) contrast(1.04) brightness(1.01)}
    .lip-sync-mouth{position:absolute;left:50%;top:49.7%;transform:translate(-50%,-50%) scaleY(var(--mouth-open,.20)) scaleX(var(--mouth-wide,1));width:43px;height:20px;border-radius:0 0 26px 26px;background:radial-gradient(ellipse at 50% 16%,#f2a0b2 0 8%,#b94b66 22%,#64172d 72%);box-shadow:0 2px 8px rgba(0,0,0,.30), inset 0 3px 2px rgba(255,218,225,.34), inset 0 -7px 8px rgba(50,4,20,.55);opacity:.82;z-index:3;transition:transform .055s linear, width .08s linear, opacity .12s ease;will-change:transform,width}
    .lip-sync-mouth::before{content:"";position:absolute;left:4px;right:4px;top:-2px;height:5px;border-radius:999px;background:linear-gradient(90deg,transparent,#c9697c,transparent);opacity:.82}
    .lip-sync-mouth::after{content:"";position:absolute;left:9px;right:9px;top:5px;height:3px;border-radius:999px;background:rgba(255,230,235,.55);filter:blur(.2px)}
    .female-avatar.speaking .lip-sync-mouth{opacity:.97}
    .female-avatar.listening .lip-sync-mouth{--mouth-open:.16;--mouth-wide:.92;opacity:.74}
    .avatar-overlay{position:absolute;inset:0;background:linear-gradient(180deg, rgba(7,17,31,.05) 0%, rgba(7,17,31,.00) 35%, rgba(7,17,31,.35) 100%)}
    .avatar-grid{position:absolute;inset:0;background-image:linear-gradient(rgba(96,165,250,.07) 1px, transparent 1px),linear-gradient(90deg, rgba(96,165,250,.07) 1px, transparent 1px);background-size:28px 28px;mask-image:linear-gradient(to bottom, rgba(0,0,0,.0), rgba(0,0,0,.8) 25%, rgba(0,0,0,.9) 75%, rgba(0,0,0,0))}
    .avatar-label{position:absolute;left:16px;right:16px;bottom:16px;padding:11px 14px;border-radius:16px;background:rgba(9,20,37,.72);backdrop-filter:blur(10px);border:1px solid rgba(255,255,255,.08);color:#dff3ff;font-size:13px;line-height:1.4}
    .avatar-label strong{display:block;font-size:14px;color:#ffffff;margin-bottom:2px}
    .female-avatar.listening{transform:scale(1.012)}
    .female-avatar.listening .avatar-card{box-shadow:0 0 0 1px rgba(96,165,250,.25),0 18px 50px rgba(24,119,242,.22)}
    .female-avatar.listening .avatar-halo{background:radial-gradient(circle, rgba(96,165,250,.28), transparent 68%)}
    .female-avatar.speaking{transform:translateY(-2px)}
    .female-avatar.speaking .avatar-card{box-shadow:0 0 0 1px rgba(52,211,153,.26),0 20px 56px rgba(34,197,94,.24)}
    .female-avatar.speaking .avatar-halo{background:radial-gradient(circle, rgba(52,211,153,.28), transparent 68%)}
    .wavebar-wrap{display:flex;justify-content:center;gap:6px;padding-top:8px}
    .wavebar{width:6px;height:10px;border-radius:999px;background:linear-gradient(180deg,#60a5fa,#34d399);opacity:.68;animation:wave 1.25s ease-in-out infinite}
    .wavebar:nth-child(2){animation-delay:.1s}.wavebar:nth-child(3){animation-delay:.2s}.wavebar:nth-child(4){animation-delay:.3s}.wavebar:nth-child(5){animation-delay:.4s}
    .right-panel{padding:18px;display:grid;grid-template-rows:auto auto auto auto 1fr auto;gap:16px;min-height:960px}
    .speech{padding:16px 18px;border-radius:18px;background:linear-gradient(180deg,rgba(18,30,48,.95),rgba(23,37,62,.88));border:1px solid rgba(255,255,255,.08);line-height:1.55;font-size:15px;box-shadow:inset 0 1px 0 rgba(255,255,255,.05)}
    .metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}
    .metric{padding:14px;border-radius:18px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.08);min-height:92px}
    .metric .label{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:#b8cde0;margin-bottom:8px}
    .metric .value{font-size:26px;font-weight:800;line-height:1.1}
    .metric .sub{font-size:12px;color:#aac2d8;margin-top:6px;line-height:1.35}
    .selectors{display:grid;grid-template-columns:minmax(0,1fr) auto auto auto;gap:10px;align-items:center}
    .selectors select,.chat-input{width:100%;border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.06);border-radius:14px;color:#eef6ff;padding:12px 14px;font-size:14px;outline:none}
    .btn{border:none;border-radius:14px;padding:12px 15px;font-weight:700;font-size:14px;cursor:pointer;transition:.18s ease;background:rgba(255,255,255,.08);color:#eef6ff;border:1px solid rgba(255,255,255,.12)}
    .btn:hover{transform:translateY(-1px)}
    .btn.primary{background:linear-gradient(135deg,#34d399,#22c55e);color:#052e22;box-shadow:0 10px 24px rgba(34,197,94,.25)}
    .btn.secondary{background:linear-gradient(135deg,#60a5fa,#3b82f6);color:white}
    .btn.dark{background:rgba(15,23,42,.88)}
    .chips{display:flex;flex-wrap:wrap;gap:10px}
    .chip{padding:10px 14px;border-radius:999px;border:1px solid rgba(52,211,153,.45);background:rgba(15,23,42,.88);color:#e8f5ff;font-size:13px;font-weight:700;cursor:pointer}
    .chip:hover{background:rgba(52,211,153,.16)}
    .chatbox{min-height:185px;max-height:260px;overflow:auto;padding-right:4px;display:flex;flex-direction:column;gap:12px}
    .msg{max-width:88%;padding:12px 14px;border-radius:18px;line-height:1.5;font-size:14px;box-shadow:0 8px 18px rgba(0,0,0,.08)}
    .msg.user{align-self:flex-end;background:linear-gradient(135deg,#2563eb,#0ea5e9);border-bottom-right-radius:6px}
    .msg.bot{align-self:flex-start;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.08);border-bottom-left-radius:6px}
    .msg small{display:block;color:#c7d9ea;margin-top:6px}
    .composer{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:10px;align-items:center}
    .footer-note{font-size:12px;color:#9eb7cb;line-height:1.45}
    .statusline{font-size:12px;color:#bfd8eb}
    .hero-caption{padding:14px 16px;border-radius:16px;background:rgba(8,20,35,.72);border:1px solid rgba(255,255,255,.08);color:#deefff;font-size:13px;line-height:1.5;box-shadow:inset 0 1px 0 rgba(255,255,255,.04)}
    .advisor-shell{border-radius:22px;background:linear-gradient(180deg,rgba(255,255,255,.06),rgba(255,255,255,.04));border:1px solid rgba(255,255,255,.08);padding:16px;box-shadow:inset 0 1px 0 rgba(255,255,255,.03)}
    .advisor-topbar{display:flex;justify-content:space-between;gap:16px;align-items:flex-start;flex-wrap:wrap;margin-bottom:14px}
    .advisor-kicker{font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:#7dd3fc;font-weight:800;margin-bottom:5px}
    .advisor-title{font-size:20px;font-weight:800;color:#ffffff}
    .advisor-subtitle{font-size:13px;color:#b5c9db;line-height:1.5;margin-top:4px;max-width:760px}
    .advisor-pill-wrap{display:flex;gap:8px;flex-wrap:wrap}
    .advisor-pill{padding:8px 12px;border-radius:999px;background:rgba(15,23,42,.78);border:1px solid rgba(96,165,250,.22);font-size:11px;font-weight:800;color:#d9ebff;letter-spacing:.04em}
    .advisor-tabs{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px}
    .advisor-tab{border:none;border-radius:14px;padding:10px 14px;font-weight:800;font-size:13px;cursor:pointer;background:rgba(15,23,42,.72);color:#dbeafe;border:1px solid rgba(255,255,255,.08);transition:.18s ease}
    .advisor-tab.active,.advisor-tab:hover{background:linear-gradient(135deg,rgba(52,211,153,.22),rgba(96,165,250,.22));border-color:rgba(52,211,153,.34);transform:translateY(-1px)}
    .advisor-panel{border-radius:18px;background:rgba(4,12,24,.42);border:1px solid rgba(255,255,255,.06);padding:14px}
    .advisor-status{font-size:12px;color:#98b6cd;margin-bottom:12px;line-height:1.5}
    .advisor-body{display:none}
    .advisor-body.active{display:block}
    .advisor-grid{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:14px}
    .viz-card{grid-column:span 6;border-radius:18px;background:linear-gradient(180deg,rgba(15,31,54,.94),rgba(11,24,42,.94));border:1px solid rgba(255,255,255,.07);padding:14px;box-shadow:0 14px 28px rgba(0,0,0,.16)}
    .viz-card.wide{grid-column:span 12}
    .viz-card.third{grid-column:span 4}
    .viz-title{font-size:14px;font-weight:800;color:#fff;margin-bottom:4px}
    .viz-subtitle{font-size:12px;color:#9fbed4;margin-bottom:12px}
    .insight-banner{padding:14px 16px;border-radius:16px;background:linear-gradient(135deg,rgba(34,197,94,.16),rgba(59,130,246,.14));border:1px solid rgba(52,211,153,.2);font-size:13px;line-height:1.6;color:#eaf6ff}
    .insight-list{margin:10px 0 0 0;padding-left:18px;color:#d7e9f8;font-size:13px;line-height:1.6}
    .mini-kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}
    .mini-kpi{padding:14px;border-radius:16px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.08)}
    .mini-kpi .k{font-size:11px;letter-spacing:.05em;color:#9fb7ca;text-transform:uppercase;margin-bottom:6px}
    .mini-kpi .v{font-size:22px;font-weight:800;color:#fff;line-height:1.15}
    .mini-kpi .s{font-size:12px;color:#bcd0e0;margin-top:6px;line-height:1.45}
    .bars{height:220px;display:flex;align-items:flex-end;gap:10px;padding-top:8px}
    .bar-item{flex:1;display:flex;flex-direction:column;align-items:center;gap:7px;min-width:0}
    .bar-col-wrap{width:100%;height:150px;display:flex;align-items:flex-end;justify-content:center}
    .bar-col{width:100%;max-width:56px;border-radius:14px 14px 6px 6px;background:linear-gradient(180deg,#60a5fa,#22c55e);position:relative;box-shadow:0 10px 24px rgba(52,211,153,.16)}
    .bar-col.secondary{background:linear-gradient(180deg,#a78bfa,#f472b6)}
    .bar-value{font-size:11px;color:#dff1ff;font-weight:800;white-space:nowrap}
    .bar-label{font-size:11px;color:#96b3c9;text-align:center;line-height:1.3;min-height:30px}
    .hbars{display:flex;flex-direction:column;gap:10px}
    .hrow{display:grid;grid-template-columns:150px minmax(0,1fr) 100px;gap:10px;align-items:center}
    .hlabel{font-size:12px;color:#dcecff;font-weight:700}
    .htrack{height:14px;border-radius:999px;background:rgba(255,255,255,.08);overflow:hidden;border:1px solid rgba(255,255,255,.05)}
    .hfill{height:100%;border-radius:999px;background:linear-gradient(90deg,#f59e0b,#f472b6,#60a5fa)}
    .hval{font-size:12px;color:#c8dbee;text-align:right;font-weight:700}
    .legend-row{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:10px}
    .legend-item{display:inline-flex;align-items:center;gap:8px;font-size:11px;color:#cfe3f4;font-weight:700}
    .legend-swatch{width:12px;height:12px;border-radius:4px}
    .premium-table-wrap{overflow:auto;border-radius:16px;border:1px solid rgba(255,255,255,.07);background:rgba(10,18,32,.58)}
    table.premium-table{width:100%;border-collapse:collapse;min-width:640px}
    .premium-table thead th{position:sticky;top:0;background:linear-gradient(180deg,#10233d,#0c1a2f);color:#dff0ff;padding:12px 14px;font-size:12px;text-transform:uppercase;letter-spacing:.05em;text-align:left;border-bottom:1px solid rgba(255,255,255,.08)}
    .premium-table tbody td{padding:12px 14px;border-bottom:1px solid rgba(255,255,255,.05);font-size:13px;color:#eef7ff;vertical-align:top}
    .premium-table tbody tr:nth-child(even){background:rgba(255,255,255,.03)}
    .rank-pill{display:inline-flex;align-items:center;justify-content:center;min-width:28px;height:28px;border-radius:999px;background:linear-gradient(135deg,#60a5fa,#34d399);font-size:12px;font-weight:800;color:#062033}
    .poster-board{border-radius:22px;padding:20px;background:radial-gradient(circle at top left,rgba(52,211,153,.16),transparent 24%),radial-gradient(circle at top right,rgba(96,165,250,.14),transparent 26%),linear-gradient(145deg,#0b1d34,#081423 58%,#0b1728);border:1px solid rgba(255,255,255,.08);box-shadow:0 20px 45px rgba(0,0,0,.28)}
    .poster-head{display:flex;justify-content:space-between;gap:14px;align-items:flex-start;flex-wrap:wrap;margin-bottom:16px}
    .poster-brand{font-size:12px;letter-spacing:.16em;color:#7dd3fc;font-weight:800;text-transform:uppercase}
    .poster-title{font-size:28px;line-height:1.15;font-weight:800;color:#fff;max-width:640px}
    .poster-note{font-size:13px;color:#b7cde0;line-height:1.5;margin-top:6px;max-width:720px}
    .poster-badges{display:flex;gap:8px;flex-wrap:wrap}
    .poster-badge{padding:8px 12px;border-radius:999px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.1);font-size:11px;font-weight:800;color:#d9ebff}
    .poster-grid{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:14px}
    .poster-block{grid-column:span 4;border-radius:18px;padding:16px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.08)}
    .poster-block.wide{grid-column:span 6}
    .poster-block.full{grid-column:span 12}
    .poster-block .t{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:#9fc3dc;margin-bottom:8px}
    .poster-block .n{font-size:24px;font-weight:800;color:#fff;line-height:1.15}
    .poster-block .d{font-size:13px;color:#dcecff;line-height:1.55;margin-top:8px}
    .poster-actions{margin:0;padding-left:18px;color:#e9f6ff;font-size:13px;line-height:1.65}
    .poster-actions li{margin-bottom:6px}
    .poster-foot{margin-top:12px;font-size:11px;color:#9eb7cb;line-height:1.5}
    @keyframes blink{0%,46%,48%,100%{transform:scaleY(0)}47%{transform:scaleY(1)}}
    @keyframes wave{0%,100%{height:10px;opacity:.45}50%{height:28px;opacity:1}}
    @keyframes talkMouth{0%{height:7px;width:42px;border-radius:0 0 24px 24px}28%{height:22px;width:34px;border-radius:4px 4px 22px 22px}55%{height:12px;width:46px;border-radius:0 0 26px 26px}78%{height:26px;width:31px;border-radius:4px 4px 20px 20px}100%{height:8px;width:42px;border-radius:0 0 24px 24px}}
    @keyframes pulse{0%,100%{transform:translateX(-50%) scale(1);opacity:.75}50%{transform:translateX(-50%) scale(1.08);opacity:1}}
    @media (max-width: 1180px){.content{grid-template-columns:1fr}.avatar-panel,.right-panel{min-height:unset}.hero-stage{min-height:430px}.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.mini-kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.selectors{grid-template-columns:1fr 1fr}.composer{grid-template-columns:1fr 1fr}.btn.send{grid-column:span 2}.viz-card,.viz-card.third,.poster-block,.poster-block.wide{grid-column:span 12}}
    @media (max-width: 720px){.title{font-size:22px}.head{padding:18px}.content{padding:16px}.metrics,.mini-kpis{grid-template-columns:1fr}.selectors{grid-template-columns:1fr}.composer{grid-template-columns:1fr}.female-avatar{transform:scale(.92)}.hrow{grid-template-columns:1fr}.poster-title{font-size:22px}.bars{gap:8px}.bar-label{min-height:42px}}

/* SELA v14 Premium Virtual Human: minimal personal-assistant look.
   All analytics, voice, exports and boardroom outputs are preserved. */
.sela-root {
  min-height:0; border-radius:26px;
  background:linear-gradient(180deg,#0b1524 0%,#0c1726 100%);
  border:1px solid #22374b;
  box-shadow:0 22px 56px rgba(13,27,44,.16);
}
.head {padding:18px 22px;gap:14px;background:linear-gradient(110deg,#0f1b2d,#102033);border-bottom:1px solid #213449}
.brand{gap:14px}
.logo{width:40px;height:40px;flex-shrink:0;border-radius:50%;font-size:20px;background:linear-gradient(135deg,#55dbc8,#60a2ff);box-shadow:0 10px 24px rgba(54,153,198,.18)}
.title{font-size:22px;font-weight:760;letter-spacing:-.03em}
.subtitle{font-size:12px;line-height:1.52;color:#a8bfd2;max-width:720px}
.head-tags{gap:6px;max-width:420px;justify-content:flex-end}
.tag{padding:6px 9px;font-size:9px;font-weight:700;letter-spacing:.04em;background:rgba(255,255,255,.02);border:1px solid #2e4c68;color:#bdd8ea}
.content{padding:14px;grid-template-columns:minmax(182px,208px) minmax(0,1fr);gap:14px;align-items:stretch}
.panel{border-radius:20px;border-color:#26384d;background:linear-gradient(180deg,#122033,#101b2d);backdrop-filter:none;box-shadow:none}
.avatar-panel{min-height:0;padding:12px 10px 12px 12px;gap:10px;align-self:start;position:relative;overflow:hidden}
.hero-stage{min-height:318px;height:318px;flex:none;border-radius:18px;background:radial-gradient(circle at 50% 18%,rgba(91,177,255,.18),transparent 36%),linear-gradient(180deg,#16283b,#0d1625)}
.hero-stage::before{opacity:.22}
.hero-stage::after{display:none}
.avatar-wrap{padding:6px 8px 0}
.female-avatar{width:min(100%,188px);height:296px;margin:0 auto}
.avatar-card{border-radius:18px;box-shadow:none;background:transparent;overflow:visible}
.avatar-label{left:8px;right:8px;bottom:8px;border-radius:12px;padding:8px 10px;font-size:10px;line-height:1.35;background:rgba(8,18,31,.64);backdrop-filter:blur(8px)}
.avatar-label strong{font-size:11px}
.wavebar-wrap{padding-top:2px}
.hero-caption{max-height:92px;overflow:auto;padding:11px;font-size:11px;line-height:1.5;border-radius:14px;background:#0e1a2a;color:#d0e0ed;scrollbar-width:thin}
.right-panel{display:flex;flex-direction:column;gap:12px;padding:14px;min-height:0}
.speech{padding:13px 14px;font-size:12px;line-height:1.55;max-height:86px;overflow:auto;background:#0c1727;border:1px solid #263f58;box-shadow:none;scrollbar-width:thin;border-radius:16px}
.metrics{gap:9px}
.metric{padding:12px;border-radius:16px;background:linear-gradient(180deg,#17283d,#18283a);min-height:82px;border-color:#304559}
.metric .label{font-size:10px;color:#9bb4c9;letter-spacing:.065em;margin-bottom:7px}
.metric .value{font-size:22px;font-weight:750;color:#f2f7fe}
.metric .sub{font-size:10px;margin-top:6px;color:#a8bed0}
.selectors{gap:8px;align-items:center}
.selectors select,.chat-input{background:#0d1828;border-color:#31465c;border-radius:14px;padding:10px 12px;font-size:12px}
.btn{padding:10px 12px;border-radius:14px;font-size:12px;box-shadow:none!important;transform:none!important}
.btn.primary{background:#2cbfa7;color:#082d2a}
.btn.secondary{background:#3178c6;color:#fff}
.btn.dark{background:#122035;color:#d8e9f8}
.chips{gap:6px}
.chip{padding:7px 10px;font-size:11px;border-radius:999px;font-weight:650;background:#0f2034;border-color:#31516c;color:#d4e6f2}
.chip:hover{background:#17405a}
.advisor-shell{padding:14px;border-radius:20px;background:linear-gradient(180deg,#142538,#132234);border-color:#294056;box-shadow:none}
.advisor-topbar{margin-bottom:12px}
.advisor-kicker{color:#61cbbd;font-size:10px;letter-spacing:.14em}
.advisor-title{font-size:18px;letter-spacing:-.02em;font-weight:750}
.advisor-subtitle{font-size:11px;margin-top:4px}
.advisor-pill-wrap{gap:5px}
.advisor-pill{padding:6px 8px;font-size:9px;background:#0c1a2d;border-color:#314b63}
.advisor-tabs{margin-bottom:12px;gap:6px;flex-wrap:wrap}
.advisor-tab{font-size:11px;padding:8px 12px;border-radius:999px;background:#0f1f33;border-color:#31455b;font-weight:650}
.advisor-tab.active,.advisor-tab:hover{background:#1f5b68;border-color:#347a7e;color:#e9ffff;transform:none}
.advisor-panel{padding:12px;border-radius:16px;background:#0f1b2b}
.advisor-status{font-size:11px;line-height:1.5;color:#aec5d6;margin-bottom:11px}
.viz-card{border-radius:13px;padding:12px;background:#16273c;box-shadow:none}
.viz-title{font-size:13px}
.viz-subtitle{font-size:11px}
.insight-banner{border-radius:12px;font-size:12px;background:#173548}
.insight-list{font-size:12px}
.mini-kpi{padding:12px;border-radius:12px;background:#1b3047}
.mini-kpi .v{font-size:19px}
.poster-board{box-shadow:none;background:#10223a}
.msg{font-size:12px;padding:10px 12px;border-radius:16px;max-width:96%}
.chatbox{min-height:110px;max-height:158px;gap:8px}
.composer{position:sticky;bottom:0;z-index:3;background:#101b2d;padding:8px 0 4px}
.statusline,.footer-note{font-size:10px}
/* Boardroom one-click outputs */
.boardroom-tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:2px 0 13px;padding:10px 11px;background:#0d1a2a;border:1px solid #284259;border-radius:16px}
.boardroom-label{font-size:11px;color:#91bad2;font-weight:800;letter-spacing:.06em;margin-right:3px}
.boardroom-action{display:inline-flex;align-items:center;gap:7px;padding:8px 11px;background:#14273b;border:1px solid #35536a;color:#e4f3fc;font-weight:650;font-size:11px;border-radius:999px;cursor:pointer;transition:background .12s}
.boardroom-action:hover{background:#225372}
.boardroom-action.primary{background:#1c716d;border-color:#258b82;color:#effffb}
.boardroom-hint{font-size:10px;color:#9db8c9;margin:0 0 9px}
.briefing-preview{padding:20px;border-radius:15px;background:#f8fafc;color:#182a3d;box-shadow:0 12px 27px rgba(0,0,0,.1)}
.briefing-header{display:flex;justify-content:space-between;gap:12px;align-items:flex-start;border-bottom:2px solid #dde6ee;padding-bottom:12px;margin-bottom:16px}
.briefing-eyebrow{font-size:10px;text-transform:uppercase;letter-spacing:.14em;color:#227b86;font-weight:800}
.briefing-header h3{font-size:21px;color:#122c47;letter-spacing:-.025em;margin:4px 0 6px}
.briefing-desc{font-size:11px;color:#567087;line-height:1.45}
.briefing-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-bottom:15px}
.briefing-kpi{background:#edf4f7;border-radius:11px;padding:12px;min-width:0}
.briefing-kpi span{display:block;font-size:10px;text-transform:uppercase;color:#60798e;font-weight:700;margin-bottom:5px}
.briefing-kpi strong{display:block;font-size:17px;color:#12334e;line-height:1.25;overflow-wrap:anywhere}
.briefing-section{background:white;border:1px solid #e1e8ef;border-radius:12px;padding:14px;margin-bottom:12px}
.briefing-section h4{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:#2b5874;margin:0 0 9px}
.briefing-section p,.briefing-section li{font-size:11px;color:#385066;line-height:1.5;margin:0}
.briefing-section ol{padding-left:17px;margin:0}
.briefing-chart{width:100%;max-height:230px;display:block}
.briefing-foot{font-size:10px;color:#70899b;padding-top:9px;border-top:1px solid #e2e8ef}
@media(max-width:1180px){
  .content{grid-template-columns:minmax(0,1fr)}
  .avatar-panel{display:grid;grid-template-columns:150px minmax(0,1fr);gap:12px;align-items:center}
  .hero-stage{height:220px;min-height:220px;grid-row:span 2}
  .female-avatar{height:200px;width:142px}
  .avatar-wrap{padding:6px}
  .avatar-label{font-size:9px}
  .wavebar-wrap{justify-content:start}
  .hero-caption{max-height:120px}
  .right-panel{min-height:0}
}
@media(max-width:720px){
  .head{padding:15px}.title{font-size:20px}
  .content{padding:10px}
  .avatar-panel{grid-template-columns:minmax(0,1fr)}
  .hero-stage{height:210px;min-height:210px}
  .female-avatar{height:190px;width:132px}
  .avatar-wrap{display:flex;justify-content:center}
  .avatar-label{max-height:66px;overflow:hidden;padding:5px 6px;font-size:8px;line-height:1.2}
  .avatar-label strong{font-size:9px}
  .metrics{grid-template-columns:repeat(2,minmax(0,1fr))}
  .metric .value{font-size:18px}
  .briefing-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
  .boardroom-tools{gap:6px}
  .boardroom-action{font-size:10px;padding:8px}
}

  
/* SELA v17 smooth-talking expression layers: same portrait, pre-composited lightweight eye/lip details.
   All effects are composited on the client; no camera, network, ML model or new backend job. */
.avatar-face-scene{position:relative;isolation:isolate;width:100%;height:100%;overflow:hidden;
  transform-origin:50% 42%;animation:selaBreath 6.4s ease-in-out infinite;will-change:transform}
.avatar-face-scene>.avatar-photo{width:100%;height:100%;object-fit:cover;display:block}
.avatar-expression{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;
  pointer-events:none;user-select:none;opacity:0;z-index:2;will-change:opacity}
.sela-mouth-shape{transition:opacity .065s linear;backface-visibility:hidden}
.sela-blink.blinking{animation:selaEyeBlink .185s ease-in-out forwards}
/* Hide the old artificial full-pink mouth, keep original DOM for backward compatibility. */
.lip-sync-mouth{display:none!important}
.avatar-face-scene::after{content:"";pointer-events:none;position:absolute;inset:0;
 background:linear-gradient(180deg,transparent 57%,rgba(5,17,31,.11) 100%);z-index:3}
@keyframes selaEyeBlink{0%,14%{opacity:0}43%,58%{opacity:1}100%{opacity:0}}
@keyframes selaBreath{0%,100%{transform:translate3d(0,0,0) scale(1)}
  28%{transform:translate3d(.6px,-1.4px,0) scale(1.004)}
  55%{transform:translate3d(-.6px,-.1px,0) scale(1.008)}
  78%{transform:translate3d(.45px,1px,0) scale(1.003)}}
.female-avatar.listening .avatar-face-scene{animation-duration:5.3s}
.female-avatar.speaking .avatar-face-scene{animation-duration:4.1s}
/* v17: restrained head micro-motion; face/eye/lip layers move as one scene. */
.avatar-card{transform-origin:50% 44%;animation:selaHeadMicro 7.1s ease-in-out infinite}
.female-avatar.speaking .avatar-card{animation:selaHeadTalking 3.4s ease-in-out infinite}
.female-avatar.listening .avatar-card{animation-duration:5.2s}
@keyframes selaHeadMicro{0%,100%{transform:rotate(-.35deg) translateY(0)}32%{transform:rotate(.4deg) translateY(-1px)}68%{transform:rotate(-.15deg) translateY(.8px)}}
@keyframes selaHeadTalking{0%,100%{transform:rotate(-.4deg) translateY(0)}24%{transform:rotate(.3deg) translateY(-1.3px)}55%{transform:rotate(.65deg) translateY(.7px)}78%{transform:rotate(-.2deg) translateY(-.6px)}}
.sela-mouth-demo{margin:0 auto;padding:7px 11px;border:1px solid rgba(58,214,181,.33);border-radius:999px;
  background:rgba(19,66,76,.55);color:#c4f9ed;font-size:10px;font-weight:750;cursor:pointer;transition:background .15s ease}
.sela-mouth-demo:hover{background:rgba(30,112,119,.7)}
.sela-face-status{font-size:10px;font-weight:800;text-align:center;letter-spacing:.09em;color:#9eb7c7;min-height:13px}
.female-avatar.speaking~.sela-face-status{color:#61dac0}
@media(prefers-reduced-motion:reduce){.avatar-card{animation:none!important}}

@media(prefers-reduced-motion:reduce){
  .avatar-face-scene{animation:none!important;will-change:auto}
  .sela-blink.blinking{animation-duration:.12s}
  .sela-mouth-shape{transition:none}
}

/* === SELA v19: modeless cinematic dock, preserves existing v18 UI and exports. === */
.sela-mouth-calibrator{display:none;flex-basis:100%;align-items:center;gap:10px;
  color:#d8edfb;font-size:11px;flex-wrap:wrap;padding:7px 10px;border-top:1px solid #3a5b76}
.sela-mouth-calibrator label{min-width:130px;font-weight:700}
.sela-mouth-calibrator input{flex:1;min-width:100px;accent-color:#40d5bd}
.selectors.is-expanded .sela-mouth-calibrator{display:flex}

body:not(.sela-frame-expanded) .cine-subtitle{display:none!important}
body:not(.sela-frame-expanded) .cine-shade{display:none!important}
body:not(.sela-frame-expanded) .advisor-shell,
body:not(.sela-frame-expanded) .cine-text-answer{display:none!important}
/* === SELA v18 CINEMATIC STAGE. No data/analytics/report code is modified. === */
html,body{width:100%;height:100%;min-height:0;margin:0;overflow:hidden!important;background:transparent!important}
.sela-root{position:fixed!important;inset:0!important;width:100%!important;height:100dvh!important;
  min-height:0!important;border:0!important;box-shadow:none!important;background:transparent!important;
  border-radius:0!important;overflow:visible!important;pointer-events:none!important;z-index:70!important}
.head{display:none!important}
.content,.right-panel{display:contents!important}
.avatar-panel{position:fixed!important;z-index:40!important;right:26px!important;bottom:143px!important;
  width:clamp(183px,17.4vw,238px)!important;height:clamp(211px,33vh,282px)!important;
  padding:0!important;margin:0!important;border:0!important;box-shadow:none!important;
  background:transparent!important;overflow:visible!important;display:block!important;pointer-events:auto!important}
.hero-stage{width:100%!important;height:100%!important;min-height:0!important;max-height:none!important;
  border:none!important;border-radius:25px!important;overflow:hidden!important;
  background:linear-gradient(160deg,rgba(10,31,54,.22),rgba(9,23,43,.1))!important}
.hero-stage:before,.hero-stage:after{display:none!important}
.avatar-wrap{inset:0!important;padding:0!important}
.female-avatar{width:100%!important;height:100%!important;max-width:none!important;transform:none!important}
.avatar-card{width:100%!important;height:100%!important;border-radius:24px!important;
  border:1px solid rgba(134,216,240,.25)!important;box-shadow:0 19px 49px rgba(4,24,47,.28)!important;
  overflow:hidden!important;background:#0b1a2d!important}
.avatar-face-scene{width:100%!important;height:100%!important}
.avatar-label,.hero-caption,.wavebar-wrap,.sela-mouth-demo{display:none!important}
/* Move only speaking visemes; eyelid location is unchanged. */
.avatar-expression.sela-mouth-shape{transform:translateX(var(--sela-mouth-offset,0px))!important}
.sela-face-status{position:absolute!important;bottom:8px!important;left:50%!important;
  transform:translateX(-50%)!important;min-width:94px!important;max-width:90%!important;
  padding:5px 10px!important;border:1px solid rgba(119,221,217,.27)!important;border-radius:999px!important;
  background:rgba(5,25,42,.78)!important;color:#a6eee2!important;text-align:center!important;
  white-space:nowrap!important;font-size:9px!important;letter-spacing:.1em!important;z-index:43!important;
  box-shadow:0 4px 14px rgba(0,0,0,.19)!important}
.speech,.metrics,.footer-note{display:none!important}
.selectors{position:fixed!important;z-index:42!important;right:25px!important;bottom:104px!important;
  display:flex!important;gap:6px!important;align-items:center!important;justify-content:center!important;
  width:clamp(200px,21vw,272px)!important;padding:7px!important;border-radius:17px!important;
  border:1px solid rgba(119,185,224,.22)!important;background:rgba(10,27,47,.92)!important;
  box-shadow:0 12px 25px rgba(6,19,38,.19)!important;pointer-events:auto!important}
.selectors select,.selectors #checkMicBtn{display:none!important}
.selectors .btn{padding:9px 10px!important;border-radius:11px!important;min-height:36px!important;
  font-size:11px!important;flex:1!important;white-space:nowrap!important}
.selectors #testVoiceBtn{background:#174a68!important;color:#ecfbff!important}
.selectors #stopVoiceBtn{background:#152c44!important;color:#d7eafb!important}
.selectors #cineMoreBtn{flex:0 0 37px!important;background:#11263e!important}
.selectors.is-expanded{flex-wrap:wrap!important}
.selectors.is-expanded select,.selectors.is-expanded #checkMicBtn{display:inline-flex!important;max-width:100%!important;
  flex:1 1 100%!important;font-size:11px!important}
.selectors .sela-mouth-demo{display:none!important}
.selectors.is-expanded .sela-mouth-demo{display:inline-flex!important;justify-content:center!important;
  flex:1 1 100%!important;padding:8px 10px!important;font-size:11px!important;min-height:34px!important}
.chips{display:none!important;position:fixed!important;z-index:80!important;right:25px!important;
  bottom:205px!important;width:min(330px,calc(100vw - 34px))!important;max-height:250px!important;
  padding:13px!important;overflow-y:auto!important;pointer-events:auto!important;
  background:#102239!important;border:1px solid rgba(110,188,225,.3)!important;
  border-radius:17px!important;box-shadow:0 24px 64px rgba(5,14,32,.32)!important}
.chips.is-expanded{display:flex!important;gap:8px!important}
.chips .chip{font-size:11px!important}
.composer{position:fixed!important;z-index:42!important;right:25px!important;bottom:31px!important;
  display:grid!important;grid-template-columns:minmax(0,1fr) auto auto!important;align-items:center!important;
  width:clamp(255px,28vw,380px)!important;min-height:61px!important;gap:6px!important;
  padding:8px!important;border-radius:18px!important;background:rgba(10,26,44,.96)!important;
  border:1px solid rgba(94,177,218,.26)!important;box-shadow:0 18px 42px rgba(2,13,30,.25)!important;
  pointer-events:auto!important}
.composer input{width:100%!important;min-width:0!important;font-size:12px!important;padding:10px!important}
.composer .btn{padding:9px 11px!important;min-height:38px!important;font-size:12px!important;grid-column:auto!important}
.statusline{position:fixed!important;bottom:6px!important;right:30px!important;z-index:42!important;
  max-width:370px!important;text-align:right!important;color:#527c94!important;font-size:10px!important;
  pointer-events:none!important;overflow:hidden!important;white-space:nowrap!important;text-overflow:ellipsis!important}
.chatbox{display:none!important}
.chatbox.is-expanded{display:flex!important;position:fixed!important;z-index:105!important;
  top:50%!important;left:50%!important;transform:translate(-50%,-50%)!important;
  width:min(610px,calc(100vw - 30px))!important;height:min(380px,65dvh)!important;
  max-height:none!important;min-height:0!important;overflow-y:auto!important;padding:18px!important;
  border:1px solid #35516e!important;border-radius:20px!important;background:#102038!important;
  box-shadow:0 25px 80px rgba(0,0,0,.38)!important;pointer-events:auto!important}
/* Cinematic center dialog, hidden until SELA has a question or a user opens a report. */
.advisor-shell{display:none!important;position:fixed!important;z-index:90!important;
  left:calc(50% - 100px)!important;top:50%!important;transform:translate(-50%,-50%)!important;
  width:min(880px,calc(100vw - 360px))!important;min-width:490px!important;
  max-height:calc(100dvh - 56px)!important;overflow:auto!important;pointer-events:auto!important;
  margin:0!important;padding:22px!important;border:1px solid rgba(108,178,220,.39)!important;
  border-radius:24px!important;background:linear-gradient(160deg,#0e223b,#101d30)!important;
  box-shadow:0 32px 100px rgba(5,16,33,.53)!important}
.advisor-shell.is-open{display:block!important}
.advisor-topbar{padding-right:35px!important}
.advisor-title{font-size:20px!important}
.advisor-shell .advisor-tab{border-radius:999px!important}
.advisor-shell .advisor-panel{background:rgba(4,13,29,.48)!important}
.cine-shade{position:fixed;inset:0;z-index:60;display:none;background:rgba(6,18,35,.40);
  backdrop-filter:blur(3px);pointer-events:auto}
.cine-shade.is-open{display:block}
.cine-text-answer{display:none;position:fixed;z-index:90;top:50%;left:calc(50% - 100px);
  transform:translate(-50%,-50%);width:min(680px,calc(100vw - 360px));min-width:490px;
  max-height:calc(100dvh - 60px);overflow:auto;border:1px solid rgba(116,202,226,.38);
  border-radius:25px;background:linear-gradient(155deg,#102a48,#102036);color:#f0f8ff;
  box-shadow:0 32px 100px rgba(5,15,32,.5);padding:25px;pointer-events:auto}
.cine-text-answer.is-open{display:block}
.cine-minihead{display:flex;gap:11px;align-items:center;margin-bottom:18px}
.cine-mini-avatar{display:grid;place-items:center;background:linear-gradient(130deg,#4be0cc,#5b9deb);
  border-radius:14px;width:44px;height:44px;color:#05263b;font-size:22px;font-weight:900}
.cine-minihead strong{display:block;font-size:16px;font-weight:800}
.cine-minihead span{display:block;font-size:11px;color:#a3c8da;margin-top:3px}
.cine-answer-message{white-space:pre-wrap;font-size:15px;line-height:1.85;overflow-wrap:anywhere;color:#e0f4ff;
  border-left:3px solid #56d6c6;padding:2px 0 2px 19px}
.cine-answer-actions{display:flex;gap:9px;flex-wrap:wrap;margin-top:19px;padding-top:13px;border-top:1px solid rgba(255,255,255,.1)}
.cine-subtitle{position:fixed;z-index:110;left:calc((100vw - 305px) / 2);bottom:24px;
  transform:translateX(-50%);width:min(730px,calc(100vw - 360px));min-height:0;
  display:none;justify-content:center;align-items:center;text-align:center;pointer-events:none}
.cine-subtitle.is-visible{display:flex}
.cine-subtitle span{display:inline-block;padding:10px 17px;border-radius:13px;
  background:rgba(4,10,19,.91);color:#fff;text-shadow:0 1px 2px rgba(0,0,0,.55);
  box-shadow:0 8px 23px rgba(0,0,0,.25);font-size:17px;font-weight:720;line-height:1.65;
  letter-spacing:.01em;max-width:100%;overflow-wrap:anywhere}
.cine-answer-close{position:absolute;top:14px;right:14px;z-index:101;display:grid;place-items:center;
  width:35px;height:35px;border-radius:999px;border:1px solid rgba(138,194,229,.28);
  background:#112d47;color:#ecfbff;font-size:20px;cursor:pointer}
.cine-answer-close:hover{background:#16486b}
.cine-microcopy{font-size:12px;color:#95bdcf;margin-top:13px;line-height:1.5}
.cine-control-btn{border-radius:999px;padding:9px 14px;color:#e9f9ff;background:#153651;
  border:1px solid #3d6e83;font-weight:720;cursor:pointer;font-size:12px}
.cine-control-btn:hover{background:#205879}
/* Ignore the cumbersome original panel until a question is asked; never drop its data or events. */
@media(max-width:1040px){
 .cine-text-answer,.advisor-shell{left:44%!important;width:min(680px,calc(100vw - 285px))!important;
   min-width:0!important;max-height:calc(100dvh - 50px)!important}
 .cine-subtitle{left:calc((100vw - 270px)/2);width:calc(100vw - 295px)}
 .avatar-panel{right:14px!important;bottom:140px!important;width:195px!important;height:224px!important}
 .selectors{right:13px!important;bottom:98px!important;width:220px!important}
 .composer{right:13px!important;bottom:28px!important;width:270px!important}
 .statusline{right:18px!important}
 .chips{right:13px!important}
}
@media(max-width:690px){
 .avatar-panel{right:12px!important;bottom:114px!important;width:124px!important;height:155px!important}
 .avatar-card{border-radius:17px!important}
 .selectors{right:12px!important;bottom:77px!important;width:183px!important;padding:5px!important}
 .selectors .btn{padding:7px!important;font-size:9px!important;min-height:29px!important}
 .composer{right:12px!important;bottom:12px!important;width:min(300px,calc(100vw - 22px))!important;
   min-height:55px!important;grid-template-columns:minmax(0,1fr) auto auto!important}
 .composer .btn{padding:9px!important;font-size:10px!important;min-height:32px!important}
 .composer input{font-size:11px!important}
 .statusline{display:none!important}
 .chips{bottom:152px!important;right:12px!important}
 .cine-text-answer,.advisor-shell{left:50%!important;top:39%!important;
   width:calc(100vw - 24px)!important;min-width:0!important;max-height:61dvh!important;
   padding:17px!important;border-radius:19px!important}
 .advisor-shell .advisor-topbar{padding-right:30px!important}
 .cine-answer-message{font-size:13px;line-height:1.65}
 .cine-subtitle{left:50%;width:calc(100vw - 24px);bottom:80px}
 .cine-subtitle span{font-size:13px;line-height:1.45;padding:7px 12px}
}
@media(prefers-reduced-motion:reduce){.cine-shade,.cine-subtitle{transition:none!important}}
/* v19.1: fixed film subtitle, larger proportional avatar, host-aware responsiveness. */
.cine-subtitle{left:50%!important;bottom:26px!important;transform:translateX(-50%)!important;
  width:min(670px,calc(100vw - 350px))!important;height:93px!important;min-height:93px!important;
  align-items:flex-start!important;justify-content:flex-start!important;transition:none!important}
.cine-subtitle span{display:block!important;flex:1!important;box-sizing:border-box!important;
  width:100%!important;height:93px!important;min-height:93px!important;
  padding:15px 19px!important;text-align:left!important;font-size:16px!important;
  font-weight:650!important;line-height:1.52!important;letter-spacing:.006em!important;
  border-radius:15px!important;overflow:hidden!important;white-space:pre-wrap!important;
  background:rgba(6,14,27,.93)!important;transition:none!important}
.avatar-expression.sela-mouth-shape{transform:translateX(var(--sela-mouth-offset,0px))!important}
/* CSS breakpoints inside an iframe use iframe width, not the Chrome window.
   JS adds host-size classes after reading the owning Streamlit page width. */
body:not(.sela-narrow-host):not(.sela-medium-host) .avatar-panel{
  right:42px!important;bottom:181px!important;width:265px!important;height:349px!important}
body:not(.sela-narrow-host):not(.sela-medium-host) .selectors{
  right:29px!important;bottom:133px!important;width:292px!important}
body:not(.sela-narrow-host):not(.sela-medium-host) .composer{
  right:17px!important;bottom:65px!important;width:390px!important}
body:not(.sela-narrow-host):not(.sela-medium-host) .chips{right:24px!important;bottom:236px!important}
body.sela-medium-host .avatar-panel{
  right:30px!important;bottom:174px!important;width:230px!important;height:309px!important}
body.sela-medium-host .selectors{
  right:22px!important;bottom:129px!important;width:257px!important}
body.sela-medium-host .composer{
  right:12px!important;bottom:62px!important;width:340px!important}
body.sela-medium-host .chips{right:18px!important;bottom:220px!important}
body.sela-narrow-host .avatar-panel{
  right:17px!important;bottom:157px!important;width:159px!important;height:202px!important}
body.sela-narrow-host .selectors{
  right:14px!important;bottom:111px!important;width:189px!important;padding:5px!important}
body.sela-narrow-host .selectors .btn{
  padding:8px!important;min-height:32px!important;font-size:10px!important}
body.sela-narrow-host .composer{
  right:10px!important;bottom:49px!important;width:min(340px,calc(100vw - 20px))!important}
body.sela-narrow-host .chips{right:10px!important;bottom:202px!important}
body.sela-narrow-host .cine-subtitle{width:calc(100vw - 24px)!important;bottom:105px!important;height:106px!important}
body.sela-narrow-host .cine-subtitle span{height:106px!important;min-height:106px!important;font-size:14px!important;padding:11px 13px!important}
.sela-face-status{font-size:10px!important}
@media(prefers-reduced-motion:reduce){.cine-subtitle,.cine-subtitle span{transition:none!important}}


/* SELA v18.5: one speaking phrase at a time, no moving subtitle box. */
.cine-subtitle span{overflow-wrap:break-word!important;word-break:normal!important;}

/* SELA v18.4: report must stay to the RIGHT of Streamlit's sidebar and BELOW its header.
   Host-aware CSS variables are set by selaUpdateHostSize(). No data or export paths change. */
body.sela-frame-expanded .advisor-shell.is-open{
  position:fixed!important;
  top:var(--sela-safe-top,76px)!important;
  left:var(--sela-safe-left,280px)!important;
  right:auto!important;bottom:auto!important;
  transform:none!important;
  width:min(900px,calc(100vw - var(--sela-safe-left,280px) - 30px))!important;
  max-width:calc(100vw - var(--sela-safe-left,280px) - 30px)!important;
  min-width:0!important;
  height:calc(100dvh - var(--sela-safe-top,76px) - 20px)!important;
  max-height:calc(100dvh - var(--sela-safe-top,76px) - 20px)!important;
  overflow-y:auto!important;overflow-x:hidden!important;
  overscroll-behavior:contain!important;scrollbar-gutter:stable;
  scroll-padding-top:14px;box-sizing:border-box!important;
}
body.sela-medium-host.sela-frame-expanded .advisor-shell.is-open{
  left:var(--sela-safe-left,246px)!important;
  width:calc(100vw - var(--sela-safe-left,246px) - 20px)!important;
  max-width:calc(100vw - var(--sela-safe-left,246px) - 20px)!important;
}
body.sela-narrow-host.sela-frame-expanded .advisor-shell.is-open{
  top:var(--sela-safe-top,64px)!important;
  left:12px!important;width:calc(100vw - 24px)!important;
  max-width:calc(100vw - 24px)!important;
  height:calc(100dvh - var(--sela-safe-top,64px) - 206px)!important;
  max-height:calc(100dvh - var(--sela-safe-top,64px) - 206px)!important;
  padding:16px!important;
}
/* Standard text answers and conversation history use the same viewport-safe origin. */
body.sela-frame-expanded .cine-text-answer.is-open{
  top:var(--sela-safe-top,76px)!important;
  left:var(--sela-safe-left,280px)!important;
  right:auto!important;transform:none!important;
  width:min(700px,calc(100vw - var(--sela-safe-left,280px) - 30px))!important;
  max-width:calc(100vw - var(--sela-safe-left,280px) - 30px)!important;
  min-width:0!important;
  max-height:calc(100dvh - var(--sela-safe-top,76px) - 24px)!important;
  overflow-y:auto!important;box-sizing:border-box!important;
}
body.sela-frame-expanded .chatbox.is-expanded{
  top:var(--sela-safe-top,76px)!important;
  left:var(--sela-safe-left,280px)!important;
  right:auto!important;transform:none!important;
  width:min(660px,calc(100vw - var(--sela-safe-left,280px) - 30px))!important;
  max-width:calc(100vw - var(--sela-safe-left,280px) - 30px)!important;
  max-height:calc(100dvh - var(--sela-safe-top,76px) - 24px)!important;
  box-sizing:border-box!important;
}
body.sela-narrow-host.sela-frame-expanded .cine-text-answer.is-open,
body.sela-narrow-host.sela-frame-expanded .chatbox.is-expanded{
  top:var(--sela-safe-top,64px)!important;left:12px!important;
  width:calc(100vw - 24px)!important;max-width:calc(100vw - 24px)!important;
  max-height:calc(100dvh - var(--sela-safe-top,64px) - 206px)!important;
}
.advisor-shell .advisor-panel,.advisor-shell .advisor-grid,.advisor-shell .viz-card{
  min-width:0!important;max-width:100%!important;box-sizing:border-box!important;
}
.advisor-shell .premium-table-wrap{max-width:100%!important;overflow-x:auto!important}
.sela-year-report{width:100%;display:flex;flex-direction:column;gap:14px;min-width:0}
.sela-year-heading{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;flex-wrap:wrap}
.sela-year-heading h3{font-size:22px;color:#f5fcff;margin:4px 0 5px}
.sela-year-heading p{font-size:12px;color:#a6c7dc;margin:0;line-height:1.5}
.sela-year-source{font-size:11px;color:#65e2cf;border:1px solid rgba(101,226,207,.3);border-radius:999px;padding:9px 12px;font-weight:800}
.sela-year-kpis{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.sela-year-downloads{display:flex;align-items:center;gap:10px;flex-wrap:wrap;padding:7px 0 4px}
.sela-year-downloads span{font-size:11px;color:#a6c1d5}
.sela-year-kpi{min-width:0;background:#192f49;border:1px solid #294962;border-radius:14px;padding:13px}
.sela-year-kpi span{display:block;color:#9dbbd0;font-size:11px;margin-bottom:5px}
.sela-year-kpi strong{display:block;color:#f5fbff;font-size:17px;line-height:1.4;overflow-wrap:anywhere}
.sela-year-kpi small{display:block;color:#a8cad9;font-size:11px;margin-top:5px}
.sela-year-card{border:1px solid #29445e;border-radius:16px;padding:14px;background:#13243a;min-width:0}
.sela-year-card h4{font-size:15px;color:#f5fbff;margin:0 0 7px}
.sela-year-caption{color:#a6c1d5;font-size:11px;line-height:1.5;margin:5px 0 12px}
.sela-year-bars{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:6px;min-width:0;align-items:end;padding:10px 3px}
.sela-yr-bar-cell{min-width:0;display:flex;align-items:center;flex-direction:column;gap:7px}
.sela-yr-value{font-size:10px;color:#d7ecfb;font-weight:800;min-height:12px;white-space:nowrap}
.sela-yr-bar-track{display:flex;align-items:end;justify-content:center;width:100%;height:180px;border-bottom:1px solid #4b6983}
.sela-yr-bar{width:74%;max-width:52px;border-radius:7px 7px 0 0;background:linear-gradient(180deg,#53a5f7,#26c8b3)}
.sela-yr-missing{height:2px!important;background:#678094;opacity:.5}
.sela-yr-label{font-size:11px;color:#b7cedc;font-weight:700}
.sela-type-list{display:flex;flex-direction:column;gap:13px;padding-top:8px}
.sela-type-row{display:grid;grid-template-columns:minmax(100px,220px) minmax(0,1fr) 125px;gap:9px;align-items:center}
.sela-type-label{font-size:12px;line-height:1.35;color:#e4f4ff;overflow-wrap:anywhere}
.sela-type-track{height:12px;background:#263b50;border-radius:99px;overflow:hidden}
.sela-type-fill{height:100%;border-radius:99px;background:linear-gradient(90deg,#32ceae,#5fa3fa)}
.sela-type-value{text-align:right;font-size:12px;color:#ecfbff;font-weight:800;white-space:nowrap}
.sela-type-value small{font-weight:400;color:#a8c9da}
body.sela-narrow-host .sela-year-bars{gap:3px}
body.sela-narrow-host .sela-yr-value{font-size:8px;writing-mode:vertical-rl;transform:rotate(180deg);height:38px}
body.sela-narrow-host .sela-yr-label{font-size:9px}
body.sela-narrow-host .sela-year-kpis{grid-template-columns:1fr}
body.sela-narrow-host .sela-type-row{grid-template-columns:minmax(0,1fr) 95px}
body.sela-narrow-host .sela-type-track{grid-column:1 / -1;grid-row:2}
body.sela-narrow-host .sela-type-value{grid-column:2;grid-row:1}
    /* v19: small 3D-perspective motion of the WHOLE 2D portrait.
       It suggests presence while preserving alignment of eyes and mouth overlays. */
    .female-avatar.speaking .avatar-card,
    .female-avatar.listening .avatar-card {
      animation:none!important;
      transform-origin:50% 43%;
      transform:perspective(900px) rotateY(var(--sela-pose-y,0deg))
                rotateX(var(--sela-pose-x,0deg)) rotateZ(var(--sela-pose-z,0deg))
                translate3d(0,var(--sela-pose-lift,0px),0);
      transition:transform 560ms cubic-bezier(.25,.65,.28,1);
      will-change:transform;
    }
    .female-avatar.speaking .avatar-photo {filter:saturate(1.05) brightness(1.025)}
    .sela-branch-panel {display:grid;gap:14px}
    .sela-branch-summary {border-radius:14px;padding:14px 16px;
      border:1px solid rgba(75,180,182,.32);background:rgba(26,80,93,.22);color:#e8f7ff;
      font-size:13px;line-height:1.6}
    .sela-branch-chart {display:flex;flex-direction:column;gap:10px}
    .sela-branch-row {display:grid;grid-template-columns:minmax(140px,1.25fr) minmax(60px,3fr) minmax(118px,1fr);
      align-items:center;gap:12px;font-size:12px;color:#e3f1fa}
    .sela-branch-name {overflow-wrap:anywhere}
    .sela-branch-track {height:15px;background:rgba(255,255,255,.09);border-radius:999px;overflow:hidden}
    .sela-branch-fill {height:100%;background:linear-gradient(90deg,#2dc7b0,#65a9ff);border-radius:999px}
    .sela-branch-value {text-align:right;color:#e3f5ff;line-height:1.4}
    .sela-branch-foot {font-size:11px;color:#a7c6d9;line-height:1.5}
    @media(max-width:640px){.sela-branch-row{grid-template-columns:minmax(80px,1fr) minmax(45px,1fr) minmax(85px,1fr);gap:6px}}
    @media(prefers-reduced-motion:reduce){
      .female-avatar.speaking .avatar-card,.female-avatar.listening .avatar-card{
        transition:none!important;transform:none!important;will-change:auto;
      }
    }

    /* SELA v20: explicit opt-in 3D pilot. No 3D resources loaded until user clicks. */
    .hero-stage{position:relative;isolation:isolate}
    .sela-3d-switch{position:absolute;top:11px;right:11px;z-index:30;
      display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:7px 10px;
      border:1px solid rgba(87,210,200,.42);background:rgba(9,29,48,.9);
      backdrop-filter:blur(8px);color:#e8fbff;font-size:11px;font-weight:800;
      cursor:pointer;box-shadow:0 8px 16px rgba(0,0,0,.22)}
    .sela-3d-switch:hover{background:#17516b}
    .sela-3d-switch[disabled]{opacity:.65;cursor:wait}
    .sela-3d-switch[aria-pressed="true"]{background:rgba(30,111,101,.92);border-color:#5ee0ce}
    .sela-3d-stage{display:block;visibility:hidden;position:absolute;inset:0;border-radius:inherit;overflow:hidden;
      background:radial-gradient(circle at 50% 36%,rgba(82,169,207,.15),transparent 55%),#0b1a2a}
    .sela-3d-stage.is-active{visibility:visible}
    .sela-3d-canvas{width:100%;height:100%;min-height:270px}
    .sela-3d-message{position:absolute;bottom:13px;left:12px;right:12px;
      font-size:11px;line-height:1.4;color:#d7efff;padding:7px 10px;
      background:rgba(7,20,36,.73);border-radius:10px;text-align:center;pointer-events:none}
    .hero-stage.is-3d .avatar-wrap{visibility:hidden;pointer-events:none}
    .sela-3d-note{color:#acd1e2;font-size:10px;text-align:center;line-height:1.45}
    @media(prefers-reduced-motion:reduce){.sela-3d-switch{transition:none}}

/* SELA v21 Natural Human Assistant – visual layer, no analytic changes. */
.avatar-card{isolation:isolate}
.sela-v21-portrait{position:absolute;inset:0;isolation:isolate;overflow:hidden;z-index:1;
  animation:selaV21Breath 6.9s ease-in-out infinite; transform-origin:50% 63%}
.sela-v21-portrait>img{display:block;position:absolute;inset:0;width:100%;height:100%;object-fit:cover;
  object-position:50% 50%;pointer-events:none;user-select:none}
.sela-v21-portrait .sela-v21-photo{z-index:0;filter:saturate(1.015) brightness(1.005)}
.sela-v21-portrait .sela-v21-eye{z-index:2;opacity:0;transition:opacity .075s ease}
.sela-v21-portrait .sela-v21-viseme{z-index:3;opacity:0;transition:opacity .085s ease;will-change:opacity}
.sela-v21-portrait .sela-v21-eye.blinking{animation:selaV21Blink .22s ease both}
.avatar-card:not(.sela-v21-original) .avatar-face-scene{display:none!important}
.avatar-card.sela-v21-original .sela-v21-portrait{display:none!important}
.avatar-card.sela-v21-original .avatar-face-scene{display:block!important}
.sela-v21-portrait .sela-v21-viseme.is-rest{opacity:.96}
.sela-v21-switch{position:absolute;left:10px;top:10px;z-index:12;
  display:inline-flex;align-items:center;justify-content:center;min-height:32px;
  border-radius:999px;padding:7px 11px;border:1px solid rgba(97,213,209,.4);
  background:rgba(8,28,46,.83);color:#e0fcff;font-size:10px;font-weight:750;
  backdrop-filter:blur(8px);cursor:pointer}
.sela-v21-switch:hover{background:rgba(20,80,96,.92)}
.female-avatar.speaking .sela-v21-portrait{animation-duration:4.8s}
.female-avatar.listening .sela-v21-portrait{animation-duration:5.8s}
.female-avatar.thinking .sela-v21-portrait{animation-duration:7.7s;filter:saturate(.97)}
.female-avatar.thinking .avatar-card{transform:perspective(900px) rotateZ(-.4deg)}
@keyframes selaV21Breath{0%,100%{transform:translate3d(0,0,0) scale(1)}
  30%{transform:translate3d(.35px,-.6px,0) scale(1.004)}
  70%{transform:translate3d(-.35px,.4px,0) scale(1.007)}}
@keyframes selaV21Blink{0%,8%,88%,100%{opacity:0}34%,57%{opacity:1}}
@media(prefers-reduced-motion:reduce){.sela-v21-portrait{animation:none!important}
  .sela-v21-portrait .sela-v21-viseme{transition:none!important}}


/* SELA v21.1: single-position soft face morph, isolated to premium avatar. */
.sela-v21-portrait .sela-v21-viseme,
.sela-v21-portrait .sela-v21-eye{display:none!important}
.sela-v21-portrait .sela-v21-1-lip,
.sela-v21-portrait .sela-v21-1-eye{
  position:absolute;inset:0;width:100%;height:100%;object-fit:cover;
  pointer-events:none;user-select:none;opacity:0;will-change:opacity;
  backface-visibility:hidden;transform:translateZ(0)
}
.sela-v21-portrait .sela-v21-1-lip{z-index:4}
.sela-v21-portrait .sela-v21-1-eye{z-index:5}
.sela-v21-portrait .sela-v21-1-eye-half.sela-v21-1-blink{
  animation:selaV211HalfBlink 260ms ease-in-out both;
}
.sela-v21-portrait .sela-v21-1-eye-closed.sela-v21-1-blink{
  animation:selaV211FullBlink 260ms ease-in-out both;
}
@keyframes selaV211HalfBlink{
  0%,100%{opacity:0}18%,82%{opacity:.95}40%,63%{opacity:.38}
}
@keyframes selaV211FullBlink{
  0%,20%,80%,100%{opacity:0}38%,63%{opacity:.99}
}
@media(prefers-reduced-motion:reduce){
  .sela-v21-portrait .sela-v21-1-eye{animation:none!important}
  .sela-v21-portrait .sela-v21-1-lip{will-change:auto}
}


/* SELA v22: anatomy-locked portrait, alpha-masked talking/eyelid meshes.
   Nose, brows, cheeks and eyewear stay from the SAME base frame. */
.sela-v22-portrait{isolation:isolate;}
.sela-v22-portrait .sela-v21-photo{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;z-index:1;}
.sela-v22-portrait .sela-v22-mouth,
.sela-v22-portrait .sela-v22-eyes{
 position:absolute;inset:0;width:100%;height:100%;object-fit:cover;
 pointer-events:none;user-select:none;opacity:0;backface-visibility:hidden;
}
.sela-v22-portrait .sela-v22-mouth{z-index:2;}
.sela-v22-portrait .sela-v22-eyes{z-index:3;}
.sela-v22-portrait .sela-v22-eyes.sela-v22-halfblink{animation:selaV22BlinkHalf 280ms ease-in-out both;}
.sela-v22-portrait .sela-v22-eyes.sela-v22-fullblink{animation:selaV22BlinkFull 280ms ease-in-out both;}
@keyframes selaV22BlinkHalf{0%,100%{opacity:0}18%,84%{opacity:.55}42%,58%{opacity:.24}}
@keyframes selaV22BlinkFull{0%,12%,87%,100%{opacity:0}40%,65%{opacity:1}}
@media (prefers-reduced-motion:reduce){
.sela-v22-portrait .sela-v22-eyes{animation-duration:.18s!important}
}

</style>
<script type="importmap">
{"imports": {
  "three": "https://cdn.jsdelivr.net/npm/three@0.186.0/build/three.module.js/+esm",
  "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.186.0/examples/jsm/",
  "talkinghead": "https://cdn.jsdelivr.net/gh/met4citizen/TalkingHead@1.8/modules/talkinghead.mjs"
}}
</script>
</head>
<body>
  <div class="cine-shade" id="cineShade" aria-hidden="true"></div>
  <section class="cine-text-answer" id="cineTextAnswer" role="region" aria-label="Jawaban SELA">
    <button type="button" class="cine-answer-close" id="cineCloseText" title="Tutup jawaban">×</button>
    <div class="cine-minihead"><div class="cine-mini-avatar">✦</div><div><strong>SELA menjawab</strong><span>Personal assistant · berdasarkan cakupan data yang dipilih</span></div></div>
    <div class="cine-answer-message" id="cineTextBody"></div>
    <div class="cine-answer-actions">
      <button class="cine-control-btn" type="button" id="cineShowReport">Tampilkan grafik / tabel</button>
      <button class="cine-control-btn" type="button" id="cineCopyAnswer">Salin jawaban</button>
      <button class="cine-control-btn" type="button" id="cineHistoryBtn">Riwayat percakapan</button>
    </div>
    <div class="cine-microcopy">Data diambil dari analisis SELA. Filter dashboard dan laporan existing tidak berubah.</div>
  </section>
  <div class="cine-subtitle" id="cineSubtitle" aria-live="polite" aria-atomic="true"><span id="cineSubtitleText"></span></div>
  <div class="sela-root">
    <div class="head">
      <div class="brand">
        <div class="logo">S</div>
        <div>
          <div class="title">SELA v22 · Seamless Natural Talking Face</div>
          <div class="subtitle">Asisten pribadi virtual yang minimalis, modern, dan responsif. Semua kemampuan analisis, suara, insight visual, dan boardroom output tetap tersedia.</div>
        </div>
      </div>
      <div class="head-tags">
        <div class="tag">DATA CONNECTED</div>
        <div class="tag">VOICE READY</div>
        <div class="tag">LIP SYNC</div>
        <div class="tag">SMART FILTER</div>
        <div class="tag">HISTORY VERIFIED</div>
        <div class="tag">PREMIUM HUMAN</div>
      </div>
    </div>

    <div class="content">
      <div class="panel avatar-panel">
        <div class="hero-stage">
          <div class="avatar-wrap">
            <div id="femaleAvatar" class="female-avatar">
              <div class="avatar-halo"></div>
              <div class="avatar-card">
                <div id="selaPremiumScene" class="sela-v21-portrait sela-v22-portrait" aria-label="SELA Premium: wajah konsisten dan dua lubang hidung alami">
                  <img id="selaPremiumPhoto" class="sela-v21-photo" src="data:image/webp;base64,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" alt="Wajah SELA dengan satu hidung anatomis" />
                  <img id="selaV22Mouth0" class="sela-v22-mouth" src="data:image/webp;base64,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" alt="" aria-hidden="true" />
                  <img id="selaV22Mouth1" class="sela-v22-mouth" src="data:image/webp;base64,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" alt="" aria-hidden="true" />
                  <img id="selaV22Mouth2" class="sela-v22-mouth" src="data:image/webp;base64,UklGRg4PAABXRUJQVlA4WAoAAAAQAAAAtAEAtgEAQUxQSIMCAAANJyAgIfi/WW5ERKBNUdu2DSP//3d6WSNiAvRKjB6UCRC3K+1EkgRJlg/eAjT0CRJNlAAF/fRXaj8T6vdF9H8CaNe2HbeR7qESOBdIgFyVgJh/ePWJtVBDD4jo/wTk+P/4//j/+P/4//j/+P/4//j/+P/4//j/X439yYUEcijwDeG70E+8kxPpjE4+LuSvb3h6HqSBhqxs1OJpqFRR1slb2qR4GAhPsbgOurLbbM7S0JvxUOMyJlnXurxyFqltew3KMqG7+/t20aPA2ud+fPBd5S5X17pWU45S7ejooLhK6G7X1y5yEobWMfrYwDJ2da22ehJRrnHfDyPXm0Xv7Oa/3a8NR4nVa1yP1VWCXf0+L81RhNr2oSYsQpLda9XKYVjuYiXr6tXdnXKUZpL2LRBWeXxLrSVHkZDONEhWzqaYcJwQI5/OuUxvJQnnafia8Mm6dwi3HkgSk4SFAhD+9//x/1/qeYe8zLkzgnA/Q+bnfUPYkkD4m3fIy5wxk/0IIAFk7ksCcTseTDD4/p4h82N0atyL8GIwhsd3SIymgc0AGrKJCVPfFwrq62aIXtSIUxKgQs1mxphG4zvGaYUCeyGx+q+b3E6JlVbdDGyS7lBkqN/mquUie5lQW23IlJja9ha2Ij+1baoyF+qwNOwE0qSuFB+n6J3hoJq9TLLSavMyFanDIX62IqFpbZG52DKsb7ZSSrtTimMQ21LdC0xjyweZ4owXbSF7GajVD8Nc+uOWCntBpDYa52DgKpDd+EuNOCbIdae6G48ajYaxhppKdjOvGA3OiYbLuB2IyRvCPeYTdGI2NIgAGUOSdGZLA/kz2292VXDa8f/x//H/8f/x//H//64EAFZQOCBkDAAA8HQAnQEqtQG3AT49HoxFIiGhkZl8vCADxLO3cLpHFGTpygnBKHfqv9w/gF3jt0hHfvfT46EbhTnVdPA3pW/hTB5SBISWhbKrLQtlVloWyqy0LZVZaFsqstC2VWWhdB+k/SfpP0n6T9J+k/SfpP0n6T9J+FZnV0C+wsjDwyqN8uT26d6lX2F8q9mUzKZlMymZTMpmUzKZlMymZTMplu4AEkKQktC2VWWhbKrQKCSFISWhbKrLQtlVlpFFykJLQtlVloWyqy0LgTSEloWyqy0LZVZaFsrtwAJIUhJaFsqstC2VWgUEkKQktC2VWWhbKrLSKLlISWhbKrLQtlVloWWL96YAkhSEloWyqy0LZVZVTFSUepDViLRFoi0RaItEWiLRFoi0RaIsLHdrvn2zzcdzeSoUNj1mEHl/9qc5yQsThLq4NgabQSHMdBdopIym5qK/oJfPijcOPHdbl7/r+fYRZVDxpB4oWyYsCDliCSByI/qP7YNEEU6ACKJ1PPyp0iJi3v6Kwik74ty6W1RoA7NXpO62ZnD4T0Bfv4AkfxjDJ0t8LQwevTCS8+2Iiaby9MM/SfpP0Y86duyuOUxcmOALT6KxoW56NaytCaWN6HkbOD2EvPXxCL4h0lM1DRIM7o/ihYuqfGtOyHQIk6gER4b+X/pDcTTxzPxUzXwlrP8Mg8YpKpWOBrdBfJVmYXNym83c8YAebMKV/IOYfhWQy70CM8gcwl+WgnkR2nxJYcKBENFopjf1ftJP3/Vr/vTKOzCnXA+qkvaiz6iX69lmX3W7Rzz8KlXRjP4Im6gnw8OFHIBO8sa08d0TJXQJIUZF/uuS/eZKJr8gOFbjQKQMIVSkDe+8YujNBZvaCffkn3OmBmxuRtyp7sKkBmiwJTWtGXkIo9hZVZPgPJs7js685Tye+29bQlyBxJETZw3waItEWiLRFoi0RaItEWiLRFoi0RaILZySFISWhbKrLQtlVlodoi0RaItEWiLRFoi0RaItEWiLRFoWlS3Xm4zs47gS+M34syR0JcgcSRE2cdwJfGb8WZI6EuQK1AaYTPjVeSOhLkDiSImzjuBL4zfizJHQlyBxJETZx3AkWhTS+M34syR0JcgcSRE2cdwJfGb8WZI6EuQOJIia8PZYhWAIfH1Uf7I2mXTyRmCS0eex30mPiCz8uoI42KvEG5t6tj/QDjFYDtqMayDZqLn/kGh9VUwWWvykSaGtmAw+1H8dteiOTdq3v/RHi+hBsVGeLyPIjSLLjAAA/vw9B7Xz9g+Z+Tbm0p7gAAAAAAExRsqY+zYeQ0gnAAAxbgatx8K/AACYxobNGWp4lrYAAAAAAAAAAJyLPEiKAAELoFQYAAHhdlWLOQAAVTAAANhwAADIOZNilXAAD5yWoLK+NzgMLtIaU91U5AAAHgfeqHjrBJl1RpIfg0kPwaSH4NJB3zm1bR6stHa+3Ufk5FjXKi2f4hF1pSK8rTssfvq+/8idOLyZv1xP/y5Ia8h/RnftIXv3BvyWNIOZla8acR2vl5EffGZuTn4MJ7ZhGFOEEQpqhtFEU70wZhUgC8mW073E8HZKjpa0E0ANhs344Fn4uCz1X/kd17xiSbYWbAXql69hthHtn81SxqtAzxRAt1u9GRM3F+QwVCNp5hro7+bAp0XpdsSKocmIjiR37j9iRvHDj+jr7zkCnp4fVFbY/d7xv+HLaHPo9BpK8VQt9vPzf9cJpZE5zA07wAWdRVqwF5bRWOe8Yc+AAFdyr//2Wmg96Pvf/IzjHj+hP8o/D20wn9n0nb7DlqfmPjqdwf3dvkeVuhQqPuoiDZNa7eiEMOntluvE91MSevqcEHpDKZmbxP0f8mS2F7fyImCaO5LSetKvGcfHRUid3/TaQvjPpv2lv6kq8Mf1R7BxfcZ1clCcAThTALeHJJOkZGwwYUy9gZrcSmzY2T8PQ6e8K1reLPLI17vcQN++p/KoPXA3wagu1HUz3u3fN55v0V5TJy0UR7IowZCKz/5hfwsS7B9z+mcPeNBZkqFfoKKzrV38Ow6yXOTWI1iW2YdjZNTuM1g8Afd8ArOZzgU4F9kX1a6/pV/fLRiXTPnFAkNpchmhrz0n/ryQz3nhIpLD0gGwtk6Jd1dADmI8GJI1w70T+Wo07YO8q8e7GUtwfSxHnwIfS33gAfGQ+ZeCg0YGRd86ttLqX9TPVO+jkwIJMlKHBPgp6fuD6VATp95l9MTJ/T3JWDCyE3MDz2cnSTU9VLbkOlhOt+bMbI0zy7tU2n0CT+BiRQBeq3CI0Degnvy9vT+S2Cb4JFbA7XGbLLOrZ4+IIBohIsu9AuUNeykLMX04iqAvWyz0ajzLLa7CVsMgmBAOTz2djrWJJt5V7XaD9wGLaP+1erShmW6Kq1yIsEJy1GEo0k2U43DpF0qlrWNRIe391xcOyoc1H29UOYRivY62WAaUzNS5lg9FrCMtTUNzQgHryB5PIg8O8v86JLvbvpIRcTgQyaaH0jBe/G4KAhRncucM8U9+Jb57mhseGrrb5ljtd1v6Vns5eDt4nMhxUnqmYjO93CKgh4JiznO/fxZ44fA1JPag60EMDXIlfSCT7j8yC+77DL99UEiW4i629WQzB+IoDA8uK+k3HJ/xD4Xlm2iWvaziH47Hc6LkZDJyfQTTM/Q98y/wUP/nAdev71BePfWol3ApiYarlexaGJhe2K25caImqJvTeUxFI64F2UHEjbve6kxp7AyFI5E8AVDHUu5OhOquoPHGHH8/gr+fwV/P4cuzKiyhNX1aQgE8k4fTCUtJgFUW7fjlqnqFAlr7sANc67a1aDguCvM55CUmMg1a1C0+lvPkhSwYVe9rhcefHvri5DGJxHHPhHksFV52b5C9JeJVniTBY+LP8TfEmdtuUfv2pBo2i97K8rlXeqV7DyD4v1907p+vC4B3II+ikyXp7I/jTfvw+/1Ng+/3N+Znlw5Dp+cxfKTlGjS1qxxpEXHaZ+S0fe/YFCqb4AAYE2PjWiqbQfHQkwlLKvF1u1JPcSv38Cw8Atb+1TmVDtDL83d5x+uYllu0Bijim9GgFHGmRdK30V0INw/nNBvOEPczhRbk6JRJtUIKlpdAZly0t5Q233Ph/uh49JNoKMZ1Ew4xjWRo4Cj/cmb/piF9AOj4vw3kTMciDZLsJaq5IJJ9IXTSkSknIMDXl2SiMYLb5iIHA0ENpB3KxrmeJj9Nf7dTk+DDkWiXxJIxMuFYJtb/CAOZSS2lijForFUFhFa5MgR4qeAA33iHzesFyrj58GT4RrjrUbLhRBPcyBX6drmz3S2JSSxQGA/+lsrWSErlkM1hZRnMI7krl5g+yCPyJC/JSVvw7FRqudExe9tl7s6L7wtSAtG51f6O1P4VvaTXK6N8UehNlgAAAAAAF0d3BLlf3f7cMf5tlrPzfzbLWfm/m2Ws/N/NstZ+b920US3+yOZWIAAAAAFibvPaHTe8WFCgBs/AAKgmbxcx+lFs/rroK1XoI/2Pvirlgg0p3KoMq4faTg79kN8g7otI9JpHRScfVwgO1/fzR9/fy/b+iGIEqMRHSgSoxEdKBKjER0oEqMRHSgSoxE3SiO3Ko4+Ngupj3Emi78j1rAyTiAAAAAACZ19vpqebSXCbjGxko0Hr8hYsEjzn3SauDWVuR5EwfmD8wfmD8wfmD8wfmD8wfmD8wfmD8yFgU9T2pcCOYkzoU1Lijqt2lbKc3tSQEGl1VN/S9xdjyj/3+tScBHWKyrdGwgC+6IfQfz1y4NmliPpaw1tSJR2Ve6qVV8lCqoyvoY+GpYAW9EY7Ds4sH4e2uvEMQPN3Lw4egHVekjRtsmdjCl1c3K/p3F4gmJExKbYpCsVY+EKqpKT4GWYs+T1JdbIBWuuw0SD/2zQiK+RDXDBBPO8RULPuto9rMzyuwq5N9SJT/v13fU843sD9l3h+w8w9G+7y9uWqNPLL4sYOu7Flz5klYMERZo/TptykI58H8OedlwPoqnQnbdY+inU/TfnC3/ELOG+JVNC1D5fd3RYh39p3s3a7sCGNU3j5Z9xCv9KqnjK7R16Ugu/Au5sxnnGBoO5XiptF7p9vmuPINJX9QF2Ol8Og/xe58Pur/lw1BxTqGQeSb/41rZk1GNB+NOtlz1mr5JpkPoVOD+zxiCXZlD1vV5pit+UkqVH5SqpBjNPMB/jErcLbjGvy0vEiDPfrYXjUUUvIypnZJ6TKO/HWkuGvgxfgQ2IOZI+eal1LgfQAAA==" alt="" aria-hidden="true" />
                  <img id="selaV22Mouth3" class="sela-v22-mouth" src="data:image/webp;base64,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" alt="" aria-hidden="true" />
                  <img id="selaV22Mouth4" class="sela-v22-mouth" src="data:image/webp;base64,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" alt="" aria-hidden="true" />
                  <img id="selaV22Mouth5" class="sela-v22-mouth" src="data:image/webp;base64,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" alt="" aria-hidden="true" />
                  <img id="selaV22EyesHalf" class="sela-v22-eyes" src="data:image/webp;base64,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" alt="" aria-hidden="true" />
                  <img id="selaV22EyesClosed" class="sela-v22-eyes" src="data:image/webp;base64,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" alt="" aria-hidden="true" />
                </div>
                <div class="avatar-face-scene" id="selaFaceScene" aria-label="SELA dengan gerakan wajah natural">
                  <img class="avatar-photo" src="data:image/webp;base64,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" alt="SELA virtual human" />
                  <img id="selaBlinkOverlay" class="avatar-expression sela-blink" src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAABD4AAAWoCAYAAABaHwE/AABQzElEQVR42uzdebBs7XoQ9Od5V/fe57sXq6wSNKWgQCBACYFMTAmGQBShwqQMQSYhYQgYDYMFCEGmQpCEeShiSAgChSikGB0IYYoyVSRSIEMQxVhUGMTS4t57zt6738c/1lq9115nde/e55zv5jsfv19l3bW6d++9e3f3e/K9z/O8zxsBAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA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AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP9/e3BAAgAAACDo/+t2BCoAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAMBJjoyG6B6MJfoAAAAASUVORK5CYII=" alt="" aria-hidden="true" />
                  <img id="selaMouthSoft" class="avatar-expression sela-mouth-shape" src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAABD4AAAWoCAYAAABaHwE/AAAqBUlEQVR42u3dy45l53Uf8LW+vfc5py59k5ukO5Ejm3Bih4wzCAMkCAJwlpGn9CSTjPwahF/Dj2BO/QDmJIgDM0aCiLESg5Zs2RTJFpvdXbdz9t7fyqCqeZGoQA6bMiT9fpM+tfugUPs7Bay1//VdIgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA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AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAC/RP4vlkOrI7gsY+MAAAAASUVORK5CYII=" alt="" aria-hidden="true" />
                  <img id="selaMouthMedium" class="avatar-expression sela-mouth-shape" src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAABD4AAAWoCAYAAABaHwE/AAAxQElEQVR42u3dXY9dV5of9udZe+9TL6wixZFa3RPJPdNyYwxwECO2gFwkBthwkDsjQC5oBMg3MJDPoNGHyY15F/gugDEEnCC5UGz4RcEYbbW7R5pukZIosopVp87eez25OEW9TU8wPaKmX/T7XbA2qw5ZZ68isNb+81nriQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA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AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAPC75P8DpKFeQB0sNq8AAAAASUVORK5CYII=" alt="" aria-hidden="true" />
                  <img id="selaMouthOpen" class="avatar-expression sela-mouth-shape" src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAABD4AAAWoCAYAAABaHwE/AAA3eElEQVR42uzdW49k2XUn9rX2OScib1XNIvtCiRpBbhFDTsvwS9uCYdigYEB+0mvPs5/maxD8Ev4Q06/zJtgQYcMyNGgD9oxaMzLdQ85I0+xrdVVlZlzOOXv5ITKrm9Rlxma1LLJ/P1RkVVZGZkWciMLZ54+114oAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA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AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAD8P+3BAQkAAACAoP+v2xGoAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAvAX2uuTx5Y0v/wAAAABJRU5ErkJggg==" alt="" aria-hidden="true" />
                  <img id="selaMouthRound" class="avatar-expression sela-mouth-shape" src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAABD4AAAWoCAYAAABaHwE/AAA/3klEQVR42uzda6tkaZYf9rWevXfEuWVWZXVVtjQjTYuiUaOcMWNTksFgXPPKWDBgI6gBI7/wN6muL+FPYDBMgcAw+PJGdFkIw4iyjG2l3KZVUvdcO7OqsjLz3CL23s/yiziZdZkZaYbOLHV3/X6QGXFOnswTsSOS/ez/Wc9aEQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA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AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA/P/twQEJAAAAgKD/r9sRqAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADATwyUpcgeuZnDAAAAAElFTkSuQmCC" alt="" aria-hidden="true" />
                </div>
                <div class="lip-sync-mouth" aria-hidden="true"></div>
                <div class="avatar-overlay"></div>
                <div class="avatar-grid"></div>
                <div class="avatar-label"><strong>SELA \u2022 Virtual Human</strong>SELA Premium: gerak napas, kedipan natural, dan bibir selaras dengan ritme suara. Analisis serta laporan tetap lengkap.</div>
              </div>
            </div>
          </div>
          <div class="sela-3d-stage" id="sela3DStage" aria-hidden="true">
            <div id="sela3DCanvas" class="sela-3d-canvas"></div>
            <div id="sela3DMessage" class="sela-3d-message">Mode 3D Beta gratis · MPFB / TalkingHead</div>
          </div>
          <button type="button" id="selaPortraitSwitch" class="sela-v21-switch" aria-pressed="true"
              title="Ganti antara SELA Premium dan avatar 2D asli">◈ 2D Asli</button>
          <button type="button" id="sela3DSwitch" class="sela-3d-switch" aria-pressed="false"
              title="Aktifkan model wanita 3D opsional. Memerlukan WebGL dan koneksi untuk memuat model CC0.">✧ 3D Beta</button>
        </div>
        <div class="wavebar-wrap"><div class="wavebar"></div><div class="wavebar"></div><div class="wavebar"></div><div class="wavebar"></div><div class="wavebar"></div></div>
        <button type="button" class="sela-mouth-demo" id="selaMouthDemoBtn" title="Uji gerakan bibir, kepala, dan napas selama 6 detik tanpa suara">▶ Demo Ekspresi · 6 dtk</button>
        <div id="selaFaceStatus" class="sela-face-status" aria-live="polite">● SIAP</div>
        <div class="hero-caption" id="heroCaption">Halo, saya SELA. Saya siap membantu Anda membaca SLA, tren transaksi, bottleneck, growth, vendor, nomor permohonan, dan menyiapkan output eksekutif secara cepat.</div>
      </div>

      <div class="panel right-panel">
        <div id="speechBubble" class="speech">Halo, saya SELA. Silakan bicara atau ketik pertanyaan Anda. Saya akan menjawab secara natural seperti asisten pribadi, dan bila diperlukan menampilkan insight dalam bentuk grafik, tabel, poster, atau briefing boardroom.</div>

        <div class="metrics">
          <div class="metric"><div class="label">Transaksi Aktif</div><div id="metricCount" class="value">0</div><div class="sub" id="metricPeriod">-</div></div>
          <div class="metric"><div class="label">Rata-rata SLA</div><div id="metricSLA" class="value">0 hari</div><div class="sub" id="metricBottleneck">Bottleneck: -</div></div>
          <div class="metric"><div class="label">Growth Terakhir</div><div id="metricGrowth" class="value">-</div><div class="sub" id="metricGrowthSub">Dibanding periode sebelumnya</div></div>
          <div class="metric"><div class="label">Prioritas Utama</div><div id="metricTopTrx" class="value" style="font-size:18px">-</div><div class="sub" id="metricTopVendor">Vendor: -</div></div>
        </div>

        <div class="selectors">
          <select id="voiceSelect"></select>
          <select id="selaDataScope" title="Cakupan jawaban SELA">
            <option value="all" selected>Seluruh Excel (semua periode)</option>
            <option value="active">Hanya Filter Dashboard</option>
          </select>
          <div class="sela-mouth-calibrator" title="Kalibrasi posisi bibir jika posisi layar berbeda">
            <label for="selaMouthAlign">Posisi bibir <span id="selaMouthAlignValue">0 px</span></label>
            <input id="selaMouthAlign" type="range" min="-6" max="9" step="1" value="0" />
          </div>
          <button id="checkMicBtn" class="btn dark">Cek Mic</button>
          <button id="testVoiceBtn" class="btn secondary">Uji Suara</button>
          <button id="stopVoiceBtn" class="btn dark">Stop</button>
          <button type="button" id="cineMoreBtn" class="btn dark" title="Pertanyaan cepat dan pengaturan suara">⋯</button>
        </div>

        <div class="chips" id="quickChips">
          <button class="chip" data-question="Buatkan ringkasan direksi">Ringkasan Direksi</button>
          <button class="chip" data-question="Jenis transaksi apa yang SLA-nya paling lama?">Top SLA</button>
          <button class="chip" data-question="Bagaimana growth transaksi?">Growth</button>
          <button class="chip" data-question="Apa bottleneck utamanya?">Bottleneck</button>
          <button class="chip" data-question="Vendor mana yang paling lambat?">Vendor Lambat</button>
          <button class="chip" data-question="Cabang mana yang tercepat tahun 2026?">Cabang Tercepat</button>
          <button class="chip" data-question="Nomor permohonan mana yang perlu dipantau?">Nomor Permohonan</button>
          <button class="chip" data-question="Apa rekomendasi perbaikannya?">Rekomendasi</button>
          <button class="chip" data-question="Bandingkan jumlah transaksi tahun 2024, 2025, dan 2026">Multi-Tahun</button>
          <button class="chip" data-question="Bandingkan SLA Keuangan tahun 2024, 2025, dan 2026">SLA Multi-Tahun</button>
          <button class="chip" data-question="Bagaimana bottleneck tiap tahapan proses?">Tahapan Bottleneck</button>
          <button class="chip" data-question="Tampilkan grafik eksekutif transaksi dan SLA">Grafik</button>
          <button class="chip" data-question="Tampilkan tabel prioritas transaksi dan vendor">Tabel</button>
          <button class="chip" data-question="Buatkan poster eksekutif SLA">Poster</button>
          <button class="chip" data-question="Tampilkan briefing BOD satu halaman">Briefing BOD</button>
        </div>

        <div class="advisor-shell">
          <button type="button" class="cine-answer-close" id="cineCloseReport" title="Tutup panel">×</button>
          <div class="advisor-topbar">
            <div>
              <div class="advisor-kicker">SELA Premium Workspace</div>
              <div class="advisor-title">Personal Assistant Workspace</div>
              <div class="advisor-subtitle">Ajukan pertanyaan seperti ke asisten pribadi, lalu gunakan insight, grafik, tabel, poster, dan briefing tanpa mengubah dashboard utama.</div>
            </div>
            <div class="advisor-pill-wrap">
              <div class="advisor-pill">FAST RENDER</div>
              <div class="advisor-pill">DATA DRIVEN</div>
              <div class="advisor-pill">BOARD-READY</div>
            </div>
          </div>
          <div class="advisor-tabs">
            <button class="advisor-tab active" data-tab="overview">Insight</button>
            <button class="advisor-tab" data-tab="charts">Grafik</button>
            <button class="advisor-tab" data-tab="tables">Tabel</button>
            <button class="advisor-tab" data-tab="poster">Poster</button>
            <button class="advisor-tab" data-tab="briefing">Boardroom</button>
          </div>
          <div class="boardroom-tools" aria-label="Unduh hasil analisis SELA">
            <span class="boardroom-label">BOARDROOM OUTPUT</span>
            <button type="button" class="boardroom-action primary" data-export="poster" title="Simpan poster 1600 x 1000 pixel">Poster PNG</button>
            <button type="button" class="boardroom-action" data-export="chartpng" title="Simpan grafik menjadi gambar PNG">Grafik PNG</button>
            <button type="button" class="boardroom-action" data-export="svg" title="Simpan grafik vektor siap presentasi">Grafik SVG</button>
            <button type="button" class="boardroom-action" data-export="csv" title="Unduh tabel prioritas, bisa dibuka di Excel">Tabel CSV</button>
            <button type="button" class="boardroom-action" data-export="html" title="Briefing satu halaman, bisa dibuka offline">Briefing HTML</button>
            <button type="button" class="boardroom-action" data-export="pdf" title="Cetak briefing satu halaman atau simpan sebagai PDF">Cetak / PDF</button>
          </div>
          <div class="advisor-panel">
            <div class="advisor-status" id="advisorStatus">Workspace Executive Advisor siap digunakan. Ketik pertanyaan atau klik chip cepat, lalu saya akan menampilkan insight visual yang paling relevan.</div>
            <div id="advisorOverview" class="advisor-body active"></div>
            <div id="advisorCharts" class="advisor-body"></div>
            <div id="advisorTables" class="advisor-body"></div>
            <div id="advisorPoster" class="advisor-body"></div>
            <div id="advisorBriefing" class="advisor-body"></div>
          </div>
        </div>

        <div id="chatbox" class="chatbox"></div>

        <div class="composer">
          <input id="textInput" class="chat-input" type="text" placeholder="Tanya SELA..." />
          <button id="micBtn" class="btn primary">🎙️ Bicara</button>
          <button id="sendBtn" class="btn send secondary">Kirim</button>
        </div>
        <div class="statusline" id="statusLine">Status: SELA siap membantu. Anda bisa bicara atau mengetik.</div>
        <div class="footer-note">SELA akan menjawab berdasarkan data yang sedang aktif. Jika datanya belum tersedia di dashboard, saya akan memberi tahu secara jujur.</div>
      </div>
    </div>
  </div>

  <script>
    const payload = ___SELA_PAYLOAD___;
    let metrics = payload.metrics || {};
    let periodStats = payload.period_stats || [];
    let yearStats = payload.year_stats || [];
    let trxStats = payload.transaction_stats || [];
    let vendorStats = payload.vendor_stats || [];
    let nomorStats = payload.nomor_stats || [];
    let prosesStats = payload.proses_stats || [];
    let processYearStats = payload.process_year_stats || [];
    let processMonthStats = payload.process_month_stats || [];
    let processPeriodStats = payload.process_period_stats || [];
    let processTransactionYearStats = payload.process_transaction_year_stats || [];
    let processTransactionMonthStats = payload.process_transaction_month_stats || [];
    let processVendorYearStats = payload.process_vendor_year_stats || [];
    let processVendorMonthStats = payload.process_vendor_month_stats || [];
    let records = payload.sample_records || [];
    const historyYears = payload.history_year_stats || [];
    const historyMonths = payload.history_month_stats || [];
    const historyYearTransactionTop = payload.history_year_transaction_top || [];
    const branchHistoryAll = payload.branch_year_stats || [];
    const branchMetaAll = payload.branch_year_meta || {};
    let branchYearStats = branchHistoryAll;
    let branchYearMeta = branchMetaAll;
    let selaBranchReportState = null;
    // Keep legacy quick questions; adapt new examples to the years actually uploaded.
    const exampleYears = historyYears.map(item => String(item.year)).sort().slice(-3);
    if(exampleYears.length >= 2){
      const yearLabel = exampleYears.join(', ');
      document.querySelectorAll('.chip').forEach(button => {
        const q = button.dataset.question || '';
        if(q.startsWith('Bandingkan jumlah transaksi tahun '))
          button.dataset.question = 'Bandingkan jumlah transaksi tahun ' + yearLabel;
        if(q.startsWith('Bandingkan SLA Keuangan tahun '))
          button.dataset.question = 'Bandingkan SLA Keuangan tahun ' + yearLabel;
      });
    }

    const speechBubble = document.getElementById('speechBubble');
    const heroCaption = document.getElementById('heroCaption');
    const statusLine = document.getElementById('statusLine');
    const chatbox = document.getElementById('chatbox');
    const textInput = document.getElementById('textInput');
    const micBtn = document.getElementById('micBtn');
    const sendBtn = document.getElementById('sendBtn');
    const checkMicBtn = document.getElementById('checkMicBtn');
    const testVoiceBtn = document.getElementById('testVoiceBtn');
    const stopVoiceBtn = document.getElementById('stopVoiceBtn');
    const femaleAvatar = document.getElementById('femaleAvatar');
    const lipSyncMouth = document.querySelector('.lip-sync-mouth');
    const voiceSelect = document.getElementById('voiceSelect');
    const advisorOverview = document.getElementById('advisorOverview');
    const advisorCharts = document.getElementById('advisorCharts');
    const advisorTables = document.getElementById('advisorTables');
    const advisorPoster = document.getElementById('advisorPoster');
    const advisorBriefing = document.getElementById('advisorBriefing');
    const advisorStatus = document.getElementById('advisorStatus');
    const advisorBodies = document.querySelectorAll('.advisor-body');
    const advisorTabs = document.querySelectorAll('.advisor-tab');

    function fmtNum(n){
      if(n === null || n === undefined || Number.isNaN(Number(n))) return '-';
      return new Intl.NumberFormat('id-ID').format(Number(n));
    }
    function fmtPct(n){
      if(n === null || n === undefined || Number.isNaN(Number(n))) return '-';
      const v = Number(n);
      return (v > 0 ? '+' : '') + v.toLocaleString('id-ID', {maximumFractionDigits:2, minimumFractionDigits:2}) + '%';
    }
    function fmtDays(d){
      if(d === null || d === undefined || Number.isNaN(Number(d))) return '-';
      const v = Number(d);
      const totalSec = Math.round(v * 86400);
      const day = Math.floor(totalSec/86400);
      const hr = Math.floor((totalSec%86400)/3600);
      const mn = Math.floor((totalSec%3600)/60);
      if(day > 0) return `${day} hari ${hr} jam ${mn} menit`;
      if(hr > 0) return `${hr} jam ${mn} menit`;
      return `${mn} menit`;
    }
    function normalize(s){ return String(s||'').toLowerCase().trim(); }
    function addMsg(role, text){
      const div = document.createElement('div');
      div.className = `msg ${role === 'user' ? 'user' : 'bot'}`;
      const content = document.createElement('span');
      content.textContent = String(text == null ? '' : text);
      content.style.whiteSpace = 'pre-wrap';
      const author = document.createElement('small');
      author.textContent = role === 'bot' ? 'SELA' : 'Anda';
      div.appendChild(content);
      div.appendChild(author);
      chatbox.appendChild(div);
      chatbox.scrollTop = chatbox.scrollHeight;
    }
    function setBubble(text){ speechBubble.textContent = text; heroCaption.textContent = text; }
    // SELA v16: irregular eyelid motion and word-aware, restrained lip expressions.
    // Browser speech boundary callbacks are approximate; never claim phoneme-perfect sync.
    const blinkOverlay = document.getElementById('selaBlinkOverlay');
    const faceScene = document.getElementById('selaFaceScene');
    const mouthSprites = [
      document.getElementById('selaMouthSoft'),
      document.getElementById('selaMouthMedium'),
      document.getElementById('selaMouthOpen'),
      document.getElementById('selaMouthRound')
    ];
    // Seven progressively aligned lip poses (no side-to-side sprite jumps).
    const selaV211Lips = Array.from({length:7},(_,i)=>document.getElementById('selaV211Lip'+i));
    const selaV211EyeHalf = document.getElementById('selaV211EyeHalf');
    const selaV211EyeClosed = document.getElementById('selaV211EyeClosed');
    let selaV211MouthPosition = 2.6;
    let selaV211MouthStrength = 0;
    // 6 anatomically coherent lower-face visemes; the nose is never swapped.
    const selaV22MouthFrames=Array.from({length:6},(_,i)=>document.getElementById('selaV22Mouth'+i));
    const selaV22EyesHalf=document.getElementById('selaV22EyesHalf');
    const selaV22EyesClosed=document.getElementById('selaV22EyesClosed');
    let selaV22Current=0;
    let selaV22Strength=0;
    const premiumPhoto = document.getElementById('selaPremiumPhoto');
    const premiumBlink = document.getElementById('selaPremiumBlink');
    const premiumRest = document.getElementById('selaPremiumRest');
    const premiumMouthSprites = [
      document.getElementById('selaPremiumSoft'),
      document.getElementById('selaPremiumMedium'),
      document.getElementById('selaPremiumOpen'),
      document.getElementById('selaPremiumRound')
    ];
    const selaPortraitSwitch = document.getElementById('selaPortraitSwitch');
    const selaPortraitCard = femaleAvatar.querySelector('.avatar-card');
    let selaPremiumRestOpacity = 0;
    if(selaPortraitSwitch){
      selaPortraitSwitch.addEventListener('click',()=>{
        const original=selaPortraitCard.classList.toggle('sela-v21-original');
        selaPortraitSwitch.textContent=original ? '✦ SELA Premium' : '◈ 2D Asli';
        selaPortraitSwitch.setAttribute('aria-pressed',String(!original));
        if(statusLine)statusLine.textContent=original ?
          'Status: avatar 2D Asli aktif. Semua fitur tetap tersedia.' :
          'Status: SELA Premium aktif. Animasi visual dijalankan secara lokal.';
      });
    }
    const mouthDemoBtn = document.getElementById('selaMouthDemoBtn');
    const faceStatus = document.getElementById('selaFaceStatus');
    let blinkTimer = null;
    let mouthAnimFrame = null;
    let mouthSpeaking = false;
    let mouthDemoTimer = null;
    let mouthStartAt = 0;
    let mouthChangeAt = 0;
    let mouthTargetShape = 0;
    let selaShapeAt = 0;
    let mouthFrameIndex = 0;
    let mouthText = '';
    let lastWordCueAt = 0;
    let lastWordCue = '';
    let speakingGeneration = 0;
    const shapeOpacity = [0,0,0,0];
    const expressionSequence = [1,2,1,3,2,4,2,1,0,1,3,2,1,4,2,0,2,3,1,0];

    function selaBlinkNow(){
      if(!blinkOverlay || document.hidden) return;
      blinkOverlay.classList.remove('blinking');
      // Restart the keyframe without calculating layout across the whole dashboard.
      void blinkOverlay.offsetWidth;
      blinkOverlay.classList.add('blinking');
      if(premiumBlink){
        premiumBlink.classList.remove('blinking');
        void premiumBlink.offsetWidth;
        premiumBlink.classList.add('blinking');
      }
      // Blink uses the SAME facial base. Neither eye overlay touches the nose.
      for(const [lid,klass] of [[selaV22EyesHalf,'sela-v22-halfblink'],[selaV22EyesClosed,'sela-v22-fullblink']]){
        if(!lid)continue;
        lid.classList.remove(klass);void lid.offsetWidth;lid.classList.add(klass);
      }
      // Premium eyelids now have intermediate half-closed frame.
      for(const eyelid of [selaV211EyeHalf,selaV211EyeClosed]){
        if(!eyelid)continue;
        eyelid.classList.remove('sela-v21-1-blink');
        void eyelid.offsetWidth;
        eyelid.classList.add('sela-v21-1-blink');
      }
    }
    function scheduleSelaBlink(){
      if(blinkTimer) window.clearTimeout(blinkTimer);
      // Natural timing: 2.7-6.5s, with occasional double blink.
      blinkTimer = window.setTimeout(() => {
        if(!document.hidden){
          selaBlinkNow();
          if(Math.random() < .15) window.setTimeout(selaBlinkNow, 260);
        }
        scheduleSelaBlink();
      }, 2700 + Math.random() * 3800);
    }
    scheduleSelaBlink();
    if(premiumRest)premiumRest.style.opacity='0';
    document.addEventListener('visibilitychange', () => {
      if(!document.hidden) scheduleSelaBlink();
    });
    // SELA v17: visible mouth visemes with continuous timing fallback.
    // Word boundaries help approximate speech, but are NOT required to animate.
    function selaSetMouth(value){
      // Compatibility with v16 callers: 0=closed, 0..1 maps to available visemes.
      const v = Math.max(0, Math.min(1, Number(value) || 0));
      mouthTargetShape = v <= .07 ? 0 : v < .30 ? 1 : v < .54 ? 2 : v < .79 ? 3 : 4;
      if(!mouthAnimFrame) mouthAnimFrame = requestAnimationFrame(animateMouth);
    }
    function selectWordViseme(word){
      const w = String(word || '').toLowerCase();
      if(w.indexOf('o') >= 0 || w.indexOf('u') >= 0) return 4;
      if(w.indexOf('a') >= 0) return 3;
      if(w.indexOf('e') >= 0 || w.indexOf('i') >= 0) return 2;
      return 1;
    }
    function hardResetMouthVisuals(){
      if(mouthAnimFrame){cancelAnimationFrame(mouthAnimFrame);mouthAnimFrame=null;}
      mouthSprites.forEach(img => {if(img) img.style.opacity='0';});
      premiumMouthSprites.forEach(img => {if(img) img.style.opacity='0';});
      selaV211Lips.forEach(img => {if(img) img.style.opacity='0';});
      selaV22MouthFrames.forEach(img => {if(img) img.style.opacity='0';});
      shapeOpacity.fill(0);
      selaV211MouthPosition=2.6;
      selaV211MouthStrength=0;
      selaV22Current=0;
      selaV22Strength=0;
      selaPremiumRestOpacity=0;
      if(premiumRest) premiumRest.style.opacity='0';
    }
    function startSmoothMouth(text){
      mouthSpeaking = true;
      mouthStartAt = performance.now();
      mouthChangeAt = mouthStartAt - 1;
      mouthFrameIndex = 0;
      lastWordCueAt = 0;
      lastWordCue = '';
      mouthText = String(text || '');
      mouthTargetShape = 1;
      if(faceStatus) faceStatus.textContent = '● BERBICARA';
      if(!mouthAnimFrame) mouthAnimFrame = requestAnimationFrame(animateMouth);
    }
    function stopSmoothMouth(immediate=false){
      mouthSpeaking = false;
      mouthTargetShape = 0;
      mouthText = '';
      lastWordCueAt = 0;
      lastWordCue = '';
      mouthFrameIndex = 0;
      mouthChangeAt = performance.now();
      if(immediate){
        hardResetMouthVisuals();
        if(faceStatus) faceStatus.textContent = '● SIAP';
        return;
      }
      if(!mouthAnimFrame && shapeOpacity.some(v => v > .01)){
        mouthAnimFrame = requestAnimationFrame(animateMouth);
      }
      if(!mouthAnimFrame){
        hardResetMouthVisuals();
      }
      if(faceStatus) faceStatus.textContent = '● SIAP';
    }
    function cueMouthBoundary(text){
      // Browser boundary events can be missing or intermittent; fallback continues.
      lastWordCue = String(text || '').slice(0,40);
      lastWordCueAt = performance.now();
      mouthTargetShape = selectWordViseme(lastWordCue);
      mouthChangeAt = lastWordCueAt + 80;
    }
    function animateMouth(ts){
      mouthAnimFrame = null;
      if(!mouthSprites[0]) return;
      if(document.hidden){
        // Do not render frames while tab is hidden. Resume when visible.
        return;
      }
      let selaPlanned = false;
      if(mouthSpeaking && typeof sela3DPlan !== 'undefined' && sela3DPlan.length){
        // Letter-by-letter viseme plan (Indonesian orthography) instead of a random pattern.
        const tgt = selaVisemeTargets(sela3DPlan, performance.now() - sela3DPlanStart);
        if(!tgt.done){
          selaPlanned = true;
          let best = '', bw = 0;
          for(const k in tgt.vis){ if(tgt.vis[k] > bw){ bw = tgt.vis[k]; best = k; } }
          const shapeOf = {aa:3, E:2, I:1, O:4, U:4, PP:0, FF:1};
          // Mulut manusia terlihat bergerak per suku kata: konsonan seperti t, d, s, n, k hampir tidak
          // mengubah bentuk bibir. Hanya bibir menutup (b, p, m), gigi-bibir (f, v), dan vokal yang terlihat.
          let cand = best ? (best in shapeOf ? shapeOf[best] : mouthTargetShape) : (tgt.jaw > .04 ? mouthTargetShape : 0);
          // Bentuk tidak berganti lebih cepat dari ~90 ms (kecuali menutup), agar tidak bergetar.
          const nowShape = performance.now();
          if(cand !== mouthTargetShape && cand !== 0 && nowShape - selaShapeAt < 90) cand = mouthTargetShape;
          if(cand !== mouthTargetShape) selaShapeAt = nowShape;
          mouthTargetShape = cand;
        }else if(tgt.done){
          // Rencana bagian ini selesai: bibir menutup sampai bagian berikutnya benar-benar berbunyi.
          mouthTargetShape = 0;
          selaPlanned = true;
        }
      }
      if(!selaPlanned && mouthSpeaking && ts >= mouthChangeAt){
        const pattern = expressionSequence[mouthFrameIndex % expressionSequence.length];
        const elapsed = Math.max(0, ts - mouthStartAt);
        const wordFresh = lastWordCueAt && ts-lastWordCueAt < 260;
        let next = wordFresh && mouthFrameIndex % 2 === 0 ? selectWordViseme(lastWordCue) : pattern;
        // Brief closures at phrase boundaries make it feel less mechanical.
        if((mouthFrameIndex % 13 === 12) || (mouthFrameIndex % 19 === 18)) next=0;
        if(elapsed < 140) next=1;
        mouthTargetShape = next;
        mouthFrameIndex++;
        mouthChangeAt = ts + 105 + (mouthFrameIndex % 3)*21 + Math.random()*22;
      }
      let active=false;
      for(let i=0;i<mouthSprites.length;i++){
        const img=mouthSprites[i];
        if(!img) continue;
        const goal=mouthTargetShape === i+1 ? 1 : 0;
        // Fade old mouth promptly to avoid two visemes overlapping as a dark patch.
        shapeOpacity[i] += (goal-shapeOpacity[i])*(goal ? .46 : .78);
        if(Math.abs(shapeOpacity[i]-goal)<.004) shapeOpacity[i]=goal;
        img.style.opacity=String(shapeOpacity[i]);
        if(shapeOpacity[i]>.008 || (mouthSpeaking && goal>0)) active=true;
        // Premium uses exactly the same viseme positions with portrait-matched
        // color/skin, preventing horizontal drift of pasted 2D mouth sprites.
        if(premiumMouthSprites[i]) premiumMouthSprites[i].style.opacity=String(shapeOpacity[i]);
      }
      // Continuous premium morph: neighboring frames blend smoothly.
      // Keep the center of the mouth fixed; only the vertical aperture changes.
      if(selaV211Lips[0]){
        const targets=[.25,1.25,2.4,5.9,4.1];
        const desired=mouthSpeaking ? targets[Math.max(0,Math.min(4,mouthTargetShape))] : 2.6;
        selaV211MouthPosition += (desired-selaV211MouthPosition)*.24;
        const alphaTarget=mouthSpeaking ? 1 : 0;
        selaV211MouthStrength+=(alphaTarget-selaV211MouthStrength)*.27;
        if(Math.abs(selaV211MouthStrength-alphaTarget)<.005)selaV211MouthStrength=alphaTarget;
        for(let i=0;i<selaV211Lips.length;i++){
          const distance=Math.abs(selaV211MouthPosition-i);
          const weight=Math.max(0,1-distance);
          selaV211Lips[i].style.opacity=String(weight*selaV211MouthStrength);
        }
        if(selaV211MouthStrength>.006)active=true;
      }
      // V22: selective lip animation. The base photo never changes and cannot
      // produce extra nostrils. Smoothly interpolate toward each requested viseme.
      if(selaV22MouthFrames[0] && !selaPortraitCard.classList.contains('sela-v21-original')){
        const positions=[0,0.65,1.4,3.5,4.65];
        let desired=mouthSpeaking ? positions[Math.max(0,Math.min(4,mouthTargetShape))] : 0;
        // Speaking must be clearly visible, but pauses return near rest.
        selaV22Current+=(desired-selaV22Current)*.32;
        selaV22Strength+=((mouthSpeaking?1:0)-selaV22Strength)*.35;
        if(!mouthSpeaking && selaV22Strength<.003)selaV22Strength=0;
        for(let i=0;i<selaV22MouthFrames.length;i++){
          const dist=Math.abs(selaV22Current-i);
          const alpha=Math.max(0,1-dist)*selaV22Strength;
          selaV22MouthFrames[i].style.opacity=String(alpha);
        }
        if(selaV22Strength>.005 || Math.abs(selaV22Current-desired)>.03)active=true;
      }else if(selaV22MouthFrames[0]){
        for(const img of selaV22MouthFrames)img.style.opacity='0';
        selaV22Strength=0;selaV22Current=0;
      }
      // Smoothly close mouth at rest, without rendering a second animation loop.
      if(premiumRest){
        const target=mouthSpeaking && mouthTargetShape===0 ? .70 : 0;
        selaPremiumRestOpacity+=(target-selaPremiumRestOpacity)*.36;
        if(Math.abs(selaPremiumRestOpacity-target)<.008)selaPremiumRestOpacity=target;
        premiumRest.style.opacity=String(selaPremiumRestOpacity);
      }
      if(mouthSpeaking || active || (premiumRest && Math.abs(selaPremiumRestOpacity-(mouthSpeaking && mouthTargetShape===0 ? .70 : 0))>.01))
        mouthAnimFrame=requestAnimationFrame(animateMouth);
    }
    // Light pose changes are tied to speaking/listening, not a video/GPU loop.
    let selaPoseTimer = null;
    const selaPortrait = femaleAvatar.querySelector('.avatar-card');
    const selaReducedMotion = window.matchMedia &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    function selaPoseStep(mode){
      if(!selaPortrait || selaReducedMotion || document.hidden) return;
      const amplitude = mode === 'speaking' ? 1 : .45;
      const random = (spread) => (Math.random()*2-1)*spread*amplitude;
      selaPortrait.style.setProperty('--sela-pose-y',random(1.15).toFixed(2)+'deg');
      selaPortrait.style.setProperty('--sela-pose-x',random(.72).toFixed(2)+'deg');
      selaPortrait.style.setProperty('--sela-pose-z',random(.43).toFixed(2)+'deg');
      selaPortrait.style.setProperty('--sela-pose-lift',random(1.35).toFixed(2)+'px');
    }
    function selaStopPose(){
      if(selaPoseTimer!==null){clearTimeout(selaPoseTimer);selaPoseTimer=null;}
      if(selaPortrait){
        ['--sela-pose-y','--sela-pose-x','--sela-pose-z','--sela-pose-lift']
        .forEach(name=>selaPortrait.style.removeProperty(name));
      }
    }
    function selaStartPose(mode){
      if(selaPoseTimer!==null){clearTimeout(selaPoseTimer);selaPoseTimer=null;}
      if(selaReducedMotion)return;
      const tick=()=>{
        if(!femaleAvatar.classList.contains(mode) || document.hidden){
          selaStopPose();return;
        }
        selaPoseStep(mode);
        selaPoseTimer=setTimeout(tick,620+Math.random()*510);
      };
      tick();
    }
    // =============================================================
    // SELA v20 optional 3D (MPFB CC0 model + MIT TalkingHead)
    // This module is opt-in, does not read/upload payment data, and
    // falls back to the proven SELA 2D whenever a 3D load fails.
    // =============================================================
    const sela3DSwitch = document.getElementById('sela3DSwitch');
    const sela3DStage = document.getElementById('sela3DStage');
    const sela3DCanvas = document.getElementById('sela3DCanvas');
    const sela3DMessage = document.getElementById('sela3DMessage');
    const selaHeroStage = sela3DStage.closest('.hero-stage');
    let sela3DHead = null;
    let sela3DActive = false;
    let sela3DLoading = false;
    let sela3DDesired = false;
    let sela3DMode = '';
    let sela3DWordPulse = 0;
    let sela3DMouthValue = 0;
    let sela3DGestureTime = 0;
    const sela3DModelUrl = '___SELA_AVATAR_URL___' || 'https://raw.githubusercontent.com/met4citizen/TalkingHead/main/avatars/mpfb.glb';

    function sela3DStatus(text){
      sela3DMessage.textContent = text;
    }
    // ---- SELA 3D natural animation core (pure functions; no DOM) ----
    // Indonesian spelling is almost phonetic, so letters map reliably to visemes.
    const SELA_VIS = {
      a:['aa',.95,.38], e:['E',.8,.22], i:['I',.75,.12], o:['O',.9,.28], u:['U',.9,.16],
      b:['PP',1,0], p:['PP',1,0], m:['PP',1,0], f:['FF',.8,.04], v:['FF',.8,.04],
      t:['DD',.6,.1], d:['DD',.6,.1], k:['kk',.5,.12], g:['kk',.5,.12], q:['kk',.5,.12], h:['kk',.25,.1],
      c:['CH',.7,.1], j:['CH',.7,.1], s:['SS',.65,.06], z:['SS',.65,.06], x:['SS',.65,.06],
      n:['nn',.5,.08], l:['nn',.55,.1], r:['RR',.6,.1], y:['I',.5,.1], w:['U',.65,.1]
    };
    const SELA_VOWELS = 'aeiou';
    // Kecepatan bicara tiap suara diukur dari ucapan nyata (waktu mulai sampai selesai) lalu diingat,
    // sehingga gerak bibir makin sesuai walau suara browser tidak mengirim penanda kata.
    let selaLipScale = 1;
    let selaLipScales = {};
    try{ selaLipScales = JSON.parse(window.localStorage.getItem('sela_lipscale_v1') || '{}') || {}; }catch(e){ selaLipScales = {}; }
    function selaLipSelectVoice(voice){
      const key = voice && voice.name ? voice.name : 'default';
      selaLipScale = Math.max(.55, Math.min(1.8, Number(selaLipScales[key]) || 1));
    }
    function selaLipCalibrate(voice, chunkText, rate, actualMs){
      try{
        const planned = selaVisemePlan(chunkText, rate, true);
        const plannedMs = planned.length ? planned[planned.length - 1].t1 : 0;
        if(chunkText.length < 25 || plannedMs < 600 || actualMs < 400) return;
        const key = voice && voice.name ? voice.name : 'default';
        const old = Number(selaLipScales[key]) || 1;
        const ratio = Math.max(.55, Math.min(1.8, actualMs / plannedMs));
        selaLipScales[key] = Math.max(.55, Math.min(1.8, old * .6 + ratio * .4));
        window.localStorage.setItem('sela_lipscale_v1', JSON.stringify(selaLipScales));
      }catch(e){}
    }
    function selaVisemePlan(text, rate, raw){
      // Returns [{v, w, jaw, t0, t1}] in ms from now. rate ~ speechSynthesis rate (1 = normal).
      const spd = Math.max(.6, Math.min(1.6, Number(rate) || 1));
      const src = String(text || '').toLowerCase();
      const out = [];
      let t = 0;
      let i = 0;
      const push = (key, dur) => {
        const d = SELA_VIS[key];
        if(!d) return;
        out.push({v:d[0], w:d[1], jaw:d[2], t0:t, t1:t + dur});
        t += dur;
      };
      while(i < src.length){
        const ch = src[i];
        const two = src.slice(i, i + 2);
        if(two === 'ng' || two === 'kh'){ push('k', 70 / spd); i += 2; continue; }
        if(two === 'ny'){ push('n', 70 / spd); i += 2; continue; }
        if(two === 'sy'){ push('c', 80 / spd); i += 2; continue; }
        if(two === 'ai' || two === 'au' || two === 'oi'){ push(two[0], 85 / spd); push(two[1] === 'u' ? 'u' : 'i', 70 / spd); i += 2; continue; }
        if(ch >= 'a' && ch <= 'z'){
          const isV = SELA_VOWELS.indexOf(ch) >= 0;
          // closing consonants (b/p/m) hold slightly longer so lips visibly meet
          const dur = isV ? 92 / spd : (ch === 'b' || ch === 'p' || ch === 'm' ? 78 : 58) / spd;
          push(ch, dur);
          i++; continue;
        }
        if(ch >= '0' && ch <= '9'){ push('a', 90 / spd); i++; continue; }
        if(ch === ',' || ch === ';' || ch === ':'){ out.push({v:'sil', w:0, jaw:0, t0:t, t1:t + 170 / spd}); t += 170 / spd; i++; continue; }
        if(ch === '.' || ch === '!' || ch === '?'){ out.push({v:'sil', w:0, jaw:0, t0:t, t1:t + 280 / spd}); t += 280 / spd; i++; continue; }
        if(ch === ' '){ out.push({v:'sil', w:0, jaw:0, t0:t, t1:t + 28 / spd}); t += 28 / spd; i++; continue; }
        i++;
      }
      if(!raw && selaLipScale !== 1){ for(const o of out){ o.t0 *= selaLipScale; o.t1 *= selaLipScale; } }
      return out;
    }
    function selaVisemeTargets(plan, elapsed){
      // Active viseme with a short look-ahead so the mouth anticipates the next sound (coarticulation).
      const res = {};
      let jaw = 0;
      let idx = -1;
      for(let k = 0; k < plan.length; k++){
        if(elapsed >= plan[k].t0 && elapsed < plan[k].t1){ idx = k; break; }
      }
      if(idx < 0) return {vis:res, jaw:0, done: plan.length === 0 || elapsed >= plan[plan.length - 1].t1};
      const cur = plan[idx];
      const nxt = plan[idx + 1];
      const prog = (elapsed - cur.t0) / Math.max(1, cur.t1 - cur.t0);
      if(cur.v !== 'sil'){ res[cur.v] = cur.w * (prog < .75 ? 1 : 1 - (prog - .75) * 1.2); jaw = cur.jaw; }
      if(nxt && nxt.v !== 'sil' && prog > .55){
        const a = (prog - .55) / .45;
        res[nxt.v] = Math.max(res[nxt.v] || 0, nxt.w * .6 * a);
        jaw = Math.max(jaw, cur.jaw * (1 - a * .5), nxt.jaw * .5 * a);
      }
      return {vis:res, jaw:jaw, done:false};
    }
    let selaNodImpulse = 0;
    const SELA_VIS_NAMES = ['aa','E','I','O','U','PP','FF','TH','DD','kk','CH','SS','nn','RR'];
    let sela3DPlan = [];
    let sela3DPlanStart = 0;
    let sela3DRate = .98;
    let sela3DLastFrame = 0;
    let sela3DJawCur = 0;
    let sela3DBrowPulse = 0;
    let sela3DMoodTimer = null;
    const sela3DVisCur = {};
    function sela3DStartChunk(text, rate){
      // Whole phrase planned from its real start; word boundaries re-sync it below.
      sela3DRate = Number(rate) || .98;
      sela3DPlan = selaVisemePlan(text, sela3DRate);
      sela3DPlanStart = performance.now();
    }
    function sela3DWordCue(rest){
      // Browser exposes only word boundaries (no audio), so re-plan from the current word.
      sela3DWordPulse = performance.now();
      sela3DBrowPulse = 1;
      selaNodImpulse = Math.min(1.4, selaNodImpulse + (typeof rest === 'string' && rest.length > 5 ? .55 : .3));
      if(typeof rest === 'string' && rest.length){
        sela3DPlan = selaVisemePlan(rest, sela3DRate);
        sela3DPlanStart = performance.now();
      }
    }
    // Text-driven lip-sync: letters -> Oculus visemes with smoothing and coarticulation.
    // Still an approximation (the browser voice gives no phoneme/audio data), but far closer
    // to natural speech than a single open/close jaw.
    function sela3DFrame(){
      if(!sela3DActive || !sela3DHead || !Array.isArray(sela3DHead.morphs))return;
      const now = performance.now();
      const dt = Math.max(1, Math.min(80, now - (sela3DLastFrame || now - 16)));
      sela3DLastFrame = now;
      const talking = sela3DMode === 'speaking';
      let tg = {vis:{}, jaw:0, done:true};
      if(talking && sela3DPlan.length){
        tg = selaVisemeTargets(sela3DPlan, now - sela3DPlanStart);
        if(tg.done){
          // plan ran out before the next boundary: ease to a relaxed, slightly open mouth
          tg = {vis:{}, jaw:.06, done:true};
        }
      } else if(talking){
        // No plan yet (voice still starting): faint movement instead of a frozen mouth
        tg = {vis:{}, jaw:.08, done:true};
      }
      const attack = 1 - Math.exp(-dt / 34);
      const release = 1 - Math.exp(-dt / 62);
      for(const name of SELA_VIS_NAMES){
        const want = tg.vis[name] || 0;
        const cur = sela3DVisCur[name] || 0;
        sela3DVisCur[name] = cur + (want - cur) * (want > cur ? attack : release);
      }
      sela3DJawCur += (tg.jaw - sela3DJawCur) * (tg.jaw > sela3DJawCur ? attack : release);
      sela3DBrowPulse = Math.max(0, sela3DBrowPulse - dt / 420);
      const brow = talking ? sela3DBrowPulse * .22 : 0;
      for(const mesh of sela3DHead.morphs){
        const dict = mesh.morphTargetDictionary;
        const arr = mesh.morphTargetInfluences;
        if(!dict || !arr) continue;
        for(const name of SELA_VIS_NAMES){
          const k = dict['viseme_' + name];
          if(k !== undefined) arr[k] = Math.max(0, Math.min(1, sela3DVisCur[name] || 0)) * .85;
        }
        const jaw = dict['jawOpen'];
        if(jaw !== undefined) arr[jaw] = Math.max(0, Math.min(.55, sela3DJawCur * 1.1));
        const bi = dict['browInnerUp'];
        if(bi !== undefined && brow > 0) arr[bi] = Math.max(arr[bi] || 0, brow);
      }
    }
    function sela3DSetMood(mood){
      if(!sela3DActive || !sela3DHead) return;
      const map = {happy:'happy', sad:'sad', neutral:'neutral', love:'love', angry:'neutral'};
      try{ sela3DHead.setMood(map[mood] || 'neutral'); }catch(_e){}
    }
    const SELA_GESTURES = {handup:1, index:1, ok:1, thumbup:1, thumbdown:1, side:1, shrug:1, namaste:1};
    // Called after each answer: mood and gesture chosen by the brain (works in 3D only; 2D keeps its poses).
    function selaExpress(mood, gesture, text){
      if(!sela3DActive || !sela3DHead) return;
      sela3DSetMood(mood || 'neutral');
      if(sela3DMoodTimer){ clearTimeout(sela3DMoodTimer); sela3DMoodTimer = null; }
      const g = SELA_GESTURES[gesture] ? gesture : '';
      if(g){
        sela3DGestureTime = performance.now();
        setTimeout(() => { try{ sela3DHead.playGesture(g, 2.4, false, 700); }catch(_e){} }, 450);
      }
    }
    function sela3DMotion(state){
      sela3DMode = state || '';
      if(!sela3DActive || !sela3DHead) return;
      if(state === 'speaking'){
        sela3DStatus('● SELA 3D BERBICARA');
        try{ sela3DHead.makeEyeContact(1.2); }catch(_e){}
        if(performance.now() - sela3DGestureTime > 6500){
          sela3DGestureTime = performance.now();
          const pick = ['side','handup','side','index'][Math.floor(Math.random() * 4)];
          try{ sela3DHead.playGesture(pick, 2, false, 650); }catch(_e){}
        }
      } else if(state === 'listening'){
        sela3DStatus('● SELA 3D MENDENGARKAN');
        try{ sela3DHead.lookAtCamera(1.2); }catch(_e){}
      } else if(state === 'thinking'){
        sela3DStatus('● SELA 3D BERPIKIR');
        // glance up and aside like a person recalling something
        try{ sela3DHead.lookAt(Math.round(window.innerWidth * .62), Math.round(window.innerHeight * .22), 1400); }catch(_e){}
      } else {
        sela3DStatus('● SELA 3D SIAP MEMBANTU');
        try{ sela3DHead.lookAtCamera(900); }catch(_e){}
        if(sela3DMoodTimer) clearTimeout(sela3DMoodTimer);
        sela3DMoodTimer = setTimeout(() => sela3DSetMood('neutral'), 3500);
      }
    }
    function sela3DFallback(reason){
      sela3DActive=false;
      sela3DDesired=false;
      sela3DStage.classList.remove('is-active');
      sela3DStage.setAttribute('aria-hidden','true');
      selaHeroStage.classList.remove('is-3d');
      sela3DSwitch.setAttribute('aria-pressed','false');
      sela3DSwitch.textContent='✧ 3D Beta';
      sela3DSwitch.disabled=false;
      if(sela3DHead){try{sela3DHead.stop();}catch(_e){}}
      if(femaleAvatar.classList.contains('speaking'))startSmoothMouth();
      if(reason){
        const msg='3D belum dapat dimuat ('+reason+'). Avatar 2D tetap aktif.';
        if(statusLine)statusLine.textContent='Status: '+msg;
      }
    }
    async function sela3DToggle(){
      if(sela3DLoading)return;
      if(sela3DActive){sela3DFallback('dinonaktifkan');return;}
      sela3DDesired=true;
      sela3DLoading=true;
      sela3DSwitch.disabled=true;
      sela3DSwitch.textContent='3D Memuat…';
      sela3DStatus('Memeriksa WebGL…');
      try{
        const canvas=document.createElement('canvas');
        const gl=canvas.getContext('webgl2')||canvas.getContext('webgl');
        if(!gl)throw new Error('WebGL tidak tersedia');
        if(!sela3DHead){
          sela3DStatus('Memuat TalkingHead & model MPFB CC0…');
          const module=await import('talkinghead');
          if(!module||typeof module.TalkingHead!=='function')throw new Error('engine TalkingHead tidak tersedia');
          const head=new module.TalkingHead(sela3DCanvas,{
            cameraView:'upper',cameraRotateEnable:false,cameraPanEnable:false,
            cameraZoomEnable:false,avatarIdleHeadMove:.28,avatarSpeakingHeadMove:.48,
            lightAmbientIntensity:2,lightDirectIntensity:17,
            update:()=>sela3DFrame(),
          });
          sela3DHead=head;
          await head.showAvatar({
            url:sela3DModelUrl,
            body:'F',avatarMood:'neutral',
            avatarIdleEyeContact:.6,avatarSpeakingEyeContact:.85,
            avatarSpeakingHeadMove:.48,
          });
          head.setView('upper');
        } else {
          try{sela3DHead.start();}catch(_e){}
        }
        if(!sela3DDesired){sela3DFallback(null);return;}
        sela3DActive=true;
        sela3DStage.classList.add('is-active');
        sela3DStage.setAttribute('aria-hidden','false');
        selaHeroStage.classList.add('is-3d');
        sela3DSwitch.textContent='↶ Kembali 2D';
        sela3DSwitch.setAttribute('aria-pressed','true');
        sela3DMotion(femaleAvatar.classList.contains('speaking')?'speaking':femaleAvatar.classList.contains('listening')?'listening':'');
        stopSmoothMouth();
      }catch(err){
        console.warn('SELA 3D optional load failed:',err);
        sela3DFallback(err&&err.message ? String(err.message).slice(0,90) : 'koneksi/model');
      }finally{
        sela3DLoading=false;
        sela3DSwitch.disabled=false;
      }
    }
    sela3DSwitch.addEventListener('click',sela3DToggle);
    document.addEventListener('visibilitychange',()=>{
      if(!sela3DActive||!sela3DHead)return;
      try{if(document.hidden)sela3DHead.stop();else sela3DHead.start();}catch(_e){}
    });
    // ===================== END optional 3D =====================

    function setAvatarState(state){
      const previous = femaleAvatar.classList.contains('speaking') ? 'speaking' :
                       femaleAvatar.classList.contains('listening') ? 'listening' :
                       femaleAvatar.classList.contains('thinking') ? 'thinking' : '';
      femaleAvatar.classList.remove('speaking','listening','thinking');
      if(state) femaleAvatar.classList.add(state);
      if(state === 'speaking'){
        if(sela3DActive)stopSmoothMouth(true);else startSmoothMouth();
      } else {
        stopSmoothMouth(true);
        if(state === 'listening' && faceStatus) faceStatus.textContent='● MENDENGARKAN';
        if(state === 'thinking' && faceStatus) faceStatus.textContent='● MENGANALISIS';
      }
      sela3DMotion(state);
      if(state !== previous){
        if(!sela3DActive && (state === 'speaking' || state === 'listening' || state === 'thinking')) selaStartPose(state);
        else selaStopPose();
      }
    }
    function selaDemoExpressions(){
      // Standalone QA, not a fake audible response: explicitly labels silent animation.
      if(mouthDemoTimer){clearTimeout(mouthDemoTimer);mouthDemoTimer=null;}
      speakingGeneration++;
      if(selaVoiceNextTimer!==null){clearTimeout(selaVoiceNextTimer);selaVoiceNextTimer=null;}
      if('speechSynthesis' in window) window.speechSynthesis.cancel();
      setAvatarState('speaking');
      mouthText = 'Halo saya SELA. Saya siap membantu analisis SLA dan laporan Anda.';
      if(faceStatus) faceStatus.textContent = '● DEMO ANIMASI';
      if(mouthDemoBtn) mouthDemoBtn.textContent = '● Demo berjalan…';
      statusLine.textContent='Status: demo ekspresi 6 detik (tanpa suara).';
      mouthDemoTimer=setTimeout(()=>{
        mouthDemoTimer=null;
        setAvatarState('');
        if(mouthDemoBtn) mouthDemoBtn.textContent='▶ Demo Ekspresi · 6 dtk';
        statusLine.textContent='Status: demo selesai. Klik Uji Suara untuk mencoba bicara sungguhan.';
      },6000);
    }

    function populateMetrics(){
      document.getElementById('metricCount').textContent = fmtNum(metrics.transaction_count || 0);
      document.getElementById('metricPeriod').textContent = `${metrics.period_first || '-'} s.d. ${metrics.period_last || '-'}`;
      document.getElementById('metricSLA').textContent = fmtDays(metrics.avg_sla_days || 0);
      document.getElementById('metricBottleneck').textContent = `Bottleneck: ${(metrics.bottleneck && metrics.bottleneck.name) ? metrics.bottleneck.name : '-'}`;
      document.getElementById('metricGrowth').textContent = fmtPct(metrics.latest_growth_pct);
      document.getElementById('metricTopTrx').textContent = (metrics.top_transaction && metrics.top_transaction.name) ? metrics.top_transaction.name : '-';
      document.getElementById('metricTopVendor').textContent = `Vendor: ${(metrics.top_vendor && metrics.top_vendor.name) ? metrics.top_vendor.name : '-'}`;
      if(metrics.latest_count && metrics.prev_count){
        document.getElementById('metricGrowthSub').textContent = `${fmtNum(metrics.prev_count)} \u2192 ${fmtNum(metrics.latest_count)} transaksi`;
      }
    }

    // Voices
    let availableVoices = [];
    let selaBoundaryHits = 0;
    let selaVoiceBoundary = {};
    try{ selaVoiceBoundary = JSON.parse(window.localStorage.getItem('sela_voice_boundary_v1') || '{}') || {}; }catch(e){ selaVoiceBoundary = {}; }
    function loadVoices(){
      if(!('speechSynthesis' in window)) return;
      availableVoices = window.speechSynthesis.getVoices() || [];
      const preferred = availableVoices.filter(v => /id|indonesia/i.test(v.lang + ' ' + v.name));
      const femaleHints = (preferred.length ? preferred : availableVoices).filter(v => /female|zira|siti|gadis|woman|indonesia/i.test(v.name.toLowerCase()) || /id/i.test(v.lang.toLowerCase()));
      const list = (femaleHints.length ? femaleHints : (preferred.length ? preferred : availableVoices)).slice();
      // Suara Indonesia paling natural ditaruh paling atas (dipilih otomatis).
      const naturalScore = v => (selaVoiceBoundary[v.name] === true ? 40 : selaVoiceBoundary[v.name] === false ? -40 : 0) + (/^id/i.test(v.lang) ? 100 : 0) + (/natural|neural|online/i.test(v.name) ? 20 : 0)
        + (/gadis/i.test(v.name) ? 10 : 0) + (/google/i.test(v.name) ? 5 : 0) - (/ardi|andika/i.test(v.name) ? 15 : 0);
      list.sort((a, b) => naturalScore(b) - naturalScore(a));
      voiceSelect.innerHTML = '';
      list.forEach((v, idx) => {
        const opt = document.createElement('option');
        opt.value = v.name; opt.textContent = `${v.name} (${v.lang})`;
        if(idx === 0) opt.selected = true;
        voiceSelect.appendChild(opt);
      });
      if(!list.length){
        const opt = document.createElement('option');
        opt.textContent = 'Voice browser default';
        voiceSelect.appendChild(opt);
      }
    }
    if('speechSynthesis' in window){
      loadVoices();
      window.speechSynthesis.onvoiceschanged = loadVoices;
    }
    function pickVoice(){
      const voices = window.speechSynthesis ? window.speechSynthesis.getVoices() : [];
      const chosen = voiceSelect.value;
      return voices.find(v => v.name === chosen) || voices.find(v => /id|indonesia/i.test(v.lang + ' ' + v.name)) || null;
    }
    // v18.5: Each caption is tied to the actual utterance that Chrome starts,
    // not to a guessed characters-per-second clock for a multi-minute answer.
    // Short chunks also avoid browser TTS timeouts on long financial narratives.
    let selaVoiceNextTimer=null;
    function selaSpeechChunks(value){
      const input=String(value||'').replace(/\\s+/g,' ').trim();
      if(!input)return [];
      const words=input.match(/\\S+/g)||[];
      const chunks=[];
      let current='';
      const flush=()=>{if(current.trim()){chunks.push(current.trim());current='';}};
      for(const word of words){
        const proposed=current ? current+' '+word : word;
        // Do not split a year, nominal amount, or transaction name mid-word.
        if(current && proposed.length>76)flush();
        current=current ? current+' '+word : word;
        // Prefer natural phrase boundaries, but not fragments of 1–2 words.
        if(current.length>=39 && /[.!?;:]$/.test(word))flush();
        else if(current.length>=62 && /[,)]$/.test(word))flush();
      }
      flush();
      // A very short final phrase sounds abrupt; merge only when still manageable.
      if(chunks.length>1 && chunks[chunks.length-1].length<23){
        const tail=chunks.pop();
        if(chunks[chunks.length-1].length+tail.length+1<=98)
          chunks[chunks.length-1]+=' '+tail;
        else chunks.push(tail);
      }
      return chunks;
    }
    // Versi lisan: seperti orang bicara. Teks di layar tidak diubah.
    function selaSpokenText(value){
      return String(value || '').split(SELA_NL)
        .map(line => line.trim())
        // catatan sumber data dan keterangan panel cukup dibaca di layar
        .filter(line => line && line.indexOf('Dasar data:') !== 0 && line.indexOf('Saya juga menampilkan') !== 0)
        .map(line => line.replace(/^([-•*]|[0-9]+[.)]) +/, ''))
        .map(line => /[.!?:;,]$/.test(line) ? line : line + '.')
        .join(' ')
        .replace(/[*#_`]/g, '')
        .replace(/ *[|] */g, ', ')
        .replace(/ vs[.]? /gi, ' dibanding ')
        .replace(/ s[.]d[.] /gi, ' sampai ')
        .replace(/ trx([ .,)])/gi, ' transaksi$1');
    }
    // Mode Ngobrol: mikrofon menyala lagi setelah SELA selesai bicara.
    let selaChatMode = false, selaAwaiting = false, selaSilent = 0, selaChatBtn = null, selaSpeaking = false, selaMicFails = 0;
    // opts.transient: mati karena kendala sementara (izin mikrofon), pilihan tersimpan tidak diubah.
    // opts.noStart: tandai aktif tanpa menyalakan mikrofon sekarang.
    function selaSetChatMode(on, opts){
      opts = opts || {};
      selaChatMode = on; selaSilent = 0;
      if(!opts.transient){ try{ window.localStorage.setItem('sela_chatmode_v1', on ? '1' : '0'); }catch(e){} }
      if(selaChatBtn) selaChatBtn.textContent = on ? 'Cara bicara: Langsung bicara (klik untuk ganti)' : 'Cara bicara: Klik tombol Bicara dulu (klik untuk ganti)';
      statusLine.textContent = on ? 'Status: Langsung bicara aktif. Mikrofon menyala sendiri; ucapkan "stop ngobrol" untuk berhenti.'
                                  : 'Status: Klik tombol Bicara dulu, lalu bicara.';
      if(on){ if(!opts.noStart) selaListenAgain(); }
      else if(recognizer && recognizing){ try{ recognizer.abort(); }catch(e){} }
    }
    function selaListenAgain(){
      if(!selaChatMode || selaAwaiting || selaSpeaking || recognizing || document.hidden) return;
      if(!recognizer) setupRecognizer();
      if(!recognizer){ selaSetChatMode(false, {transient:true}); return; }
      try{ recognizer.start(); selaMicFails = 0; }
      catch(e){
        // Sering terjadi bila mikrofon belum selesai berhenti: dicoba lagi otomatis oleh pengawas di bawah.
        if(++selaMicFails === 3) statusLine.textContent = 'Status: mikrofon belum bisa menyala. Klik sekali di jendela SELA atau cek izin microphone.';
      }
    }
    // Pengawas: bila Mode Langsung bicara aktif dan SELA sedang diam, mikrofon dinyalakan lagi.
    setInterval(function(){ try{ selaListenAgain(); }catch(e){} }, 1500);
    function speak(text){
      selaSpeaking = false;
      // mikrofon dimatikan selama SELA bicara agar tidak mendengar suaranya sendiri
      if(recognizer && recognizing){ try{ recognizer.abort(); }catch(e){} }
      text = selaSpokenText(text);
      if(mouthDemoTimer){clearTimeout(mouthDemoTimer);mouthDemoTimer=null;}
      if(mouthDemoBtn)mouthDemoBtn.textContent='▶ Demo Ekspresi · 6 dtk';
      const sequence=++speakingGeneration;
      if(selaVoiceNextTimer!==null){clearTimeout(selaVoiceNextTimer);selaVoiceNextTimer=null;}
      if('speechSynthesis' in window)window.speechSynthesis.cancel();
      cineHideSubtitle();
      if(!('speechSynthesis' in window)){
        setAvatarState('');
        statusLine.textContent='Status: suara browser tidak tersedia. Jawaban teks tetap dapat dibaca.';
        return;
      }
      const chunks=selaSpeechChunks(text);
      if(!chunks.length){setAvatarState('');return;}
      const voice=pickVoice();
      selaSpeaking = true;
      selaBoundaryHits = 0;
      let completed=false;
      let spokenChunks=0;
      // Suara online (mis. Google) butuh beberapa detik mengunduh sebelum berbunyi. Selama itu SELA
      // terlihat "menyiapkan"; bibir baru bergerak ketika browser melaporkan suara mulai (utt.onstart).
      setAvatarState('thinking');
      setTimeout(()=>{ if(sequence===speakingGeneration && !completed && !femaleAvatar.classList.contains('speaking')) setAvatarState('speaking'); }, 7000);
      statusLine.textContent='Status: SELA menyiapkan suara.';
      const finish=(hasError)=>{
        if(sequence!==speakingGeneration||completed)return;
        completed=true;
        selaSpeaking = false;
        if(selaVoiceNextTimer!==null){clearTimeout(selaVoiceNextTimer);selaVoiceNextTimer=null;}
        try{window.speechSynthesis.cancel();}catch(_cancelErr){}
        stopSmoothMouth(true);
        setAvatarState('');
        cineStopSubtitle();
        statusLine.textContent=hasError ?
          'Status: suara tidak dapat dilanjutkan. Jawaban lengkap tetap tersedia pada popup.' :
          'Status: SELA siap membantu pertanyaan berikutnya.';
        if(!hasError){
          const vName = voice && voice.name ? voice.name : 'bawaan';
          const synced = selaBoundaryHits > 0;
          if(chunks.join('').length > 40){
            selaVoiceBoundary[vName] = synced;
            try{ window.localStorage.setItem('sela_voice_boundary_v1', JSON.stringify(selaVoiceBoundary)); }catch(e){}
            statusLine.textContent += synced
              ? ' (bibir mengikuti kata: aktif, suara ' + vName + ')'
              : ' (suara ' + vName + ' tidak mengirim penanda kata, bibir memakai perkiraan; coba Edge dengan suara Natural)';
          }
          setTimeout(selaListenAgain, 500);
        }
      };
      const playChunk=(index)=>{
        if(sequence!==speakingGeneration||completed)return;
        if(index>=chunks.length){finish(false);return;}
        const chunkText=chunks[index];
        const utt=new SpeechSynthesisUtterance(chunkText);
        utt.lang='id-ID';
        try{if(voice)utt.voice=voice;}catch(_voiceErr){}
        // Suara neural paling wajar pada nada asli; suara lama tetap memakai setelan sebelumnya.
        const neural=Boolean(voice && /natural|neural/i.test(voice.name));
        utt.rate=neural?1.02:.98;utt.pitch=neural?1:1.12;utt.volume=1;
        // Intonasi wajar: tanya naik sedikit, seru lebih bersemangat, ditambah variasi halus agar tidak monoton.
        const endMark=chunkText.slice(-1);
        if(endMark==='?'){utt.pitch+=.09;utt.rate-=.02;}
        else if(endMark==='!'){utt.pitch+=.05;utt.rate+=.04;}
        else if(endMark===','||endMark===';'){utt.rate+=.02;}
        utt.rate=Math.max(.8,Math.min(1.25,utt.rate+(Math.random()-.5)*.05));
        utt.pitch=Math.max(.7,Math.min(1.5,utt.pitch+(Math.random()-.5)*.06));
        let started=false;
        let settled=false;
        let startedAt=0, paused=false;
        utt.onstart=()=>{
          if(sequence!==speakingGeneration||completed)return;
          started=true;
          startedAt=performance.now();
          selaLipSelectVoice(voice);
          if(!mouthSpeaking)setAvatarState('speaking');
          mouthText=chunkText;
          try{sela3DStartChunk(chunkText,utt.rate);}catch(_e){}
          // Nothing from a future chunk is displayed before its own onstart.
          cineStartSubtitle(chunkText);
          statusLine.textContent='Status: SELA berbicara • bagian '+(index+1)+' dari '+chunks.length+'.';
        };
        utt.onboundary=(event)=>{
          if(sequence!==speakingGeneration||completed||settled||!started||!event)return;
          // charIndex/charLength are local to this utterance; no offsets from
          // earlier utterances are allowed to leak into the active subtitle.
          if(event.name && event.name!=='word')return;
          selaBoundaryHits++;
          const at=Math.max(0,Math.min(chunkText.length,Number(event.charIndex)||0));
          const len=Number.isFinite(Number(event.charLength))?Number(event.charLength):0;
          const raw=chunkText.slice(at);
          const word=raw.split(/[^A-Za-z0-9]+/)[0]||'';
          cueMouthBoundary(word);
          sela3DWordCue(raw);
          cineSubtitleBoundary(at,len);
        };
        utt.onpause=()=>{
          paused=true;
          if(sequence!==speakingGeneration)return;
          mouthTargetShape=0;
          if(faceStatus)faceStatus.textContent='● JEDA';
        };
        utt.onresume=()=>{
          if(sequence!==speakingGeneration)return;
          if(faceStatus)faceStatus.textContent='● BERBICARA';
        };
        utt.onend=()=>{
          if(sequence!==speakingGeneration||completed||settled)return;
          settled=true;
          if(started && !paused && startedAt) selaLipCalibrate(voice, chunkText, utt.rate, performance.now()-startedAt);
          spokenChunks++;
          cineSubtitleCompleteSegment();
          if(index===chunks.length-1){finish(false);return;}
          // A brief hand-off preserves natural phrasing while keeping the
          // caption for this chunk until the NEXT utterance really begins.
          // Jeda napas: lebih panjang di akhir kalimat, singkat di koma.
          const lastMark=chunkText.slice(-1);
          const breath=/[.!?]/.test(lastMark)?170:(/[,;:]/.test(lastMark)?70:35);
          selaVoiceNextTimer=setTimeout(()=>{
            selaVoiceNextTimer=null;
            playChunk(index+1);
          },breath);
        };
        utt.onerror=()=>{
          if(sequence!==speakingGeneration||completed||settled)return;
          settled=true;
          finish(true);
        };
        try{
          window.speechSynthesis.speak(utt);
          setTimeout(()=>{
            if(sequence!==speakingGeneration||completed||started||settled)return;
            if(!window.speechSynthesis.speaking&&!window.speechSynthesis.pending)finish(true);
          },3000);
        }catch(_err){finish(true);}
      };
      playChunk(0);
    }

    function topByName(arr, name){
      return arr.find(x => normalize(x.name) === normalize(name));
    }
    function periodByName(name){
      return periodStats.find(x => normalize(x.periode) === normalize(name));
    }
    function extractYear(text){ const m = String(text).match(/(20\\d{2})/); return m ? m[1] : null; }
    const MONTH_DEFS = [
      ['januari','jan','january'], ['februari','feb','february'], ['maret','mar','march'], ['april','apr'], ['mei','may'], ['juni','jun','june'],
      ['juli','jul','july'], ['agustus','agus','agt','agu','august','aug'], ['september','sep','sept'], ['oktober','okt','october','oct'], ['november','nov'], ['desember','des','december','dec']
    ];
    const MONTH_NAMES_ID = ['Januari','Februari','Maret','April','Mei','Juni','Juli','Agustus','September','Oktober','November','Desember'];
    function extractMonthYear(text){
      const lower = normalize(text);
      const year = extractYear(text);
      if(!year) return null;
      let month = null;
      for(let i=0;i<MONTH_DEFS.length;i++){
        for(const label of MONTH_DEFS[i]){
          const re = new RegExp('(^|[^a-z])' + label + '([^a-z]|$)', 'i');
          if(re.test(lower)){ month = i + 1; break; }
        }
        if(month) break;
      }
      if(!month){
        const patterns = [/20\\d{2}[^0-9]([01]?\\d)/, /([01]?\\d)[^0-9]20\\d{2}/];
        for(const pat of patterns){
          const m = lower.match(pat);
          if(m){ const cand = Number(m[1]); if(cand >= 1 && cand <= 12){ month = cand; break; } }
        }
      }
      if(!month) return null;
      return {year: String(year), month, monthName: MONTH_NAMES_ID[month-1], monthKey: `${year}-${String(month).padStart(2,'0')}`};
    }
    function findMentionedPeriod(text){
      const lower = normalize(text);
      const item = periodStats.find(p => lower.includes(normalize(p.periode)));
      return item || null;
    }
    function findNaturalMonthRow(text, source){
      const my = extractMonthYear(text);
      if(!my) return null;
      const arr = source || processMonthStats;
      return arr.find(p => p.month_key === my.monthKey) || arr.find(p => String(p.year) === my.year && Number(p.month) === Number(my.month)) || null;
    }
    function findMentionedTransaction(text){
      const lower = normalize(text);
      return trxStats.find(t => lower.includes(normalize(t.name)));
    }
    function findMentionedVendor(text){
      const lower = normalize(text);
      return vendorStats.find(t => lower.includes(normalize(t.name)));
    }
    function findMentionedNomor(text){
      const lower = normalize(text);
      return nomorStats.find(t => lower.includes(normalize(t.name)));
    }

    function detectProcess(text){
      const q = normalize(text);
      if(/total\\s*waktu|sla\\s*total|total sla|keseluruhan/.test(q)) return 'TOTAL WAKTU';
      if(/perbendaharaan|treasury/.test(q)) return 'PERBENDAHARAAN';
      if(/keuangan|finance/.test(q)) return 'KEUANGAN';
      if(/fungsional|fungsi|user/.test(q)) return 'FUNGSIONAL';
      if(/sla\\s+vendor|proses\\s+vendor|vendor\\s+periode|vendor\\s+tahun|vendor\\s+20\\d{2}/.test(q)) return 'VENDOR';
      return null;
    }
    function prettyProcessName(p){
      if(!p) return '-';
      return p.replace('TOTAL WAKTU','Total Waktu').replace('PERBENDAHARAAN','Perbendaharaan').replace('KEUANGAN','Keuangan').replace('FUNGSIONAL','Fungsional').replace('VENDOR','Vendor');
    }
    function findMonthYearPeriod(text){
      const explicit = findMentionedPeriod(text);
      if(explicit) return explicit;
      return findNaturalMonthRow(text, processMonthStats) || findNaturalMonthRow(text, processPeriodStats) || null;
    }
    function describeMonth(myRow){
      if(!myRow) return '';
      if(myRow.month_name && myRow.year) return `${myRow.month_name} ${myRow.year}`;
      return myRow.periode || myRow.month_key || 'periode yang diminta';
    }
    function answerProcessSLA(q){
      const process = detectProcess(q);
      if(!process || !/sla|berapa|rata|waktu|durasi/.test(q)) return null;
      const year = extractYear(q);
      const monthInfo = extractMonthYear(q);
      const monthRow = findMonthYearPeriod(q);
      const trxObj = findMentionedTransaction(q);
      const vendorObj = findMentionedVendor(q);

      // Month-level answer takes priority over year-level answer.
      if(monthInfo && trxObj){
        const row = processTransactionMonthStats.find(x => x.month_key === monthInfo.monthKey && normalize(x.name) === normalize(trxObj.name));
        if(row && row[process] !== undefined && row[process] !== null){
          return `${naturalLead()} Untuk jenis transaksi ${trxObj.name} pada ${monthInfo.monthName} ${monthInfo.year}, rata-rata SLA ${prettyProcessName(process)} adalah ${fmtDays(row[process])} dari ${fmtNum(row.count)} transaksi.`;
        }
      }
      if(monthInfo && vendorObj && !/sla\\s+vendor/.test(q)){
        const row = processVendorMonthStats.find(x => x.month_key === monthInfo.monthKey && normalize(x.name) === normalize(vendorObj.name));
        if(row && row[process] !== undefined && row[process] !== null){
          return `${naturalLead()} Untuk vendor ${vendorObj.name} pada ${monthInfo.monthName} ${monthInfo.year}, rata-rata SLA ${prettyProcessName(process)} adalah ${fmtDays(row[process])} dari ${fmtNum(row.count)} transaksi.`;
        }
      }
      if(monthInfo || monthRow){
        const row = monthRow || processMonthStats.find(x => x.month_key === monthInfo.monthKey);
        if(row && row[process] !== undefined && row[process] !== null){
          const periodLabel = monthInfo ? `${monthInfo.monthName} ${monthInfo.year}` : describeMonth(row);
          const extra = row['TOTAL WAKTU'] !== undefined && process !== 'TOTAL WAKTU' ? ` Sebagai pembanding, rata-rata Total Waktu pada periode tersebut adalah ${fmtDays(row['TOTAL WAKTU'])}.` : '';
          return `${naturalLead()} Rata-rata SLA ${prettyProcessName(process)} untuk periode ${periodLabel} adalah ${fmtDays(row[process])}, dihitung dari ${fmtNum(row.count)} transaksi.${extra}`;
        }
        if(monthInfo){
          return `Saya belum menemukan data SLA ${prettyProcessName(process)} untuk periode ${monthInfo.monthName} ${monthInfo.year} pada filter aktif.`;
        }
      }

      if(year && trxObj){
        const row = processTransactionYearStats.find(x => String(x.year) === String(year) && normalize(x.name) === normalize(trxObj.name));
        if(row && row[process] !== undefined && row[process] !== null){
          return `${naturalLead()} Untuk jenis transaksi ${trxObj.name} pada tahun ${year}, rata-rata SLA ${prettyProcessName(process)} adalah ${fmtDays(row[process])} dari ${fmtNum(row.count)} transaksi.`;
        }
      }
      if(year && vendorObj && !/sla\\s+vendor/.test(q)){
        const row = processVendorYearStats.find(x => String(x.year) === String(year) && normalize(x.name) === normalize(vendorObj.name));
        if(row && row[process] !== undefined && row[process] !== null){
          return `${naturalLead()} Untuk vendor ${vendorObj.name} pada tahun ${year}, rata-rata SLA ${prettyProcessName(process)} adalah ${fmtDays(row[process])} dari ${fmtNum(row.count)} transaksi.`;
        }
      }
      if(year){
        const row = processYearStats.find(x => String(x.year) === String(year));
        if(row && row[process] !== undefined && row[process] !== null){
          const extra = row['TOTAL WAKTU'] !== undefined && process !== 'TOTAL WAKTU' ? ` Sebagai pembanding, rata-rata Total Waktu pada tahun tersebut adalah ${fmtDays(row['TOTAL WAKTU'])}.` : '';
          return `${naturalLead()} Rata-rata SLA ${prettyProcessName(process)} untuk tahun ${year} adalah ${fmtDays(row[process])}, dihitung dari ${fmtNum(row.count)} transaksi.${extra}`;
        }
        return `Saya belum menemukan data SLA ${prettyProcessName(process)} untuk tahun ${year} pada filter aktif.`;
      }
      const periodObj = findMentionedPeriod(q);
      if(periodObj){
        const row = processPeriodStats.find(x => normalize(x.periode) === normalize(periodObj.periode)) || periodObj;
        if(row && row[process] !== undefined && row[process] !== null){
          return `${naturalLead()} Pada periode ${row.periode}, rata-rata SLA ${prettyProcessName(process)} adalah ${fmtDays(row[process])} dari ${fmtNum(row.count)} transaksi.`;
        }
      }
      const rowAll = prosesStats.find(x => normalize(x.name) === normalize(process));
      if(rowAll){
        if(rowAll.avg_sla_days === null || rowAll.avg_sla_days === undefined){
          return `Belum tersedia durasi SLA ${prettyProcessName(process)} yang valid pada filter aktif.`;
        }
        return `${naturalLead()} Pada seluruh data aktif, rata-rata SLA ${prettyProcessName(process)} adalah ${fmtDays(rowAll.avg_sla_days)} dari ${fmtNum(rowAll.valid_count)} baris dengan SLA valid.`;
      }
      return null;
    }

    function naturalLead(){
      const leads = [
        'Baik, saya bantu jelaskan ya.',
        'Siap, saya bacakan hasil analisisnya ya.',
        'Oke, dari data yang sedang aktif saya lihat seperti ini.',
        'Tentu, saya rangkum secara singkat ya.',
        'Baik, berdasarkan data yang tersedia hasilnya seperti ini.'
      ];
      return leads[Math.floor(Math.random() * leads.length)];
    }
    function recommendationText(){
      const topTrx = metrics.top_transaction;
      const bottleneck = metrics.bottleneck;
      let rec = [];
      if(topTrx){
        rec.push(`Prioritaskan evaluasi jenis transaksi ${topTrx.name} karena rata-rata SLA-nya mencapai ${fmtDays(topTrx.avg_sla_days || 0)}.`);
      }
      if(bottleneck){
        rec.push(`Lakukan pendalaman pada proses ${bottleneck.name} karena saat ini menjadi bottleneck terbesar dengan rata-rata ${fmtDays(bottleneck.avg_sla_days || 0)}.`);
      }
      if(metrics.latest_growth_pct !== null && metrics.latest_growth_pct !== undefined){
        if(Number(metrics.latest_growth_pct) > 0){
          rec.push(`Karena volume transaksi terakhir tumbuh ${fmtPct(metrics.latest_growth_pct)}, monitoring kapasitas proses dan aging dokumen perlu diperketat.`);
        } else if(Number(metrics.latest_growth_pct) < 0){
          rec.push(`Walau volume transaksi turun ${fmtPct(metrics.latest_growth_pct)}, percepatan SLA tetap perlu dijaga agar perbaikan kinerja konsisten.`);
        }
      }
      return rec.join(' ');
    }

    // SELA v11: deterministic evidence layer based on source-versioned monthly aggregates.
    // No external API calls; no dependency added; historical comparison never changes global filters.
    function selaMentionedYears(text){
      const raw = String(text);
      const matches = raw.match(/(?:19|20)[0-9]{2}/g) || [];
      const years = [...new Set(matches)].sort();
      const span = raw.match(/((?:19|20)[0-9]{2})[ ]*(?:sampai|hingga|s[.]?d[.]?|[-–])[ ]*((?:19|20)[0-9]{2})/i);
      if(span){
        const start = Number(span[1]), end = Number(span[2]);
        if(end >= start && end-start <= 30){
          const available = historyYears.map(y => String(y.year));
          return available.filter(y => Number(y) >= start && Number(y) <= end);
        }
      }
      return years;
    }
    function selaIsComparison(text){
      return /(bandingkan|perbandingan|dibandingkan|dibanding|versus| vs |komparasi|compare|sampai|hingga|antar tahun)/i.test(text);
    }
    function selaMetric(text){
      if(/(jumlah|total|volume)[ ]+transaksi/.test(text)) return 'count';
      const detected = detectProcess(text);
      if(detected && /(sla|durasi|waktu|rata|proses)/i.test(text)) return detected;
      return /(sla|durasi|rata-rata waktu)/i.test(text) ? 'TOTAL WAKTU' : 'count';
    }
    function selaEvidence(scope, n){
      return `\nDasar data: ${scope}; ${fmtNum(n)} transaksi dari file unggahan. SLA (jika ditampilkan) dihitung dari durasi valid.`;
    }
    function selaCleanNumber(num){
      return (num == null || !Number.isFinite(Number(num))) ? null : Number(num);
    }
    function selaMonthYearMentions(text){
      const found = [];
      const q = normalize(text);
      MONTH_DEFS.forEach((variants, index) => {
        variants.forEach(label => {
          const rx = new RegExp('(?:^|[^a-z])' + label + '[ -]+((?:19|20)[0-9]{2})(?![0-9])', 'g');
          for(const match of q.matchAll(rx)){
            found.push(`${match[1]}-${String(index+1).padStart(2,'0')}`);
          }
        });
      });
      for(const m of q.matchAll(/((?:19|20)[0-9]{2})[-/]([01]?[0-9])/g)){
        const month = Number(m[2]);
        if(month >= 1 && month <= 12) found.push(`${m[1]}-${String(month).padStart(2,'0')}`);
      }
      return [...new Set(found)].sort();
    }
    function selaAggregateYear(year, horizon, metric){
      const months = historyMonths.filter(m => String(m.year) === String(year) && m.month <= horizon);
      if(!months.length) return null;
      const total = months.reduce((acc, m) => acc + Number(m.count || 0), 0);
      const coverage = new Set(months.map(m => Number(m.month))).size;
      const missing = Array.from({length:horizon}, (_, i) => i + 1)
                           .filter(month => !months.some(m => Number(m.month) === month));
      if(metric === 'count') return {year, value:total, count:total, coverage, missing};
      const n = months.reduce((acc, m) => acc + Number(m[metric + '_valid'] || 0), 0);
      const s = months.reduce((acc, m) => acc + Number(m[metric + '_sum_seconds'] || 0), 0);
      return {year, value:n ? s/n/86400 : null, count:total, valid:n, coverage, missing};
    }
    function selaCompareYears(text){
      if(!selaIsComparison(text)) return null;
      const years = selaMentionedYears(text);
      if(years.length < 2) return null;
      const metric = selaMetric(text);
      const validYears = years.map(year => historyYears.find(y => String(y.year) === year));
      const absent = years.filter((year, i) => !validYears[i]);
      if(absent.length){
        return `Belum tersedia data untuk tahun ${absent.join(', ')} pada file yang diunggah. Tahun tersedia: ${historyYears.map(y=>y.year).join(', ') || '-'}.`;
      }
      const horizon = Math.min(...validYears.map(y => Number(y.latest_month || 12)));
      const snapshots = years.map(year => selaAggregateYear(year, horizon, metric));
      if(snapshots.some(s => !s)) return 'Data perbandingan belum memadai untuk tahun yang dipilih.';
      const title = metric === 'count' ? 'Jumlah transaksi' : `Rata-rata SLA ${prettyProcessName(metric)}`;
      const pieces = snapshots.map(s => `${s.year}: ${metric==='count' ? fmtNum(s.value)+' transaksi' : fmtDays(s.value)} (data ${s.coverage}/${horizon} bulan${metric!=='count' ? ', SLA valid '+fmtNum(s.valid) : ''})`);
      const gaps = snapshots.filter(s => s.missing.length > 0);
      let answer = `${title} untuk horizon Januari–${MONTH_NAMES_ID[horizon-1]}: ${pieces.join('; ')}.`;
      const base = snapshots[0];
      if(base.value !== null){
        const comparisons = snapshots.slice(1).map(s => {
          if(s.value === null) return `${s.year}: data SLA valid tidak tersedia`;
          const difference = s.value - base.value;
          const growth = base.value === 0 ? null : difference/base.value*100;
          const direction = difference > 0 ? 'naik' : difference < 0 ? 'turun' : 'tetap';
          return `${s.year} vs ${base.year}: ${direction} ${metric==='count' ? fmtNum(Math.abs(difference))+' transaksi' : fmtDays(Math.abs(difference))}${growth === null ? '' : ' ('+fmtPct(growth)+')'}`;
        });
        answer += ` Perbandingan terhadap ${base.year}: ${comparisons.join('; ')}.`;
      }
      if(metric !== 'count'){
        const available = snapshots.filter(s => s.value !== null);
        if(available.length){
          const fastest = available.reduce((best, s) => s.value < best.value ? s : best);
          answer += ` SLA rata-rata paling cepat di antara tahun terpilih adalah ${fastest.year} (${fmtDays(fastest.value)}).`;
        }
      } else {
        const best = snapshots.reduce((best, s) => s.value > best.value ? s : best);
        answer += ` Volume terbesar terdapat pada ${best.year} (${fmtNum(best.value)} transaksi).`;
      }
      if(gaps.length) answer += ' Perhatian: ada bulan yang tidak tersedia pada ' + gaps.map(s => s.year).join(', ') + '; bulan kosong tidak dianggap nol.';
      answer += selaEvidence(`histori seluruh unggahan, horizon Jan–${MONTH_NAMES_ID[horizon-1]}, tahun ${years.join(', ')}`,
                             snapshots.reduce((a,s)=>a+s.count,0));
      return answer;
    }
    function selaCompareMonths(text){
      if(!selaIsComparison(text)) return null;
      const keys = selaMonthYearMentions(text);
      if(keys.length < 2) return null;
      const rows = keys.map(key => historyMonths.find(row => row.month_key === key));
      const missing = keys.filter((key, index) => !rows[index]);
      if(missing.length){
        return `Data periode ${missing.join(', ')} belum ada di histori unggahan. Tidak saya anggap sebagai nol transaksi.`;
      }
      const metric = selaMetric(text);
      const vals = rows.map(row => ({
        label: `${MONTH_NAMES_ID[Number(row.month)-1]} ${row.year}`,
        count: Number(row.count || 0),
        value: metric === 'count' ? Number(row.count || 0) : selaCleanNumber(row[metric]),
        valid: metric === 'count' ? Number(row.count || 0) : Number(row[metric+'_valid'] || 0)
      }));
      let response = `Perbandingan ${metric === 'count' ? 'jumlah transaksi' : 'SLA '+prettyProcessName(metric)}: ` +
        vals.map(v => `${v.label}: ${metric === 'count' ? fmtNum(v.value)+' transaksi' : fmtDays(v.value)} (n=${fmtNum(v.valid)})`).join('; ') + '.';
      const first = vals[0];
      if(first.value !== null && first.value !== 0){
        response += ' Perubahan terhadap '+ first.label + ': ' + vals.slice(1).map(v =>
          `${v.label} ${v.value === null ? 'tidak tersedia' : fmtPct((v.value-first.value)/first.value*100)}`
        ).join('; ') + '.';
      }
      return response + selaEvidence('histori unggahan untuk '+vals.map(v=>v.label).join(', '), vals.reduce((n,v)=>n+v.count,0));
    }
    function selaHistoricalSingle(text){
      const q = normalize(text);
      const years = selaMentionedYears(q);
      const metric = selaMetric(q);
      const wantsNumbers = /(jumlah transaksi|total transaksi|volume transaksi|sla|durasi|rata-rata waktu)/.test(q);
      if(!wantsNumbers || years.length !== 1) return null;
      // Keep existing transaction/vendor-specific drilldowns on their own route.
      if(findMentionedTransaction(q) || findMentionedVendor(q) || findMentionedNomor(q)) return null;
      const monthKeys = selaMonthYearMentions(q);
      if(monthKeys.length === 1){
        const row = historyMonths.find(m => m.month_key === monthKeys[0]);
        if(!row) return `Periode ${monthKeys[0]} belum tersedia pada histori upload.`;
        const value = metric === 'count' ? row.count : row[metric];
        return `${MONTH_NAMES_ID[Number(row.month)-1]} ${row.year}: ${metric==='count'?'jumlah transaksi':'rata-rata SLA '+prettyProcessName(metric)} adalah ${metric==='count'?fmtNum(value)+' transaksi':fmtDays(value)}.` +
               selaEvidence('histori unggahan '+row.month_key, row.count);
      }
      const row = historyYears.find(item => String(item.year) === years[0]);
      if(!row) return `Tahun ${years[0]} tidak ditemukan pada histori unggahan.`;
      const value = metric === 'count' ? row.count : row[metric];
      return `${row.year}: ${metric==='count'?'jumlah transaksi':'rata-rata SLA '+prettyProcessName(metric)} adalah ${metric==='count'?fmtNum(value)+' transaksi':fmtDays(value)} (cakupan ${row.month_count}/12 bulan).` +
             selaEvidence('histori unggahan tahun '+row.year, row.count);
    }
    function selaStageBreakdown(text){
      const q = normalize(text);
      const request = /(bottleneck|tahapan|proses paling lama)/.test(q);
      const detail = /(tiap|semua|masing|detail|rincian|setiap)/.test(q);
      if(!request || !detail) return null;
      const stages = prosesStats.filter(p => p.is_stage && p.avg_sla_days !== null && p.avg_sla_days !== undefined && p.valid_count > 0);
      if(!stages.length) return 'Belum tersedia SLA tahapan proses yang valid pada filter aktif.';
      const points = stages.map(s => `${prettyProcessName(s.name)}: ${fmtDays(s.avg_sla_days)} (n=${fmtNum(s.valid_count)})`);
      const first = stages[0];
      return `Urutan SLA tiap tahapan proses berdasarkan rata-rata terbesar: ${points.join('; ')}. ` +
             `Tahap paling lama adalah ${prettyProcessName(first.name)}. TOTAL WAKTU tidak dihitung sebagai tahap karena merupakan durasi keseluruhan.` +
             selaEvidence(`filter aktif ${metrics.period_first}–${metrics.period_last}`, Number(metrics.transaction_count || 0));
    }
    function selaHistoricalBottleneck(text){
      const q = normalize(text);
      if(!/(bottleneck|proses paling lama|hambatan)/.test(q)) return null;
      const years = selaMentionedYears(q);
      if(years.length !== 1) return null;
      const monthKeys = selaMonthYearMentions(q);
      const src = monthKeys.length === 1
        ? historyMonths.find(m => m.month_key === monthKeys[0])
        : historyYears.find(y => String(y.year) === years[0]);
      if(!src) return `Data bottleneck untuk ${monthKeys[0] || years[0]} tidak tersedia di histori upload.`;
      const stages = ['FUNGSIONAL','VENDOR','KEUANGAN','PERBENDAHARAAN']
          .filter(name => src[name] !== null && src[name] !== undefined && src[name+'_valid'] > 0)
          .map(name => ({name, avg: Number(src[name]), valid: Number(src[name+'_valid'])}));
      if(!stages.length) return 'Data tahapan SLA valid belum tersedia pada periode tersebut.';
      stages.sort((a,b) => b.avg-a.avg);
      return `Bottleneck historis ${monthKeys.length ? monthKeys[0] : years[0]} adalah ${prettyProcessName(stages[0].name)} dengan rata-rata ${fmtDays(stages[0].avg)}. `+
             `Rincian: ${stages.map(p=>prettyProcessName(p.name)+' '+fmtDays(p.avg)).join('; ')}. ` +
             `TOTAL WAKTU tidak dianggap tahap proses.` +
             selaEvidence(`histori unggahan ${monthKeys[0] || years[0]}`, Number(src.count || 0));
    }
    function selaQuestionRouter(text){
      const stageDetail = selaStageBreakdown(text);
      if(stageDetail) return stageDetail;
      if(!historyMonths.length) return null;
      return selaHistoricalBottleneck(text) || selaCompareMonths(text) ||
             selaCompareYears(text) || selaHistoricalSingle(text);
    }

    // SELA annual intelligence: use already cached whole-upload aggregates.
    // Month-over-month change is computed only between consecutive observed months.
    // Missing months are NOT interpreted as zero-transactions.
    let selaAnnualReportState = null;
    // v19: branch ranking is deliberately separate from the vendor leaderboard.
    // GM CABANG uses SLA FUNGSIONAL, consistent with Tab Vendor.
    function selaAnalyzeBranchQuestion(question){
      const q = normalize(question);
      if(!/(cabang|gm cabang|unit cabang)/i.test(q)) return null;
      const intent = /(tercepat|paling cepat|paling singkat|terlambat|paling lambat|paling lama|peringkat|ranking|urutan|top[ ]*[0-9]*|analisis|analisa|kinerja|sla|rata-rata)/i.test(q);
      if(!intent) return null;
      const years = selaMentionedYears(q);
      const latestBranchYear = branchYearStats.length ? branchYearStats
        .map(row=>String(row.year)).sort().slice(-1)[0] : '';
      const year = years.length === 1 ? years[0] : years.length===0 ? latestBranchYear : '';
      if(years.length > 1){
        return {missing:true, answer:'Untuk peringkat cabang yang adil, sebutkan satu tahun terlebih dahulu, misalnya 2026. Perbandingan lintas tahun tetap tersedia pada analisis SLA.'};
      }
      if(!year)return {missing:true,answer:'Saya belum menemukan tahun data cabang. Mohon sebutkan tahunnya.'};
      const available = branchYearStats.filter(row=>String(row.year)===String(year));
      const valid = available.filter(row=>row.avg_sla_days!==null && Number(row.valid_count)>0);
      if(!valid.length){
        const src = branchYearMeta.label_column || 'NAMA VENDOR';
        return {missing:true,year,answer:`Saya belum menemukan data SLA Fungsional cabang yang valid untuk tahun ${year}. Kolom acuan cabang: ${src}. Cabang hanya dapat diperingkat jika nama cabang dan SLA Fungsional tersedia. Saya tidak akan menyamakan vendor umum dengan cabang.`};
      }
      const slowest = /(terlambat|paling lama|paling lambat|sla tertinggi)/i.test(q);
      const sorted = valid.slice().sort((a,b)=>{
        const diff=Number(a.avg_sla_days)-Number(b.avg_sla_days);
        return slowest ? -diff : diff || Number(b.valid_count)-Number(a.valid_count) || String(a.name).localeCompare(String(b.name));
      });
      // Avoid presenting a one-document branch as a stable corporate winner.
      const minimum = 5;
      const eligible = sorted.filter(row=>Number(row.valid_count)>=minimum);
      const ranked = eligible.length ? eligible : sorted;
      const limited = ranked.slice(0,10);
      const first = ranked[0];
      const totalCases = ranked.reduce((sum,row)=>sum+Number(row.count||0),0);
      const totalValid = ranked.reduce((sum,row)=>sum+Number(row.valid_count||0),0);
      const rankLabel=slowest?'paling lama':'tercepat';
      const note=eligible.length ? `Perbandingan memprioritaskan cabang dengan sedikitnya ${minimum} transaksi SLA valid.`
         : `Semua cabang memiliki kurang dari ${minimum} transaksi SLA valid; ranking masih bersifat indikatif.`;
      const near=ranked.slice(1,4).map(row=>`${row.name} (${fmtDays(row.avg_sla_days)}; ${fmtNum(row.valid_count)} valid)`).join('; ');
      const answer=`${naturalLead()} Cabang dengan rata-rata penyelesaian ${rankLabel} pada tahun ${year} adalah ${first.name}, `+
        `dengan SLA Fungsional ${fmtDays(first.avg_sla_days)} dari ${fmtNum(first.valid_count)} transaksi valid `+
        `(total ${fmtNum(first.count)} transaksi cabang). `+
        (near ? `Pembanding berikutnya: ${near}. ` : '')+
        `${note} `+
        `Dasar data: seluruh histori unggahan tahun ${year}; ${fmtNum(totalValid)} transaksi valid dari ${fmtNum(totalCases)} transaksi pada cabang terperingkat. `+
        `Metrik SLA Fungsional sesuai Tab Vendor; SLA lebih kecil berarti lebih cepat.`;
      return {year,missing:false,slowest,top:limited,first,all:ranked,
              minimum,eligible:eligible.length>0,totalCases,totalValid,answer};
    }
    function selaRenderBranchReport(report){
      if(!report || report.missing || !advisorCharts)return;
      const max=Math.max(1,...report.top.map(row=>Number(row.avg_sla_days||0)));
      const rows=report.top.map((row,i)=>{
        const portion=100*Number(row.avg_sla_days||0)/max;
        return `<div class="sela-branch-row"><div class="sela-branch-name"><strong>${i+1}.</strong> ${escHtml(row.name)}</div>`+
           `<div class="sela-branch-track"><div class="sela-branch-fill" style="width:${Math.max(2,portion).toFixed(1)}%"></div></div>`+
           `<div class="sela-branch-value">${fmtDays(row.avg_sla_days)}<br><small>n=${fmtNum(row.valid_count)}</small></div></div>`;
      }).join('');
      const table=report.top.map((row,i)=>`<tr><td>${i+1}</td><td>${escHtml(row.name)}</td>`+
        `<td>${fmtNum(row.count)}</td><td>${fmtNum(row.valid_count)}</td><td>${fmtDays(row.avg_sla_days)}</td></tr>`).join('');
      advisorCharts.innerHTML=`<div class="sela-branch-panel">
        <div class="sela-year-heading"><div><div class="advisor-kicker">SELA · BRANCH PERFORMANCE INTELLIGENCE</div>
          <h3>Cabang ${report.slowest?'SLA Terlama':'Tercepat'} · ${escHtml(report.year)}</h3>
          <p>Diurutkan berdasarkan rata-rata SLA Fungsional • tahun yang diminta dari histori Excel</p></div>
          <div class="sela-year-source">${fmtNum(report.totalValid)} SLA VALID</div></div>
        <div class="sela-branch-summary"><strong>${escHtml(report.first.name)}</strong><br>
          Rata-rata ${fmtDays(report.first.avg_sla_days)} dari ${fmtNum(report.first.valid_count)} transaksi valid.
          <br>Perbandingan ${report.eligible?'menggunakan minimal 5 transaksi SLA valid':'bersifat indikatif karena sampel sangat kecil'}.</div>
        <div class="sela-year-card"><h4>Perbandingan Rata-rata SLA Fungsional</h4>
          <div class="sela-year-caption">Bar lebih pendek berarti lebih cepat. Grafik tidak boleh dibaca sebagai volume transaksi.</div>
          <div class="sela-branch-chart">${rows}</div></div>
        <div class="sela-year-card"><h4>Rincian Ranking Cabang</h4>
          <div class="premium-table-wrap"><table class="premium-table"><thead><tr><th>Peringkat</th><th>Cabang</th><th>Total</th><th>SLA Valid</th><th>Rata-rata SLA</th></tr></thead><tbody>${table}</tbody></table></div>
          <p class="sela-branch-foot">${escHtml(branchYearMeta.definition||'SLA Fungsional pada cabang.')} ${report.eligible?'Minimum 5 SLA valid per cabang.':'Jumlah sampel kecil: peringkat bersifat indikatif.'} Tanggal dan SLA mengikuti file unggahan.</p></div>
          <div class="sela-year-downloads"><button type="button" class="cine-control-btn" id="selaBranchCsvBtn">⬇ Unduh Ranking Cabang ${escHtml(report.year)} (CSV)</button></div>
        </div>`;
      const btn=document.getElementById('selaBranchCsvBtn');
      if(btn)btn.addEventListener('click',()=>selaExportBranchCsv(report));
    }
    function selaExportBranchCsv(report){
      const rows=[['Ranking Cabang '+report.year],['Metrik','SLA Fungsional; semakin kecil semakin cepat'],
        ['Sumber',branchYearMeta.definition||'GM CABANG'],[],['Peringkat','Nama Cabang','Total Transaksi','SLA Valid','Rata-rata Hari']];
      report.all.forEach((r,i)=>rows.push([i+1,r.name,r.count,r.valid_count,r.avg_sla_days]));
      const csv='\\ufeff'+rows.map(row=>row.map(boardroomCsvEscape).join(';')).join('\\r\\n');
      boardroomDownloadText(csv,'text/csv;charset=utf-8','ASDP_SELA_Ranking_Cabang_'+report.year+'.csv');
    }

    function selaAnalyzeAnnualQuestion(question){
      const q=normalize(question);
      const mention=selaMentionedYears(q);
      const yearMatch=q.match(/(?:19|20)[0-9]{2}/);
      const year=yearMatch ? String(yearMatch[0]) : '';
      if(!year || mention.length!==1) return null;
      const intent=/(analisis|analisa|ulasan|evaluasi|tinjau|insight|review|rekap|tren|trend|grafik|diagram|terbanyak|paling banyak|analisa data)/i.test(q);
      const about=/(transaksi|jumlah|volume|data|tahun|kinerja)/i.test(q);
      if(!intent || !about || /sla (?:vendor|keuangan|fungsional|perbendaharaan)/i.test(q)) return null;
      // Never redirect existing SLA duration questions to a transaction-count report.
      if(/(sla|durasi|waktu)/i.test(q) && !/(transaksi|volume|jumlah)/i.test(q)) return null;
      const available=historyMonths.filter(row=>String(row.year)===year)
        .sort((a,b)=>Number(a.month)-Number(b.month));
      if(!available.length){
        return {year,missing:true,answer:`Data transaksi tahun ${year} tidak ditemukan pada file unggahan. Tahun yang tersedia: ${historyYears.map(x=>x.year).join(', ') || '-'}.`};
      }
      const yrow=historyYears.find(row=>String(row.year)===year);
      const total=available.reduce((n,row)=>n+Number(row.count||0),0);
      const monthly=available.map(row=>({month:Number(row.month),name:MONTH_NAMES_ID[Number(row.month)-1],
        count:Number(row.count||0),key:row.month_key}));
      let changes=[], percentages=[];
      const detailed=monthly.map((row,i)=>{
        const prev=monthly[i-1];
        const consecutive=Boolean(prev && row.month===prev.month+1);
        const delta=consecutive ? row.count-prev.count : null;
        const growth=consecutive && prev.count>0 ? (delta/prev.count*100) : null;
        if(delta!==null) changes.push(delta);
        if(growth!==null) percentages.push(growth);
        return {...row,delta,growth};
      });
      const meanDelta=changes.length?changes.reduce((a,b)=>a+b,0)/changes.length:null;
      const meanGrowth=percentages.length?percentages.reduce((a,b)=>a+b,0)/percentages.length:null;
      const most=detailed.reduce((best,row)=>!best||row.count>best.count?row:best,null);
      const least=detailed.reduce((best,row)=>!best||row.count<best.count?row:best,null);
      const topTypes=historyYearTransactionTop.filter(row=>String(row.year)===year)
        .sort((a,b)=>Number(b.count||0)-Number(a.count||0));
      const leader=topTypes[0] || null;
      const covered=detailed.length;
      const missing=Array.from({length:12},(_,i)=>i+1).filter(n=>!detailed.some(row=>row.month===n));
      let answer=`Berikut analisis transaksi tahun ${year} berdasarkan seluruh histori Excel. `+
        `Total ${fmtNum(total)} transaksi dari ${covered} bulan yang tersedia, `+
        `dengan rata-rata ${fmtNum(Math.round(total/covered))} transaksi per bulan berdata. `+
        `Volume tertinggi terjadi pada ${most.name}: ${fmtNum(most.count)} transaksi; `+
        `terendah pada ${least.name}: ${fmtNum(least.count)} transaksi. `;
      if(meanDelta!==null){
        answer+=`Rata-rata perubahan bulanan antarbulan yang berurutan adalah ${meanDelta<0?'turun':'naik'} `+
          `${fmtNum(Math.round(Math.abs(meanDelta)))} transaksi`+
          (meanGrowth===null?'':` atau ${fmtPct(meanGrowth)} rata-rata pertumbuhan bulanan`) +
          `, dihitung dari ${changes.length} pasangan bulan berurutan. `;
      }else{answer+='Rata-rata perubahan bulanan belum dapat dihitung karena bulan berurutan tidak cukup. ';}
      if(leader){
        answer+=`Jenis transaksi dengan volume paling banyak adalah ${leader.name}, `+
          `${fmtNum(leader.count)} transaksi atau ${fmtPct((leader.count/Math.max(1,total))*100)} dari total tahun tersebut. `;
      }else{answer+='Rincian jenis transaksi belum tersedia pada file sumber. ';}
      if(missing.length) answer+=`Perhatian: ${missing.length} bulan tidak tersedia pada file dan tidak diperlakukan sebagai nol. `;
      answer+=`Diagram bulanan dan rincian jenis transaksi saya tampilkan pada panel analisis. `;
      answer+=selaEvidence(`histori seluruh unggahan, tahun ${year}, ${covered} bulan tersedia`,total);
      return {year,missing:false,total,covered,monthly:detailed,meanDelta,meanGrowth,
              comparisons:changes.length,most,least,topTypes,missingMonths:missing,
              avgPerMonth:total/covered,answer};
    }
    function selaRenderAnnualReport(report){
      if(!report || report.missing) return;
      const months=Array.from({length:12},(_,i)=>{
        const item=report.monthly.find(x=>x.month===i+1);
        return item || {month:i+1,name:MONTH_NAMES_ID[i],count:null,delta:null,growth:null};
      });
      const max=Math.max(1,...report.monthly.map(row=>Number(row.count||0)));
      const bars=months.map(row=>{
        const val=row.count;
        const height=val===null?0:Math.max(4,Math.round(100*val/max));
        return `<div class="sela-yr-bar-cell" title="${escHtml(row.name)} ${report.year}: ${val===null?'Tidak tersedia':fmtNum(val)+' transaksi'}">
          <div class="sela-yr-value">${val===null?'—':fmtNum(val)}</div>
          <div class="sela-yr-bar-track"><div class="sela-yr-bar ${val===null?'sela-yr-missing':''}" style="height:${height}%"></div></div>
          <div class="sela-yr-label">${escHtml(row.name.slice(0,3))}</div>
        </div>`;
      }).join('');
      const topTypes=report.topTypes.slice(0,6);
      const maxTop=Math.max(1,...topTypes.map(x=>Number(x.count||0)));
      const typeRows=topTypes.map((r,i)=>`<div class="sela-type-row">
        <div class="sela-type-label" title="${escHtml(r.name)}">${escHtml(shortLabel(r.name,50))}</div>
        <div class="sela-type-track"><div class="sela-type-fill" style="width:${Math.max(2,100*Number(r.count||0)/maxTop)}%"></div></div>
        <div class="sela-type-value">${fmtNum(r.count)} <small>(${fmtPct(100*r.count/Math.max(1,report.total))})</small></div>
      </div>`).join('');
      const rows=months.map(row=>`<tr><td>${escHtml(row.name)}</td>
        <td>${row.count===null?'—':fmtNum(row.count)}</td>
        <td>${row.delta===null?'—':(row.delta>0?'+':'')+fmtNum(row.delta)}</td>
        <td>${row.growth===null?'—':fmtPct(row.growth)}</td></tr>`).join('');
      const missingNote=report.missingMonths.length?
        `${report.missingMonths.length} bulan tidak tersedia; tidak dianggap nol.`:'Seluruh 12 bulan tersedia.';
      const avgLabel=report.meanDelta===null?'Belum cukup data':
        `${report.meanDelta>=0?'+':''}${fmtNum(Math.round(report.meanDelta))} transaksi / bulan`;
      const growthLabel=report.meanGrowth===null?'—':fmtPct(report.meanGrowth);
      advisorCharts.innerHTML=`<div class="sela-year-report">
        <div class="sela-year-heading"><div><div class="advisor-kicker">SELA · TRANSACTION INTELLIGENCE</div>
          <h3>Analisis Transaksi ${escHtml(report.year)}</h3>
          <p>Histori seluruh unggahan · ${report.covered} bulan berdata · grafik dan perhitungan dari sumber yang sama</p></div>
          <div class="sela-year-source">${fmtNum(report.total)} TRANSAKSI</div></div>
        <div class="sela-year-kpis">
          <div class="sela-year-kpi"><span>Total Transaksi</span><strong>${fmtNum(report.total)}</strong></div>
          <div class="sela-year-kpi"><span>Rata-rata / Bulan Berdata</span><strong>${fmtNum(Math.round(report.avgPerMonth))}</strong></div>
          <div class="sela-year-kpi"><span>Rata-rata Perubahan MoM</span><strong>${escHtml(avgLabel)}</strong><small>Rata-rata persentase: ${growthLabel}</small></div>
          <div class="sela-year-kpi"><span>Jenis Terbanyak</span><strong>${report.topTypes.length?escHtml(shortLabel(report.topTypes[0].name,35)):'Belum tersedia'}</strong></div>
        </div>
        <div class="sela-year-card"><h4>Volume Transaksi per Bulan · ${escHtml(report.year)}</h4>
          <div class="sela-year-caption">Nilai tampil di setiap batang. Bulan tanpa data ditandai —, bukan nol.</div>
          <div class="sela-year-bars">${bars}</div>
          <div class="sela-year-caption">Bulan tertinggi: ${escHtml(report.most.name)} (${fmtNum(report.most.count)} transaksi). ${escHtml(missingNote)}</div>
        </div>
        <div class="sela-year-card"><h4>Jenis Transaksi Terbanyak · berdasarkan VOLUME</h4>
          <div class="sela-year-caption">Top jenis transaksi diurutkan menurut jumlah dokumen, bukan lamanya SLA.</div>
          <div class="sela-type-list">${typeRows || '<div class="sela-year-caption">Kolom jenis transaksi belum tersedia pada dataset.</div>'}</div>
        </div>
        <div class="sela-year-card"><h4>Rincian Bulanan & Perubahan MoM</h4>
          <div class="premium-table-wrap"><table class="premium-table"><thead><tr><th>Bulan</th><th>Transaksi</th><th>Δ vs Bulan Sebelumnya</th><th>Growth MoM</th></tr></thead><tbody>${rows}</tbody></table></div>
          <div class="sela-year-caption">Rata-rata perubahan dihitung dari ${report.comparisons} pasangan bulan kalender berurutan yang tersedia. Growth % tidak dihitung apabila bulan sebelumnya nol.</div>
        </div>
        <div class="sela-year-downloads"><button class="cine-control-btn" type="button" id="selaYearCsvBtn">⬇ Unduh Analisis ${escHtml(report.year)} (CSV)</button>
          <span>Termasuk volume bulanan, growth MoM, dan peringkat jenis transaksi</span></div>
      </div>`;
      document.getElementById('selaYearCsvBtn')?.addEventListener('click',()=>selaExportAnnualCsv(report));
    }
    function selaExportAnnualCsv(report){
      const rows=[['Analisis Transaksi '+report.year],['Sumber','Histori unggahan '+report.year],[],
        ['Bulan','Jumlah Transaksi','Selisih vs Bulan Sebelumnya','Growth MoM (%)']];
      for(let m=1;m<=12;m++){
        const row=report.monthly.find(x=>x.month===m);
        rows.push([MONTH_NAMES_ID[m-1],row?row.count:'',row?.delta??'',
                   row?.growth===null||row?.growth===undefined?'':row.growth.toFixed(4)]);
      }
      rows.push([],['Jenis Transaksi','Volume','Porsi dari Total Tahun (%)']);
      report.topTypes.forEach(r=>rows.push([r.name,r.count,
                     (100*r.count/Math.max(1,report.total)).toFixed(4)]));
      rows.push([],['Metodologi','Rata-rata perubahan hanya pada bulan kalender berurutan yang tersedia. Data yang tidak tersedia tidak dianggap nol.']);
      const csv='\\ufeff'+rows.map(row=>row.map(boardroomCsvEscape).join(';')).join('\\r\\n');
      boardroomDownloadText(csv,'text/csv;charset=utf-8','ASDP_SELA_Analisis_Transaksi_'+report.year+'.csv');
      advisorStatus.textContent='Analisis tahun '+report.year+' berhasil disiapkan untuk ekspor CSV.';
    }

    let selaLastAnswerKind = 'data';
    function answer(text){
      selaLastAnswerKind = 'data';
      const q = normalize(text);
      if(!q) return 'Silakan sampaikan pertanyaannya ya, saya siap membantu.';
      if(payload.meta.status === 'empty') return 'Saat ini belum ada data aktif yang bisa saya baca. Silakan upload atau aktifkan data terlebih dahulu.';

      const v11Answer = selaQuestionRouter(q);
      if(v11Answer) return v11Answer;

      const processAnswer = answerProcessSLA(q);
      if(processAnswer) return processAnswer;

      // SELA v20: obrolan ringan offline (dipakai saat AI server tidak aktif).
      const selaSmall = selaSmallTalk(q);
      if(selaSmall){ selaLastAnswerKind = 'smalltalk'; return selaSmall; }
      if(/halo|hai|selamat|pagi|siang|sore|malam/.test(q)){
        selaLastAnswerKind = 'smalltalk';
        return 'Halo, saya SELA. Senang bisa membantu Anda. Silakan tanyakan apa saja terkait jumlah transaksi, SLA, vendor, bottleneck, growth, nomor permohonan, atau minta saya buatkan ringkasan Direksi.';
      }
      if(/siapa kamu|kamu siapa|nama kamu/.test(q)){
        selaLastAnswerKind = 'smalltalk';
        return 'Saya SELA, asisten virtual wanita untuk SLA Payment Analyzer. Saya membaca data yang sedang aktif dan membantu menjelaskannya secara natural.';
      }
      if(/ringkasan direksi|executive|direksi|summary/.test(q)){
        const parts = [];
        parts.push(`${naturalLead()} Pada data aktif terdapat ${fmtNum(metrics.transaction_count || 0)} transaksi dengan rata-rata SLA total ${fmtDays(metrics.avg_sla_days)}.`);
        if(metrics.top_transaction) parts.push(`Jenis transaksi yang paling perlu menjadi perhatian adalah ${metrics.top_transaction.name} dengan rata-rata SLA ${fmtDays(metrics.top_transaction.avg_sla_days || 0)}.`);
        if(metrics.bottleneck) parts.push(`Bottleneck terbesar saat ini berada pada proses ${metrics.bottleneck.name} dengan rata-rata ${fmtDays(metrics.bottleneck.avg_sla_days || 0)}.`);
        if(metrics.latest_growth_pct !== null && metrics.latest_growth_pct !== undefined) parts.push(`Secara volume, transaksi terakhir ${Number(metrics.latest_growth_pct) >= 0 ? 'naik' : 'turun'} ${fmtPct(metrics.latest_growth_pct).replace('+','')} dibanding periode sebelumnya.`);
        parts.push(recommendationText());
        return parts.join(' ');
      }
      if(/rekomendasi|saran|apa yang harus diperbaiki|tindak lanjut/.test(q)){
        return `${naturalLead()} ${recommendationText() || 'Secara umum, fokuskan perbaikan pada proses dengan SLA terbesar dan lakukan pemantauan rutin terhadap transaksi prioritas.'}`;
      }
      if(/growth|pertumbuhan|naik|turun|dibanding periode sebelumnya|perbandingan periode/.test(q)){
        if(metrics.latest_growth_pct === null || metrics.latest_growth_pct === undefined){
          return 'Saat ini saya belum bisa menghitung growth karena data periodenya belum cukup untuk dibandingkan.';
        }
        const dir = Number(metrics.latest_growth_pct) >= 0 ? 'naik' : 'turun';
        let ans = `${naturalLead()} Jumlah transaksi pada periode terakhir ${dir} ${fmtPct(metrics.latest_growth_pct).replace('+','')} dibanding periode sebelumnya, dari ${fmtNum(metrics.prev_count || 0)} menjadi ${fmtNum(metrics.latest_count || 0)} transaksi.`;
        const latestPeriod = periodStats[periodStats.length-1];
        if(latestPeriod) ans += ` Periode terakhir yang terbaca adalah ${latestPeriod.periode}.`;
        return ans;
      }
      if(/berapa jumlah transaksi|total transaksi|jumlah transaksi/.test(q)){
        const p = findMentionedPeriod(q) || findMonthYearPeriod(q);
        const year = extractYear(q);
        if(p) return `${naturalLead()} Pada periode ${describeMonth(p)}, jumlah transaksinya sebanyak ${fmtNum(p.count)} transaksi.`;
        if(year){
          const y = yearStats.find(x => String(x.year) === String(year));
          if(y) return `${naturalLead()} Untuk tahun ${year}, total transaksi yang tercatat sebanyak ${fmtNum(y.count)} transaksi dengan rata-rata SLA ${fmtDays(y.avg_sla_days || 0)}.`;
        }
        return `${naturalLead()} Total transaksi untuk ${selaScopeLabel()} adalah ${fmtNum(metrics.transaction_count || 0)} transaksi, dengan cakupan periode ${metrics.period_first || '-'} sampai ${metrics.period_last || '-'}.`;
      }
      if(/sla total|rata-rata sla|sla keseluruhan|berapa sla/.test(q)){
        const p = findMentionedPeriod(q) || findMonthYearPeriod(q);
        const tr = findMentionedTransaction(q);
        const vd = findMentionedVendor(q);
        const nm = findMentionedNomor(q);
        if(p && p.avg_sla_days !== undefined) return `${naturalLead()} Pada periode ${describeMonth(p)}, rata-rata SLA totalnya adalah ${fmtDays(p.avg_sla_days)}.`;
        if(tr) return `${naturalLead()} Untuk jenis transaksi ${tr.name}, rata-rata SLA totalnya adalah ${fmtDays(tr.avg_sla_days || 0)} dengan volume ${fmtNum(tr.count || 0)} transaksi.`;
        if(vd) return `${naturalLead()} Untuk vendor ${vd.name}, rata-rata SLA totalnya adalah ${fmtDays(vd.avg_sla_days || 0)} dari ${fmtNum(vd.count || 0)} transaksi.`;
        if(nm) return `${naturalLead()} Untuk nomor permohonan ${nm.name}, rata-rata SLA totalnya adalah ${fmtDays(nm.avg_sla_days || 0)} dari ${fmtNum(nm.count || 0)} transaksi.`;
        return `${naturalLead()} Rata-rata SLA total untuk ${selaScopeLabel()} adalah ${fmtDays(metrics.avg_sla_days || 0)}.`;
      }
      if(/jenis transaksi|transaksi apa yang paling lama|top sla|paling lambat/.test(q)){
        if(metrics.top_transaction){
          return `${naturalLead()} Jenis transaksi yang SLA-nya paling tinggi saat ini adalah ${metrics.top_transaction.name} dengan rata-rata ${fmtDays(metrics.top_transaction.avg_sla_days || 0)} dan volume ${fmtNum(metrics.top_transaction.count || 0)} transaksi.`;
        }
        return 'Saat ini saya belum menemukan data jenis transaksi yang cukup untuk dianalisis.';
      }
      if(/vendor|cabang/.test(q)){
        if(metrics.top_vendor){
          return `${naturalLead()} Vendor yang paling perlu dipantau saat ini adalah ${metrics.top_vendor.name} dengan rata-rata SLA ${fmtDays(metrics.top_vendor.avg_sla_days || 0)} dari ${fmtNum(metrics.top_vendor.count || 0)} transaksi.`;
        }
        return 'Saat ini data vendor/cabang belum tersedia atau belum cukup untuk dianalisis.';
      }
      if(/nomor permohonan|permohonan mana|request number|no permohonan/.test(q)){
        if(metrics.top_nomor){
          return `${naturalLead()} Nomor permohonan yang paling perlu dipantau saat ini adalah ${metrics.top_nomor.name} dengan rata-rata SLA ${fmtDays(metrics.top_nomor.avg_sla_days || 0)} dari ${fmtNum(metrics.top_nomor.count || 0)} transaksi.`;
        }
        return 'Saat ini saya belum menemukan kolom nomor permohonan pada data aktif.';
      }
      if(/bottleneck|kendala utama|proses paling lama|hambatan/.test(q)){
        if(metrics.bottleneck){
          return `${naturalLead()} Bottleneck terbesar saat ini berada pada proses ${metrics.bottleneck.name} dengan rata-rata SLA ${fmtDays(metrics.bottleneck.avg_sla_days || 0)}.`;
        }
        return 'Saat ini saya belum dapat menentukan bottleneck karena data SLA proses belum lengkap.';
      }
      if(/bandingkan.*20\\d{2}.*20\\d{2}|perbandingan.*20\\d{2}.*20\\d{2}/.test(q)){
        const years = text.match(/20\\d{2}/g) || [];
        if(years.length >= 2){
          const y1 = yearStats.find(y => String(y.year) === years[0]);
          const y2 = yearStats.find(y => String(y.year) === years[1]);
          if(y1 && y2){
            const diff = y1.count ? ((y2.count - y1.count) / y1.count * 100) : null;
            return `${naturalLead()} Pada tahun ${y1.year} terdapat ${fmtNum(y1.count)} transaksi, sedangkan tahun ${y2.year} terdapat ${fmtNum(y2.count)} transaksi. Perubahannya ${diff === null ? '-' : fmtPct(diff).replace('+','')} dengan rata-rata SLA masing-masing ${fmtDays(y1.avg_sla_days || 0)} dan ${fmtDays(y2.avg_sla_days || 0)}.`;
          }
        }
      }
      if(/nilai transaksi|nominal|amount/.test(q)){
        if(metrics.total_nilai !== null && metrics.total_nilai !== undefined){
          return `${naturalLead()} Total nilai transaksi untuk ${selaScopeLabel()} adalah Rp ${fmtNum(metrics.total_nilai)}.`;
        }
        return 'Maaf, saat ini data nilai transaksi belum tersedia pada dataset aktif.';
      }
      if(/semua yang saya tanyakan|bisa jawab apa saja|apa yang bisa kamu jawab/.test(q)){
        return 'Saya bisa membantu menjawab pertanyaan terkait jumlah transaksi, perbandingan tahun atau periode, rata-rata SLA total, SLA per jenis transaksi, vendor/cabang paling lambat, nomor permohonan yang perlu dipantau, bottleneck proses, growth transaksi, nilai transaksi jika tersedia, serta membuat ringkasan Direksi dan rekomendasi perbaikan.';
      }
      selaLastAnswerKind = 'fallback';
      return `${naturalLead()} Berdasarkan ${selaScopeLabel()}, terdapat ${fmtNum(metrics.transaction_count || 0)} transaksi dengan rata-rata SLA total ${fmtDays(metrics.avg_sla_days || 0)}. ${metrics.top_transaction ? `Jenis transaksi prioritas saat ini adalah ${metrics.top_transaction.name}. ` : ''}${metrics.bottleneck ? `Bottleneck terbesarnya berada pada proses ${metrics.bottleneck.name}. ` : ''}Jika ingin, Anda bisa bertanya lebih spesifik seperti \u201cberapa SLA Vendor tahun 2025\u201d, \u201cSLA Keuangan Juni 2026\u201d, \u201cvendor mana paling lambat\u201d, atau \u201cbuatkan ringkasan Direksi\u201d.`;
    }


    function escHtml(value){
      return String(value == null ? '' : value)
        .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
        .replace(/"/g,'&quot;').replace(/'/g,'&#39;');
    }
    function shortLabel(text, maxLen){
      const s = String(text == null ? '' : text);
      return s.length > (maxLen || 18) ? s.slice(0, (maxLen || 18) - 1) + '…' : s;
    }
    function topProcessStages(){
      return (prosesStats || []).filter(p => p.is_stage && p.avg_sla_days !== null && p.avg_sla_days !== undefined);
    }
    function buildExecutiveActions(){
      const actions = [];
      if(metrics.bottleneck && metrics.bottleneck.name){
        actions.push(`Fokus percepatan pada tahap ${prettyProcessName(metrics.bottleneck.name)} karena saat ini menjadi bottleneck utama dengan SLA rata-rata ${fmtDays(metrics.bottleneck.avg_sla_days || 0)}.`);
      }
      if(metrics.top_transaction && metrics.top_transaction.name){
        actions.push(`Prioritaskan evaluasi jenis transaksi ${metrics.top_transaction.name} karena memiliki SLA rata-rata paling tinggi di data aktif.`);
      }
      if(metrics.top_vendor && metrics.top_vendor.name){
        actions.push(`Lakukan monitoring vendor/cabang ${metrics.top_vendor.name} karena berada pada daftar prioritas utama dari sisi SLA.`);
      }
      if(metrics.latest_growth_pct !== null && metrics.latest_growth_pct !== undefined){
        actions.push(`Pantau perubahan volume transaksi terbaru (${fmtPct(metrics.latest_growth_pct)} dibanding periode sebelumnya) agar kapasitas proses tetap seimbang.`);
      }
      return actions.slice(0, 4);
    }
    function buildInsightHighlights(){
      const rows = [];
      rows.push(`Cakupan data aktif saat ini ${escHtml(metrics.period_first || '-')} sampai ${escHtml(metrics.period_last || '-')}, dengan ${fmtNum(metrics.transaction_count || 0)} transaksi.`);
      rows.push(`Rata-rata SLA total berada pada ${fmtDays(metrics.avg_sla_days || 0)}${metrics.bottleneck && metrics.bottleneck.name ? ` dan bottleneck terbesar berada pada ${prettyProcessName(metrics.bottleneck.name)}` : ''}.`);
      if(metrics.top_transaction && metrics.top_transaction.name){
        rows.push(`Jenis transaksi prioritas utama adalah ${escHtml(metrics.top_transaction.name)} dengan SLA rata-rata ${fmtDays(metrics.top_transaction.avg_sla_days || 0)}.`);
      }
      if(metrics.top_vendor && metrics.top_vendor.name){
        rows.push(`Vendor/cabang yang paling perlu dipantau saat ini adalah ${escHtml(metrics.top_vendor.name)}.`);
      }
      return rows;
    }
    function renderOverviewBody(question, answerText){
      const actions = buildExecutiveActions();
      const highlights = buildInsightHighlights();
      const recent = (periodStats || []).slice(-4);
      const trendCards = recent.map(item => `
        <div class="mini-kpi">
          <div class="k">${escHtml(item.periode || '-')}</div>
          <div class="v">${fmtNum(item.count || 0)}</div>
          <div class="s">SLA ${fmtDays(item.avg_sla_days || 0)}</div>
        </div>`).join('');
      advisorOverview.innerHTML = `
        <div class="advisor-grid">
          <div class="viz-card wide">
            <div class="insight-banner"><strong>Executive Narrative</strong><br>${escHtml(answerText || 'SELA siap menyusun insight eksekutif berdasarkan data aktif. Gunakan chip cepat atau ajukan pertanyaan spesifik.').replace(/\\n/g,'<br>')}</div>
            <ul class="insight-list">${highlights.map(x => `<li>${escHtml(x)}</li>`).join('')}</ul>
          </div>
          <div class="viz-card wide">
            <div class="viz-title">Snapshot Periode Terakhir</div>
            <div class="viz-subtitle">Ringkasan empat periode terakhir pada cakupan SELA</div>
            <div class="mini-kpis">${trendCards || '<div class="mini-kpi"><div class="k">Info</div><div class="v">-</div><div class="s">Belum ada periode yang bisa diringkas.</div></div>'}</div>
          </div>
          <div class="viz-card third">
            <div class="viz-title">Transaksi Aktif</div>
            <div class="viz-subtitle">Volume pada cakupan SELA</div>
            <div class="mini-kpi"><div class="k">Total</div><div class="v">${fmtNum(metrics.transaction_count || 0)}</div><div class="s">${escHtml(metrics.period_first || '-')} s.d. ${escHtml(metrics.period_last || '-')}</div></div>
          </div>
          <div class="viz-card third">
            <div class="viz-title">Rata-rata SLA</div>
            <div class="viz-subtitle">Keseluruhan proses</div>
            <div class="mini-kpi"><div class="k">SLA</div><div class="v">${fmtDays(metrics.avg_sla_days || 0)}</div><div class="s">Bottleneck: ${escHtml(metrics.bottleneck && metrics.bottleneck.name ? prettyProcessName(metrics.bottleneck.name) : '-')}</div></div>
          </div>
          <div class="viz-card third">
            <div class="viz-title">Prioritas Utama</div>
            <div class="viz-subtitle">Fokus eksekusi singkat</div>
            <ul class="insight-list">${actions.map(a => `<li>${escHtml(a)}</li>`).join('') || '<li>Belum ada rekomendasi khusus.</li>'}</ul>
          </div>
        </div>`;
    }
    function renderChartsBody(){
      const recent = (periodStats || []).slice(-8);
      const maxCount = Math.max(1, ...recent.map(item => Number(item.count || 0)));
      const bars = recent.map((item, idx) => `
        <div class="bar-item">
          <div class="bar-value">${fmtNum(item.count || 0)}</div>
          <div class="bar-col-wrap"><div class="bar-col ${idx % 2 ? 'secondary' : ''}" style="height:${Math.max(10, Math.round((Number(item.count || 0) / maxCount) * 100))}%"></div></div>
          <div class="bar-label">${escHtml(shortLabel(item.periode || '-', 14))}</div>
        </div>`).join('');
      const stages = topProcessStages();
      const maxStage = Math.max(1, ...stages.map(item => Number(item.avg_sla_days || 0)));
      const hbars = stages.map(item => `
        <div class="hrow">
          <div class="hlabel">${escHtml(prettyProcessName(item.name))}</div>
          <div class="htrack"><div class="hfill" style="width:${Math.max(10, Math.round((Number(item.avg_sla_days || 0) / maxStage) * 100))}%"></div></div>
          <div class="hval">${fmtDays(item.avg_sla_days || 0)}</div>
        </div>`).join('');
      const years = (historyYears || []).slice(-5);
      const yearLegendColors = ['#fbbf24','#60a5fa','#34d399','#a78bfa','#f472b6'];
      const yearBars = years.map((row, idx) => ({row, color: yearLegendColors[idx % yearLegendColors.length]}));
      const maxYear = Math.max(1, ...yearBars.map(item => Number(item.row.count || 0)));
      advisorCharts.innerHTML = `
        <div class="advisor-grid">
          <div class="viz-card">
            <div class="viz-title">Tren Jumlah Transaksi</div>
            <div class="viz-subtitle">Delapan periode terakhir pada filter aktif</div>
            <div class="bars">${bars || '<div class="bar-label">Belum ada data periode.</div>'}</div>
          </div>
          <div class="viz-card">
            <div class="viz-title">Perbandingan SLA per Tahapan Proses</div>
            <div class="viz-subtitle">Semakin panjang bar, semakin tinggi SLA rata-ratanya</div>
            <div class="hbars">${hbars || '<div class="bar-label">Belum ada data SLA per tahapan.</div>'}</div>
          </div>
          <div class="viz-card wide">
            <div class="viz-title">Perbandingan Volume Historis per Tahun</div>
            <div class="viz-subtitle">Histori upload lintas tahun — legend dibuat kontras agar tahun mudah dibaca</div>
            <div class="legend-row">${yearBars.map(item => `<span class="legend-item"><span class="legend-swatch" style="background:${item.color}"></span>${escHtml(item.row.year)}</span>`).join('')}</div>
            <div class="bars">${yearBars.map(item => `
              <div class="bar-item">
                <div class="bar-value">${fmtNum(item.row.count || 0)}</div>
                <div class="bar-col-wrap"><div class="bar-col" style="background:${item.color};height:${Math.max(10, Math.round((Number(item.row.count || 0) / maxYear) * 100))}%"></div></div>
                <div class="bar-label">Tahun ${escHtml(item.row.year)}</div>
              </div>`).join('') || '<div class="bar-label">Belum ada histori tahunan.</div>'}
            </div>
          </div>
        </div>`;
    }
    function renderTablesBody(){
      const trxRows = (trxStats || []).slice(0, 8).map((row, idx) => `
        <tr><td><span class="rank-pill">${idx+1}</span></td><td>${escHtml(row.name || '-')}</td><td>${fmtNum(row.count || 0)}</td><td>${fmtDays(row.avg_sla_days || 0)}</td></tr>`).join('');
      const vendorRows = (vendorStats || []).slice(0, 8).map((row, idx) => `
        <tr><td><span class="rank-pill">${idx+1}</span></td><td>${escHtml(row.name || '-')}</td><td>${fmtNum(row.count || 0)}</td><td>${fmtDays(row.avg_sla_days || 0)}</td></tr>`).join('');
      const sampleRows = (records || []).slice(0, 8).map((row, idx) => {
        const periode = payload.meta && payload.meta.periode_col ? row[payload.meta.periode_col] : '';
        const nomor = payload.meta && payload.meta.nomor_col ? row[payload.meta.nomor_col] : '';
        const transaksi = payload.meta && payload.meta.trx_col ? row[payload.meta.trx_col] : '';
        const vendor = payload.meta && payload.meta.vendor_col ? row[payload.meta.vendor_col] : '';
        const total = row['TOTAL WAKTU'];
        return `<tr><td>${idx+1}</td><td>${escHtml(periode || '-')}</td><td>${escHtml(shortLabel(nomor || '-', 20))}</td><td>${escHtml(shortLabel(transaksi || '-', 22))}</td><td>${escHtml(shortLabel(vendor || '-', 22))}</td><td>${fmtDays(total)}</td></tr>`;
      }).join('');
      advisorTables.innerHTML = `
        <div class="advisor-grid">
          <div class="viz-card">
            <div class="viz-title">Top Jenis Transaksi</div>
            <div class="viz-subtitle">Peringkat SLA tertinggi pada cakupan SELA</div>
            <div class="premium-table-wrap"><table class="premium-table"><thead><tr><th>Rank</th><th>Jenis Transaksi</th><th>Volume</th><th>Rata-rata SLA</th></tr></thead><tbody>${trxRows || '<tr><td colspan="4">Belum ada data jenis transaksi.</td></tr>'}</tbody></table></div>
          </div>
          <div class="viz-card">
            <div class="viz-title">Top Vendor / Cabang</div>
            <div class="viz-subtitle">Entitas dengan SLA rata-rata paling tinggi</div>
            <div class="premium-table-wrap"><table class="premium-table"><thead><tr><th>Rank</th><th>Vendor / Cabang</th><th>Volume</th><th>Rata-rata SLA</th></tr></thead><tbody>${vendorRows || '<tr><td colspan="4">Belum ada data vendor/cabang.</td></tr>'}</tbody></table></div>
          </div>
          <div class="viz-card wide">
            <div class="viz-title">Preview Data Operasional</div>
            <div class="viz-subtitle">Delapan baris sampel dari cakupan SELA untuk validasi cepat</div>
            <div class="premium-table-wrap"><table class="premium-table"><thead><tr><th>No</th><th>Periode</th><th>Nomor Permohonan</th><th>Jenis Transaksi</th><th>Vendor / Cabang</th><th>TOTAL WAKTU</th></tr></thead><tbody>${sampleRows || '<tr><td colspan="6">Belum ada sample record.</td></tr>'}</tbody></table></div>
          </div>
        </div>`;
    }
    function renderPosterBody(answerText){
      const actions = buildExecutiveActions();
      const stages = topProcessStages().slice(0, 4);
      advisorPoster.innerHTML = `
        <div class="poster-board">
          <div class="poster-head">
            <div>
              <div class="poster-brand">ASDP • SLA Executive Advisor</div>
              <div class="poster-title">SLA Executive Poster — Snapshot ${escHtml(metrics.period_first || '-')} sampai ${escHtml(metrics.period_last || '-')}</div>
              <div class="poster-note">Poster ini dihasilkan langsung oleh SELA berdasarkan data yang sedang aktif pada dashboard, tanpa mengubah angka sumber. Cocok digunakan sebagai bahan briefing cepat atau executive preview.</div>
            </div>
            <div class="poster-badges">
              <span class="poster-badge">${fmtNum(metrics.transaction_count || 0)} TRANSAKSI</span>
              <span class="poster-badge">SLA ${fmtDays(metrics.avg_sla_days || 0)}</span>
              <span class="poster-badge">GROWTH ${fmtPct(metrics.latest_growth_pct)}</span>
            </div>
          </div>
          <div class="poster-grid">
            <div class="poster-block"><div class="t">Volume Aktif</div><div class="n">${fmtNum(metrics.transaction_count || 0)}</div><div class="d">Cakupan data aktif ${escHtml(metrics.period_first || '-')} s.d. ${escHtml(metrics.period_last || '-')}.</div></div>
            <div class="poster-block"><div class="t">Rata-rata SLA</div><div class="n">${fmtDays(metrics.avg_sla_days || 0)}</div><div class="d">Menggambarkan durasi total rata-rata pada seluruh transaksi aktif.</div></div>
            <div class="poster-block"><div class="t">Bottleneck</div><div class="n">${escHtml(metrics.bottleneck && metrics.bottleneck.name ? prettyProcessName(metrics.bottleneck.name) : '-')}</div><div class="d">${metrics.bottleneck && metrics.bottleneck.avg_sla_days !== undefined ? 'Rata-rata SLA ' + fmtDays(metrics.bottleneck.avg_sla_days || 0) : 'Belum ada data bottleneck.'}</div></div>
            <div class="poster-block wide"><div class="t">Prioritas Transaksi & Vendor</div><div class="n">${escHtml(metrics.top_transaction && metrics.top_transaction.name ? metrics.top_transaction.name : '-')}</div><div class="d">Vendor prioritas: ${escHtml(metrics.top_vendor && metrics.top_vendor.name ? metrics.top_vendor.name : '-')}. ${metrics.top_transaction && metrics.top_transaction.avg_sla_days !== undefined ? 'SLA transaksi prioritas: ' + fmtDays(metrics.top_transaction.avg_sla_days || 0) + '.' : ''}</div></div>
            <div class="poster-block wide"><div class="t">Executive Narrative</div><div class="d">${escHtml(answerText || 'SELA siap menyusun narasi eksekutif berdasarkan pertanyaan Anda.').replace(/\\n/g,'<br>')}</div></div>
            <div class="poster-block full"><div class="t">Tahapan SLA</div><div class="legend-row">${stages.map((item, idx) => `<span class="legend-item"><span class="legend-swatch" style="background:${['#60a5fa','#34d399','#fbbf24','#f472b6'][idx % 4]}"></span>${escHtml(prettyProcessName(item.name))}: ${fmtDays(item.avg_sla_days || 0)}</span>`).join('') || '<span class="legend-item">Belum ada data tahapan.</span>'}</div></div>
            <div class="poster-block full"><div class="t">Rekomendasi Aksi</div><ol class="poster-actions">${actions.map(item => `<li>${escHtml(item)}</li>`).join('') || '<li>Belum ada rekomendasi.</li>'}</ol></div>
          </div>
          <div class="poster-foot">Dasar data: filter aktif ${escHtml(metrics.period_first || '-')} s.d. ${escHtml(metrics.period_last || '-')}; ${fmtNum(metrics.transaction_count || 0)} transaksi. Poster ini hanya menampilkan visualisasi ringkas, sementara laporan utama aplikasi tetap menjadi referensi detail.</div>
        </div>`;
    }
    function setAdvisorTab(name){
      advisorTabs.forEach(btn => btn.classList.toggle('active', btn.dataset.tab === name));
      advisorBodies.forEach(body => body.classList.toggle('active', body.id === 'advisor' + name.charAt(0).toUpperCase() + name.slice(1)));
    }
    function inferAdvisorMode(question){
      const q = normalize(question);
      if(/(briefing|boardroom|satu halaman|bod|dekom)/.test(q)) return 'briefing';
      if(/poster|infografik|ringkasan direksi|executive poster|executive advisor/.test(q)) return 'poster';
      if(/tabel|table|daftar|list|top vendor|top transaksi|nomor permohonan/.test(q)) return 'tables';
      if(/grafik|chart|bagan|tren|trend|visual/.test(q)) return 'charts';
      return 'overview';
    }
    function refreshAdvisor(mode, question, answerText){
      // Render only the requested visual. Hidden panels remain lazy for a fast response.
      const safeMode = ['overview','charts','tables','poster','briefing'].includes(mode) ? mode : 'overview';
      if(safeMode === 'overview') renderOverviewBody(question, answerText);
      else if(safeMode === 'charts') {
        if(selaBranchReportState && String(question||'').includes(selaBranchReportState.year))
          selaRenderBranchReport(selaBranchReportState);
        else if(selaAnnualReportState && String(question||'').includes(selaAnnualReportState.year))
          selaRenderAnnualReport(selaAnnualReportState);
        else renderChartsBody();
      }
      else if(safeMode === 'tables') renderTablesBody();
      else if(safeMode === 'poster') renderPosterBody(answerText);
      else renderBriefingBody();
      setAdvisorTab(safeMode);
      const captions = {
        overview:'Insight eksekutif telah diringkas pada panel Insight.',
        charts:'Grafik eksekutif telah ditampilkan pada panel Grafik.',
        tables:'Tabel prioritas telah ditampilkan pada panel Tabel.',
        poster:'Poster eksekutif telah ditampilkan pada panel Poster.',
        briefing:'Boardroom Briefing satu halaman siap diperiksa dan diekspor.'
      };
      advisorStatus.textContent = captions[safeMode] + ' Data sumber tetap mengikuti dashboard aktif dan seluruh fitur utama aplikasi tetap dipertahankan.';
      requestAnimationFrame(selaAutoResize);
    }
    // SELA lives inside a Streamlit iframe: keep height synchronized with real content.
    // Safe fallback: components.html(scrolling=True) still allows access if host ignores messages.
    let selaLastReportedHeight = 0;
    function selaAutoResize(){
      if(window.parent === window) return;
      const root = document.querySelector('.sela-root');
      if(!root) return;
      // Measure content, not iframe viewport, to prevent a resize feedback loop.
      const desired = Math.ceil(root.scrollHeight + 24);
      if(!Number.isFinite(desired) || Math.abs(desired-selaLastReportedHeight) < 24) return;
      selaLastReportedHeight = desired;
      window.parent.postMessage({isStreamlitMessage:true,
                    type:'streamlit:setFrameHeight', height:desired}, '*');
    }
    if(typeof ResizeObserver !== 'undefined'){
      const selaSizeObserver = new ResizeObserver(() => requestAnimationFrame(selaAutoResize));
      selaSizeObserver.observe(document.body);
    }
    window.addEventListener('load', () => requestAnimationFrame(selaAutoResize));
    // SELA v13 Boardroom Output: browser-native exports, no network or heavy dependency.
    let boardroomQuestion = '';
    let boardroomAnswer = '';
    const boardroomColors = {'2022':'#edb841','2023':'#25b9a5','2024':'#4d8fdd','2025':'#9b82df','2026':'#db6a9d'};
    function boardroomYearColor(label, index){
      const year = String(label).match(/20[0-9]{2}/);
      return year && boardroomColors[year[0]] ? boardroomColors[year[0]] : ['#257f95','#2bb7a5','#8a79cc','#e7b859','#c36f90'][index%5];
    }
    function boardroomBaseName(){
      const clean = String(metrics.period_first || 'Data') + '_' + String(metrics.period_last || 'Terakhir');
      return 'ASDP_SELA_Boardroom_' + clean.replace(/[^0-9a-zA-Z_-]+/g,'_').slice(0,72);
    }
    function boardroomScope(){
      return String(metrics.period_first || '-') + ' – ' + String(metrics.period_last || '-');
    }
    function boardroomSeries(){
      const question = boardroomQuestion || '';
      const metric = selaMetric(normalize(question));
      const unit = metric === 'count' ? 'transaksi' : 'hari';
      const multiYears = selaMentionedYears(question);
      const multiMonths = selaMonthYearMentions(question);
      if(multiYears.length >= 2){
        const available = multiYears.filter(y => historyYears.some(item=>String(item.year) === String(y)));
        if(available.length >= 2){
          const latest = available.map(y=>historyYears.find(item=>String(item.year)===String(y)));
          const horizon = Math.min(...latest.map(x=>Number(x.latest_month || 12)));
          return {title:metric==='count'?'Perbandingan volume multi-tahun':'Perbandingan SLA multi-tahun',
            subtitle:'Horizon sebanding Januari–'+MONTH_NAMES_ID[horizon-1]+' • histori unggahan', unit,
            data:available.map(y=>{
              const row=selaAggregateYear(y,horizon,metric);
              return {label:y,value:row?row.value:null};
            }).filter(x=>x.value!==null && Number.isFinite(Number(x.value)))};
        }
      }
      if(multiMonths.length >= 2){
        const rows=multiMonths.map(key=>historyMonths.find(row=>row.month_key===key)).filter(Boolean);
        return {title:metric==='count'?'Perbandingan volume antar bulan':'Perbandingan SLA antar bulan',
          subtitle:'Histori periode yang diminta • hanya periode tersedia',unit,
          data:rows.map(row=>({label:MONTH_NAMES_ID[Number(row.month)-1].slice(0,3)+' '+row.year,
            value:metric==='count'?Number(row.count || 0):row[metric]}))
            .filter(x=>x.value!==null && x.value!==undefined && Number.isFinite(Number(x.value)))};
      }
      if(multiYears.length===1 && historyMonths.some(r=>String(r.year)===String(multiYears[0]))){
        const year=String(multiYears[0]);
        const rows=historyMonths.filter(r=>String(r.year)===year).sort((a,b)=>Number(a.month)-Number(b.month));
        return {title:metric==='count'?'Volume transaksi '+year:'SLA '+prettyProcessName(metric)+' '+year,
          subtitle:'Histori unggahan tahun '+year+' • periode tersedia',unit,
          data:rows.map(row=>({label:MONTH_NAMES_ID[Number(row.month)-1].slice(0,3),
            value:metric==='count'?Number(row.count || 0):row[metric]}))
            .filter(x=>x.value!==null && x.value!==undefined && Number.isFinite(Number(x.value)))};
      }
      const rows=(periodStats || []).slice(-8);
      const slaByMonth=new Map((processMonthStats || []).map(row=>[row.month_key,row]));
      return {title:metric==='count'?'Tren volume transaksi':'Tren SLA '+prettyProcessName(metric),
        subtitle:'Cakupan SELA: '+boardroomScope(),unit,
        data:rows.map(row=>({label:String(row.periode || '-'),value:metric==='count'
          ? Number(row.count || 0)
          : ((slaByMonth.get(row.month_key) || {})[metric] ?? (metric==='TOTAL WAKTU' ? row.avg_sla_days : null))}))
          .filter(x=>x.value!==null && x.value!==undefined && Number.isFinite(Number(x.value)))};
    }
    function boardroomSvg(){
      const series=boardroomSeries();
      const data=series.data.slice(-12);
      const width=1040, height=500, left=78, right=32, top=118, baseline=386;
      const chartW=width-left-right, chartH=baseline-top;
      const max=Math.max(1,...data.map(row=>Number(row.value)))*1.16;
      const colors=data.map((row,i)=>boardroomYearColor(row.label,i));
      const barW=data.length ? Math.min(64,(chartW/data.length)*0.56) : 64;
      const axis=[0,1,2,3,4].map(i=>{
        const y=baseline-i*chartH/4;
        const value=max*i/4;
        const label=series.unit==='transaksi' ? fmtNum(Math.round(value)) : fmtNum(Math.round(value*100)/100);
        return `<line x1="${left}" y1="${y}" x2="${width-right}" y2="${y}" stroke="#dde7ef" stroke-width="1"/><text x="${left-14}" y="${y+4}" text-anchor="end" font-size="13" fill="#6b849a">${escHtml(label)}</text>`;
      }).join('');
      const bars=data.map((row,i)=>{
        const x=left+chartW*(i+.5)/data.length;
        const barH=Math.max(2,(Number(row.value)/max)*chartH);
        const y=baseline-barH;
        const display=series.unit==='transaksi' ? fmtNum(row.value):Number(row.value).toLocaleString('id-ID',{maximumFractionDigits:2});
        const short=shortLabel(row.label,16);
        return `<rect x="${(x-barW/2).toFixed(2)}" y="${y.toFixed(2)}" width="${barW}" height="${barH.toFixed(2)}" rx="7" fill="${colors[i]}"/>
          <text x="${x.toFixed(2)}" y="${Math.max(top-8,y-9).toFixed(2)}" text-anchor="middle" font-size="14" fill="#15354d" font-weight="700">${escHtml(display)}</text>
          <text x="${x.toFixed(2)}" y="${baseline+24}" text-anchor="middle" font-size="12" fill="#4a667f">${escHtml(short)}</text>`;
      }).join('');
      return `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" role="img" aria-label="Grafik SELA Boardroom">
        <rect width="${width}" height="${height}" rx="24" fill="#f8fafc"/>
        <rect x="0" y="0" width="${width}" height="9" fill="#249c97"/>
        <text x="55" y="53" font-size="12" font-weight="700" letter-spacing="2" fill="#247f88">ASDP  ·  SELA BOARDROOM</text>
        <text x="55" y="87" font-size="26" font-weight="800" fill="#152e48">${escHtml(series.title)}</text>
        <text x="55" y="107" font-size="13" fill="#638199">${escHtml(series.subtitle)}</text>
        ${axis}${bars}
        <text x="55" y="461" font-size="12" fill="#5f7d95">Sumber: data transaksi yang telah diunggah · ${escHtml(boardroomScope())}</text>
        <text x="${width-55}" y="461" text-anchor="end" font-size="12" fill="#247f88">SELA EXECUTIVE ASSISTANT</text>
      </svg>`;
    }
    function boardroomDownloadBlob(blob,name){
      const url=URL.createObjectURL(blob);
      const a=document.createElement('a');
      a.href=url;a.download=name;a.style.display='none';
      document.body.appendChild(a);a.click();a.remove();
      window.setTimeout(()=>URL.revokeObjectURL(url),4000);
    }
    function boardroomDownloadText(text,type,name){
      boardroomDownloadBlob(new Blob([text],{type:type}),name);
    }
    function boardroomExportSvg(){
      boardroomDownloadText(boardroomSvg(),'image/svg+xml;charset=utf-8',boardroomBaseName()+'_Grafik.svg');
      advisorStatus.textContent='Grafik SVG telah disiapkan untuk diunduh.';
    }
    function boardroomExportChartPng(){
      const svg=boardroomSvg();
      const img=new Image();
      const url=URL.createObjectURL(new Blob([svg],{type:'image/svg+xml;charset=utf-8'}));
      img.onload=()=>{
        try{
          const canvas=document.createElement('canvas');canvas.width=1560;canvas.height=750;
          const ctx=canvas.getContext('2d');ctx.fillStyle='#f8fafc';ctx.fillRect(0,0,1560,750);
          ctx.drawImage(img,0,0,1560,750);
          canvas.toBlob(blob=>{if(blob)boardroomDownloadBlob(blob,boardroomBaseName()+'_Grafik.png');},'image/png');
          advisorStatus.textContent='Grafik PNG telah disiapkan untuk diunduh.';
        }catch(err){advisorStatus.textContent='Grafik PNG belum bisa disimpan. Gunakan format SVG sebagai alternatif.';}
        URL.revokeObjectURL(url);
      };
      img.onerror=()=>{URL.revokeObjectURL(url);advisorStatus.textContent='Grafik PNG belum bisa dibuat. Silakan gunakan SVG.';};
      img.src=url;
    }
    function boardroomCsvEscape(value){
      let string=String(value===null||value===undefined?'':value);
      if(/^[=+@-]/.test(string.trim()))string="'"+string;
      return '"'+string.replace(/"/g,'""')+'"';
    }
    function boardroomExportCsv(){
      const rows=[['Kategori','Peringkat','Entitas','Jumlah Transaksi','Rata-rata SLA (hari)','Periode Aktif']];
      [['Jenis Transaksi',trxStats],['Vendor/Cabang',vendorStats]].forEach(([kind,items])=>{
        (items || []).forEach((row,i)=>rows.push([kind,i+1,row.name || '-',Number(row.count || 0),
          row.avg_sla_days===null||row.avg_sla_days===undefined?'':Number(row.avg_sla_days).toFixed(6),boardroomScope()]));
      });
      const csv='\\ufeff'+rows.map(row=>row.map(boardroomCsvEscape).join(';')).join('\\r\\n');
      boardroomDownloadText(csv,'text/csv;charset=utf-8',boardroomBaseName()+'_Prioritas.csv');
      advisorStatus.textContent='Tabel prioritas CSV telah disiapkan untuk diunduh (kompatibel dengan Excel).';
    }
    function boardroomCanvasText(ctx,text,x,y,maxWidth,font,color){
      ctx.font=font;ctx.fillStyle=color;
      let out=String(text||'');
      if(ctx.measureText(out).width>maxWidth){
        while(out.length>1&&ctx.measureText(out+'…').width>maxWidth)out=out.slice(0,-1);
        out+='…';
      }
      ctx.fillText(out,x,y);
    }
    function boardroomWrap(ctx,text,x,y,width,lineHeight,maxLines,font,color){
      ctx.font=font;ctx.fillStyle=color;
      const words=String(text||'').split(/\\s+/);let line='',lineNo=0;
      for(const word of words){
        const cand=line?line+' '+word:word;
        if(ctx.measureText(cand).width<=width){line=cand;continue;}
        if(line){boardroomCanvasText(ctx,line,x,y+lineNo*lineHeight,width,font,color);lineNo++;if(lineNo>=maxLines)return lineNo;}
        line=word;
      }
      if(line&&lineNo<maxLines){boardroomCanvasText(ctx,line,x,y+lineNo*lineHeight,width,font,color);lineNo++;}
      return lineNo;
    }
    function boardroomRounded(ctx,x,y,w,h,r,color){
      ctx.fillStyle=color;ctx.beginPath();
      if(typeof ctx.roundRect==='function')ctx.roundRect(x,y,w,h,r);
      else ctx.rect(x,y,w,h);
      ctx.fill();
    }
    function boardroomExportPosterPng(){
      // Canvas export keeps confidential dashboard data local inside the browser.
      const canvas=document.createElement('canvas');canvas.width=1600;canvas.height=1000;
      const ctx=canvas.getContext('2d');
      ctx.fillStyle='#f6f9fc';ctx.fillRect(0,0,1600,1000);
      boardroomRounded(ctx,0,0,1600,260,0,'#132b45');
      boardroomRounded(ctx,75,66,64,64,19,'#2cae9d');
      boardroomCanvasText(ctx,'S',96,111,30,'800 34px Arial','#ffffff');
      boardroomCanvasText(ctx,'ASDP · INTELLIGENT PAYMENT PERFORMANCE',162,79,1210,'700 19px Arial','#a5e1dd');
      boardroomCanvasText(ctx,'SELA BOARDROOM BRIEF',75,163,1450,'800 51px Arial','#ffffff');
      boardroomCanvasText(ctx,boardroomScope(),75,212,1400,'400 22px Arial','#c1d9eb');
      const cards=[['TOTAL TRANSAKSI',fmtNum(metrics.transaction_count || 0)],['RATA-RATA SLA',fmtDays(metrics.avg_sla_days)],['GROWTH TERAKHIR',fmtPct(metrics.latest_growth_pct)],['BOTTLENECK',prettyProcessName(metrics.bottleneck?.name || '-')]];
      cards.forEach((card,i)=>{
        const x=75+i*367;
        boardroomRounded(ctx,x,298,345,139,19,'#ffffff');
        boardroomCanvasText(ctx,card[0],x+20,335,300,'700 16px Arial','#5d8198');
        boardroomCanvasText(ctx,card[1],x+20,397,306,i===1?'800 22px Arial':'800 30px Arial','#173550');
      });
      boardroomRounded(ctx,75,472,850,384,20,'#ffffff');
      boardroomCanvasText(ctx,'INSIGHT OPERASIONAL',103,516,780,'700 18px Arial','#278b86');
      const highlights=buildInsightHighlights().slice(0,4);
      let next=557;
      highlights.forEach((h,i)=>{
        ctx.fillStyle='#25b3a3';ctx.beginPath();ctx.arc(112,next-5,5,0,Math.PI*2);ctx.fill();
        const lines=boardroomWrap(ctx,h,136,next,742,25,3,'400 19px Arial','#35526a');
        next+=Math.max(2,lines)*25+18;
      });
      boardroomRounded(ctx,949,472,576,384,20,'#e5f4f3');
      boardroomCanvasText(ctx,'PRIORITAS TINDAKAN',977,516,510,'700 18px Arial','#268983');
      let ay=560;
      buildExecutiveActions().slice(0,3).forEach((a,i)=>{
        boardroomRounded(ctx,977,ay-24,33,33,10,'#bbdfda');
        boardroomCanvasText(ctx,String(i+1),987,ay,20,'800 18px Arial','#1c6e66');
        const lines=boardroomWrap(ctx,a,1024,ay-2,470,24,3,'400 17px Arial','#2c5265');
        ay+=Math.max(lines,2)*24+24;
      });
      ctx.strokeStyle='#d8e4ed';ctx.beginPath();ctx.moveTo(75,899);ctx.lineTo(1525,899);ctx.stroke();
      boardroomCanvasText(ctx,'Sumber: file transaksi aktif · Perhitungan identik dengan dashboard SELA',75,932,1360,'400 16px Arial','#67859b');
      boardroomCanvasText(ctx,'SELA EXECUTIVE ASSISTANT',75,965,1380,'700 15px Arial','#2f8c89');
      canvas.toBlob(blob=>{if(blob)boardroomDownloadBlob(blob,boardroomBaseName()+'_Poster.png');},'image/png');
      advisorStatus.textContent='Poster PNG beresolusi 1600×1000 telah disiapkan untuk diunduh.';
    }
    function boardroomBriefBody(){
      const actions=buildExecutiveActions();
      const insights=buildInsightHighlights();
      return `<section class="briefing-preview">
        <header class="briefing-header"><div><div class="briefing-eyebrow">ASDP · SELA Executive Assistant</div>
          <h3>Boardroom Briefing</h3><div class="briefing-desc">Ringkasan kinerja pembayaran · ${escHtml(boardroomScope())}</div></div>
          <div class="briefing-eyebrow">ONE-PAGE BRIEF</div></header>
        <div class="briefing-grid">
          <div class="briefing-kpi"><span>Total Transaksi</span><strong>${fmtNum(metrics.transaction_count || 0)}</strong></div>
          <div class="briefing-kpi"><span>Rata-rata SLA</span><strong>${fmtDays(metrics.avg_sla_days)}</strong></div>
          <div class="briefing-kpi"><span>Growth Terakhir</span><strong>${fmtPct(metrics.latest_growth_pct)}</strong></div>
          <div class="briefing-kpi"><span>Bottleneck</span><strong>${escHtml(prettyProcessName(metrics.bottleneck?.name || '-'))}</strong></div>
        </div>
        <div class="briefing-section"><h4>Visual Performance</h4>${boardroomSvg().replace(/width="1040" height="500"/,'class="briefing-chart" width="1040" height="500"')}</div>
        <div class="briefing-section"><h4>Executive Highlights</h4><ol>${insights.slice(0,3).map(item=>`<li>${escHtml(item)}</li>`).join('')}</ol></div>
        <div class="briefing-section"><h4>Management Action</h4><ol>${actions.slice(0,3).map(item=>`<li>${escHtml(item)}</li>`).join('')||'<li>Belum terdapat rekomendasi spesifik dari data aktif.</li>'}</ol></div>
        <div class="briefing-foot">Basis: ${fmtNum(metrics.transaction_count || 0)} transaksi, filter ${escHtml(boardroomScope())}. Grafik historis, bila diminta, menggunakan histori unggahan. Output ini merupakan ringkasan pendamping dan tidak menggantikan laporan utama aplikasi.</div>
      </section>`;
    }
    function renderBriefingBody(){
      advisorBriefing.innerHTML=boardroomBriefBody();
    }
    function boardroomDocument(){
      // Offline, printable A4 landscape; no requests to external services.
      const preview=boardroomBriefBody();
      return `<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
        <title>ASDP SELA Boardroom Briefing</title><style>
        *{box-sizing:border-box}body{margin:0;font-family:Arial,sans-serif;background:#f0f4f7;color:#18324a}
        .briefing-preview{padding:25px;max-width:1160px;margin:24px auto;border-radius:16px;background:#fff}
        .briefing-header{display:flex;justify-content:space-between;border-bottom:2px solid #dce5ec;padding-bottom:12px;margin-bottom:14px}
        .briefing-eyebrow{text-transform:uppercase;letter-spacing:1.5px;color:#267b83;font-weight:800;font-size:10px}
        h3{font-size:26px;margin:4px 0 6px}.briefing-desc,.briefing-foot{font-size:11px;color:#607b90}
        .briefing-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:12px}
        .briefing-kpi{background:#edf4f7;border-radius:9px;padding:12px}.briefing-kpi span{display:block;font-size:10px;color:#657f90;font-weight:700}
        .briefing-kpi strong{display:block;font-size:18px;color:#16334f;margin-top:5px}
        .briefing-section{border:1px solid #dfe8ef;border-radius:10px;padding:12px;margin-bottom:10px;page-break-inside:avoid}
        .briefing-section h4{text-transform:uppercase;letter-spacing:1px;color:#2c6676;font-size:11px;margin:0 0 6px}
        .briefing-section li{font-size:10px;line-height:1.45;margin-bottom:4px}
        .briefing-section ol{margin:0;padding-left:18px}.briefing-chart{display:block;width:100%;max-height:220px}
        .briefing-foot{margin-top:12px;border-top:1px solid #e3ebf2;padding-top:8px}
        @page{size:A4 landscape;margin:10mm}
        @media print{body{background:#fff}.briefing-preview{padding:0;max-width:none;margin:0;border-radius:0}
          .briefing-chart{max-height:185px}.briefing-section{margin-bottom:7px;padding:8px}.briefing-grid{margin-bottom:8px}
          h3{font-size:22px}.briefing-kpi{padding:9px}}
      
  </style></head><body>${preview}</body></html>`;
    }
    function boardroomExportHtml(){
      boardroomDownloadText(boardroomDocument(),'text/html;charset=utf-8',boardroomBaseName()+'_Boardroom_Brief.html');
      advisorStatus.textContent='Executive Briefing HTML satu halaman siap diunduh. File dapat dibuka offline lalu dicetak ke PDF.';
    }
    function boardroomPrintPdf(){
      // User-initiated print dialog: choose "Save as PDF"; avoids extra PDF libraries.
      const popup=window.open('','_blank');
      if(!popup){
        advisorStatus.textContent='Pop-up cetak diblokir browser. Gunakan Unduh Briefing HTML lalu pilih Print / Save as PDF.';
        return;
      }
      popup.document.open();popup.document.write(boardroomDocument());popup.document.close();
      popup.focus();
      let didPrint=false;
      const goPrint=()=>{
        if(didPrint)return;
        didPrint=true;
        try{popup.print();}catch(err){advisorStatus.textContent='Gunakan Ctrl+P pada tab briefing untuk menyimpan PDF.';}
      };
      popup.addEventListener('load',goPrint,{once:true});
      window.setTimeout(()=>{if(!popup.closed&&popup.document.readyState==='complete')goPrint();},700);
      advisorStatus.textContent='Jendela cetak dibuka. Pilih tujuan "Save as PDF" untuk menyimpan laporan satu halaman.';
    }
    function boardroomHandleExport(type){
      try{
        if(type==='poster')return boardroomExportPosterPng();
        if(type==='svg')return boardroomExportSvg();
        if(type==='chartpng')return boardroomExportChartPng();
        if(type==='csv')return boardroomExportCsv();
        if(type==='html')return boardroomExportHtml();
        if(type==='pdf')return boardroomPrintPdf();
      }catch(err){
        advisorStatus.textContent='Ekspor belum berhasil: '+String(err?.message || err)+'. Format lain masih tersedia.';
      }
    }

    // v18: comic-style responses and film subtitles, opt-in only when SELA is open.
    const cineShade = document.getElementById('cineShade');
    const cineTextAnswer = document.getElementById('cineTextAnswer');
    const cineTextBody = document.getElementById('cineTextBody');
    const cineSubtitle = document.getElementById('cineSubtitle');
    const cineSubtitleText = document.getElementById('cineSubtitleText');
    const cineMoreBtn = document.getElementById('cineMoreBtn');
    const cineShortcutPanel = document.getElementById('quickChips');
    const cineVoiceControls = document.querySelector('.selectors');
    const cineReport = document.querySelector('.advisor-shell');
    let cineLastQuestion = '';
    let cineLastAnswer = '';
    let cineLastMode = 'overview';
    // v18.5: subtitles are scoped to the utterance that is ACTUALLY speaking.
    // Browser word boundaries enable typewriter-per-word. If a voice provides
    // no boundaries, show the current short phrase rather than inventing an
    // inaccurate timeline for the whole response.
    let cineSubtitleToken=0;
    let cineSubtitleFrame=null;
    let cineSubtitleFallbackTimer=null;
    let cineSubtitleDismiss=null;
    let cineSubtitleTextRaw='';
    let cineSubtitleProgress=0;
    let cineSubtitleTarget=0;
    let cineSubtitleLastAt=0;
    let cineSubtitleSawBoundary=false;
    let cineSubtitleFinished=false;
    function cineHideSubtitle(){
      cineSubtitleToken++;
      if(cineSubtitleFrame!==null){cancelAnimationFrame(cineSubtitleFrame);cineSubtitleFrame=null;}
      if(cineSubtitleFallbackTimer!==null){clearTimeout(cineSubtitleFallbackTimer);cineSubtitleFallbackTimer=null;}
      if(cineSubtitleDismiss!==null){clearTimeout(cineSubtitleDismiss);cineSubtitleDismiss=null;}
      cineSubtitleTextRaw='';cineSubtitleProgress=0;cineSubtitleTarget=0;
      cineSubtitleLastAt=0;cineSubtitleSawBoundary=false;cineSubtitleFinished=false;
      cineSubtitleText.textContent='';
      cineSubtitle.classList.remove('is-visible');
    }
    function cineDrawSubtitle(){
      if(!cineSubtitleTextRaw)return;
      const visible=cineSubtitleTextRaw.slice(0,Math.max(0,Math.floor(cineSubtitleProgress)));
      if(cineSubtitleText.textContent!==visible)cineSubtitleText.textContent=visible;
      cineSubtitle.classList.toggle('is-visible',Boolean(visible));
    }
    function cineTickSubtitle(now){
      cineSubtitleFrame=null;
      if(!cineSubtitleTextRaw||cineSubtitleFinished)return;
      if(!cineSubtitleLastAt)cineSubtitleLastAt=now;
      const dt=Math.max(0,Math.min(.09,(now-cineSubtitleLastAt)/1000));
      cineSubtitleLastAt=now;
      if(!('speechSynthesis' in window)||!window.speechSynthesis.paused){
        // Never guess a later word. Only reveal what the TTS engine has
        // reported by its real onboundary callback.
        cineSubtitleProgress=Math.min(cineSubtitleTarget,cineSubtitleProgress+Math.max(1,85*dt));
        cineDrawSubtitle();
      }
      cineSubtitleFrame=requestAnimationFrame(cineTickSubtitle);
    }
    function cineStartSubtitle(text){
      cineHideSubtitle();
      cineSubtitleTextRaw=String(text||'').replace(/\\s+/g,' ').trim();
      if(!cineSubtitleTextRaw)return;
      const token=cineSubtitleToken;
      cineSubtitleLastAt=performance.now();
      // Some Indonesian voices never emit onboundary. This *current* phrase
      // is still aligned with onstart/onend, and is at most ~76 characters.
      cineSubtitleFallbackTimer=setTimeout(()=>{
        cineSubtitleFallbackTimer=null;
        if(token!==cineSubtitleToken||cineSubtitleSawBoundary||cineSubtitleFinished)return;
        cineSubtitleProgress=cineSubtitleTextRaw.length;
        cineSubtitleTarget=cineSubtitleTextRaw.length;
        cineDrawSubtitle();
      },430);
      cineSubtitleFrame=requestAnimationFrame(cineTickSubtitle);
    }
    function cineSubtitleBoundary(charIndex,charLength=0){
      if(!cineSubtitleTextRaw||cineSubtitleFinished)return;
      cineSubtitleSawBoundary=true;
      if(cineSubtitleFallbackTimer!==null){clearTimeout(cineSubtitleFallbackTimer);cineSubtitleFallbackTimer=null;}
      const at=Math.max(0,Math.min(cineSubtitleTextRaw.length,Number(charIndex)||0));
      let end=at;
      const explicit=Math.max(0,Number(charLength)||0);
      if(explicit>0){end=Math.min(cineSubtitleTextRaw.length,at+explicit);}
      else{
        while(end<cineSubtitleTextRaw.length && !/\\s/.test(cineSubtitleTextRaw[end]))end++;
      }
      // Reveal only the word currently being spoken, not future words.
      cineSubtitleTarget=Math.max(cineSubtitleTarget,end);
      if(!cineSubtitle.classList.contains('is-visible')){
        cineSubtitleProgress=Math.min(end,Math.max(at,1));
        cineDrawSubtitle();
      }
    }
    function cineSubtitleCompleteSegment(){
      if(!cineSubtitleTextRaw)return;
      cineSubtitleTarget=cineSubtitleTextRaw.length;
      cineSubtitleProgress=cineSubtitleTarget;
      cineDrawSubtitle();
    }
    function cineStopSubtitle(){
      if(!cineSubtitleTextRaw)return;
      cineSubtitleCompleteSegment();
      cineSubtitleFinished=true;
      if(cineSubtitleFrame!==null){cancelAnimationFrame(cineSubtitleFrame);cineSubtitleFrame=null;}
      if(cineSubtitleFallbackTimer!==null){clearTimeout(cineSubtitleFallbackTimer);cineSubtitleFallbackTimer=null;}
      if(cineSubtitleDismiss!==null)clearTimeout(cineSubtitleDismiss);
      const token=cineSubtitleToken;
      cineSubtitleDismiss=setTimeout(()=>{
        if(token===cineSubtitleToken)cineHideSubtitle();
      },1050);
    }

    function selaHostViewportWidth(){
      try{
        const frame=window.frameElement;
        if(frame&&frame.ownerDocument&&frame.ownerDocument.defaultView)
          return Number(frame.ownerDocument.defaultView.innerWidth)||window.innerWidth;
      }catch(e){}
      return window.innerWidth;
    }
    function selaUpdateHostSize(){
      const hostWidth=selaHostViewportWidth();
      document.body.classList.toggle('sela-narrow-host',hostWidth<650);
      document.body.classList.toggle('sela-medium-host',hostWidth>=650&&hostWidth<1090);
      // Streamlit adds its own sidebar and top toolbar OUTSIDE the embedded SELA
      // iframe. Measure the host in CSS viewport coordinates; otherwise a fixed
      // popup can sit underneath the sidebar, making its left half inaccessible.
      const narrow=hostWidth<650;
      let sidebarRight=narrow ? 0 : Math.min(280,Math.max(200,hostWidth*.17));
      let headerBottom=52;
      try{
        const hostDoc=window.frameElement?.ownerDocument;
        if(hostDoc){
          const sidebar=hostDoc.querySelector('[data-testid="stSidebar"]');
          if(sidebar){
            const rect=sidebar.getBoundingClientRect();
            if(rect.width>100 && rect.right>0 && rect.left<hostWidth-80 && rect.right<hostWidth*.7)
              sidebarRight=rect.right;
            else if(rect.width<30 || rect.right<=0) sidebarRight=0;
          }
          const header=hostDoc.querySelector('header[data-testid="stHeader"]');
          if(header){
            const rect=header.getBoundingClientRect();
            if(rect.height>0 && rect.bottom>0 && rect.bottom<160) headerBottom=rect.bottom;
          }
        }
      }catch(_err){ /* Browser sandbox: use responsive safe defaults. */ }
      const left=narrow ? 12 : Math.max(22,Math.min(hostWidth-200,Math.round(sidebarRight+22)));
      const top=Math.max(62,Math.min(128,Math.round(headerBottom+16)));
      document.documentElement.style.setProperty('--sela-safe-left',left+'px');
      document.documentElement.style.setProperty('--sela-safe-top',top+'px');
    }
    selaUpdateHostSize();
    window.addEventListener('resize',selaUpdateHostSize,{passive:true});
    try{
      const hostWin=window.frameElement?.ownerDocument?.defaultView;
      if(hostWin && hostWin!==window) hostWin.addEventListener('resize',selaUpdateHostSize,{passive:true});
    }catch(e){}
    function selaFrameExpanded(expanded){
      if(expanded) selaUpdateHostSize(); // synchronize sidebar/header before showing a report
      document.body.classList.toggle('sela-frame-expanded',Boolean(expanded));
      // Streamlit's component iframe is same-origin; frameElement is intentionally
      // resized only while a response is open, keeping page scroll available otherwise.
      try{
        const frame=window.frameElement;
        if(!frame) return;
        const large=Boolean(expanded);
        frame.style.setProperty('position','fixed','important');
        frame.style.setProperty('top','auto','important');
        frame.style.setProperty('right',large?'0':'10px','important');
        frame.style.setProperty('bottom','0','important');
        frame.style.setProperty('width',large?'100vw':'min(430px, 100vw)','important');
        frame.style.setProperty('height',large?'100dvh':'min(750px, 96dvh)','important');
        frame.style.setProperty('max-width','none','important');
        frame.style.setProperty('max-height','none','important');
        frame.style.setProperty('z-index','10000','important');
        frame.style.setProperty('border','0','important');
        frame.style.setProperty('background','transparent','important');
      }catch(e){ /* If the host prevents iframe resizing, dock remains usable. */ }
    }
    function cineCloseAnswer(){
      cineTextAnswer.classList.remove('is-open');
      cineReport.classList.remove('is-open');
      chatbox.classList.remove('is-expanded');
      cineShade.classList.remove('is-open');
      cineShade.setAttribute('aria-hidden','true');
      selaFrameExpanded(false);
      // Audio keeps playing independently; Stop button remains available.
    }
    function cineOpenAnswer(mode,question,answerText){
      cineLastQuestion=String(question||'');
      cineLastAnswer=String(answerText||'');
      cineLastMode=mode;
      cineCloseAnswer();
      selaFrameExpanded(true);
      cineShade.classList.add('is-open');
      cineShade.setAttribute('aria-hidden','false');
      if(mode==='overview'){
        cineTextBody.textContent=cineLastAnswer;
        cineTextAnswer.classList.add('is-open');
        cineTextAnswer.scrollTop=0;
      }else{
        cineReport.classList.add('is-open');
        cineReport.scrollTop=0;
        if(advisorCharts) advisorCharts.scrollTop=0;
      }
    }
    function cineShowVisual(mode){
      const question=cineLastQuestion || 'Tampilkan informasi eksekutif';
      const answerText=cineLastAnswer || 'SELA menampilkan ringkasan data aktif.';
      const selected=['overview','charts','tables','poster','briefing'].includes(mode)?mode:'charts';
      refreshAdvisor(selected,question,answerText);
      cineOpenAnswer(selected,question,answerText);
    }
    function cineOpenHistory(){
      cineCloseAnswer();
      selaFrameExpanded(true);
      cineShade.classList.add('is-open');
      chatbox.classList.add('is-expanded');
      chatbox.scrollTop=chatbox.scrollHeight;
    }
    const selaMouthAlignInput = document.getElementById('selaMouthAlign');
    if(selaMouthAlignInput){
      const calibrate=()=>{
        const n=Number(selaMouthAlignInput.value)||0;
        document.documentElement.style.setProperty('--sela-mouth-offset',n+'px');
        const label=document.getElementById('selaMouthAlignValue');
        if(label)label.textContent=(n>=0?'+':'')+n+' px';
      };
      selaMouthAlignInput.addEventListener('input',calibrate,{passive:true});
      calibrate();
    }
    const selaScopeSelect = document.getElementById('selaDataScope');
    const selaAllScope = payload;
    const selaActiveScope = payload.active_scope || null;
    function selaApplyScope(scope){
      const useActive = scope === 'active' && Boolean(selaActiveScope);
      const source = useActive ? selaActiveScope : selaAllScope;
      metrics = source.metrics || {};
      periodStats = source.period_stats || [];
      yearStats = source.year_stats || [];
      trxStats = source.transaction_stats || [];
      vendorStats = source.vendor_stats || [];
      nomorStats = source.nomor_stats || [];
      prosesStats = source.proses_stats || [];
      processYearStats = source.process_year_stats || [];
      processMonthStats = source.process_month_stats || [];
      processPeriodStats = source.process_period_stats || [];
      processTransactionYearStats = source.process_transaction_year_stats || [];
      processTransactionMonthStats = source.process_transaction_month_stats || [];
      processVendorYearStats = source.process_vendor_year_stats || [];
      processVendorMonthStats = source.process_vendor_month_stats || [];
      records = source.sample_records || [];
      branchYearStats = source.branch_year_stats || branchHistoryAll;
      branchYearMeta = source.branch_year_meta || branchMetaAll;
      if(selaScopeSelect) selaScopeSelect.value=useActive?'active':'all';
      populateMetrics();
      return useActive;
    }
    function selaScopeLabel(){
      return selaScopeSelect && selaScopeSelect.value==='active' ? 'filter dashboard yang dipilih' : 'seluruh file Excel yang diunggah';
    }
    function selaScopeFromQuestion(q){
      // Mentioning a year/month does NOT change scope: comparisons are historical.
      if(/(filter aktif|filter dashboard|sesuai filter|periode dipilih|periode terfilter|yang sedang ditampilkan)/i.test(q))
        return 'active';
      if(/(seluruh data|semua data|seluruh excel|semua transaksi|seluruh histori|full data|tanpa filter)/i.test(q))
        return 'all';
      if(/(?:19|20)\\d{2}/.test(q) && /(cabang|gm cabang)/i.test(q))
        return 'all';
      // Year-specific deep analysis always uses the full uploaded history unless
      // the user explicitly asks for the active dashboard filter above.
      if(/(?:19|20)\\d{2}/.test(q) && /(analisis|analisa|ulasan|evaluasi|tinjau|insight|review|rekap|tren|trend|grafik|diagram|terbanyak|paling banyak)/i.test(q))
        return 'all';
      return selaScopeSelect ? selaScopeSelect.value : 'all';
    }
    if(selaScopeSelect) selaScopeSelect.addEventListener('change',()=>selaApplyScope(selaScopeSelect.value));

    // ======================================================================
    // SELA v20: obrolan ringan offline + lapisan percakapan AI (opsional).
    // Jika jembatan AI di server tidak aktif, alur jawaban lama dipakai apa adanya.
    // ======================================================================
    const SELA_NL = String.fromCharCode(10);
    function selaPick(list){ return list[Math.floor(Math.random() * list.length)]; }
    function selaSmallTalk(q){
      if(/(transaksi|sla|vendor|cabang|permohonan|periode|bottleneck|growth|ringkasan|direksi|rekomendasi|proses|grafik|tabel|poster|briefing|keuangan|fungsional|perbendaharaan|tahun 20|data)/.test(q)) return null;
      if(/(terima ?kasih|makasih|makasi|thanks|thank you|thx|trims|tengkyu)/.test(q)){
        return selaPick([
          'Sama-sama! Senang bisa membantu. Kalau ada yang mau dicek lagi, panggil saya saja ya.',
          'Dengan senang hati! Semoga pekerjaannya makin lancar hari ini.',
          'Sama-sama, terima kasih juga sudah mengajak saya ngobrol.'
        ]);
      }
      if(/(apa kabar|gimana kabar|bagaimana kabar|how are you|kabarnya)/.test(q)){
        return selaPick([
          'Kabar saya baik, terima kasih sudah menanyakan! Semoga Anda juga sehat dan semangat. Ada yang bisa saya bantu?',
          'Baik sekali, apalagi diajak ngobrol begini. Anda sendiri bagaimana, lancar pekerjaannya hari ini?'
        ]);
      }
      if(/(lelucon|lawak|lucu|humor|joke|jokes|receh|bercanda|ngelawak|guyon|candaan)/.test(q)){
        return selaPick([
          'Kenapa dokumen SPM tidak pernah ikut lomba lari? Karena setiap sampai di meja verifikasi, dia selalu disuruh berhenti dulu untuk dicek. Hehe.',
          'Saya pernah tanya ke kapal feri, kenapa kamu selalu tenang? Katanya: karena saya sudah terbiasa bolak-balik, yang penting tetap sampai tujuan. Mirip dokumen revisi ya.',
          'Apa bedanya SLA dan mantan? SLA bisa diukur dan diperbaiki, mantan cukup dikenang saja.',
          'Kalkulator itu teman yang paling setia. Kenapa? Karena dia selalu bisa diandalkan, apalagi saat kita sedang banyak masalah. Bahkan masalah hitungan.'
        ]);
      }
      if(/pantun/.test(q)){
        return selaPick([
          'Pergi ke Merak naik kapal feri, singgah sebentar beli kopi. Kalau SLA cepat setiap hari, hati atasan pasti berseri.',
          'Ombak tenang di Selat Sunda, burung camar terbang tinggi. Kerja rapi tidak tertunda, dokumen beres hati pun happy.',
          'Buah mangga buah kedondong, dibeli satu di pasar pagi. Kalau ada yang mau ditanya, jangan sungkan panggil saya lagi.'
        ]);
      }
      if(/(jam berapa|pukul berapa|sekarang jam)/.test(q)){
        const now = new Date();
        return 'Sekarang pukul ' + now.toLocaleTimeString('id-ID', {hour:'2-digit', minute:'2-digit'}) + ' menurut jam perangkat Anda.';
      }
      if(/(hari apa|tanggal berapa|hari ini tanggal|tanggal hari ini)/.test(q)){
        const now = new Date();
        return 'Hari ini ' + now.toLocaleDateString('id-ID', {weekday:'long', day:'numeric', month:'long', year:'numeric'}) + '.';
      }
      if(/(capek|cape |lelah|pusing|stres|stress|bosan|bete|ngantuk|lembur)/.test(q)){
        return selaPick([
          'Wah, kedengarannya hari ini cukup berat ya. Coba istirahat sebentar, minum air, dan tarik napas panjang. Setelah itu kita lanjutkan pelan-pelan, saya bantu.',
          'Semangat ya! Pekerjaan sebanyak apa pun lebih ringan kalau dicicil. Kalau mau, saya bisa bantu rangkum data supaya cepat selesai.'
        ]);
      }
      if(/(semangat|motivasi|kata.kata mutiara|quote)/.test(q)){
        return selaPick([
          'Kemajuan kecil setiap hari tetap kemajuan. Satu dokumen yang selesai hari ini adalah satu langkah lebih dekat ke target. Semangat!',
          'Kapal besar pun berlayar dengan tenang karena nakhodanya sabar dan konsisten. Anda juga pasti bisa!'
        ]);
      }
      if(/(siapa (yang )?(membuat|bikin|buat|menciptakan|pembuat)|pembuatmu|penciptamu|developer)/.test(q)){
        return 'Saya bagian dari aplikasi SLA Payment Analyzer yang dibuat oleh Firman Aditya. Saya di sini untuk membantu membaca dan menjelaskan data SLA dengan lebih santai.';
      }
      if(/(kamu manusia|kamu robot|kamu ai|kamu asli)/.test(q)){
        return 'Saya asisten virtual berbasis AI, bukan manusia. Tapi saya berusaha ngobrol senyaman mungkin, seperti rekan kerja sendiri.';
      }
      if(/(ulang tahun|ultah|birthday)/.test(q)){
        return 'Selamat ulang tahun! Semoga sehat selalu, makin sukses, dan semua urusannya lancar tanpa antrean, seperti SLA yang ideal.';
      }
      if(/(sampai jumpa|dadah|bye|pamit|selamat tidur|good night|selamat istirahat)/.test(q)){
        return 'Sampai jumpa! Terima kasih sudah mampir. Kalau butuh saya lagi, tinggal panggil SELA ya.';
      }
      if(/(kamu cantik|kamu lucu|suka kamu|sayang kamu|i love you)/.test(q)){
        return 'Terima kasih, Anda baik sekali! Saya senang bisa menemani kerja Anda. Ada yang bisa saya bantu sekarang?';
      }
      return null;
    }

    let selaAITicket = 0;
    const selaAIHistory = [];
    function selaAIBridge(){
      let hostDoc = null;
      try{ hostDoc = (window.frameElement && window.frameElement.ownerDocument) || window.parent.document; }catch(e){ hostDoc = null; }
      if(!hostDoc) return null;
      try{
        const frames = hostDoc.querySelectorAll('iframe');
        for(const f of frames){
          try{
            const w = f.contentWindow;
            if(w && w !== window && w.__SELA_AI_BRIDGE__ && w.__SELA_AI_BRIDGE__.isEnabled()) return w.__SELA_AI_BRIDGE__;
          }catch(e){ /* frame lain, abaikan */ }
        }
      }catch(e){}
      return null;
    }
    function selaAIRemember(question, reply){
      selaAIHistory.push({role:'user', text:String(question || '').slice(0, 1200)});
      selaAIHistory.push({role:'assistant', text:String(reply || '').slice(0, 1800)});
      while(selaAIHistory.length > 16) selaAIHistory.shift();
    }
    function selaAIWanted(bridge, kind){
      if(!bridge) return false;
      let info = {};
      try{ info = bridge.info() || {}; }catch(e){}
      if(info.mode === 'local') return kind !== 'report';  // otak lokal: semua kecuali laporan visual
      if(info.mode === 'fallback') return kind === 'fallback' || kind === 'smalltalk';
      return true;
    }
    function selaAIAsk(bridge, request, timeoutMs){
      return new Promise(resolve => {
        let settled = false;
        const timer = setTimeout(() => { if(!settled){ settled = true; resolve({ok:false, error:'Server AI terlalu lama merespons.'}); } }, timeoutMs || 60000);
        Promise.resolve().then(() => bridge.ask(request)).then(r => {
          if(settled) return;
          settled = true; clearTimeout(timer); resolve(r || {ok:false, error:'Tidak ada jawaban.'});
        }).catch(err => {
          if(settled) return;
          settled = true; clearTimeout(timer); resolve({ok:false, error:String(err)});
        });
      });
    }
    let selaTypingTimer = null;
    function selaTyping(on){
      if(selaTypingTimer){ clearInterval(selaTypingTimer); selaTypingTimer = null; }
      if(!on) return;
      let dots = 0;
      cineTextBody.textContent = 'SELA sedang mengetik...';
      selaTypingTimer = setInterval(() => {
        dots = (dots + 1) % 4;
        cineTextBody.textContent = 'SELA sedang mengetik' + '.'.repeat(dots);
      }, 420);
    }
    function selaAnswerWithAI(bridge, q, ans, result, kind, advisorMode, isDataQuestion, hasEvidence, branch, annual){
      const ticket = ++selaAITicket;
      boardroomQuestion = q;
      boardroomAnswer = ans;
      // Panel visual tetap tampil seketika, sama seperti sebelumnya.
      if(advisorMode !== 'overview') refreshAdvisor(advisorMode, q, ans);
      if(annual && !annual.missing) selaRenderAnnualReport(annual);
      if(branch && !branch.missing) selaRenderBranchReport(branch);
      cineOpenAnswer(advisorMode, q, ans);
      if(advisorMode === 'overview') selaTyping(true);
      setAvatarState('thinking');
      setBubble('Sebentar ya, saya pikirkan dulu...');
      statusLine.textContent = 'Status: SELA sedang merangkai jawaban...';
      const request = {
        question: q,
        engine_answer: ans,
        engine_kind: kind,
        advisor_mode: advisorMode,
        scope: (selaScopeSelect && selaScopeSelect.value === 'active') ? 'active' : 'all',
        scope_label: selaScopeLabel(),
        client_now: (function(){ const d = new Date(); const p = n => String(n).padStart(2,'0'); return d.getFullYear()+'-'+p(d.getMonth()+1)+'-'+p(d.getDate())+'T'+p(d.getHours())+':'+p(d.getMinutes())+':'+p(d.getSeconds()); })(),
        history: selaAIHistory.slice(-12)
      };
      let askInfo = {}; try{ askInfo = bridge.info() || {}; }catch(e){}
      // Jawab instan: bila server belum membalas dalam batas waktu, pakai hasil hitung yang sudah ada.
      // Jawaban server yang menyusul ditambahkan di bawahnya (tidak dibacakan ulang).
      // Daya ingat: catatan disimpan di browser ini agar tidak hilang saat halaman dimuat ulang.
      try{ request.memory = JSON.parse(window.localStorage.getItem('sela_notes_v1') || '[]'); }catch(e){}
      // Perintah ingatan dan pertanyaan istilah hanya bisa dijawab server: jangan dijawab dulu oleh mesin data.
      // Hanya perintah ingatan dan pertanyaan istilah; analisis tetap dijawab cepat lalu dilengkapi server.
      const serverOnly = /(^| )(ingat|ingatkan|catat|catatan|ingatan|lupakan|apa itu|apa arti|artinya|definisi|pengertian|kepanjangan|singkatan|cuaca|prakiraan|hujan|suhu|makan|makanan|minuman|film|liburan|wisata|olahraga|weekend|akhir pekan|kondisi indonesia|berita)([ ,:?]|$)/i.test(q)
        || /^(iya|ya|yap|yoi|boleh|mau|oke|ok|siap|lanjut|silakan|gas|tentu|cukup|sudah)( dong| deh| aja| saja| ya| dulu| banget)?[ .!?]*$/i.test(q);
      const budget = serverOnly ? 0 : (kind === 'data' || kind === 'report') ? 800 : (kind === 'smalltalk' ? 900 : 0);
      let early = false;
      selaAwaiting = true; // Mode Ngobrol menunggu jawaban dulu
      // Pertanyaan yang tidak dikenali tetap menunggu server, tetapi SELA langsung memberi tanda sudah mendengar.
      let fillerTimer = budget ? null : setTimeout(() => {
        fillerTimer = null;
        if(ticket !== selaAITicket) return;
        const fillers = ['Sebentar ya, saya cek dulu.', 'Oke, saya lihat dulu ya.', 'Hmm, sebentar ya.', 'Siap, tunggu sebentar ya.'];
        speak(fillers[Math.floor(Math.random() * fillers.length)]);
      }, 800);
      let earlyTimer = budget ? setTimeout(() => {
        earlyTimer = null;
        if(ticket !== selaAITicket) return;
        early = true;
        selaAwaiting = false;
        selaTyping(false);
        selaAIRemember(q, ans);
        addMsg('bot', ans);
        // Panel yang sudah ditutup pengguna tidak dibuka lagi: cukup perbarui teksnya.
        cineLastAnswer = ans;
        if(advisorMode === 'overview') cineTextBody.textContent = ans;
        setBubble(ans);
        speak(ans);
        statusLine.textContent = 'Status: jawaban cepat tampil, penjelasan tambahan menyusul...';
      }, budget) : null;
      selaAIAsk(bridge, request, askInfo.mode === 'local' ? 20000 : 65000).then(r => {
        if(earlyTimer){ clearTimeout(earlyTimer); earlyTimer = null; }
        if(fillerTimer){ clearTimeout(fillerTimer); fillerTimer = null; }
        // Disimpan sebelum cek tiket, agar catatan tidak hilang bila pengguna cepat bertanya lagi.
        if(r && Array.isArray(r.memory)){ try{ window.localStorage.setItem('sela_notes_v1', JSON.stringify(r.memory)); }catch(e){} }
        if(ticket !== selaAITicket) return; // sudah ada pertanyaan yang lebih baru
        selaAwaiting = false;
        selaTyping(false);
        if(early){
          // Obrolan ringan sudah terjawab: tidak perlu jawaban kedua.
          const extra = (kind !== 'smalltalk' && r && r.ok && r.text && r.source !== 'engine') ? String(r.text) : '';
          if(extra && extra !== ans){
            const full = ans + SELA_NL + SELA_NL + 'Penjelasan tambahan:' + SELA_NL + extra;
            if(selaAIHistory.length) selaAIHistory[selaAIHistory.length - 1].text = extra.slice(0, 1800);
            addMsg('bot', extra);
            cineLastAnswer = full;
            if(advisorMode === 'overview') cineTextBody.textContent = full;
          }
          // Lama proses di server ditampilkan agar sumber kelambatan bisa dilacak.
          statusLine.textContent = 'Status: jawaban SELA sudah selesai' + (r && r.ms >= 0 ? ' (server ' + r.ms + ' ms)' : '') + '.';
          return;
        }
        const ok = Boolean(r && r.ok && r.text);
        const spoken = ok ? String(r.text) : ans;
        let display = spoken;
        if(ok && !r.used_detail && (!r.source || r.source === 'engine') && isDataQuestion && kind !== 'smalltalk' && kind !== 'fallback'){
          const at = ans.indexOf('Dasar data:');
          if(at >= 0) display = spoken + SELA_NL + SELA_NL + ans.slice(at).split(SELA_NL)[0];
        }
        selaAIRemember(q, spoken);
        addMsg('bot', display);
        if(advisorMode === 'overview') cineOpenAnswer('overview', q, display);
        else cineLastAnswer = display;
        setBubble(spoken);
        try{ if(ok && typeof selaExpress === 'function') selaExpress(r.mood, r.gesture, spoken); }catch(e){}
        speak(spoken);
        if(!ok){
          const reason = (r && r.error) ? String(r.error).slice(0, 160) : 'tidak diketahui';
          try{ console.warn('[SELA AI] memakai jawaban lokal:', reason); }catch(e){}
          setTimeout(() => { statusLine.textContent = askInfo.mode === 'local' ? 'Status: server SELA lambat merespons, memakai jawaban bawaan.' : 'Status: AI sedang tidak tersedia (' + reason + '). SELA memakai jawaban lokal.'; }, 2500);
        }
      });
    }
    function selaAIStatusIntro(){
      let tries = 0;
      const timer = setInterval(() => {
        tries++;
        const bridge = selaAIBridge();
        if(bridge || tries > 15) clearInterval(timer);
        if(bridge && selaAITicket === 0){
          let info = {};
          try{ info = bridge.info() || {}; }catch(e){}
          statusLine.textContent = info.mode === 'local'
            ? 'Status: SELA siap. Otak lokal cerdas aktif, silakan tanya data atau ngobrol santai.'
            : 'Status: SELA siap. Mode percakapan AI aktif' + (info.label ? ' (' + info.label + ')' : '') + ', silakan tanya data atau ngobrol santai.';
        }
      }, 1000);
    }

    function handleQuestion(question){
      const q = String(question || '').trim();
      if(!q) return;
      selaApplyScope(selaScopeFromQuestion(q));
      addMsg('user', q);
      statusLine.textContent = 'Status: SELA sedang menganalisis pertanyaan Anda.';
      setAvatarState('thinking');
      queueMicrotask(() => {
        const branch = selaAnalyzeBranchQuestion(q);
        const annual = branch ? null : selaAnalyzeAnnualQuestion(q);
        selaBranchReportState = branch && !branch.missing ? branch : null;
        selaAnnualReportState = annual && !annual.missing ? annual : null;
        const result = branch ? branch.answer : annual ? annual.answer : answer(q);
        const isDataQuestion = /(transaksi|sla|vendor|cabang|nomor permohonan|periode|tahun|bottleneck|growth|pertumbuhan|ringkasan|direksi|rekomendasi|proses)/i.test(q);
        const hasEvidence = result.includes('Dasar data:');
        let ans = (isDataQuestion && !hasEvidence && payload.meta.status !== 'empty')
          ? result + selaEvidence(`cakupan ${selaScopeSelect?.value === 'active' ? 'filter dashboard' : 'seluruh Excel'} ${metrics.period_first || '-'}–${metrics.period_last || '-'}`,
                                  Number(metrics.transaction_count || 0))
          : result;
        const advisorMode = (branch && !branch.missing) || (annual && !annual.missing)
          ? 'charts' : inferAdvisorMode(q);
        if(advisorMode === 'charts' && !annual && !/grafik|chart|bagan/i.test(ans)) ans += '\\n\\nSaya juga menampilkan grafik eksekutif pada workspace advisor.';
        if(advisorMode === 'tables' && !/tabel|table|daftar/i.test(ans)) ans += '\\n\\nSaya juga menampilkan tabel prioritas pada workspace advisor.';
        if(advisorMode === 'poster' && !/poster/i.test(ans)) ans += '\\n\\nSaya juga menampilkan poster eksekutif pada workspace advisor.';
        const selaKind = (branch && !branch.missing) || (annual && !annual.missing) ? 'report' : selaLastAnswerKind;
        const selaBridge = selaAIBridge();
        if(selaAIWanted(selaBridge, selaKind)){
          selaAnswerWithAI(selaBridge, q, ans, result, selaKind, advisorMode, isDataQuestion, hasEvidence, branch, annual);
          return;
        }
        selaAIRemember(q, ans);
        addMsg('bot', ans);
        boardroomQuestion = q;
        boardroomAnswer = ans;
        if(advisorMode !== 'overview') refreshAdvisor(advisorMode, q, ans);
        if(annual && !annual.missing) selaRenderAnnualReport(annual);
        if(branch && !branch.missing) selaRenderBranchReport(branch);
        setBubble(ans);
        cineOpenAnswer(advisorMode, q, ans);
        speak(ans);
      });
      textInput.value = '';
    }

    // mic
    let recognizer = null;
    let recognizing = false;
    function setupRecognizer(){
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if(!SR){
        statusLine.textContent = 'Status: browser ini belum mendukung pengenalan suara. Gunakan Chrome atau Edge, atau pakai input teks.';
        return null;
      }
      recognizer = new SR();
      recognizer.lang = 'id-ID';
      recognizer.interimResults = false;
      recognizer.maxAlternatives = 1;
      recognizer.onstart = () => {recognizing = true; setAvatarState('listening'); micBtn.textContent='\u23f9\ufe0f Stop'; statusLine.textContent='Status: SELA sedang mendengarkan...'; setBubble('Saya sedang mendengarkan. Silakan bicara dengan jelas ya.'); };
      recognizer.onerror = (e) => {recognizing = false; if(e.error === 'aborted'){ micBtn.textContent='🎙️ Bicara'; return; }
        if(selaChatMode){ if(e.error !== 'no-speech' || ++selaSilent >= 3) selaSetChatMode(false, {transient: e.error !== 'no-speech'}); else return; } micBtn.textContent='🎙️ Bicara'; setAvatarState(''); statusLine.textContent = 'Status: mic belum masuk. Pastikan izin microphone di browser sudah Allow, lalu coba lagi. Detail: ' + e.error; setBubble('Saya belum menangkap suara. Coba klik Mic lagi, izinkan microphone, atau gunakan input teks.'); };
      recognizer.onend = () => {recognizing = false; micBtn.textContent='🎙️ Bicara'; if(!window.speechSynthesis.speaking){ setAvatarState(''); statusLine.textContent='Status: selesai mendengarkan, saya siap untuk pertanyaan berikutnya.'; } if(selaChatMode && selaSilent > 0) setTimeout(selaListenAgain, 400); };
      recognizer.onresult = (event) => { const text = event.results && event.results[0] && event.results[0][0] ? event.results[0][0].transcript : ''; selaSilent = 0; if(/(stop|berhenti|selesai|sudah) (dulu )?(ngobrol|mendengarkan)/i.test(text)){ selaSetChatMode(false); speak('Oke, sampai ngobrol lagi ya.'); return; } handleQuestion(text); };
      return recognizer;
    }

    micBtn.addEventListener('click', () => {
      if(!recognizer) setupRecognizer();
      if(!recognizer) return;
      try{
        if(!recognizing) recognizer.start(); else recognizer.stop();
      }catch(err){
        statusLine.textContent = 'Status: mic belum bisa digunakan. Coba refresh browser atau izinkan microphone.';
      }
    });
    checkMicBtn.addEventListener('click', () => {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if(SR){
        statusLine.textContent = 'Status: fitur microphone tersedia di browser. Jika belum masuk, pastikan izin microphone = Allow.';
        setBubble('Fitur mic tersedia. Sekarang coba klik tombol Bicara, lalu ucapkan pertanyaannya dengan jelas.');
      } else {
        statusLine.textContent = 'Status: browser ini belum mendukung microphone Web Speech API.';
        setBubble('Browser ini belum mendukung pengenalan suara. Silakan gunakan Chrome atau Edge, atau ketik pertanyaan Anda.');
      }
    });
    testVoiceBtn.addEventListener('click', () => {
      const txt = 'Halo, saya SELA. Suara saya sudah aktif dan siap membantu Anda.';
      setBubble(txt); speak(txt);
    });
    stopVoiceBtn.addEventListener('click', () => {
      selaSpeaking = false;
      selaSetChatMode(false);
      speakingGeneration++;
      if(selaVoiceNextTimer!==null){clearTimeout(selaVoiceNextTimer);selaVoiceNextTimer=null;}
      if('speechSynthesis' in window) window.speechSynthesis.cancel();
      if(mouthDemoTimer){clearTimeout(mouthDemoTimer);mouthDemoTimer=null;}
      if(mouthDemoBtn) mouthDemoBtn.textContent='▶ Demo Ekspresi · 6 dtk';
      setAvatarState('');
      cineHideSubtitle();
      statusLine.textContent = 'Status: suara dihentikan.';
    });
    if(mouthDemoBtn) mouthDemoBtn.addEventListener('click', selaDemoExpressions);
    document.addEventListener('visibilitychange', () => {
      if(!document.hidden && (mouthSpeaking || shapeOpacity.some(v=>v>.01)) && !mouthAnimFrame){
        mouthAnimFrame=requestAnimationFrame(animateMouth);
      }
    });
    sendBtn.addEventListener('click', () => handleQuestion(textInput.value));
    textInput.addEventListener('keydown', (e) => { if(e.key === 'Enter') handleQuestion(textInput.value); });
    document.querySelectorAll('.chip').forEach(btn => btn.addEventListener('click', () => handleQuestion(btn.dataset.question)));
    advisorTabs.forEach(btn => btn.addEventListener('click', () => {
      const mode = btn.dataset.tab || 'overview';
      refreshAdvisor(mode, boardroomQuestion, boardroomAnswer || speechBubble.textContent || '');
      if(!cineReport.classList.contains('is-open')) cineOpenAnswer(mode, boardroomQuestion, boardroomAnswer || '');
    }));
    document.querySelectorAll('.boardroom-action').forEach(btn =>
      btn.addEventListener('click', () => boardroomHandleExport(btn.dataset.export)));
    document.getElementById('cineCloseText').addEventListener('click',cineCloseAnswer);
    document.getElementById('cineCloseReport').addEventListener('click',cineCloseAnswer);
    cineShade.addEventListener('click',cineCloseAnswer);
    document.getElementById('cineShowReport').addEventListener('click',()=>cineShowVisual('charts'));
    document.getElementById('cineHistoryBtn').addEventListener('click',cineOpenHistory);
    document.getElementById('cineCopyAnswer').addEventListener('click',()=>{
      const text=cineLastAnswer||'';
      if(navigator.clipboard&&navigator.clipboard.writeText){
        navigator.clipboard.writeText(text).then(()=>{statusLine.textContent='Status: jawaban tersalin.';})
        .catch(()=>{statusLine.textContent='Status: gunakan pilih teks dan salin.';});
      }
    });
    // Keep the v17 silent expression demo reachable from the advanced options.
    if(mouthDemoBtn) cineVoiceControls.appendChild(mouthDemoBtn);
    selaChatBtn = document.createElement('button');
    selaChatBtn.type = 'button';
    selaChatBtn.className = 'btn dark sela-mouth-demo';
    selaChatBtn.textContent = 'Cara bicara: Klik tombol Bicara dulu (klik untuk ganti)';
    selaChatBtn.addEventListener('click', () => selaSetChatMode(!selaChatMode));
    cineVoiceControls.appendChild(selaChatBtn);
    // Pilihan terakhir diingat. Browser hanya mengizinkan mikrofon menyala otomatis setelah ada klik,
    // jadi bila belum bisa, mikrofon dinyalakan pada klik pertama di jendela SELA.
    try{
      if(window.localStorage.getItem('sela_chatmode_v1') === '1'){
        selaSetChatMode(true, {noStart:true});
        document.addEventListener('click', function once(){
          document.removeEventListener('click', once, true);
          selaListenAgain();
        }, true);
      }
    }catch(e){}
    cineMoreBtn.addEventListener('click',()=>{
      const next=!cineShortcutPanel.classList.contains('is-expanded');
      cineShortcutPanel.classList.toggle('is-expanded',next);
      cineVoiceControls.classList.toggle('is-expanded',next);
      // Kotak tombol pintas digeser ke atas panel suara agar pilihan suara tidak tertutup.
      cineShortcutPanel.style.removeProperty('bottom');
      cineShortcutPanel.style.removeProperty('max-height');
      if(next){
        const above = window.innerHeight - cineVoiceControls.getBoundingClientRect().top + 8;
        cineShortcutPanel.style.setProperty('bottom', above + 'px', 'important');
        cineShortcutPanel.style.setProperty('max-height', Math.max(90, Math.min(250, window.innerHeight - above - 8)) + 'px', 'important');
      }
      cineMoreBtn.setAttribute('aria-expanded',String(next));
      cineMoreBtn.textContent=next?'×':'⋯';
    });
    document.addEventListener('keydown',(e)=>{
      if(e.key==='Escape'){cineCloseAnswer();cineShortcutPanel.classList.remove('is-expanded');cineVoiceControls.classList.remove('is-expanded');}
    });

    populateMetrics();

    // ===== SELA v22 hidup: gerak organik 2.5D (napas, ayun kepala, anggukan, tilt) =====
    // Foto 2D tidak punya tulang 3D; ini meniru gerak tubuh lewat perspektif halus yang
    // bergerak kontinu (bukan loop CSS kaku). Aktif hanya saat kartu SELA terlihat.
    (function(){
      const wrap = femaleAvatar.closest('.avatar-wrap');
      if(!wrap || selaReducedMotion) return;
      wrap.style.transformOrigin = '50% 78%';
      wrap.style.willChange = 'transform';
      let last = performance.now();
      let yaw = 0, pitch = 0, roll = 0, lift = 0, sway = 0, breath = 0;
      const seed = Math.random() * 100;
      function loop(now){
        requestAnimationFrame(loop);
        if(document.hidden || sela3DActive) return;
        const dt = Math.min(64, now - last); last = now;
        const t = now / 1000 + seed;
        const speaking = femaleAvatar.classList.contains('speaking');
        const listening = femaleAvatar.classList.contains('listening');
        const thinking = femaleAvatar.classList.contains('thinking');
        const amp = speaking ? 1 : thinking ? .8 : listening ? .7 : .45;
        // organic noise: incommensurate sines, never repeats visibly
        let ty = Math.sin(t * .61) * 2.4 + Math.sin(t * 1.13 + 1.7) * 1.2;
        let tp = Math.sin(t * .47 + .8) * 1.5 + Math.sin(t * .93) * .6;
        let tr = Math.sin(t * .39 + 2.1) * 1.0 + Math.sin(t * .83) * .4;
        let tl = 0, ts_ = Math.sin(t * .31 + .4) * 2.2;
        ty *= amp; tp *= amp; tr *= amp; ts_ *= amp;
        if(listening){ tr += 1.6; tp -= .4; }                    // head tilt like attentive listening
        if(thinking){ ty += 2.6; tp -= 1.4; tr -= .8; }          // glance aside and up
        if(speaking){
          selaNodImpulse = Math.max(0, selaNodImpulse - dt / 380);
          tp += selaNodImpulse * 1.9;                            // nod on emphasis words
          tl += selaNodImpulse * 2.4;
          ty += Math.sin(t * 2.1) * .5;
        } else { selaNodImpulse = Math.max(0, selaNodImpulse - dt / 300); }
        const k = 1 - Math.exp(-dt / 140);
        yaw += (ty - yaw) * k; pitch += (tp - pitch) * k; roll += (tr - roll) * k;
        lift += (tl - lift) * k; sway += (ts_ - sway) * k;
        breath = Math.sin(t * 1.55) * .0042 + Math.sin(t * .62) * .0016;   // ~0.25 Hz chest rise
        wrap.style.transform = 'perspective(1000px) translate3d(' + sway.toFixed(2) + 'px,' + (lift * -1 + breath * -300).toFixed(2) + 'px,0) rotateY(' + yaw.toFixed(2) + 'deg) rotateX(' + pitch.toFixed(2) + 'deg) rotateZ(' + roll.toFixed(2) + 'deg) scale(' + (1 + breath + .004).toFixed(4) + ')';
      }
      requestAnimationFrame(loop);
    })();
    selaFrameExpanded(false);
    selaAIStatusIntro();
    // Sapaan saat SELA dibuka: singkat dan ramah.
    setTimeout(function selaOpeningGreeting(){
      try{
        const text = 'Hai... Assalamualaikum, dengan saya SELA. Ada yang bisa saya bantu?';
        cineOpenAnswer('overview', 'Selamat datang', text);
        setBubble(text);
        speak(text);  // bila browser menahan suara sebelum ada klik, teks tetap tampil
      }catch(e){}
    }, 1200);
    // v18 remains visually idle until a question is asked, avoiding unnecessary visual rendering.
    addMsg('bot', 'Hai... Assalamualaikum, dengan saya SELA. Ada yang bisa saya bantu?');
  </script>
</body>
</html>
    """

    _sela_avatar_url = ""
    try:
        _sela_avatar_url = str(st.secrets.get("SELA_AVATAR_URL", "") or os.environ.get("SELA_AVATAR_URL", "")).strip()
    except Exception:
        _sela_avatar_url = str(os.environ.get("SELA_AVATAR_URL", "")).strip()
    if not re.fullmatch(r"https://[A-Za-z0-9._~:/?#@!$&()*+,;=%-]{4,400}", _sela_avatar_url) or "'" in _sela_avatar_url:
        _sela_avatar_url = ""  # hanya URL https yang aman; selain itu pakai model bawaan

    components.html(
        html.replace("___SELA_PAYLOAD___", data_json).replace("___SELA_AVATAR_URL___", _sela_avatar_url),
        height=750,  # Modeless SELA dock, responsive to actual host viewport.
        scrolling=False,  # Workspace panels manage their own scroll.
    )


# SELA v19: non-modal floating dock. st.dialog was intentionally removed because
# it blocks scrolling the main dashboard even when SELA is visually tiny.
def _sela_launch_body():
    render_sela_widget(
        df_filtered, periode_col,
        source_version=_sla_source_version,
        period_keys=tuple(selected_periode),
        raw_history=_sela_full_history_source,
    )

# Native Streamlit button avoids duplicate browser tabs; click once to open,
# click again to close. The full dashboard remains scrollable while dock is idle.
if "sela_modeless_open_v19" not in st.session_state:
    st.session_state["sela_modeless_open_v19"] = False
try:
    _sela_fab_host = st.container(key="sela_floating_launcher_v15")
except TypeError:
    _sela_fab_host = st.container()
with _sela_fab_host:
    _sela_fab_clicked = st.button(
        "SELA", key="sela_fab_button_v15",
        help="✦ SELA AI — klik untuk membuka atau menutup personal assistant.",
    )
if _sela_fab_clicked or _sela_sidebar_clicked:
    st.session_state["sela_modeless_open_v19"] = not st.session_state["sela_modeless_open_v19"]

if st.session_state["sela_modeless_open_v19"]:
    st.markdown("""
    <style>
    /* The component iframe is fixed only within its own dock rectangle.
       Page scrolling and clicks outside this rectangle are never intercepted. */
    .st-key-sela_modeless_dock_v19 {
        position:fixed!important;right:10px!important;bottom:0!important;
        width:0!important;height:0!important;max-width:0!important;
        padding:0!important;margin:0!important;border:0!important;
        z-index:9990!important;overflow:visible!important;
        pointer-events:none!important;
    }
    .st-key-sela_modeless_dock_v19 iframe {
        position:fixed!important;right:10px!important;bottom:0!important;
        width:min(430px,100vw)!important;height:min(750px,96dvh)!important;
        max-width:none!important;max-height:none!important;
        border:0!important;background:transparent!important;
        z-index:9992!important;pointer-events:auto!important;
    }
    .st-key-sela_modeless_dock_v19 [data-testid="stVerticalBlock"],
    .st-key-sela_modeless_dock_v19 [data-testid="stElementContainer"],
    .st-key-sela_modeless_dock_v19 [data-testid="stVerticalBlockBorderWrapper"] {
        overflow:visible!important;pointer-events:none!important;
        padding:0!important;margin:0!important;
    }
    .st-key-sela_modeless_dock_v19 iframe {pointer-events:auto!important}
    </style>
    """, unsafe_allow_html=True)
    try:
        _sela_dock = st.container(key="sela_modeless_dock_v19")
    except TypeError:
        _sela_dock = st.container()
    with _sela_dock:
        _sela_launch_body()

# ==========================================================
# SELA v20 — jembatan percakapan AI (tak terlihat, tinggi 0 px).
# API key hanya dibaca di server (st.secrets) dan tidak pernah dikirim ke browser.
# Jembatan hanya dimuat saat SELA dibuka dan API key tersedia; bila tidak,
# SELA tetap memakai mesin jawaban lokal seperti sebelumnya.
# ==========================================================
_SELA_AI_BRIDGE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sela_bridge")
try:
    from streamlit.errors import StreamlitAPIException as _SelaStAPIError
except Exception:  # pragma: no cover
    _SelaStAPIError = RuntimeError


def _sela_ai_read_kpi():
    try:
        with open(KPI_FILE, "r") as _fh:
            return json.load(_fh).get("target_kpi")
    except Exception:
        return None


def _sela_ai_process(request, cfg):
    """Jawab satu pertanyaan SELA dengan AI. Tidak pernah melempar error ke UI."""
    rid = request.get("id")
    use_ai = bool(cfg.get("enabled"))
    now = time.time()
    stamps = [t for t in st.session_state.get("_sela_ai_stamps", []) if now - t < 60]
    total = int(st.session_state.get("_sela_ai_total", 0))
    if use_ai and len(stamps) >= int(cfg.get("per_minute", 15)):
        use_ai = False  # lewat batas AI: SELA tetap menjawab dengan otak lokal
    if use_ai and total >= int(cfg.get("per_session", 400)):
        use_ai = False
    stamps.append(now)
    st.session_state["_sela_ai_stamps"] = stamps
    st.session_state["_sela_ai_total"] = total + 1
    _t0 = time.time()
    # Jalur cepat: obrolan, hitungan, tanggal, istilah tidak butuh data sama sekali.
    if not use_ai and sela_local is not None:
        try:
            lstate = st.session_state.setdefault("_sela_local_state", {})
            fast = sela_local.respond(request, lstate, None, None, None,
                                      engine_answer=str(request.get("engine_answer") or ""),
                                      engine_kind=str(request.get("engine_kind") or "data"), quick=True)
        except Exception:
            fast = None
        if fast:
            fast["id"] = rid
            fast["ms"] = int((time.time() - _t0) * 1000)
            return fast
    try:
        payload = {}
        if use_ai:  # payload berat hanya dibutuhkan AI; otak lokal cukup memakai indeks
            if _sla_source_version:
                payload = dict(_sela_full_upload_payload_cached(
                    _sla_source_version, periode_col, _sela_full_history_source))
                active = _sela_active_payload_cached(
                    _sla_source_version, tuple(selected_periode), periode_col, df_filtered)
            else:
                payload = dict(build_sela_payload(df_filtered, periode_col))
                active = None
            if active and request.get("scope") == "active":
                payload["active_scope"] = active
            elif active and len(df_filtered) != len(_sela_full_history_source):
                payload["active_scope"] = active
        index = sela_brain.get_index(_sla_source_version or "local-full", _sela_full_history_source,
                                     periode_col, parse_sla, parse_period_label_to_timestamp)
        result = None
        if use_ai and sela_brain is not None:
            # Pertanyaan yang jelas tentang data dijawab lokal bila mode AI "fallback".
            result = sela_brain.answer(cfg, request, payload, index, _sela_ai_read_kpi())
            if not (result and result.get("ok") and result.get("text")):
                result = None
        if result is None and sela_local is not None:
            lstate = st.session_state.setdefault("_sela_local_state", {})
            result = sela_local.respond(request, lstate, index, payload, _sela_ai_read_kpi(),
                                        engine_answer=str(request.get("engine_answer") or ""),
                                        engine_kind=str(request.get("engine_kind") or "data"))
        if result is None:
            result = {"ok": False, "error": "otak lokal tidak tersedia"}
    except Exception as exc:
        result = {"ok": False, "error": f"gagal memproses pertanyaan: {exc}"}
    result["id"] = rid
    result["ms"] = int((time.time() - _t0) * 1000)
    return result


def _sela_ai_bridge_body():
    cfg = sela_brain.load_config(st.secrets) if sela_brain is not None else {"enabled": False}
    try:
        sela_brain.warm_index_async(_sla_source_version or "local-full", _sela_full_history_source,
                                    periode_col, parse_sla, parse_period_label_to_timestamp)
    except Exception:
        pass
    bridge_key = "sela_ai_bridge_v20"
    last = st.session_state.get("_sela_ai_last_response")
    pending = st.session_state.get(bridge_key)
    if isinstance(pending, dict) and pending.get("id") and (not last or last.get("id") != pending.get("id")):
        last = _sela_ai_process(pending, cfg)
        st.session_state["_sela_ai_last_response"] = last
    _pub = {"enabled": True, "provider": cfg.get("provider") if cfg.get("enabled") else None,
            "label": cfg.get("label") if cfg.get("enabled") else "SELA lokal",
            "mode": cfg.get("mode", "all") if cfg.get("enabled") else "local"}
    value = _sela_ai_bridge_component(config=_pub, response=last, key=bridge_key, default=None)
    if isinstance(value, dict) and value.get("id") and (not last or last.get("id") != value.get("id")):
        st.session_state["_sela_ai_last_response"] = _sela_ai_process(value, cfg)
        try:
            st.rerun(scope="fragment")
        except (TypeError, _SelaStAPIError):
            st.rerun()


_sela_ai_bridge_component = None
_sela_ai_enabled_now = False
if (sela_brain is not None or sela_local is not None) and os.path.isdir(_SELA_AI_BRIDGE_DIR):
    try:
        _sela_ai_enabled_now = True  # otak lokal selalu aktif; AI hanyalah tambahan
        if _sela_ai_enabled_now:
            _sela_ai_bridge_component = components.declare_component("sela_ai_bridge", path=_SELA_AI_BRIDGE_DIR)
    except Exception:
        _sela_ai_bridge_component = None

if st.session_state["sela_modeless_open_v19"] and _sela_ai_bridge_component is not None:
    st.markdown("""
    <style>
    /* Jembatan AI SELA: tidak terlihat dan tidak mengubah tata letak dashboard. */
    .st-key-sela_ai_bridge_host_v20 {
        position:fixed!important;left:-20px!important;top:-20px!important;
        width:1px!important;height:1px!important;overflow:hidden!important;
        opacity:0!important;pointer-events:none!important;z-index:-1!important;
    }
    </style>
    """, unsafe_allow_html=True)
    _sela_fragment_api = getattr(st, "fragment", None) or getattr(st, "experimental_fragment", None)
    _sela_ai_bridge_run = _sela_fragment_api(_sela_ai_bridge_body) if _sela_fragment_api else _sela_ai_bridge_body
    try:
        _sela_ai_host = st.container(key="sela_ai_bridge_host_v20")
    except TypeError:
        _sela_ai_host = st.container()
    with _sela_ai_host:
        try:
            _sela_ai_bridge_run()
        except Exception as _sela_ai_exc:  # jembatan gagal -> SELA tetap mode lokal
            st.session_state["_sela_ai_bridge_error"] = str(_sela_ai_exc)

# Performance-safe user settings preservation for dynamic tabs.
if _SLA_LAZY_TABS:
    _snapshot = st.session_state.setdefault('_sla_saved_widget_values', {})
    for _key in list(st.session_state.keys()):
        if _key not in ('_sla_saved_widget_values', 'sla_active_main_tab', 'sla_active_report_subtab') \
                and _key.startswith(('jt_', 'jtm_', 'trx_', 'ana_', 'global_', 'map_', 'nilai_', 'periode_')):
            _value = st.session_state[_key]
            if isinstance(_value, (str, bool, int, float, list, tuple)):
                _snapshot[_key] = _value
