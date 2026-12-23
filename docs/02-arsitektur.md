# Arsitektur

## Gambaran besar

```
Browser (frontend/)                        FastAPI (app/)                         Apache Jena Fuseki 2.4.1
  Tanya | Graph Explorer |      HTTP        main.py  /api/*                        /konservasi           (raw, 3.774 triple)
  BI Dashboard | SPARQL     ───────────▶    rag/pipeline.py ── SPARQLWrapper ───▶  /konservasi_reasoned  (InfModel + R1-R9,
  Vis.js, Chart.js                          dashboard.py, enrich.py                                       5.864 triple)
        ▲                                        │
        │                                        ├── SBERT (sentence-transformers, lokal)
        │                                        ├── LLM opsional (Gemini / HF / OpenAI-compatible)
        └──────── JSON ──────────────────────────┴── Wikidata & DBpedia (federasi LOD)
```

- **Satu sumber kebenaran:** semua fakta jawaban berasal dari kueri SPARQL ke Fuseki. SBERT hanya dipakai untuk memahami pertanyaan (mencari entitas dan maksud), dan LLM hanya untuk merapikan kalimat.
- **Dua endpoint, satu dataset TDB:** `/konservasi` membaca data apa adanya; `/konservasi_reasoned` membungkus dataset yang sama dengan `GenericRuleReasoner` berisi aturan `fuseki/konservasi.rules`. Reasoning Toggle di UI hanya memilih endpoint mana yang ditanya.

## Pipeline GraphRAG (`POST /api/ask`)

File: `app/rag/pipeline.py`

| # | Tahap | File | Keterangan |
|---|---|---|---|
| 1 | Entity linking | `rag/linker.py`, `rag/catalog.py` | Mencocokkan sebutan di pertanyaan ke 91 entitas KG. Dua cara: leksikal (label, nama ilmiah, `ex:search_terms` seperti "badak bercula satu") dan SBERT (ambang `LINK_THRESHOLD` 0,72). |
| 2 | Klasifikasi intent | `rag/intents.py` | 18 intent (status, ancaman, habitat, regulasi, taksonomi, populasi, rekomendasi, daftar prioritas, dll.). Nama entitas diganti placeholder ("badak jawa" menjadi "satwa itu") lalu dibandingkan dengan contoh kalimat tiap intent lewat SBERT, ditambah bonus kata kunci. |
| 3 | Penolakan dini | `pipeline.py` | Bila tidak ada entitas yang cocok atau skor intent di bawah `INTENT_THRESHOLD` (0,45), sistem menolak (`out_of_scope`) dan menyarankan entitas terdekat. Tidak ada tebakan. |
| 4 | Retrieval SPARQL | `rag/handlers.py`, `kg.py` | Setiap intent punya handler berisi kueri SPARQL ke endpoint raw atau reasoned. Hasilnya daftar fakta (triple) dan teks jawaban template. |
| 5 | Tandai fakta implisit | `pipeline.py`, `handlers.rule_for` | Dalam mode reasoning, setiap fakta dicek ulang ke endpoint raw (`ASK`). Fakta yang hanya ada di endpoint reasoned ditandai `inferred: true` beserta aturannya (R1–R9). |
| 6 | Jawaban | `pipeline.py`, `rag/llm.py` | Jawaban template disusun dari fakta. Bila LLM aktif, LLM menulis ulang kalimatnya dan hasilnya wajib lolos grounding check; kalau tidak lolos, template yang dipakai. |
| 7 | Subgraf bukti | `rag/graph.py` | Node dan edge untuk Vis.js; edge hasil inferensi diberi gaya berbeda. |

Status jawaban yang mungkin:

| `status` | Arti |
|---|---|
| `answered` | Terjawab dari fakta graf |
| `out_of_scope` | Tidak ada entitas/maksud yang cocok dengan KG; disertai `suggestions` |
| `needs_reasoning` | Mode Tanpa Reasoning tidak menemukan fakta, tetapi mode Dengan Reasoning punya; pengguna diminta menyalakan toggle |
| `no_facts` | Entitas dikenal, tetapi KG tidak punya fakta untuk maksud itu |

## Reasoning Toggle

