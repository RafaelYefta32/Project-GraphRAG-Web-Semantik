# Fungsi LLM

## Ringkasan

LLM di proyek ini **tidak menjawab pertanyaan** dan **tidak mencari fakta**. Jawaban selalu disusun lebih dulu dari hasil SPARQL ke Knowledge Graph (jawaban template). LLM hanya diminta **menulis ulang jawaban template itu menjadi paragraf yang lebih enak dibaca**, lalu hasilnya diperiksa otomatis (grounding check). Bila pemeriksaan gagal atau LLM tidak bisa dihubungi, pengguna melihat jawaban template.

Akibatnya:

- Aplikasi tetap berfungsi penuh tanpa LLM (`LLM_PROVIDER=none`).
- LLM tidak bisa memasukkan angka atau entitas yang tidak ada di graf ke jawaban yang ditampilkan.
- Evaluasi (`eval/run_eval.py`) selalu memakai jawaban template, jadi metrik laporan tidak bergantung pada LLM.

## Posisi LLM di pipeline

```
pertanyaan
  → entity linking (SBERT)
  → intent (SBERT)
  → SPARQL ke Fuseki ─────────────▶ FAKTA + JAWABAN TEMPLATE      ← sumber kebenaran
  → [opsional] LLM menulis ulang JAWABAN TEMPLATE
  → grounding check ── lolos ──▶ tampilkan versi LLM
                    └─ gagal ──▶ tampilkan JAWABAN TEMPLATE
```

LLM hanya dipanggil untuk jawaban berstatus `answered`. Pertanyaan yang ditolak (`out_of_scope`), `needs_reasoning`, dan `no_facts` tidak pernah dikirim ke LLM.

## Apa yang dikirim ke LLM

File: `app/rag/llm.py`, fungsi `polish()`.

Pesan sistem (ringkas): tulis ulang JAWABAN DRAF menjadi paragraf Bahasa Indonesia; **gunakan hanya** informasi di JAWABAN DRAF dan FAKTA; jangan menambah angka, nama, tahun, atau klaim baru; jangan menghapus peringatan konflik data; pertahankan kode aturan R1–R9.

Pesan pengguna:

```
PERTANYAAN: <pertanyaan asli>

JAWABAN DRAF:
<jawaban template dari graf>

FAKTA:
- Jalak Bali | bertipe | Prioritas Konservasi Mendesak
- ...            (maksimal 80 fakta, dalam bentuk label)
```

Parameter: `temperature: 0`, `max_tokens: 600`, `reasoning_effort` dari `LLM_REASONING` (bawaan `minimal` untuk Gemini supaya cepat), batas waktu `LLM_TIMEOUT` (30 detik). Tidak ada data pengguna lain yang dikirim.

## Grounding check

Fungsi `grounding_check(output, context)` dengan `context` = jawaban template + daftar fakta.

| Pemeriksaan | Aturan | Contoh ditolak |
|---|---|---|
| Angka | Setiap angka di keluaran LLM harus muncul di konteks (pemisah ribuan dinormalkan, jadi "5.864" = "5864") | "tersisa **12** ekor" padahal 12 tidak ada di fakta |
| Entitas | Setiap nama entitas KG (label atau nama ilmiah) yang muncul di keluaran harus termasuk entitas yang ada di konteks | menyebut **Orangutan Tapanuli** pada jawaban tentang Badak Jawa |

Sebuah entitas dianggap ada di konteks bila salah satu namanya (label, nama ilmiah, atau `ex:search_terms` di KG) muncul di konteks. Jadi LLM boleh menulis "Taman Nasional Ujung Kulon" walaupun faktanya berbunyi "TN Ujung Kulon", tetapi tetap tidak boleh memunculkan entitas lain.

Keterbatasan yang perlu disebut di laporan:

- Pemeriksaan hanya menolak **tambahan** informasi. Bila LLM **menghilangkan** sebagian fakta (mis. hanya menyebut 1 dari 5 ancaman), hasilnya tetap lolos.
- Klaim baru tanpa angka atau nama entitas KG (mis. kata sifat yang berlebihan) tidak terdeteksi. `temperature: 0` dan instruksi sistem menekan risiko ini, dan jawaban template asli selalu tersedia di respons API (`template_answer`).

