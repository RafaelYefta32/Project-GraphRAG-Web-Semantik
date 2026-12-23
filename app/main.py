"""Backend FastAPI - GraphRAG Konservasi & Taksonomi Satwa Terancam Punah (Tahap 5).

Jalankan:  .venv\\Scripts\\python.exe -m uvicorn app.main:app --port 8000
Swagger :  http://localhost:8000/docs
"""

from __future__ import annotations

import logging
import re
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config
from .dashboard import dashboard, rule_comparison
from .enrich import enrich
from .kg import get_kg
from .rag import pipeline
from .rag.catalog import get_catalog
from .rag.graph import GraphBuilder
from .rag.linker import get_linker

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("api")

EXAMPLES = [
    "Apa ancaman badak bercula satu?",
    "Bagaimana status macan loreng sumatra?",
    "Satwa apa saja yang ada di Taman Nasional Ujung Kulon?",
    "Berapa populasi badak jawa?",
    "Satwa mana yang menjadi prioritas konservasi mendesak?",
    "Kawasan konservasi mana yang menjadi prioritas?",
    "Apa rekomendasi konservasi untuk jalak bali?",
    "Klasifikasi taksonomi harimau sumatera",
    "Satwa apa yang rentan perdagangan ilegal?",
    "Apakah ada data populasi yang saling bertentangan?",
    "Apa status harimau jawa?",
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    t0 = time.time()
    pipeline.warmup()
    log.info("Siap dalam %.1f detik | %s", time.time() - t0, get_kg().status())
    yield


app = FastAPI(
    title="GraphRAG Konservasi Satwa Terancam Punah",
    description="Topik 16 (SDG 14 & 15). Backend FastAPI + SPARQLWrapper ke Apache Jena Fuseki, "
                "Semantic Search SBERT, dan Reasoning Toggle (endpoint raw vs reasoned).",
    version="1.0.0",
    lifespan=lifespan,
)


class AskBody(BaseModel):
    question: str = Field(..., min_length=2, max_length=500, examples=["Apa ancaman badak jawa?"])
    reasoning: bool = True
    use_llm: bool | None = None


class SparqlBody(BaseModel):
    query: str
    reasoning: bool = True


def _entity(id_or_uri: str) -> str:
    cat = get_catalog()
    uri = id_or_uri if id_or_uri.startswith("http") else config.EX + id_or_uri
    if uri not in cat.entities:
        raise HTTPException(404, f"Entitas tidak ada di Knowledge Graph: {id_or_uri}")
    return uri


# ------------------------------------------------------------------ API
@app.get("/api/health", tags=["sistem"])
def health():
    kg = get_kg()
    q = "SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }"
    triples = {mode: int(kg.select(q, flag)[0]["n"]["value"]) for mode, flag in (("raw", False), ("reasoned", True))}
    return {"status": "ok", "kg": kg.status(), "triples": triples, "entities": len(get_catalog().entities),
            "llm": config.LLM_PROVIDER, "sbert": config.SBERT_MODEL}


@app.get("/api/examples", tags=["sistem"])
def examples():
    return EXAMPLES


@app.post("/api/ask", tags=["graphrag"], summary="Tanya jawab bahasa alami berbasis Knowledge Graph")
def ask(body: AskBody):
    return pipeline.ask(body.question, body.reasoning, body.use_llm)


@app.get("/api/search", tags=["graphrag"], summary="Semantic search entitas (leksikal + SBERT)")
def search(q: str = Query(..., min_length=1)):
    cat, linker = get_catalog(), get_linker()
    hits = {e.uri: {**e.to_dict(), "score": 1.0, "method": "lexical"} for e in cat.search_text(q, 8)}
    for m in linker.link(q):
        hits.setdefault(m.uri, m.to_dict(cat))
    if len(q) >= 3:
        for s in linker.suggest(q, 5):
            hits.setdefault(s["uri"], {**s, "method": "sbert-suggest"})
    return list(hits.values())[:10]


@app.get("/api/entities", tags=["graphrag"])
def entities(category: str | None = None):
    cat = get_catalog()
    ents = cat.by_category(category) if category else cat.entities.values()
    return sorted((e.to_dict() for e in ents), key=lambda d: (d["category"], d["label"]))


@app.get("/api/graph", tags=["visualisasi"], summary="Subgraf untuk Vis.js (edge implisit ditandai)")
def graph(entity: str | None = None, hops: int = Query(1, ge=1, le=2), reasoning: bool = True):
    gb = GraphBuilder(get_kg(), get_catalog())
    data = gb.neighborhood(_entity(entity), reasoning, hops) if entity else gb.overview(reasoning)
    data["mode"] = "reasoning" if reasoning else "raw"
    return data


@app.get("/api/dashboard", tags=["dashboard"], summary="KPI & data chart BI dashboard")
def get_dashboard(reasoning: bool = True):
    return dashboard(reasoning)


@app.get("/api/rules/compare", tags=["dashboard"], summary="Komparasi Q0-Q9: Tanpa vs Dengan Reasoning")
def compare():
    return rule_comparison()


@app.get("/api/entity/{entity_id}/enrich", tags=["lod"], summary="Pengayaan Wikidata/DBpedia (federated)")
def entity_enrich(entity_id: str):
    return enrich(_entity(entity_id))


@app.post("/api/sparql", tags=["sistem"], summary="Konsol SPARQL read-only (SELECT/ASK)")
def sparql(body: SparqlBody):
    q = re.sub(r"(?im)^\s*(PREFIX|BASE)\b[^\n]*\n", "", body.query).strip()
    if not re.match(r"(?i)^(SELECT|ASK)\b", q) or re.search(r"(?i)\b(INSERT|DELETE|LOAD|CLEAR|DROP|CREATE)\b", q):
        raise HTTPException(400, "Hanya kueri SELECT/ASK yang diizinkan.")
    t0 = time.perf_counter()
    try:
        rows = get_kg().select(body.query, body.reasoning, cache=False)
    except Exception as exc:
        raise HTTPException(400, f"Kueri gagal: {exc}") from exc
    return {"rows": rows[:500], "count": len(rows), "ms": round((time.perf_counter() - t0) * 1000),
            "endpoint": get_kg().endpoint(body.reasoning)}


@app.post("/api/cache/clear", tags=["sistem"])
def clear_cache():
    get_kg().clear_cache()
    return {"cleared": True}


# ------------------------------------------------------------------ frontend
app.mount("/static", StaticFiles(directory=config.FRONTEND_DIR), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(config.FRONTEND_DIR / "index.html")
