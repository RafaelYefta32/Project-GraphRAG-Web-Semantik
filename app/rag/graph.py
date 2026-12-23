"""Bangun data node/edge untuk Vis.js dari Knowledge Graph.

Edge implisit (ada di mode reasoned tetapi tidak di raw) ditandai `inferred=True`
beserta aturan penghasilnya, sehingga frontend bisa menggambar garis putus-putus
dan pengguna melihat perubahan topologi saat Reasoning Toggle diubah.
"""

from __future__ import annotations

from ..config import EX
from ..kg import KnowledgeGraph, val
from .catalog import Catalog
from .handlers import PRED_LABEL, RDF_TYPE, ROLE_CLASSES, Fact, local, rule_for

EDGE_PREDS = [
    "threatenedBy", "criticallyThreatenedBy", "threatens", "occursIn", "soleWildPopulationIn", "hostsTaxon",
    "hasCurrentIUCNStatus", "listedInCITES", "protectedBy", "protectedByNationalRegulation", "protectsTaxon",
    "amendedBy", "directlyAmendedBy", "amends", "hasDirectParentTaxon", "hasParentTaxon", "hasChildTaxon",
    "locatedInProvince", "inhabitsRealm", "potentialConflictWith", "estimatesTaxon", "hasPopulationEstimate",
]
OVERVIEW_PREDS = ["threatenedBy", "criticallyThreatenedBy", "occursIn", "hostsTaxon", "hasCurrentIUCNStatus"]


def _values(preds: list[str]) -> str:
    return " ".join(f"ex:{p}" for p in preds)


def _roles() -> str:
    return " ".join(f"<{r}>" for r in ROLE_CLASSES)


class GraphBuilder:
    def __init__(self, kg: KnowledgeGraph, catalog: Catalog) -> None:
        self.kg, self.cat = kg, catalog

    # ------------------------------------------------------------- utilities
    def _node(self, uri: str, literal: bool = False) -> dict:
        if literal:
            return {"id": uri, "label": uri.split("|")[-1][:40], "group": "literal", "title": "nilai literal"}
        ent = self.cat.get(uri)
        group = self.cat.category(uri)
        if group == "other" and "PopEst_" in uri:
            group = "evidence"
        label = self.cat.label(uri)
        title = f"{label}\n{ent.to_dict()['category_label'] if ent else group}\n{local(uri)}"
        return {"id": uri, "label": label if len(label) <= 32 else label[:30] + "…", "group": group, "title": title}

    def _edge(self, s: str, p: str, o: str, inferred: bool) -> dict:
        lp = "type" if p == RDF_TYPE else local(p)
        return {
            "id": f"{s}|{p}|{o}",
            "from": s,
            "to": o,
            "label": PRED_LABEL.get(p if p == RDF_TYPE else lp, lp),
            "predicate": lp,
            "inferred": inferred,
            "rule": rule_for(p, o) if inferred else "",
        }

    def _assemble(self, triples: set[tuple[str, str, str]], reasoning: bool, focus: list[str] | None = None) -> dict:
        explicit = self.kg.ask_many(sorted(triples), False) if reasoning else triples
        nodes: dict[str, dict] = {}
        edges = []
        for s, p, o in sorted(triples):
            for u in (s, o):
                if u not in nodes:
                    nodes[u] = self._node(u)
            edges.append(self._edge(s, p, o, (s, p, o) not in explicit))
        for f in focus or []:
            if f in nodes:
                nodes[f]["focus"] = True
        return {
            "nodes": list(nodes.values()),
            "edges": edges,
            "stats": {"nodes": len(nodes), "edges": len(edges), "inferred_edges": sum(e["inferred"] for e in edges)},
        }

    # ------------------------------------------------------------- public
    def from_facts(self, facts: list[Fact], focus: list[str]) -> dict:
        nodes: dict[str, dict] = {}
        edges = []
        for f in facts:
            o = f"{f.s}|{local(f.p)}|{f.o}" if f.o_literal else f.o
            nodes.setdefault(f.s, self._node(f.s))
            nodes.setdefault(o, self._node(o, literal=f.o_literal))
            e = self._edge(f.s, f.p, o, f.inferred)
            e["rule"] = f.rule if f.inferred else ""
            edges.append(e)
        for u in focus:
            if u in nodes:
                nodes[u]["focus"] = True
        uniq = {e["id"]: e for e in edges}
        return {"nodes": list(nodes.values()), "edges": list(uniq.values()),
                "stats": {"nodes": len(nodes), "edges": len(uniq), "inferred_edges": sum(e["inferred"] for e in uniq.values())}}

    def neighborhood(self, uri: str, reasoning: bool, hops: int = 1, limit: int = 220) -> dict:
        frontier, seen = {uri}, {uri}
        triples: set[tuple[str, str, str]] = set()
        for hop in range(hops):
            vals = " ".join(f"<{u}>" for u in frontier)
            rows = self.kg.select(f"""SELECT ?s ?p ?o WHERE {{
              VALUES ?x {{ {vals} }}
              {{ ?x ?p ?o . BIND(?x AS ?s) VALUES ?p {{ {_values(EDGE_PREDS)} }} FILTER(isIRI(?o)) }}
              UNION {{ ?s ?p ?x . BIND(?x AS ?o) VALUES ?p {{ {_values(EDGE_PREDS)} }} }}
              UNION {{ ?x a ?o . BIND(?x AS ?s) BIND(rdf:type AS ?p) VALUES ?o {{ {_roles()} }} }}
            }}""", reasoning)
            nxt = set()
            for r in rows:
                t = (val(r, "s"), val(r, "p"), val(r, "o"))
                triples.add(t)
                for u in (t[0], t[2]):
                    if u not in seen and self.cat.category(u) in ("taxon", "area", "threat"):
                        nxt.add(u)
            if len(triples) >= limit:
                break
            seen |= nxt
            frontier = nxt
            if not frontier:
                break
        # hop kedua tidak perlu membawa rantai taksonomi lengkap (agar kanvas tetap terbaca)
        triples = {t for t in triples if not (hops > 1 and t[0] != uri and t[2] != uri and local(t[1]) in ("hasParentTaxon", "hasChildTaxon"))}
        triples = set(sorted(triples)[:limit])
        return self._assemble(triples, reasoning, [uri])

    def overview(self, reasoning: bool) -> dict:
        rows = self.kg.select(f"""SELECT ?s ?p ?o WHERE {{
          {{ ?s ex:commonNameId ?n . ?s ?p ?o . VALUES ?p {{ {_values(OVERVIEW_PREDS)} }} }}
          UNION {{ ?o ex:commonNameId ?n . ?s ex:hostsTaxon ?o . BIND(ex:hostsTaxon AS ?p) }}
          UNION {{ ?s a ?o . BIND(rdf:type AS ?p) VALUES ?o {{ {_roles()} }} }}
        }}""", reasoning)
        triples = {(val(r, "s"), val(r, "p"), val(r, "o")) for r in rows}
        return self._assemble(triples, reasoning)


def role_class_uris() -> list[str]:
    return [EX + c for c in ("ThreatenedTaxon", "UrgentConservationPriorityTaxon", "TradeSensitiveTaxon", "PriorityProtectedArea")]
