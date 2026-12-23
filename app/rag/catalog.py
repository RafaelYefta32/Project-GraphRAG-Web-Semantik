"""Katalog entitas domain yang dibaca dari Knowledge Graph (sekali saat startup).

Memuat, untuk setiap individu penting: kategori (taxon/area/threat/...), label
tampilan, dan seluruh istilah pencarian (ex:search_terms, label, nama ilmiah, dll.).
Katalog ini menjadi kosakata acuan entity linking dan pelabelan node graf.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..config import EX
from ..kg import get_kg, val

# kelas akar -> kategori. Urutan penting: yang lebih spesifik diperiksa dulu.
CATEGORY_ROOTS = [
    ("HigherTaxon", "higher_taxon"),
    ("Taxon", "taxon"),
    ("ProtectedArea", "area"),
    ("Threat", "threat"),
    ("LegalInstrument", "law"),
    ("IUCNRedListCategory", "iucn"),
    ("CITESAppendix", "cites"),
    ("AdministrativeRegion", "province"),
    ("EcosystemRealm", "realm"),
]
CATEGORY_LABEL = {
    "taxon": "Satwa",
    "higher_taxon": "Takson Tinggi",
    "area": "Kawasan Konservasi",
    "threat": "Ancaman",
    "law": "Regulasi",
    "iucn": "Status IUCN",
    "cites": "Apendiks CITES",
    "province": "Provinsi",
    "realm": "Ekosistem",
    "class": "Kelas Ontologi",
    "other": "Lainnya",
}

TERM_PROPS = [
    "ex:search_terms", "rdfs:label", "ex:commonNameId", "ex:scientificName",
    "ex:areaNameId", "ex:instrumentTitle", "ex:citesAppendixCode",
]

# Kelas hasil inferensi (kosakata tambahan Subbab 2.4.1) - tidak ada di file T-Box.
INFERRED_CLASS_LABEL = {
    EX + "ThreatenedTaxon": "Takson Terancam Punah",
    EX + "UrgentConservationPriorityTaxon": "Prioritas Konservasi Mendesak",
    EX + "TradeSensitiveTaxon": "Rentan Perdagangan Ilegal",
    EX + "PriorityProtectedArea": "Kawasan Konservasi Prioritas",
}


@dataclass
class Entity:
    uri: str
    category: str
    label: str = ""
    scientific: str = ""
    terms: set[str] = field(default_factory=set)

    @property
    def local(self) -> str:
        return self.uri.split("#")[-1]

    def to_dict(self) -> dict:
        return {
            "uri": self.uri,
            "id": self.local,
            "label": self.label,
            "scientific": self.scientific,
            "category": self.category,
            "category_label": CATEGORY_LABEL.get(self.category, self.category),
        }


def norm(text: str) -> str:
    text = text.lower().replace("’", "'")
    text = re.sub(r"[^\w\s'.-]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


class Catalog:
    def __init__(self) -> None:
        kg = get_kg()
        self.entities: dict[str, Entity] = {}
        roots = " ".join(f"ex:{r}" for r, _ in CATEGORY_ROOTS)
        rows = kg.select(
            f"SELECT DISTINCT ?e ?root WHERE {{ VALUES ?root {{ {roots} }} "
            f"?e a ?c . ?c rdfs:subClassOf* ?root . }}",
            reasoning=False,
        )
        rank = {EX + r: i for i, (r, _) in enumerate(CATEGORY_ROOTS)}
        cat_of = {EX + r: c for r, c in CATEGORY_ROOTS}
        best: dict[str, str] = {}
        for r in rows:
            e, root = val(r, "e"), val(r, "root")
            if e not in best or rank[root] < rank[best[e]]:
                best[e] = root
        for e, root in best.items():
            self.entities[e] = Entity(uri=e, category=cat_of[root])

        props = " ".join(TERM_PROPS)
        rows = kg.select(
            f"SELECT ?e ?p ?t WHERE {{ VALUES ?p {{ {props} }} ?e ?p ?t . }}", reasoning=False
        )
        labels: dict[str, dict[str, str]] = {}
        for r in rows:
            e = val(r, "e")
            if e not in self.entities:
                continue
            p, t = val(r, "p").split("#")[-1], val(r, "t")
            ent = self.entities[e]
            if p != "citesAppendixCode" or len(t) > 3:
                ent.terms.add(norm(t))
            lang = r["t"].get("lang", "")
            labels.setdefault(e, {})
            if p == "label":
                labels[e]["label_" + (lang or "x")] = t
            else:
                labels[e][p] = t
        for e, ent in self.entities.items():
            lb = labels.get(e, {})
            ent.scientific = lb.get("scientificName", "")
            ent.label = (
                lb.get("commonNameId") or lb.get("areaNameId") or lb.get("label_id")
                or lb.get("instrumentTitle") or lb.get("label_en") or lb.get("label_x")
                or ent.scientific or ent.local.replace("_", " ")
            )
            ent.terms.discard("")

        # label kelas ontologi (untuk node tipe di graf)
        self.class_labels: dict[str, str] = dict(INFERRED_CLASS_LABEL)
        for r in kg.select(
            "SELECT ?c ?l WHERE { ?c a owl:Class ; rdfs:label ?l . }", reasoning=False
        ):
            c = val(r, "c")
            if c not in self.class_labels or r["l"].get("lang") == "id":
                self.class_labels[c] = val(r, "l")

    # ----------------------------------------------------------------- lookup
    def get(self, uri: str) -> Entity | None:
        return self.entities.get(uri)

    def label(self, uri: str) -> str:
        if uri in self.entities:
            return self.entities[uri].label
        if uri in self.class_labels:
            return self.class_labels[uri]
        return uri.split("#")[-1].split("/")[-1].replace("_", " ")

    def category(self, uri: str) -> str:
        if uri in self.entities:
            return self.entities[uri].category
        if uri in self.class_labels:
            return "class"
        return "other"

    def by_category(self, *cats: str) -> list[Entity]:
        return [e for e in self.entities.values() if e.category in cats]

    def search_text(self, q: str, limit: int = 10) -> list[Entity]:
        """Pencarian leksikal sederhana (autocomplete di frontend)."""
        nq = norm(q)
        scored = []
        for e in self.entities.values():
            hay = [norm(e.label), *e.terms]
            if any(h.startswith(nq) for h in hay):
                scored.append((0, e.label, e))
            elif any(nq in h for h in hay):
                scored.append((1, e.label, e))
        return [e for _, _, e in sorted(scored, key=lambda x: (x[0], x[1]))[:limit]]


_catalog: Catalog | None = None


def get_catalog() -> Catalog:
    global _catalog
    if _catalog is None:
        _catalog = Catalog()
    return _catalog
