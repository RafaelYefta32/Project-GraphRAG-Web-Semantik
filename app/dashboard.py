"""Data Executive BI Dashboard (Chart.js) + tabel komparasi Q0-Q9 (raw vs reasoned)."""

from __future__ import annotations

from .kg import get_kg, val
from .rag.catalog import get_catalog

IUCN_ORDER = ["CR", "EN", "VU", "NT", "LC"]

# Kueri uji Tahap 4 (Tabel 4.1), versi hitung, dijalankan pada kedua endpoint.
RULE_QUERIES = [
    ("Q0", "Semua", "Total triple", "SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }"),
    ("Q1", "R1", "Individu bertipe ex:Taxon", "SELECT (COUNT(DISTINCT ?t) AS ?n) WHERE { ?t a ex:Taxon }"),
    ("Q1b", "R1", "Relasi ex:affectedBy", "SELECT (COUNT(*) AS ?n) WHERE { ?s ex:affectedBy ?o }"),
    ("Q1c", "R1", "Relasi ex:regulatedBy", "SELECT (COUNT(*) AS ?n) WHERE { ?s ex:regulatedBy ?o }"),
    ("Q2", "R2", "Keturunan ordo Carnivora", "SELECT (COUNT(DISTINCT ?t) AS ?n) WHERE { ?t ex:hasParentTaxon ex:Carnivora }"),
    ("Q3", "R3", "Pasangan ex:hostsTaxon", "SELECT (COUNT(*) AS ?n) WHERE { ?a ex:hostsTaxon ?t }"),
    ("Q4", "R4", "ex:ThreatenedTaxon", "SELECT (COUNT(DISTINCT ?t) AS ?n) WHERE { ?t a ex:ThreatenedTaxon }"),
    ("Q5", "R5", "Pasangan ex:criticallyThreatenedBy", "SELECT (COUNT(*) AS ?n) WHERE { ?t ex:criticallyThreatenedBy ?a }"),
    ("Q6", "R6", "ex:PriorityProtectedArea", "SELECT (COUNT(DISTINCT ?a) AS ?n) WHERE { ?a a ex:PriorityProtectedArea }"),
    ("Q7", "R7", "ex:UrgentConservationPriorityTaxon", "SELECT (COUNT(DISTINCT ?t) AS ?n) WHERE { ?t a ex:UrgentConservationPriorityTaxon }"),
    ("Q8", "R8", "ex:TradeSensitiveTaxon", "SELECT (COUNT(DISTINCT ?t) AS ?n) WHERE { ?t a ex:TradeSensitiveTaxon }"),
    ("Q9", "R9", "Pasangan konflik populasi", "SELECT (COUNT(*) AS ?n) WHERE { ?a ex:potentialConflictWith ?b . ?a ex:populationMax ?m . ?b ex:populationMin ?x . FILTER(?m < ?x) }"),
]


def _n(q: str, reasoning: bool) -> int:
    rows = get_kg().select(q, reasoning)
    return int(val(rows[0], "n", "0")) if rows else 0


def rule_comparison() -> list[dict]:
    out = []
    for code, rule, desc, q in RULE_QUERIES:
        raw, inf = _n(q, False), _n(q, True)
        out.append({"code": code, "rule": rule, "desc": desc, "raw": raw, "reasoned": inf, "delta": inf - raw})
    return out


