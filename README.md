---
title: GraphRAG Konservasi Satwa
emoji: 🦏
colorFrom: gray
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
short_description: GraphRAG + Fuseki reasoning untuk satwa terancam punah
---

# GraphRAG Konservasi & Taksonomi Satwa Terancam Punah — Tahap 5

Topik 16 (SDG 14 & 15), IN264 Web Semantik. Aplikasi cerdas di atas Knowledge Graph Tahap 3 dan reasoning Tahap 4:

- **Backend FastAPI** + **SPARQLWrapper** ke Apache Jena Fuseki (endpoint `konservasi` dan `konservasi_reasoned`).
- **GraphRAG / Semantic Search**: entity linking (leksikal `ex:search_terms` + SBERT `paraphrase-multilingual-MiniLM-L12-v2`), klasifikasi intent SBERT, retrieval SPARQL per intent, jawaban template yang hanya memuat fakta graf (opsional dipoles LLM dengan *grounding check*). Pertanyaan di luar KG ditolak.
- **Interactive Knowledge Graph Visualizer** (Vis.js): relasi implisit hasil reasoning digambar putus-putus biru beserta kode aturannya (R1–R9).
- **Executive BI Dashboard** (Chart.js): KPI konservasi, distribusi IUCN, ancaman, kawasan prioritas, komparasi kueri Q1–Q9.
- **Reasoning Toggle Switch**: mengganti endpoint *Tanpa Reasoning* (3.774 triple) ↔ *Dengan Reasoning* (5.864 triple) untuk seluruh modul.
- Pengayaan **Linked Open Data** real-time (Wikidata/DBpedia lewat `owl:sameAs`) dan konsol SPARQL read-only.

## Struktur

```
app/
  main.py            FastAPI (routes /api/*, melayani frontend)
  config.py          konfigurasi lewat environment variable
  kg.py              klien KG: SPARQLWrapper ke Fuseki, atau fallback rdflib lokal
  local_reasoner.py  replika Python aturan R1–R9 (dipakai hanya bila Fuseki tidak aktif)
  dashboard.py       KPI & komparasi Q0–Q9
  enrich.py          federasi Wikidata/DBpedia
  rag/               catalog, embed, linker, intents, handlers, graph, pipeline, llm
frontend/            index.html, style.css, app.js (Vis.js + Chart.js via CDN)
fuseki/              config_fuseki2_reasoning.ttl, konservasi.rules, start_fuseki.ps1, queries/
ontology/            ontology_tbox.ttl, data_abox.ttl (dari Tahap 3)
eval/                questions.json (31 pertanyaan), run_eval.py
```

## Dokumentasi

Dokumentasi lengkap ada di folder [`docs/`](docs/README.md):

- [Menjalankan proyek langkah demi langkah](docs/01-menjalankan.md), termasuk pemecahan masalah
- [Arsitektur dan pipeline GraphRAG](docs/02-arsitektur.md)
- [Fungsi LLM dan grounding check](docs/03-llm.md)
- [Referensi API](docs/04-api.md)
- [Konfigurasi / environment variable](docs/05-konfigurasi.md)

## Demo dari laptop (satu perintah)

Prasyarat sekali saja: `.venv` terpasang (lihat "Menjalankan"), Java 17, dan Fuseki 2.4.1 diekstrak di `..\tools\apache-jena-fuseki-2.4.1` (atau beri `-FusekiHome`). Key Gemini opsional di `.env`.

```powershell
.\start_demo.ps1
```

Skrip ini menyalakan Fuseki dan aplikasi di jendela masing-masing, memuat data bila TDB masih kosong, mencocokkan jumlah triple (3.774 / 5.864), memanaskan cache dashboard, menguji satu pertanyaan (termasuk LLM) dan Linked Open Data, lalu membuka browser. Dari kondisi mati sekitar 1 menit. Hentikan dengan `.\stop_demo.ps1`.

Checklist sebelum maju:

| Kapan | Cek |
|---|---|
| H-1 | Jalankan `start_demo.ps1` sekali di laptop demo; semua baris harus `OK`. |
| H-1 | Coba keenam skenario demo di bawah; catat yang lambat. |
| 15 menit sebelum | Laptop dicas, mode tidur/hemat daya mati, notifikasi mati. |
| 10 menit sebelum | Sambungkan proyektor, lalu jalankan `start_demo.ps1`. Baris `!!` di LLM atau LOD berarti internet bermasalah: demo tetap jalan dengan jawaban template, lewati skenario Banteng atau jelaskan. |
| 5 menit sebelum | Zoom browser 125-150% agar terbaca dari belakang; tutup tab lain; Reasoning ON. |
| Saat demo | Buka "Jejak pipeline" untuk menunjukkan grounding check. |

## Menjalankan

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

### 1. Fuseki (mode utama)

