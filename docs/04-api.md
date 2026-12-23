# Referensi API

Base URL lokal: `http://localhost:8000`. Swagger interaktif: `http://localhost:8000/docs`. Semua respons berformat JSON. Contoh di bawah diambil dari server yang berjalan dengan backend Fuseki.

Parameter `reasoning` (boolean, bawaan `true`) memilih endpoint Fuseki: `true` = `/konservasi_reasoned` (R1–R9), `false` = `/konservasi` (raw).

| Method | Path | Fungsi |
|---|---|---|
| GET | [`/api/health`](#get-apihealth) | Status backend KG, jumlah triple, provider LLM |
| GET | [`/api/examples`](#get-apiexamples) | Contoh pertanyaan untuk UI |
| POST | [`/api/ask`](#post-apiask) | Tanya-jawab GraphRAG |
| GET | [`/api/search`](#get-apisearch) | Semantic search entitas |
| GET | [`/api/entities`](#get-apientities) | Daftar entitas KG |
| GET | [`/api/graph`](#get-apigraph) | Subgraf untuk Vis.js |
| GET | [`/api/dashboard`](#get-apidashboard) | KPI dan data chart |
| GET | [`/api/rules/compare`](#get-apirulescompare) | Kueri pembanding Q0–Q9 tanpa vs dengan reasoning |
| GET | [`/api/entity/{id}/enrich`](#get-apientityidenrich) | Pengayaan Wikidata/DBpedia |
| POST | [`/api/sparql`](#post-apisparql) | Konsol SPARQL read-only |
| POST | [`/api/cache/clear`](#post-apicacheclear) | Kosongkan cache kueri |

## GET /api/health

```json
{
  "status": "ok",
  "kg": {
    "backend": "fuseki",
    "endpoint_raw": "http://localhost:3030/konservasi/sparql",
    "endpoint_reasoned": "http://localhost:3030/konservasi_reasoned/sparql"
  },
  "triples": { "raw": 3774, "reasoned": 5864 },
  "entities": 91,
  "llm": "gemini",
  "sbert": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
}
```

`kg.backend` bernilai `fuseki` atau `local` (rdflib cadangan). `llm` bernilai `none`, `gemini`, `huggingface`, atau `openai_compat`.

## GET /api/examples

Array string contoh pertanyaan, mis. `"Apa ancaman badak bercula satu?"`.

## POST /api/ask

Body:

| Field | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `question` | string (2–500 karakter) | ya | pertanyaan bahasa alami |
| `reasoning` | boolean | tidak, bawaan `true` | mode Dengan/Tanpa Reasoning |
| `use_llm` | boolean atau null | tidak | `false` memaksa jawaban template; `null`/kosong = ikuti konfigurasi |

```powershell
Invoke-RestMethod http://localhost:8000/api/ask -Method Post -ContentType "application/json" -Body '{"question":"Satwa mana yang menjadi prioritas konservasi mendesak?","reasoning":true}'
```

Respons (dipotong):

```json
{
  "question": "Satwa mana yang menjadi prioritas konservasi mendesak?",
  "status": "answered",
  "mode": "reasoning",
  "endpoint": "http://localhost:3030/konservasi_reasoned/sparql",
  "entities": [],
  "intent": {
    "name": "list_urgent",
    "title": "Prioritas konservasi mendesak",
    "score": 1.08,
    "top": [
      { "intent": "list_urgent", "score": 1.08 },
      { "intent": "list_priority_area", "score": 0.956 },
      { "intent": "recommendation", "score": 0.882 }
    ]
  },
  "answer": "Berdasarkan aturan R7, terdapat 2 satwa yang disimpulkan sebagai Prioritas Konservasi Mendesak, yaitu Jalak Bali ... dan Badak Jawa ...",
  "template_answer": "**2 satwa** disimpulkan sebagai **Prioritas Konservasi Mendesak** (R7): ...",
  "facts": [
    {
      "s": "http://example.org/konservasi#Leucopsar_rothschildi",
      "p": "http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
      "o": "http://example.org/konservasi#UrgentConservationPriorityTaxon",
      "s_label": "Jalak Bali",
      "p_label": "bertipe",
      "o_label": "Prioritas Konservasi Mendesak",
      "triple": "ex:Leucopsar_rothschildi rdf:type ex:UrgentConservationPriorityTaxon",
      "literal": false,
      "inferred": true,
      "rule": "R7"
    }
  ],
  "recommendations": [],
  "table": [],
  "graph": { "nodes": [], "edges": [], "stats": { "nodes": 7, "edges": 10, "inferred_edges": 2 } },
  "suggestions": [],
  "llm": { "used": true, "provider": "gemini", "model": "gemini-flash-lite-latest", "grounded": true, "violations": [] },
  "latency_ms": 788
}
```

| Field | Arti |
|---|---|
| `status` | `answered`, `out_of_scope`, `needs_reasoning`, atau `no_facts` (lihat [02-arsitektur.md](02-arsitektur.md#pipeline-graphrag-post-apiask)) |
| `entities` | entitas yang tertaut dari pertanyaan, dengan skor dan metode (`lexical`/`sbert`) |
| `intent` | intent terpilih dan 3 kandidat teratas |
| `answer` | jawaban yang ditampilkan (versi LLM bila lolos grounding, selain itu template) |
| `template_answer` | jawaban template dari graf (hanya pada `answered`) |
| `facts[]` | triple bukti; `inferred: true` dan `rule` menandai fakta hasil reasoning |
| `graph` | node dan edge Vis.js; `stats.inferred_edges` = edge hasil inferensi |
| `suggestions` | entitas terdekat saat pertanyaan ditolak |
| `llm` | detail pemanggilan LLM (lihat [03-llm.md](03-llm.md#field-llm-pada-respons-apiask)); tidak ada pada status selain `answered` |

Contoh penolakan (`"Apa status harimau jawa?"`):

```json
{
  "status": "out_of_scope",
  "answer": "Maaf, pertanyaan ini tidak dapat dijawab dari Knowledge Graph konservasi: ... Mungkin maksud Anda: **Harimau Sumatera**, **Badak Jawa**?",
  "suggestions": [ { "label": "Harimau Sumatera", "...": "..." }, { "label": "Badak Jawa", "...": "..." } ]
}
```

## GET /api/search

Query: `q` (wajib). Menggabungkan pencarian leksikal, entity linking, dan saran SBERT; maksimal 10 hasil.

```
GET /api/search?q=badak
```

```json
[
  {
    "uri": "http://example.org/konservasi#Rhinoceros_sondaicus",
    "id": "Rhinoceros_sondaicus",
    "label": "Badak Jawa",
    "scientific": "Rhinoceros sondaicus",
    "category": "taxon",
    "category_label": "Satwa",
    "score": 1.0,
    "method": "lexical"
  }
]
```

## GET /api/entities

Query: `category` (opsional): `taxon`, `higher_taxon`, `area`, `threat`, `law`, `iucn`, `cites`, `province`, `realm`. Tanpa `category`, mengembalikan ke-91 entitas.

## GET /api/graph

| Query | Bawaan | Keterangan |
|---|---|---|
| `entity` | – | id lokal (mis. `TN_Ujung_Kulon`) atau URI lengkap; kosong = overview 14 satwa |
| `hops` | 1 | 1 atau 2 |
| `reasoning` | true | mode |

```
GET /api/graph?entity=TN_Ujung_Kulon&hops=1&reasoning=true
```

```json
{
  "mode": "reasoning",
  "stats": { "nodes": 6, "edges": 9, "inferred_edges": 4 },
  "nodes": [ "..." ],
  "edges": [
    {
      "id": "...#Bos_javanicus|...#occursIn|...#TN_Ujung_Kulon",
      "from": "http://example.org/konservasi#Bos_javanicus",
      "to": "http://example.org/konservasi#TN_Ujung_Kulon",
      "label": "terdapat di",
      "predicate": "occursIn",
      "inferred": false,
      "rule": ""
    }
  ]
}
```

Entitas yang tidak ada di KG menghasilkan `404`.

## GET /api/dashboard

Query: `reasoning` (bawaan `true`). Hasil di-cache di memori.

Kunci respons: `mode`, `kpi`, `iucn`, `groups`, `realms`, `threats`, `areas`, `watchlist`.

```json
"kpi": {
  "triples": 5864,
  "taxa": 14,
  "threatened": 13,
  "threatened_pct": 92.9,
  "urgent": 2,
  "trade": 3,
  "areas": 7,
  "priority_areas": 5,
  "conflicts": 2,
  "critical_threat_links": 25
}
```

Dengan `reasoning=false`, KPI yang bergantung pada inferensi (`threatened`, `urgent`, `trade`, `priority_areas`, `conflicts`, `critical_threat_links`) bernilai 0.

## GET /api/rules/compare

Array 12 baris, satu per kueri pembanding di `fuseki/queries/`: Q0, Q1, Q1b, Q1c, Q2 sampai Q9 (Q1b dan Q1c memecah aturan R1 per jenis pewarisan).

```json
{ "code": "Q1", "rule": "R1", "desc": "Individu bertipe ex:Taxon", "raw": 0, "reasoned": 50, "delta": 50 }
```

## GET /api/entity/{id}/enrich

Mengikuti `owl:sameAs` entitas ke Wikidata dan DBpedia. Dengan backend Fuseki, kueri dibungkus `SERVICE SILENT <endpoint>` dan dieksekusi oleh Fuseki (federated query SPARQL 1.1); dengan backend `local`, kueri dikirim langsung dari Python ke endpoint publik.

```
GET /api/entity/Bos_javanicus/enrich
```

Kunci respons: `uri`, `label`, `local_iucn`, `same_as`, `wikidata` (`id`, `url`, `image`, `iucn`, `cites_id`, `description`), `dbpedia` (`url`, `thumbnail`, abstrak), `status_check`, `backend`.

```json
"status_check": {
  "local": "EN",
  "wikidata": "critically endangered",
  "consistent": false,
  "note": "Status berbeda dengan Wikidata: sinyal pembaruan data bagi pengelola graf (bukan diganti otomatis)."
}
```

Bila Wikidata/DBpedia tidak terjangkau, `SERVICE SILENT` mengembalikan hasil kosong sehingga bagian yang bersangkutan bernilai `null`; endpoint tetap merespons.

## POST /api/sparql

Body: `{"query": "...", "reasoning": true}`. Hanya `SELECT` dan `ASK` yang diizinkan; kueri yang memuat `INSERT`, `DELETE`, `LOAD`, `CLEAR`, `DROP`, atau `CREATE` ditolak.

```json
{ "rows": [ "..." ], "count": 14, "ms": 35, "endpoint": "http://localhost:3030/konservasi_reasoned/sparql" }
```

`rows` dibatasi 500 baris (format SPARQL JSON bindings). Contoh penolakan:

```json
{ "detail": "Hanya kueri SELECT/ASK yang diizinkan." }
```

HTTP 400 juga dikembalikan bila kueri gagal diurai Fuseki.

## POST /api/cache/clear

Mengosongkan cache hasil kueri KG (dashboard, compare, graf). Respons: `{"cleared": true}`. Pakai setelah memuat ulang data ke Fuseki tanpa me-restart aplikasi.

## Kode status HTTP

| Kode | Kapan |
|---|---|
| 200 | berhasil (termasuk jawaban `out_of_scope`, karena penolakan adalah jawaban yang sah) |
| 400 | kueri SPARQL tidak diizinkan atau gagal |
| 404 | entitas tidak ada di KG (`/api/graph`, `/api/entity/{id}/enrich`) |
| 422 | body/query tidak valid (mis. `question` kosong) |
