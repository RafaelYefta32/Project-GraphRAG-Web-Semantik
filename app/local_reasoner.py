"""Replika Python aturan R1-R9 (fuseki/konservasi.rules) dengan forward chaining.

Dipakai hanya saat Fuseki tidak berjalan (KG_BACKEND=local/auto) supaya aplikasi,
uji, dan demo cadangan tetap bisa jalan. Semantik aturannya sama dengan
GenericRuleReasoner: aturan diulang sampai fixpoint (tidak ada triple baru).
"""

from __future__ import annotations

from collections import defaultdict

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF, RDFS

from .config import EX

E = lambda n: URIRef(EX + n)  # noqa: E731

TAXON = E("Taxon")
THREATENED_TAXON = E("ThreatenedTaxon")
THREATENED_CAT = E("ThreatenedCategory")
IUCN_CR = E("IUCN_CR")
HAS_STATUS = E("hasCurrentIUCNStatus")
THREATENED_BY = E("threatenedBy")


def _num(lit):
    if isinstance(lit, Literal):
        try:
            return float(lit.toPython())
        except (TypeError, ValueError):
            return None
    return None


def materialize(base: Graph) -> tuple[Graph, dict[str, int]]:
    """Kembalikan graf baru (eksplisit + implisit) dan jumlah triple baru per aturan."""
    triples: set = set(base)
    per_rule: dict[str, int] = defaultdict(int)

    def add(t, rule):
        if t not in triples:
            triples.add(t)
            new.append((t, rule))

    while True:
        new: list = []
        sp = defaultdict(set)  # (s,p) -> objects
        po = defaultdict(set)  # (p,o) -> subjects
        by_p = defaultdict(set)  # p -> (s,o)
        for s, p, o in triples:
            sp[(s, p)].add(o)
            po[(p, o)].add(s)
            by_p[p].add((s, o))

        types = lambda x: sp[(x, RDF.type)]  # noqa: E731
        is_a = lambda x, c: c in sp[(x, RDF.type)]  # noqa: E731

        # R1
        for c, d in by_p[RDFS.subClassOf]:
            for x in po[(RDF.type, c)]:
                add((x, RDF.type, d), "R1")
        for p, q in by_p[RDFS.subPropertyOf]:
            for x, y in by_p[p]:
                add((x, q, y), "R1")
        # R2
        for p in po[(RDF.type, OWL.TransitiveProperty)]:
            for a, b in by_p[p]:
                for c in sp[(b, p)]:
                    add((a, p, c), "R2")
        # R3
        for p, q in by_p[OWL.inverseOf]:
            for x, y in by_p[p]:
                if not isinstance(y, Literal):
                    add((y, q, x), "R3")
            for x, y in by_p[q]:
                if not isinstance(y, Literal):
                    add((y, p, x), "R3")
        # R4
        for t in po[(RDF.type, TAXON)]:
            for c in sp[(t, HAS_STATUS)]:
                if is_a(c, THREATENED_CAT):
                    add((t, RDF.type, THREATENED_TAXON), "R4")
        # R5
        for t in po[(RDF.type, TAXON)]:
            if IUCN_CR in sp[(t, HAS_STATUS)]:
                for a in sp[(t, THREATENED_BY)]:
                    add((t, E("criticallyThreatenedBy"), a), "R5")
        # R6
        for k in po[(RDF.type, E("ProtectedArea"))]:
            for t in po[(E("occursIn"), k)]:
                if IUCN_CR in sp[(t, HAS_STATUS)]:
                    add((k, RDF.type, E("PriorityProtectedArea")), "R6")
        # R7
        for t in po[(RDF.type, THREATENED_TAXON)]:
            if IUCN_CR not in sp[(t, HAS_STATUS)]:
                continue
            threats = sp[(t, THREATENED_BY)]
            if any(is_a(a, E("DirectExploitationThreat")) for a in threats) and any(
                is_a(a, E("SmallPopulationEffect")) for a in threats
            ):
                add((t, RDF.type, E("UrgentConservationPriorityTaxon")), "R7")
        # R8
        for t in po[(RDF.type, TAXON)]:
            if E("CITES_Appendix_I") in sp[(t, E("listedInCITES"))] and any(
                is_a(a, E("IllegalWildlifeTrade")) for a in sp[(t, THREATENED_BY)]
            ):
                add((t, RDF.type, E("TradeSensitiveTaxon")), "R8")
        # R9
        ests = po[(RDF.type, E("PopulationEstimate"))]
        for e1 in ests:
            for e2 in ests:
                if not (sp[(e1, E("estimatesTaxon"))] & sp[(e2, E("estimatesTaxon"))]):
                    continue
                if not (sp[(e1, E("estimateYear"))] & sp[(e2, E("estimateYear"))]):
                    continue
                for mx in sp[(e1, E("populationMax"))]:
                    for mn in sp[(e2, E("populationMin"))]:
                        a, b = _num(mx), _num(mn)
                        if a is not None and b is not None and a < b:
                            add((e1, E("potentialConflictWith"), e2), "R9")
                            add((e2, E("potentialConflictWith"), e1), "R9")
        del types
        if not new:
            break
        for _, rule in new:
            per_rule[rule] += 1

    out = Graph()
    for prefix, ns in base.namespaces():
        out.bind(prefix, ns)
    for t in triples:
        out.add(t)
    return out, dict(per_rule)


if __name__ == "__main__":
    from .config import ABOX_PATH, TBOX_PATH

    g = Graph()
    g.parse(TBOX_PATH)
    g.parse(ABOX_PATH)
    inf, stats = materialize(g)
    print(f"eksplisit={len(g)} reasoned={len(inf)} implisit={len(inf) - len(g)} per_rule={stats}")