Butuh Apache Jena Fuseki 2.4.1 (`apache-jena-fuseki-2.4.1.zip` dari https://archive.apache.org/dist/jena/binaries/) dan Java (teruji dengan JDK 17). Ekstrak di luar folder proyek, lalu dari root proyek:

```powershell
.\fuseki\start_fuseki.ps1 -FusekiHome "C:\path\ke\apache-jena-fuseki-2.4.1"
```

Muat data sekali (dataset TDB1 kosong pada pemakaian pertama), lalu restart Fuseki supaya InfModel membaca ulang TDB:

```powershell
.venv\Scripts\python.exe -m app.load_fuseki
```

Cek: `SELECT (COUNT(*) AS ?n) {?s ?p ?o}` harus 3.774 di `/konservasi/sparql` dan 5.864 di `/konservasi_reasoned/sparql`. Skrip `load_fuseki` mencetak kedua angka ini.

Catatan Windows + JDK 16 ke atas: bila Fuseki berhenti dengan `Unable to establish loopback connection`, itu karena pipe internal Java memakai AF_UNIX socket di `%TEMP%`. `start_fuseki.ps1` sudah mengarahkannya ke `fuseki/run/udtmp` lewat `-Djdk.net.unixdomain.tmpdir`. Peringatan `Bad IRI` saat start hanya akibat path Windows yang berisi spasi dan tidak memengaruhi hasil.

### 2. Aplikasi

```powershell
.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

Buka http://localhost:8000 (Swagger: http://localhost:8000/docs). Pemuatan model SBERT sekitar 20 detik.

`KG_BACKEND=auto` (bawaan) memakai Fuseki bila `http://localhost:3030/$/ping` merespons. Bila tidak, aplikasi memuat TTL ke rdflib dan menjalankan replika R1–R9 (hasilnya identik: 3.774 → 5.864, +2.090). Badge di kanan atas menunjukkan mode yang aktif.

| Variabel | Bawaan | Fungsi |
|---|---|---|
| `FUSEKI_URL` | `http://localhost:3030` | alamat Fuseki |
| `KG_BACKEND` | `auto` | `auto` / `fuseki` / `local` |
| `LLM_PROVIDER` | `none`; otomatis `gemini` bila ada key Gemini | `gemini`, `huggingface`, atau `openai_compat` untuk memoles jawaban |
| `GEMINI_API_KEY` (atau `GEMINI_API`) | – | API key Google AI Studio; dipakai bila `LLM_PROVIDER=gemini` |
| `HF_TOKEN` | – | token Hugging Face (izin *Make calls to Inference Providers*, butuh kredit/PRO); dipakai bila `LLM_PROVIDER=huggingface` |
| `LLM_MODEL` | `gemini-flash-lite-latest` (gemini), `Qwen/Qwen2.5-72B-Instruct` (huggingface) | id model provider |
| `LLM_REASONING` | `minimal` (gemini) | `reasoning_effort` yang dikirim; rendah agar jawaban ~1 detik |
| `LLM_BASE_URL`, `LLM_API_KEY` | diisi otomatis per provider | untuk `openai_compat`: endpoint lain, mis. Ollama `http://localhost:11434/v1` |
| `LLM_TIMEOUT` | `30` | detik; bila lewat, jawaban template yang dipakai |

Tanpa LLM, jawaban berasal dari template. Bila LLM aktif dan keluarannya memuat angka atau nama entitas yang tidak ada di fakta graf, sistem kembali ke jawaban template.

## Deploy ke Hugging Face Spaces (Docker)

> Catatan: per Desember 2026 SDK Docker di Spaces berbayar untuk akun gratis, jadi demo memakai laptop (lihat atas). Bagian ini disimpan untuk akun yang punya akses Docker.

Vercel tidak bisa menjalankan Fuseki (server Java yang harus hidup terus) dan batas fungsi Python-nya (500 MB) terlalu kecil untuk torch + SBERT. Spaces menjalankan satu container berisi Fuseki 2.4.1, FastAPI, dan SBERT; tier gratis CPU basic (2 vCPU, 16 GB RAM) cukup.

Isi container (`Dockerfile`, `deploy/start.sh`):

1. Build: Python 3.11 + OpenJDK 17, Fuseki 2.4.1 dari archive.apache.org (dicek SHA1), torch versi CPU, dependensi, dan model SBERT (diunduh saat build agar request pertama tidak menunggu).
2. Start: `tdbloader` mengisi TDB1 dari `ontology/*.ttl` **sebelum** Fuseki hidup, jadi `/konservasi_reasoned` langsung menghitung R1–R9 tanpa restart. Fuseki hanya terbuka di dalam container (port 3030); log start menampilkan jumlah triple raw/reasoned (target 3774/5864).
3. FastAPI melayani API dan frontend di port publik 7860 (`KG_BACKEND=fuseki`).

Langkah:

1. Buat Space baru di https://huggingface.co/new-space → SDK **Docker** → template **Blank** → hardware **CPU basic (free)**.
2. Push repo ini ke Space (blok YAML di awal README ini adalah konfigurasi Space):
   ```powershell
   git remote add space https://huggingface.co/spaces/<username>/<nama-space>
   git push space master:main
   ```
   Login memakai access token Hugging Face (role *write*) sebagai password.
3. Tunggu build (±10 menit pertama kali), lalu buka `https://<username>-<nama-space>.hf.space`. Cek di tab **Logs** baris `[start] raw : 3774` dan `[start] reasoned : 5864`.

Variabel opsional (Settings → Variables and secrets):

- `FUSEKI_HEAP` (default `2g`).
- LLM Gemini: tambah **Secret** `GEMINI_API_KEY` berisi API key Google AI Studio. Itu cukup; provider `gemini` aktif otomatis. Jangan simpan key sebagai Variable: Variable terlihat publik.
- Alternatif Hugging Face Inference Providers: Variable `LLM_PROVIDER=huggingface` dan Secret `HF_TOKEN` (akun perlu kredit atau PRO).
- Bila kuota habis, key salah, atau provider lebih lambat dari `LLM_TIMEOUT`, aplikasi otomatis memakai jawaban template.
- Lokal: tulis key di file `.env` (sudah diabaikan git dan Docker), mis. `GEMINI_API_KEY=...`.

Catatan: Space gratis tertidur setelah ±48 jam tanpa pengunjung dan butuh ±1–2 menit untuk bangun; buka beberapa menit sebelum demo. Data TDB dibuat ulang setiap container start (tidak perlu penyimpanan persisten).

Uji container di laptop (butuh Docker Desktop):

```powershell
docker build -t konservasi-graphrag .
docker run --rm -p 7860:7860 konservasi-graphrag
```

## API

| Method | Path | Keterangan |
|---|---|---|
| GET | `/api/health` | status backend KG |
| POST | `/api/ask` | `{question, reasoning}` → jawaban, fakta (eksplisit/implisit + aturan), subgraf bukti |
| GET | `/api/search?q=` | semantic search entitas |
| GET | `/api/graph?entity=&hops=&reasoning=` | subgraf Vis.js (tanpa `entity` = overview 14 satwa) |
| GET | `/api/dashboard?reasoning=` | KPI dan data chart |
| GET | `/api/rules/compare` | Q0–Q9 tanpa vs dengan reasoning |
| GET | `/api/entity/{id}/enrich` | data Wikidata/DBpedia |
| POST | `/api/sparql` | konsol SELECT/ASK read-only |

## Evaluasi

```powershell
.venv\Scripts\python.exe -m eval.run_eval --both
```

Hasil (31 pertanyaan: 25 dalam cakupan, 6 di luar KG; angka identik untuk backend Fuseki 2.4.1 dan backend lokal, kecuali latensi) tersimpan di `eval/results/` (`.json` dan tabel `.md`):

| Metrik | Dengan Reasoning | Tanpa Reasoning |
|---|---|---|
| Ketepatan status (jawab/tolak) | 100% | 100% |
| Akurasi intent | 96% | 96% |
| Entity linking precision / recall | 0,91 / 1,00 | 0,91 / 1,00 |
| Recall kata kunci jawaban | 100% | 78,9% |
| Grounding fakta (diverifikasi ulang via SPARQL) | 100% | 100% |
| Jawaban berhalusinasi | 0 | 0 |
| Penolakan pertanyaan di luar KG | 6/6 | 6/6 |
| Latensi p50 / p95 (Fuseki) | 47 / 66 ms | 36 / 54 ms |
| Latensi p50 / p95 (lokal) | 41 / 57 ms | 34 / 54 ms |

Pada mode Tanpa Reasoning, pertanyaan yang bergantung pada R2–R9 (mis. prioritas mendesak, kawasan prioritas, satwa di sebuah taman nasional) dijawab dengan pemberitahuan bahwa fakta tersebut hanya tersedia bila Reasoning diaktifkan. Kesalahan intent yang tersisa: T25 ("sensitif terhadap perdagangan internasional") diklasifikasikan sebagai ancaman perdagangan ilegal, bukan R8.

## Skenario demo (10 menit)

1. "Apa ancaman badak bercula satu?" → sinonim ditautkan ke `ex:Rhinoceros_sondaicus`, jawaban + tabel fakta + subgraf bukti.
2. "Satwa mana yang menjadi prioritas konservasi mendesak?" dengan toggle OFF lalu ON → 0 hasil vs Badak Jawa & Jalak Bali (R7).
3. Graph Explorer, Taman Nasional Ujung Kulon: edge `hostsTaxon [R3]` dan `PriorityProtectedArea [R6]` muncul saat toggle ON.
4. BI Dashboard: KPI berubah sesuai toggle; chart komparasi Q1–Q9.
5. "Apa status harimau jawa?" → ditolak, disertai saran entitas terdekat.
6. Panel LOD Banteng: status lokal EN vs Wikidata.