def dashboard(reasoning: bool) -> dict:
    kg, cat = get_kg(), get_catalog()
    L = cat.label
    def q(s: str, key: str) -> list[dict]:
        # Jena/Fuseki 3.1.x mengembalikan satu baris "kosong" (kunci GROUP BY tak terikat,
        # COUNT = 0) bila tidak ada solusi; rdflib mengembalikan nol baris. Samakan.
        return [r for r in kg.select(s, reasoning) if val(r, key)]

    taxa_total = _n("SELECT (COUNT(DISTINCT ?t) AS ?n) WHERE { ?t ex:commonNameId ?x }", reasoning)
    kpi = {
        "triples": _n("SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }", reasoning),
        "taxa": taxa_total,
        "threatened": _n("SELECT (COUNT(DISTINCT ?t) AS ?n) WHERE { ?t a ex:ThreatenedTaxon ; ex:commonNameId ?x }", reasoning),
        "urgent": _n("SELECT (COUNT(DISTINCT ?t) AS ?n) WHERE { ?t a ex:UrgentConservationPriorityTaxon }", reasoning),
        "trade": _n("SELECT (COUNT(DISTINCT ?t) AS ?n) WHERE { ?t a ex:TradeSensitiveTaxon }", reasoning),
        "areas": _n("SELECT (COUNT(DISTINCT ?a) AS ?n) WHERE { ?a ex:areaNameId ?x }", reasoning),
        "priority_areas": _n("SELECT (COUNT(DISTINCT ?a) AS ?n) WHERE { ?a a ex:PriorityProtectedArea }", reasoning),
        "conflicts": _n("SELECT (COUNT(*) AS ?n) WHERE { ?a ex:potentialConflictWith ?b . ?a ex:populationMax ?m . ?b ex:populationMin ?x . FILTER(?m < ?x) }", reasoning),
        "critical_threat_links": _n("SELECT (COUNT(*) AS ?n) WHERE { ?t ex:criticallyThreatenedBy ?a }", reasoning),
    }
    kpi["threatened_pct"] = round(100 * kpi["threatened"] / taxa_total, 1) if taxa_total else 0

    iucn = {c: 0 for c in IUCN_ORDER}
    for r in q("SELECT ?c (COUNT(DISTINCT ?t) AS ?n) WHERE { ?t ex:commonNameId ?x ; ex:hasCurrentIUCNStatus/ex:iucnCode ?c } GROUP BY ?c", "c"):
        iucn[val(r, "c")] = int(val(r, "n"))

    groups = {}
    for r in q("""SELECT ?cls (COUNT(DISTINCT ?t) AS ?n) WHERE { ?t ex:commonNameId ?x ; ex:hasDirectParentTaxon+ ?cls .
                 ?cls ex:taxonomicRank "Class" } GROUP BY ?cls""", "cls"):
        groups[L(val(r, "cls"))] = int(val(r, "n"))

    threats = {}
    for r in q("""SELECT ?th (COUNT(DISTINCT ?t) AS ?n) (COUNT(DISTINCT ?c) AS ?k) WHERE {
                 ?t ex:threatenedBy ?th . OPTIONAL { ?c ex:criticallyThreatenedBy ?th . } } GROUP BY ?th""", "th"):
        threats[L(val(r, "th"))] = {"all": int(val(r, "n")), "critical": int(val(r, "k"))}
    threats = dict(sorted(threats.items(), key=lambda x: -x[1]["all"]))

    areas = {}
    for a in cat.by_category("area"):
        areas[a.label] = {"hosts": 0, "cr": 0, "priority": False}
    for r in q("""SELECT ?a (COUNT(DISTINCT ?t) AS ?n) (COUNT(DISTINCT ?cr) AS ?k) WHERE { ?a ex:hostsTaxon ?t .
                 OPTIONAL { ?a ex:hostsTaxon ?cr . ?cr ex:hasCurrentIUCNStatus ex:IUCN_CR . } } GROUP BY ?a""", "a"):
        areas[L(val(r, "a"))].update(hosts=int(val(r, "n")), cr=int(val(r, "k")))
    for r in q("SELECT ?a WHERE { ?a a ex:PriorityProtectedArea }", "a"):
        areas[L(val(r, "a"))]["priority"] = True

    realms = {}
    for r in q("SELECT ?r (COUNT(DISTINCT ?t) AS ?n) WHERE { ?t ex:commonNameId ?x ; ex:inhabitsRealm ?r } GROUP BY ?r", "r"):
        realms[L(val(r, "r"))] = int(val(r, "n"))

    watch = []
    for r in q("""SELECT ?t ?code (COUNT(DISTINCT ?th) AS ?nt) (SAMPLE(?u) AS ?urg) (SAMPLE(?tr) AS ?trd) WHERE {
                 ?t ex:commonNameId ?x ; ex:hasCurrentIUCNStatus/ex:iucnCode ?code .
                 OPTIONAL { ?t ex:threatenedBy ?th . }
                 OPTIONAL { ?t a ex:UrgentConservationPriorityTaxon . BIND(1 AS ?u) }
                 OPTIONAL { ?t a ex:TradeSensitiveTaxon . BIND(1 AS ?tr) } } GROUP BY ?t ?code""", "t"):
        watch.append({"uri": val(r, "t"), "satwa": L(val(r, "t")), "iucn": val(r, "code"), "ancaman": int(val(r, "nt", "0")),
                      "mendesak": "urg" in r, "perdagangan": "trd" in r})
    watch.sort(key=lambda w: (IUCN_ORDER.index(w["iucn"]) if w["iucn"] in IUCN_ORDER else 9, -w["ancaman"], w["satwa"]))

    return {"mode": "reasoning" if reasoning else "raw", "kpi": kpi, "iucn": iucn, "groups": groups,
            "threats": threats, "areas": areas, "realms": realms, "watchlist": watch}
