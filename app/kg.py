"""Akses Knowledge Graph: Fuseki (SPARQLWrapper) dengan fallback rdflib lokal.

Semua modul lain hanya memanggil `kg.select(query, reasoning)`. Hasilnya selalu
list of dict {var: {"type", "value", "lang", "datatype"}} (format SPARQL JSON),
baik dari Fuseki maupun dari graf lokal, sehingga kode di atasnya tidak peduli
backend mana yang aktif.

Reasoning Toggle = memilih endpoint:
  reasoning=False -> /konservasi/sparql          (fakta eksplisit)
  reasoning=True  -> /konservasi_reasoned/sparql (eksplisit + implisit R1-R9)
"""

from __future__ import annotations

import logging
import threading
import time
import urllib.request
from typing import Any

from rdflib import Graph, Literal, URIRef
from SPARQLWrapper import JSON, POST, SPARQLWrapper

from . import config
from .local_reasoner import materialize

log = logging.getLogger("kg")

PREFIXES = f"""PREFIX ex:   <{config.EX}>
PREFIX rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX owl:  <http://www.w3.org/2002/07/owl#>
PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>
"""

Row = dict[str, dict[str, Any]]


def _ping(url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/$/ping", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def _term_to_json(t) -> dict[str, Any]:
    if isinstance(t, URIRef):
        return {"type": "uri", "value": str(t)}
    if isinstance(t, Literal):
        d: dict[str, Any] = {"type": "literal", "value": str(t)}
        if t.language:
            d["lang"] = t.language
        if t.datatype:
            d["datatype"] = str(t.datatype)
        return d
    return {"type": "bnode", "value": str(t)}


class KnowledgeGraph:
    def __init__(self) -> None:
        self.backend = "local"
        self._local: dict[bool, Graph] = {}
        self._cache: dict[tuple[str, bool], list[Row]] = {}
        self._lock = threading.Lock()
        # parser SPARQL rdflib (pyparsing) tidak thread-safe -> serialisasi kueri lokal
        self._local_lock = threading.RLock()
        self.stats: dict[str, Any] = {}
        mode = config.KG_BACKEND
        if mode in ("auto", "fuseki") and _ping(config.FUSEKI_URL):
            self.backend = "fuseki"
        elif mode == "fuseki":
            raise RuntimeError(f"Fuseki tidak merespons di {config.FUSEKI_URL}")
        if self.backend == "local":
            self._load_local()
        log.info("KG backend: %s", self.backend)

    # ------------------------------------------------------------------ setup
    def _load_local(self) -> None:
        t0 = time.time()
        raw = Graph()
        raw.parse(config.TBOX_PATH)
        raw.parse(config.ABOX_PATH)
        inf, per_rule = materialize(raw)
        self._local = {False: raw, True: inf}
        self.stats = {
            "materialize_seconds": round(time.time() - t0, 2),
            "inferred_per_rule": per_rule,
        }

    def endpoint(self, reasoning: bool) -> str:
        if self.backend == "fuseki":
            return config.ENDPOINT_REASONED if reasoning else config.ENDPOINT_RAW
        return "local://rdflib/" + ("reasoned" if reasoning else "raw")

    def status(self) -> dict[str, Any]:
        return {
            "backend": self.backend,
            "endpoint_raw": self.endpoint(False),
            "endpoint_reasoned": self.endpoint(True),
            **self.stats,
        }

    # ------------------------------------------------------------------ query
    def select(self, query: str, reasoning: bool = True, cache: bool = True) -> list[Row]:
        q = query if query.lstrip().upper().startswith("PREFIX") else PREFIXES + query
        key = (q, reasoning)
        if cache and key in self._cache:
            return self._cache[key]
        rows = self._select_fuseki(q, reasoning) if self.backend == "fuseki" else self._select_local(q, reasoning)
        if cache:
            with self._lock:
                self._cache[key] = rows
        return rows

    def ask_many(self, triples: list[tuple[str, str, str]], reasoning: bool) -> set[tuple[str, str, str]]:
        """Kembalikan subset triple (s,p,o) ber-URI yang benar-benar ada di graf mode tsb."""
        triples = [t for t in dict.fromkeys(triples) if all(x.startswith("http") for x in t)]
        found: set[tuple[str, str, str]] = set()
        for i in range(0, len(triples), 150):
            chunk = triples[i : i + 150]
            values = "\n".join(f"(<{s}> <{p}> <{o}>)" for s, p, o in chunk)
            rows = self.select(
                f"SELECT ?s ?p ?o WHERE {{ VALUES (?s ?p ?o) {{ {values} }} ?s ?p ?o . }}",
                reasoning,
            )
            found.update((r["s"]["value"], r["p"]["value"], r["o"]["value"]) for r in rows)
        return found

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()

    def _select_fuseki(self, q: str, reasoning: bool) -> list[Row]:
        sw = SPARQLWrapper(self.endpoint(reasoning), agent="KonservasiGraphRAG-App/1.0")
        sw.setQuery(q)
        sw.setMethod(POST)
        sw.setReturnFormat(JSON)
        sw.setTimeout(config.SPARQL_TIMEOUT)
        res = sw.queryAndConvert()
        out: list[Row] = []
        for b in res["results"]["bindings"]:
            row = {}
            for k, v in b.items():
                d = {"type": "uri" if v["type"] == "uri" else ("literal" if "literal" in v["type"] else v["type"]), "value": v["value"]}
                if "xml:lang" in v:
                    d["lang"] = v["xml:lang"]
                if "datatype" in v:
                    d["datatype"] = v["datatype"]
                row[k] = d
            out.append(row)
        return out

    def _select_local(self, q: str, reasoning: bool) -> list[Row]:
        with self._local_lock:
            return self._select_local_unsafe(q, reasoning)

    def _select_local_unsafe(self, q: str, reasoning: bool) -> list[Row]:
        res = self._local[reasoning].query(q)
        out: list[Row] = []
        for b in res:
            row = {}
            for var in res.vars:
                v = b[var]
                if v is not None:
                    row[str(var)] = _term_to_json(v)
            out.append(row)
        return out

    # ------------------------------------------------------------ federated
    def remote_select(self, service: str, inner: str) -> list[Row]:
        """Jalankan kueri ke Wikidata/DBpedia.

        Mode Fuseki: dibungkus SERVICE SILENT dan dieksekusi oleh Fuseki lokal
        (federated query sesungguhnya, arq:serviceAllowed). Mode lokal: dikirim
        langsung ke endpoint publik sebagai cadangan.
        """
        if self.backend == "fuseki":
            body = inner.strip()
            sel, _, where = body.partition("WHERE")
            q = f"{sel} WHERE {{ SERVICE SILENT <{service}> {{ {sel} WHERE {where} }} }}"
            return self.select(q, reasoning=False)
        key = (service + inner, False)
        if key in self._cache:
            return self._cache[key]
        sw = SPARQLWrapper(service, agent="KonservasiGraphRAG-App/1.0 (student project)")
        sw.setQuery(inner)
        sw.setReturnFormat(JSON)
        sw.setTimeout(20)
        try:
            res = sw.queryAndConvert()
        except Exception as exc:  # endpoint publik bisa down: setara SERVICE SILENT
            log.warning("remote %s gagal: %s", service, exc)
            return []
        rows = [
            {k: {"type": v["type"], "value": v["value"], **({"lang": v["xml:lang"]} if "xml:lang" in v else {})} for k, v in b.items()}
            for b in res["results"]["bindings"]
        ]
        self._cache[key] = rows
        return rows


def val(row: Row, key: str, default: str = "") -> str:
    return row[key]["value"] if key in row else default


_kg: KnowledgeGraph | None = None


def get_kg() -> KnowledgeGraph:
    global _kg
    if _kg is None:
        _kg = KnowledgeGraph()
    return _kg
