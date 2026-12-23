"""Konfigurasi terpusat aplikasi Tahap 5 (bisa ditimpa lewat environment variable)."""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ONTOLOGY_DIR = PROJECT_ROOT / "ontology"
TBOX_PATH = ONTOLOGY_DIR / "ontology_tbox.ttl"
ABOX_PATH = ONTOLOGY_DIR / "data_abox.ttl"
FRONTEND_DIR = PROJECT_ROOT / "frontend"
QUERIES_DIR = PROJECT_ROOT / "fuseki" / "queries"
CACHE_DIR = PROJECT_ROOT / ".cache"

EX = "http://example.org/konservasi#"


def _load_dotenv(path: Path) -> None:
    """Baca KEY=VALUE dari .env lokal (tanpa dependensi). Environment yang sudah ada menang."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.removeprefix("export ").strip()
        os.environ.setdefault(key, val.strip().strip("'\""))


_load_dotenv(PROJECT_ROOT / ".env")

# --- Triplestore -----------------------------------------------------------
FUSEKI_URL = os.getenv("FUSEKI_URL", "http://localhost:3030").rstrip("/")
ENDPOINT_RAW = os.getenv("FUSEKI_RAW", f"{FUSEKI_URL}/konservasi/sparql")
ENDPOINT_REASONED = os.getenv("FUSEKI_REASONED", f"{FUSEKI_URL}/konservasi_reasoned/sparql")
GSP_RAW = os.getenv("FUSEKI_GSP", f"{FUSEKI_URL}/konservasi/data")
# auto  : pakai Fuseki bila hidup, kalau tidak jatuh ke graf rdflib lokal
# fuseki: wajib Fuseki | local: selalu rdflib lokal (untuk pengembangan/uji)
KG_BACKEND = os.getenv("KG_BACKEND", "auto").lower()
SPARQL_TIMEOUT = int(os.getenv("SPARQL_TIMEOUT", "30"))

# --- SBERT (sama dengan Tahap 2) -----------------------------------------
SBERT_MODEL = os.getenv(
    "SBERT_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)
# Ambang entity linking untuk pertanyaan pengguna. Lebih longgar dari ER_THRESHOLD
# Tahap 2 (0.85) karena dibandingkan per n-gram pertanyaan, bukan istilah NER bersih.
LINK_THRESHOLD = float(os.getenv("LINK_THRESHOLD", "0.72"))
INTENT_THRESHOLD = float(os.getenv("INTENT_THRESHOLD", "0.45"))

# --- LLM opsional (hanya merapikan kalimat; jawaban template tetap acuan) ---
# provider:
#   none          : nonaktif (bawaan), jawaban 100% template dari graf
#   gemini        : Google Gemini lewat endpoint kompatibel OpenAI,
#                   key dari LLM_API_KEY, GEMINI_API_KEY, atau GEMINI_API
#   huggingface   : Hugging Face Inference Providers (router kompatibel OpenAI),
#                   token dari LLM_API_KEY atau HF_TOKEN
#   openai_compat : API kompatibel OpenAI lain (Ollama http://localhost:11434/v1, Groq, LM Studio)
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "none").lower()
# Tanpa LLM_PROVIDER, key Gemini di .env cukup untuk mengaktifkan Gemini.
_GEMINI_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_API") or ""
if LLM_PROVIDER == "none" and "LLM_PROVIDER" not in os.environ and _GEMINI_KEY:
    LLM_PROVIDER = "gemini"
_PRESETS = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "gemini-flash-lite-latest", _GEMINI_KEY),
    "huggingface": ("https://router.huggingface.co/v1", "Qwen/Qwen2.5-72B-Instruct", os.getenv("HF_TOKEN", "")),
}
_PRESETS["hf"] = _PRESETS["huggingface"]
_base, _model, _key = _PRESETS.get(LLM_PROVIDER, ("", "", ""))
LLM_MODEL = os.getenv("LLM_MODEL", _model)
LLM_BASE_URL = os.getenv("LLM_BASE_URL", _base)
LLM_API_KEY = os.getenv("LLM_API_KEY", _key)
# Hanya merapikan kalimat: penalaran model ditekan serendah mungkin agar cepat (~1 detik).
# gemini-flash-lite-latest menerima minimal|low; model Gemini 2.5 menerima none.
LLM_REASONING = os.getenv("LLM_REASONING", "minimal" if LLM_PROVIDER == "gemini" else "")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "30"))