| Aturan | Isi | Contoh dampak |
|---|---|---|
| R1 | Pewarisan sub-kelas dan sub-properti | 50 individu menjadi `ex:Taxon` |
| R2 | Relasi transitif | rantai taksonomi spesies sampai kelas |
| R3 | Relasi kebalikan (`owl:inverseOf`) | `hostsTaxon` dari `occursIn` |
| R4 | Takson terancam (CR/EN/VU) | 13 takson `ThreatenedTaxon` |
| R5 | Ancaman pada takson kritis | `criticallyThreatenedBy` |
| R6 | Kawasan konservasi prioritas | 5 kawasan `PriorityProtectedArea` |
| R7 | Prioritas konservasi mendesak | Jalak Bali, Badak Jawa |
| R8 | Rentan perdagangan ilegal (SDG 15.7) | 3 takson `TradeSensitiveTaxon` |
| R9 | Konflik estimasi populasi | 2 pasangan estimasi yang bertentangan |

Kueri pembanding Q0–Q9 (`fuseki/queries/`, 12 kueri termasuk Q1b dan Q1c) dijalankan di kedua endpoint oleh `GET /api/rules/compare` dan ditampilkan di dashboard.

## Komponen lain

| Komponen | File | Fungsi |
|---|---|---|
| Klien KG | `app/kg.py` | SPARQLWrapper ke Fuseki, cache hasil kueri di memori, kunci (lock) untuk rdflib karena parser SPARQL-nya tidak thread-safe, deteksi backend `auto/fuseki/local` |
| Reasoner cadangan | `app/local_reasoner.py` | Replika Python R1–R9, dipakai hanya saat Fuseki tidak ada |
| BI Dashboard | `app/dashboard.py` | KPI (jumlah triple, takson terancam, prioritas, perdagangan, kawasan prioritas, konflik), sebaran IUCN, kelompok, ekosistem, ancaman, kawasan, watchlist |
| Linked Open Data | `app/enrich.py`, `kg.remote_select` | Mengikuti `owl:sameAs` ke Wikidata dan DBpedia lewat federated query (`SERVICE SILENT`, dieksekusi Fuseki); membandingkan status IUCN lokal dengan Wikidata (ketidakcocokan ditampilkan sebagai sinyal pembaruan, tidak diganti otomatis) |
| Pemuat data | `app/load_fuseki.py` | Mengunggah `ontology/ontology_tbox.ttl` + `ontology/data_abox.ttl` ke Fuseki lewat Graph Store Protocol (`PUT`) |
| Frontend | `frontend/index.html`, `app.js`, `ui.js`, `style.css` | HTML/JS tanpa build step; Vis.js dan Chart.js dari CDN; komponen select, combobox, dan tooltip ala shadcn di `ui.js` |

## Peta file

```
app/
  main.py            route FastAPI /api/* dan penyaji frontend
  config.py          konfigurasi dari environment variable dan .env
  kg.py              klien KG (Fuseki / rdflib), cache, lock
  local_reasoner.py  replika R1-R9 untuk mode tanpa Fuseki
  dashboard.py       KPI dan komparasi Q0-Q9
  enrich.py          federasi Wikidata / DBpedia
  load_fuseki.py     unggah TTL ke Fuseki
  rag/
    catalog.py       katalog 91 entitas (label, nama ilmiah, search terms, kategori)
    embed.py         pemuat model SBERT
    linker.py        entity linking leksikal + SBERT, saran entitas
    intents.py       18 intent dan klasifikasinya
    handlers.py      kueri SPARQL dan template jawaban per intent, atribusi aturan
    graph.py         subgraf untuk Vis.js
    pipeline.py      orkestrasi tahap 1-7
    llm.py           LLM opsional + grounding check
frontend/            UI (4 tab)
fuseki/              konfigurasi Fuseki, aturan R1-R9, kueri Q0-Q9, start_fuseki.ps1
ontology/            T-Box dan A-Box (Tahap 3)
eval/                31 pertanyaan uji, run_eval.py, hasil
start_demo.ps1       demo satu perintah
stop_demo.ps1        hentikan Fuseki + aplikasi
Dockerfile, deploy/  image container (Fuseki + aplikasi dalam satu container)
```
