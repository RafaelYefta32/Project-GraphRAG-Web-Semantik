# Menjalankan proyek

Panduan ini untuk Windows (PowerShell), sesuai laptop yang dipakai untuk demo. Semua perintah dijalankan dari folder proyek:

```powershell
cd "D:\Kuliah\Semester 7\Web Semantik\konservasi-graphrag-app"
```

## 1. Prasyarat

| Kebutuhan | Versi teruji | Cek |
|---|---|---|
| Python | 3.11 | `python --version` |
| Java (JDK/JRE) | 17 | `java -version` |
| Apache Jena Fuseki | 2.4.1 (sama dengan Tahap 4) | file `fuseki-server.jar` |
| Internet | – | hanya untuk unduhan awal, Linked Open Data, dan LLM |
| RAM | ± 3 GB bebas | Fuseki 1 GB + SBERT/torch |

## 2. Pemasangan (sekali saja)

### Langkah 1: virtualenv dan dependensi Python

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\pip install -r requirements.txt
```

Pemasangan pertama mengunduh torch dan sentence-transformers (beberapa ratus MB). Model SBERT `paraphrase-multilingual-MiniLM-L12-v2` diunduh otomatis saat aplikasi pertama kali dijalankan.

### Langkah 2: Apache Jena Fuseki 2.4.1

1. Unduh `apache-jena-fuseki-2.4.1.zip` dari https://archive.apache.org/dist/jena/binaries/ .
2. Ekstrak ke `D:\Kuliah\Semester 7\Web Semantik\tools\apache-jena-fuseki-2.4.1` (folder `tools` sejajar dengan folder proyek). Lokasi ini yang dicari `start_demo.ps1`; lokasi lain bisa diberikan lewat `-FusekiHome`.

Jangan ekstrak Fuseki di dalam folder proyek.

### Langkah 3 (opsional): key LLM

LLM hanya merapikan kalimat jawaban dan tidak wajib (lihat [03-llm.md](03-llm.md)). Untuk mengaktifkan Gemini, buat file `.env` di root proyek:

```
GEMINI_API_KEY=isi-key-dari-aistudio.google.com
```

`.env` sudah diabaikan oleh git dan Docker, jadi key tidak ikut ter-commit. Tanpa `.env`, aplikasi tetap berjalan dengan jawaban template.

## 3. Menjalankan: cara cepat (satu perintah)

```powershell
.\start_demo.ps1
```

Skrip ini:

1. Mengecek `.venv`, Java, dan Fuseki.
2. Menyalakan Fuseki di jendela PowerShell sendiri (judul `Fuseki :3030`).
3. Bila dataset masih kosong, memuat T-Box + A-Box lalu menyalakan ulang Fuseki supaya lapisan reasoning membaca data baru.
4. Mencocokkan jumlah triple: raw **3.774**, reasoned **5.864** (angka laporan Tahap 4).
5. Menyalakan aplikasi di jendela sendiri (judul `GraphRAG app :8000`) dengan backend Fuseki.
6. Memanaskan cache dashboard, menguji satu pertanyaan (termasuk LLM), dan mengecek Wikidata/DBpedia.
7. Membuka http://localhost:8000 di browser.

Dari kondisi mati, total sekitar 1 menit. Contoh keluaran yang sehat:

```
== Fuseki
   OK  jalan di http://localhost:3030
   OK  triple raw 3774, reasoned 5864 (sesuai laporan Tahap 4)
== Aplikasi
   OK  backend: fuseki, entitas: 91, LLM: gemini
== Pemanasan (cache KPI, InfModel, LLM)
   OK  tanya-jawab OK, LLM lolos grounding (745 ms)
   OK  Linked Open Data (Wikidata/DBpedia) terjangkau
```

Baris bertanda `!!` adalah peringatan, bukan kegagalan: aplikasi tetap bisa dipakai.

Mematikan:

```powershell
.\stop_demo.ps1
```

Parameter opsional `start_demo.ps1`: `-FusekiHome <folder>`, `-FusekiPort 3030`, `-AppPort 8000`.

## 4. Menjalankan: cara manual (dua terminal)

Berguna untuk melihat log masing-masing proses atau saat mengubah kode.

**Terminal 1, Fuseki:**

```powershell
.\fuseki\start_fuseki.ps1 -FusekiHome "D:\Kuliah\Semester 7\Web Semantik\tools\apache-jena-fuseki-2.4.1"
```

Hanya pada pemakaian pertama (dataset TDB masih kosong), dari terminal lain muat data lalu hentikan dan nyalakan ulang Fuseki:

```powershell
.venv\Scripts\python.exe -m app.load_fuseki
```

Restart diperlukan karena endpoint `/konservasi_reasoned` (Jena InfModel) menghitung inferensi saat start.

**Terminal 2, aplikasi:**

```powershell
$env:KG_BACKEND = "fuseki"; .venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

