# Dokumentasi GraphRAG Konservasi Satwa

Aplikasi Tahap 5 Capstone IN264 Web Semantik, topik 16 "GraphRAG Pengetahuan Konservasi & Taksonomi Satwa Terancam Punah" (SDG 14 & 15).

Aplikasi ini menjawab pertanyaan berbahasa Indonesia tentang satwa terancam punah di Indonesia **hanya dari Knowledge Graph** (ontologi Tahap 3, reasoning R1–R9 Tahap 4) yang disimpan di Apache Jena Fuseki. Selain tanya-jawab, aplikasi punya Graph Explorer (Vis.js), BI Dashboard (Chart.js), konsol SPARQL, dan pengayaan Linked Open Data dari Wikidata/DBpedia. Semua fitur bisa dibandingkan dalam mode **Tanpa Reasoning** dan **Dengan Reasoning** lewat satu toggle.

| Dokumen | Isi |
|---|---|
| [01-menjalankan.md](01-menjalankan.md) | Langkah demi langkah memasang dan menjalankan proyek, demo satu perintah, evaluasi, dan pemecahan masalah |
| [02-arsitektur.md](02-arsitektur.md) | Komponen sistem, alur pipeline GraphRAG, Reasoning Toggle, dan peta file |
| [03-llm.md](03-llm.md) | Fungsi LLM di proyek ini, grounding check, provider, konfigurasi, dan perilaku saat gagal |
| [04-api.md](04-api.md) | Referensi semua endpoint REST beserta contoh request dan response |
| [05-konfigurasi.md](05-konfigurasi.md) | Semua environment variable dan file `.env` |

Ringkasan cepat:

```powershell
.\start_demo.ps1     # nyalakan Fuseki + aplikasi, lalu buka http://localhost:8000
.\stop_demo.ps1      # matikan keduanya
```

Swagger (dokumentasi API interaktif) tersedia di http://localhost:8000/docs saat aplikasi berjalan.
