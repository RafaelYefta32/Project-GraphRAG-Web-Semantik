# Konfigurasi

Semua konfigurasi dibaca di `app/config.py` dari environment variable. File `.env` di root proyek dibaca otomatis saat aplikasi start (format `KUNCI=nilai`, satu per baris, `#` untuk komentar). Environment variable yang sudah di-set di shell selalu menang atas `.env`. Ubah konfigurasi lalu **restart aplikasi**.

`.env` sudah tercantum di `.gitignore` dan `.dockerignore`.

## Knowledge Graph

| Variabel | Bawaan | Fungsi |
|---|---|---|
| `KG_BACKEND` | `auto` | `auto` (Fuseki bila `/$/ping` merespons, selain itu rdflib), `fuseki` (wajib Fuseki), `local` (rdflib + replika R1–R9) |
| `FUSEKI_URL` | `http://localhost:3030` | alamat Fuseki |
| `FUSEKI_RAW` | `{FUSEKI_URL}/konservasi/sparql` | endpoint Tanpa Reasoning |
| `FUSEKI_REASONED` | `{FUSEKI_URL}/konservasi_reasoned/sparql` | endpoint Dengan Reasoning |
| `FUSEKI_GSP` | `{FUSEKI_URL}/konservasi/data` | Graph Store Protocol untuk `load_fuseki` |
| `SPARQL_TIMEOUT` | `30` | detik per kueri SPARQL |

## Pemahaman pertanyaan (SBERT)

| Variabel | Bawaan | Fungsi |
|---|---|---|
| `SBERT_MODEL` | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | model embedding (sama dengan Tahap 2) |
| `LINK_THRESHOLD` | `0.72` | ambang kemiripan entity linking |
| `INTENT_THRESHOLD` | `0.45` | ambang skor intent; di bawahnya pertanyaan ditolak bila tidak ada entitas |

Mengubah ambang memengaruhi hasil evaluasi; jalankan ulang `eval.run_eval` bila diubah.

## LLM (opsional)

Penjelasan lengkap di [03-llm.md](03-llm.md).

| Variabel | Bawaan | Fungsi |
|---|---|---|
| `LLM_PROVIDER` | `none`; otomatis `gemini` bila ada key Gemini | `none`, `gemini`, `huggingface` (`hf`), `openai_compat` |
| `GEMINI_API_KEY` / `GEMINI_API` | – | key Google AI Studio |
| `HF_TOKEN` | – | token Hugging Face (Inference Providers) |
| `LLM_API_KEY` | key provider di atas | menimpa key bawaan provider |
| `LLM_MODEL` | per provider | id model |
| `LLM_BASE_URL` | per provider | base URL API kompatibel OpenAI |
| `LLM_REASONING` | `minimal` untuk Gemini, kosong lainnya | nilai `reasoning_effort` yang dikirim; kosong = tidak dikirim |
| `LLM_TIMEOUT` | `30` | detik; lewat dari ini jawaban template dipakai |

## Container (Dockerfile / deploy/start.sh)

| Variabel | Bawaan | Fungsi |
|---|---|---|
| `PORT` | `7860` | port uvicorn di container |
| `FUSEKI_HEAP` | `2g` | heap Java untuk Fuseki |
| `JAVA_EXTRA_OPTS` | – | opsi Java tambahan |

## Contoh `.env`

```
# LLM Gemini (opsional)
GEMINI_API_KEY=isi-key

# Paksa backend Fuseki (gagal tegas bila Fuseki mati)
KG_BACKEND=fuseki

# Nonaktifkan LLM sementara tanpa menghapus key
# LLM_PROVIDER=none
```