Tunggu log `Siap dalam ... detik`, lalu buka http://localhost:8000.

Tambahkan `--reload` pada uvicorn saat mengembangkan kode Python. Perubahan di `frontend/` cukup dengan refresh browser (Ctrl+Shift+R).

## 5. Menjalankan tanpa Fuseki (fallback)

Bila Java/Fuseki tidak tersedia:

```powershell
$env:KG_BACKEND = "local"; .venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

Aplikasi memuat file TTL ke rdflib dan menjalankan replika Python aturan R1–R9 (`app/local_reasoner.py`). Jumlah triple dan hasil evaluasi identik dengan Fuseki, tetapi mode ini **tidak** memenuhi syarat rubrik "backend terhubung ke Fuseki". Pakai hanya sebagai cadangan. Badge di kanan atas aplikasi menunjukkan backend yang aktif.

Dengan `KG_BACKEND=auto` (bawaan), aplikasi memakai Fuseki bila `http://localhost:3030/$/ping` merespons, dan rdflib bila tidak.

## 6. Mengecek bahwa semuanya bekerja

| Cek | Cara | Hasil yang benar |
|---|---|---|
| Kesehatan | buka http://localhost:8000/api/health | `"backend": "fuseki"`, `"triples": {"raw": 3774, "reasoned": 5864}` |
| Tanya-jawab | tab **Tanya**, "Apa ancaman badak bercula satu?" | Badak Jawa, 5 ancaman, cap R5 |
| Reasoning Toggle | "Satwa mana yang menjadi prioritas konservasi mendesak?", toggle OFF lalu ON | OFF: pemberitahuan butuh reasoning; ON: Jalak Bali dan Badak Jawa (R7) |
| Grounding LLM | buka "Jejak pipeline" di bawah jawaban | "LLM lolos grounding" (bila LLM aktif) |
| Graph Explorer | cari "Ujung Kulon" | edge biru putus-putus = hasil inferensi |
| Dashboard | tab **BI Dashboard**, toggle OFF/ON | KPI berubah (mis. terancam 0 menjadi 13) |
| Penolakan | "Apa status harimau jawa?" | ditolak sebagai di luar KG, dengan saran entitas |

## 7. Evaluasi (subbab 4.3 laporan)

```powershell
.venv\Scripts\python.exe -m eval.run_eval --both
```

Menjalankan 31 pertanyaan di `eval/questions.json` dalam mode Dengan dan Tanpa Reasoning, lalu menulis `eval/results/eval_reasoning.md` dan `eval_raw.md` (tabel siap tempel). Evaluasi selalu memakai jawaban template (`use_llm=False`), jadi hasilnya tidak bergantung pada LLM dan bisa diulang.

## 8. Pemecahan masalah

| Gejala | Penyebab | Solusi |
|---|---|---|
| Fuseki berhenti dengan `Unable to establish loopback connection` | JDK 16+ di Windows membuat pipe internal lewat AF_UNIX socket di `%TEMP%` | Sudah ditangani `start_fuseki.ps1` (`-Djdk.net.unixdomain.tmpdir`). Jalankan Fuseki lewat skrip itu, bukan `fuseki-server.bat`. |
| Banyak peringatan `Bad IRI` saat Fuseki start | Path Windows berisi spasi | Aman diabaikan. |
| Reasoned bukan 5.864 setelah memuat data | InfModel belum membaca ulang TDB | Restart Fuseki. |
| Badge menunjukkan `local`, bukan `fuseki` | Fuseki belum jalan saat aplikasi start | Nyalakan Fuseki dulu, lalu restart aplikasi; atau set `KG_BACKEND=fuseki` agar gagal tegas. |
| Port 3030/8000 sudah dipakai | Proses lama masih jalan | `.\stop_demo.ps1` |
| `start_demo.ps1` tidak bisa dijalankan (execution policy) | Kebijakan PowerShell | `powershell -ExecutionPolicy Bypass -File .\start_demo.ps1` |
| Jejak pipeline: "LLM tidak tersedia, memakai template" | Key salah, kuota habis, internet putus, atau lewat `LLM_TIMEOUT` | Lihat field `llm.error` di respons `/api/ask`. Demo tetap aman dengan jawaban template. |
| Panel Linked Open Data "tidak terjangkau" | Wikidata/DBpedia lambat atau internet putus | Cek koneksi; fitur lain tidak terpengaruh. |
| Tampilan tidak berubah setelah edit CSS/JS | Cache browser | Ctrl+Shift+R |
