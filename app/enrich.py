"""Pengayaan entitas dari Linked Open Data (Wikidata + DBpedia) secara real-time.

Alur: owl:sameAs dibaca dari KG lokal -> VALUES ditaruh DI DALAM blok SERVICE
(menghindari unbound hash-join Jena 3.1.1, lihat Subbab 4.1.4) -> SERVICE SILENT
supaya endpoint publik yang down tidak menggagalkan respons.
"""

from __future__ import annotations

from .kg import get_kg, val
from .rag.catalog import get_catalog

WIKIDATA = "https://query.wikidata.org/sparql"
DBPEDIA = "https://dbpedia.org/sparql"
IUCN_EN = {"CR": "critically endangered", "EN": "endangered", "VU": "vulnerable", "NT": "near threatened", "LC": "least concern"}


def enrich(uri: str) -> dict:
    kg, cat = get_kg(), get_catalog()
    links = kg.select(f"SELECT ?x WHERE {{ <{uri}> owl:sameAs ?x }}", False)
    wd = [val(r, "x") for r in links if "wikidata.org/entity/" in val(r, "x")]
    dbr = [val(r, "x") for r in links if "dbpedia.org/resource/" in val(r, "x")]
    code_rows = kg.select(f"SELECT ?c WHERE {{ <{uri}> ex:hasCurrentIUCNStatus/ex:iucnCode ?c }}", False)
    local_code = val(code_rows[0], "c") if code_rows else ""
    out = {"uri": uri, "label": cat.label(uri), "same_as": wd + dbr, "local_iucn": local_code,
           "wikidata": None, "dbpedia": None, "status_check": None, "backend": kg.backend}

    if wd:
        rows = kg.remote_select(WIKIDATA, f"""SELECT ?img ?iucnLabel ?citesId ?desc ?descEn WHERE {{
          VALUES ?e {{ <{wd[0]}> }}
          OPTIONAL {{ ?e <http://www.wikidata.org/prop/direct/P18> ?img . }}
          OPTIONAL {{ ?e <http://www.wikidata.org/prop/direct/P2040> ?citesId . }}
          OPTIONAL {{ ?e <http://www.wikidata.org/prop/direct/P141> ?iucn .
                     ?iucn <http://www.w3.org/2000/01/rdf-schema#label> ?iucnLabel . FILTER(LANG(?iucnLabel) = "en") }}
          OPTIONAL {{ ?e <http://schema.org/description> ?desc . FILTER(LANG(?desc) = "id") }}
          OPTIONAL {{ ?e <http://schema.org/description> ?descEn . FILTER(LANG(?descEn) = "en") }}
        }} LIMIT 1""")
        if rows:
            r = rows[0]
            out["wikidata"] = {"id": wd[0].rsplit("/", 1)[-1], "url": wd[0].replace("/entity/", "/wiki/"),
                               "image": val(r, "img"), "iucn": val(r, "iucnLabel"), "cites_id": val(r, "citesId"),
                               "description": val(r, "desc") or val(r, "descEn")}
            if local_code and val(r, "iucnLabel"):
                same = IUCN_EN.get(local_code, "") == val(r, "iucnLabel").lower()
                out["status_check"] = {
                    "local": local_code, "wikidata": val(r, "iucnLabel"), "consistent": same,
                    "note": "Status lokal sama dengan Wikidata." if same else
                    "Status berbeda dengan Wikidata: sinyal pembaruan data bagi pengelola graf (bukan diganti otomatis).",
                }
    if dbr:
        rows = kg.remote_select(DBPEDIA, f"""SELECT ?abstract ?thumb WHERE {{
          VALUES ?e {{ <{dbr[0]}> }}
          OPTIONAL {{ ?e <http://dbpedia.org/ontology/abstract> ?abstract . FILTER(LANG(?abstract) = "en") }}
          OPTIONAL {{ ?e <http://dbpedia.org/ontology/thumbnail> ?thumb . }}
        }} LIMIT 1""")
        if rows:
            ab = val(rows[0], "abstract")
            out["dbpedia"] = {"url": dbr[0].replace("/resource/", "/page/"), "thumbnail": val(rows[0], "thumb"),
                              "abstract": (ab[:600] + "…") if len(ab) > 600 else ab}
    return out