## Hasil yang terlihat di UI

Di tab **Tanya**, buka "Jejak pipeline" di bawah jawaban:

| Teks | Arti | Yang ditampilkan |
|---|---|---|
| (tidak ada keterangan LLM) | LLM nonaktif | jawaban template |
| LLM lolos grounding | LLM menjawab dan lolos pemeriksaan | versi LLM |
| LLM ditolak grounding check, memakai template | LLM menambah angka/entitas di luar fakta | jawaban template |
| LLM tidak tersedia, memakai template | key salah, kuota habis, jaringan putus, atau lewat batas waktu | jawaban template |

Tabel fakta, cap aturan (R1–R9), dan subgraf bukti selalu berasal dari graf, tidak pernah dari LLM.

## Provider

Semua provider dipanggil lewat API yang kompatibel dengan OpenAI (`POST {base_url}/chat/completions`) memakai `httpx`, tanpa SDK tambahan.

| `LLM_PROVIDER` | Base URL bawaan | Model bawaan | Key dibaca dari | Catatan |
|---|---|---|---|---|
| `none` (bawaan bila tidak ada key) | – | – | – | Jawaban template saja |
| `gemini` | `https://generativelanguage.googleapis.com/v1beta/openai` | `gemini-flash-lite-latest` | `LLM_API_KEY`, `GEMINI_API_KEY`, atau `GEMINI_API` | Aktif otomatis bila ada key Gemini dan `LLM_PROVIDER` tidak diisi. Teruji: 0,6–1,2 detik per jawaban. |
| `huggingface` | `https://router.huggingface.co/v1` | `Qwen/Qwen2.5-72B-Instruct` | `LLM_API_KEY` atau `HF_TOKEN` | Butuh kredit Inference Providers atau akun PRO (akun gratis ditolak dengan `402 Payment Required`). |
| `openai_compat` | wajib diisi `LLM_BASE_URL` | wajib diisi `LLM_MODEL` | `LLM_API_KEY` | Ollama (`http://localhost:11434/v1`), LM Studio, Groq, dll. |

Catatan pemilihan model Gemini (diuji Desember 2026): `gemini-2.5-flash` sudah tidak tersedia untuk pengguna baru; `gemini-flash-latest` berjalan tetapi butuh 23–30 detik per jawaban; `gemini-flash-lite-latest` dengan `reasoning_effort: minimal` sekitar 1 detik. Model lain bisa dipakai lewat `LLM_MODEL` tanpa mengubah kode. Bila model menolak nilai `reasoning_effort`, ubah `LLM_REASONING` (mis. `low`, atau `none` untuk Gemini 2.5).

## Mengaktifkan dan menonaktifkan

Aktifkan Gemini: tambahkan ke `.env` lalu restart aplikasi.

```
GEMINI_API_KEY=...
```

Nonaktifkan sementara tanpa menghapus key:

```
LLM_PROVIDER=none
```

Per pertanyaan lewat API: kirim `"use_llm": false` di body `POST /api/ask`.

Cek provider yang aktif: `GET /api/health` → field `llm`.

## Field `llm` pada respons `/api/ask`

```json
"llm": {
  "used": true,
  "provider": "gemini",
  "model": "gemini-flash-lite-latest",
  "grounded": true,
  "violations": [],
  "raw_output": "Berdasarkan aturan R7, terdapat 2 satwa ..."
}
```

| Field | Arti |
|---|---|
| `used` | LLM dipanggil untuk pertanyaan ini |
| `grounded` | keluaran lolos grounding check dan dipakai sebagai `answer` |
| `violations` | daftar pelanggaran, mis. `"angka tidak berdasar: 12"`, `"entitas di luar konteks: Orangutan Tapanuli"` |
| `raw_output` | keluaran LLM apa adanya (ada juga saat ditolak, untuk audit) |
| `error` | pesan galat bila panggilan gagal |

Jawaban template asli selalu ada di field `template_answer`.

## Keamanan key

- Simpan key hanya di `.env` (diabaikan git dan Docker) atau sebagai *Secret* di platform hosting, jangan sebagai variable biasa.
- Key dikirim hanya sebagai header `Authorization: Bearer` ke base URL provider yang dipilih.
- Jangan tempel key ke chat, issue, atau screenshot laporan.
