"""Handler per intent: SPARQL ke Knowledge Graph -> fakta + jawaban template.

Prinsip anti-halusinasi: setiap kalimat jawaban disusun HANYA dari baris hasil
SPARQL, dan setiap baris dicatat sebagai `Fact` (triple s-p-o) yang ikut
dikirim ke pengguna sebagai sitasi. Tidak ada fakta yang dikarang.
"""

from __future__ import annotations

from collections import OrderedDict, defaultdict
from dataclasses import dataclass, field
from typing import Callable

from ..config import EX
from ..kg import KnowledgeGraph, val
from .catalog import Catalog

RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"

PRED_LABEL = {
    RDF_TYPE: "bertipe",
    "hasCurrentIUCNStatus": "berstatus IUCN",
    "listedInCITES": "tercantum di",
    "threatenedBy": "terancam oleh",
    "criticallyThreatenedBy": "terancam kritis oleh",
    "affectedBy": "terdampak oleh",
    "threatens": "mengancam",
    "occursIn": "terdapat di",
    "soleWildPopulationIn": "satu-satunya populasi liar di",
    "hostsTaxon": "menjadi habitat",
    "locatedInProvince": "terletak di provinsi",
    "locatedIn": "terletak di",
    "inhabitsRealm": "hidup di",
    "protectedBy": "dilindungi oleh",
    "protectedByNationalRegulation": "dilindungi regulasi nasional",
    "regulatedBy": "diatur oleh",
    "protectsTaxon": "melindungi",
    "amendedBy": "diubah oleh",
    "directlyAmendedBy": "diubah langsung oleh",
    "amends": "mengubah",
    "hasDirectParentTaxon": "induk langsung",
    "hasParentTaxon": "takson induk",
    "hasChildTaxon": "takson anak",
    "estimatesTaxon": "estimasi untuk",
    "hasPopulationEstimate": "memiliki estimasi populasi",
    "potentialConflictWith": "berpotensi konflik dengan",
    "populationMin": "populasi minimum",
    "populationMax": "populasi maksimum",
    "estimateYear": "tahun estimasi",
    "populationScope": "cakupan",
    "assessmentYear": "tahun penilaian",
    "taxonAlignedWithSDG": "selaras dengan",
    "partOfConvention": "bagian dari",
}

# Atribusi aturan untuk fakta implisit (Subbab 2.4 / 4.1)
TYPE_RULE = {
    EX + "ThreatenedTaxon": "R4",
    EX + "UrgentConservationPriorityTaxon": "R7",
    EX + "TradeSensitiveTaxon": "R8",
    EX + "PriorityProtectedArea": "R6",
}
PRED_RULE = {
    "criticallyThreatenedBy": "R5",
    "potentialConflictWith": "R9",
    "hostsTaxon": "R3",
    "threatens": "R3",
    "protectsTaxon": "R3",
    "hasChildTaxon": "R3",
    "amends": "R3",
    "hasParentTaxon": "R1+R2",
    "amendedBy": "R1+R2",
    "locatedIn": "R1+R2",
}

ROLE_CLASSES = list(TYPE_RULE)
IUCN_ORDER = {"CR": 0, "EN": 1, "VU": 2, "NT": 3, "LC": 4}


def local(uri: str) -> str:
    return uri.split("#")[-1].split("/")[-1]


def rule_for(p: str, o: str) -> str:
    if p == RDF_TYPE:
        return TYPE_RULE.get(o, "R1")
    return PRED_RULE.get(local(p), "R1")


@dataclass
class Fact:
    s: str
    p: str
    o: str
    o_literal: bool = False
    inferred: bool = False
    rule: str = ""

    def key(self) -> tuple[str, str, str]:
        return (self.s, self.p, self.o)


@dataclass
class HandlerResult:
    text: str
    facts: list[Fact] = field(default_factory=list)
    focus: list[str] = field(default_factory=list)  # URI node yang disorot di graf
    recommendations: list[dict] = field(default_factory=list)
    table: list[dict] = field(default_factory=list)
    empty: bool = False


class Ctx:
    def __init__(self, kg: KnowledgeGraph, catalog: Catalog, reasoning: bool) -> None:
        self.kg, self.cat, self.reasoning = kg, catalog, reasoning

    def q(self, sparql: str):
        return self.kg.select(sparql, self.reasoning)

    def L(self, uri: str) -> str:
        return self.cat.label(uri)

    def name(self, uri: str) -> str:
        e = self.cat.get(uri)
        if e and e.scientific and e.scientific != e.label:
            return f"**{e.label}** (*{e.scientific}*)"
        return f"**{self.L(uri)}**"


def fmt_list(items: list[str]) -> str:
    items = list(OrderedDict.fromkeys(items))
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " dan " + items[-1]


def E(n: str) -> str:
    return EX + n


# ============================================================ handlers per satwa
def taxon_status(c: Ctx, t: str) -> HandlerResult:
    rows = c.q(f"""SELECT ?st ?code ?cites ?role ?y WHERE {{
      OPTIONAL {{ <{t}> ex:hasCurrentIUCNStatus ?st . ?st ex:iucnCode ?code .
                 OPTIONAL {{ <{t}> ex:hasAssessment ?a . ?a ex:assignsStatus ?st ; ex:assessmentYear ?y . }} }}
      OPTIONAL {{ <{t}> ex:listedInCITES ?cites . }}
      OPTIONAL {{ <{t}> a ?role . VALUES ?role {{ {' '.join(f'<{r}>' for r in ROLE_CLASSES)} }} }}
    }}""")
    facts, parts = [], []
    st = next((val(r, "st") for r in rows if "st" in r), None)
    if st:
        years = sorted({val(r, "y") for r in rows if "y" in r})
        facts.append(Fact(t, E("hasCurrentIUCNStatus"), st))
        yr = f" (penilaian terakhir {years[-1]})" if years else ""
        parts.append(f"{c.name(t)} berstatus IUCN **{c.L(st)}**{yr}.")
    cites = sorted({val(r, "cites") for r in rows if "cites" in r})
    for x in cites:
        facts.append(Fact(t, E("listedInCITES"), x))
    if cites:
        parts.append(f"Tercantum dalam {fmt_list([c.L(x) for x in cites])}.")
    roles = sorted({val(r, "role") for r in rows if "role" in r})
    for r in roles:
        facts.append(Fact(t, RDF_TYPE, r))
    if roles:
        parts.append("Hasil penalaran: termasuk " + fmt_list([f"**{c.L(r)}** ({TYPE_RULE[r]})" for r in roles]) + ".")
    elif st and not c.reasoning:
        parts.append("_Klasifikasi turunan (mis. Takson Terancam Punah) baru muncul bila Reasoning aktif._")
    if not facts:
        return HandlerResult("", empty=True)
    return HandlerResult(" ".join(parts), facts, [t])


def taxon_threats(c: Ctx, t: str) -> HandlerResult:
    rows = c.q(f"""SELECT ?th ?crit WHERE {{
      <{t}> ex:threatenedBy ?th .
      OPTIONAL {{ <{t}> ex:criticallyThreatenedBy ?th . BIND(true AS ?crit) }}
    }}""")
    if not rows:
        return HandlerResult("", empty=True)
    threats: dict[str, str] = OrderedDict((val(r, "th"), "") for r in rows)
    crit = {val(r, "th") for r in rows if "crit" in r}
    # jenis ancaman = kelas eksplisit (paling spesifik), bukan kelas induk hasil R1
    for r in c.kg.select(
        "SELECT ?th ?cls WHERE { VALUES ?th { " + " ".join(f"<{x}>" for x in threats)
        + " } ?th a ?cls . FILTER(STRSTARTS(STR(?cls), STR(ex:))) }", False
    ):
        threats[val(r, "th")] = val(r, "cls")
    facts = [Fact(t, E("threatenedBy"), th) for th in threats]
    facts += [Fact(t, E("criticallyThreatenedBy"), th) for th in crit]
    lines = [f"- {c.L(th)}" + (f" — _{c.L(kind)}_" if kind else "") for th, kind in threats.items()]
    text = f"{c.name(t)} tercatat menghadapi {len(threats)} ancaman:\n" + "\n".join(lines)
    if crit:
        text += f"\n\nKarena berstatus Kritis (CR), {len(crit)} ancaman tersebut disimpulkan sebagai `ex:criticallyThreatenedBy` (R5)."
    return HandlerResult(text, facts, [t, *threats])


def taxon_habitat(c: Ctx, t: str) -> HandlerResult:
    rows = c.q(f"""SELECT ?a ?prov ?sole ?realm ?prio WHERE {{
      {{ <{t}> ex:occursIn ?a . OPTIONAL {{ ?a ex:locatedInProvince ?prov . }}
         OPTIONAL {{ <{t}> ex:soleWildPopulationIn ?a . BIND(true AS ?sole) }}
         OPTIONAL {{ ?a a ex:PriorityProtectedArea . BIND(true AS ?prio) }} }}
      UNION {{ <{t}> ex:inhabitsRealm ?realm . }}
    }}""")
    if not rows:
        return HandlerResult("", empty=True)
    facts, lines, realms = [], [], []
    seen = set()
    for r in rows:
        if "realm" in r:
            realms.append(val(r, "realm"))
            facts.append(Fact(t, E("inhabitsRealm"), val(r, "realm")))
            continue
        a = val(r, "a")
        if a in seen:
            continue
        seen.add(a)
        facts.append(Fact(t, E("occursIn"), a))
        s = f"- {c.L(a)}"
        if "prov" in r:
            facts.append(Fact(a, E("locatedInProvince"), val(r, "prov")))
            s += f" (Provinsi {c.L(val(r, 'prov'))})"
        if "sole" in r:
            facts.append(Fact(t, E("soleWildPopulationIn"), a))
            s += " — **satu-satunya populasi liar**"
        if "prio" in r:
            facts.append(Fact(a, RDF_TYPE, E("PriorityProtectedArea")))
            s += " — Kawasan Konservasi Prioritas (R6)"
        lines.append(s)
    text = ""
    if lines:
        text = f"{c.name(t)} tercatat terdapat di:\n" + "\n".join(lines)
    if realms:
        text += ("\n\n" if text else f"{c.name(t)} ") + f"Ekosistem: {fmt_list([c.L(x) for x in realms])}."
    return HandlerResult(text, facts, [t, *seen])


def taxon_regulation(c: Ctx, t: str) -> HandlerResult:
    rows = c.q(f"""SELECT ?law ?year ?cites ?newer WHERE {{
      {{ <{t}> ex:protectedBy ?law . OPTIONAL {{ ?law ex:enactmentYear ?year . }}
         OPTIONAL {{ ?law ex:amendedBy ?newer . }} }}
      UNION {{ <{t}> ex:listedInCITES ?cites . }}
    }}""")
    if not rows:
        return HandlerResult("", empty=True)
    laws: dict[str, set[str]] = OrderedDict()
    cites, facts = [], []
    for r in rows:
        if "cites" in r:
            cites.append(val(r, "cites"))
            continue
        laws.setdefault(val(r, "law"), set())
        if "newer" in r:
            laws[val(r, "law")].add(val(r, "newer"))
    lines = []
    for law, newer in laws.items():
        facts.append(Fact(t, E("protectedBy"), law))
        s = f"- {c.L(law)}"
        if newer:
            for n in newer:
                facts.append(Fact(law, E("amendedBy"), n))
            s += f" — telah diubah oleh {fmt_list([c.L(n) for n in sorted(newer)])}"
        lines.append(s)
    for x in cites:
        facts.append(Fact(t, E("listedInCITES"), x))
    text = ""
    if lines:
        text = f"{c.name(t)} dilindungi oleh:\n" + "\n".join(lines)
    if cites:
        text += ("\n\n" if text else f"{c.name(t)} ") + f"Perdagangan internasional diatur {fmt_list([c.L(x) for x in cites])}."
    return HandlerResult(text, facts, [t, *laws, *cites])


def taxon_taxonomy(c: Ctx, t: str) -> HandlerResult:
    up = c.q(f"""SELECT DISTINCT ?a ?rank ?direct WHERE {{
      <{t}> ex:hasParentTaxon|ex:hasDirectParentTaxon ?a .
      OPTIONAL {{ ?a ex:taxonomicRank ?rank . }}
      OPTIONAL {{ <{t}> ex:hasDirectParentTaxon ?a . BIND(true AS ?direct) }}
    }}""")
    down = c.q(f"""SELECT DISTINCT ?d ?rank WHERE {{
      ?d ex:hasParentTaxon|ex:hasDirectParentTaxon <{t}> . OPTIONAL {{ ?d ex:taxonomicRank ?rank . }}
    }}""")
    if not up and not down:
        return HandlerResult("", empty=True)
    order = ["Kingdom", "Phylum", "Class", "Order", "Family", "Subfamily", "Genus", "Species", "Subspecies"]
    rk = lambda r: order.index(val(r, "rank")) if val(r, "rank") in order else 99  # noqa: E731
    facts, parts = [], []
    if up:
        chain = sorted({val(r, "a"): r for r in up}.values(), key=rk)
        for r in chain:
            p = "hasDirectParentTaxon" if "direct" in r else "hasParentTaxon"
            facts.append(Fact(t, E(p), val(r, "a")))
        parts.append(
            f"Klasifikasi {c.name(t)}: "
            + " → ".join(f"{c.L(val(r, 'a'))} _({val(r, 'rank', '?')})_" for r in chain)
            + "."
        )
        if not c.reasoning and len(chain) == 1:
            parts.append("_Hanya induk langsung yang tersimpan eksplisit; rantai lengkap muncul lewat R1+R2 (transitif) saat Reasoning aktif._")
    if down:
        kids = sorted({val(r, "d") for r in down}, key=c.L)
        for d in kids:
            facts.append(Fact(d, E("hasParentTaxon"), t))
        parts.append(f"Takson turunan {c.name(t)} ({len(kids)}): " + fmt_list([c.L(d) for d in kids]) + ".")
    return HandlerResult("\n\n".join(parts), facts, [t])


def taxon_population(c: Ctx, t: str) -> HandlerResult:
    rows = c.q(f"""SELECT ?e ?y ?min ?max ?scope ?other WHERE {{
      ?e ex:estimatesTaxon <{t}> ; ex:estimateYear ?y .
      OPTIONAL {{ ?e ex:populationMin ?min . }} OPTIONAL {{ ?e ex:populationMax ?max . }}
      OPTIONAL {{ ?e ex:populationScope ?scope . }}
      OPTIONAL {{ ?e ex:potentialConflictWith ?other . }}
    }} ORDER BY DESC(?y)""")
    if not rows:
        return HandlerResult("", empty=True)
    ests: dict[str, dict] = OrderedDict()
    for r in rows:
        e = ests.setdefault(val(r, "e"), {"y": val(r, "y"), "min": val(r, "min"), "max": val(r, "max"),
                                          "scope": val(r, "scope"), "conf": set()})
        if "other" in r:
            e["conf"].add(val(r, "other"))
    facts, lines, table = [], [], []
    for uri, e in ests.items():
        facts.append(Fact(uri, E("estimatesTaxon"), t))
        rng = e["min"] if e["min"] == e["max"] else f"{e['min']}–{e['max']}"
        for k, p in (("min", "populationMin"), ("max", "populationMax"), ("y", "estimateYear")):
            if e[k]:
                facts.append(Fact(uri, E(p), e[k], o_literal=True))
        s = f"- {e['y']}: **{rng} individu**" + (f" — cakupan: {e['scope']}" if e["scope"] else "")
        if e["conf"]:
            s += " ⚠️ berpotensi konflik dengan estimasi lain tahun yang sama (R9)"
            for o in e["conf"]:
                facts.append(Fact(uri, E("potentialConflictWith"), o))
        lines.append(s)
        table.append({"estimasi": local(uri), "tahun": e["y"], "min": e["min"], "max": e["max"], "cakupan": e["scope"],
                      "konflik": ", ".join(local(x) for x in e["conf"])})
    text = f"Estimasi populasi {c.name(t)} di Knowledge Graph:\n" + "\n".join(lines)
    if any(e["conf"] for e in ests.values()):
        text += ("\n\nSistem tidak memilih salah satu angka: estimasi yang berkonflik ditampilkan berdampingan "
                 "beserta cakupannya untuk diverifikasi.")
    return HandlerResult(text, facts, [t, *ests], table=table)


# ============================================================ handler entitas lain
def area_taxa(c: Ctx, a: str) -> HandlerResult:
    rows = c.q(f"""SELECT ?t ?code ?prov ?prio WHERE {{
      <{a}> ex:hostsTaxon ?t . OPTIONAL {{ ?t ex:hasCurrentIUCNStatus/ex:iucnCode ?code . }}
      OPTIONAL {{ <{a}> ex:locatedInProvince ?prov . }}
      OPTIONAL {{ <{a}> a ex:PriorityProtectedArea . BIND(true AS ?prio) }}
    }}""")
    if not rows:
        return HandlerResult("", empty=True)
    taxa = sorted({(val(r, "t"), val(r, "code")) for r in rows}, key=lambda x: (IUCN_ORDER.get(x[1], 9), c.L(x[0])))
    facts = [Fact(a, E("hostsTaxon"), t) for t, _ in taxa]
    prov = next((val(r, "prov") for r in rows if "prov" in r), None)
    text = f"**{c.L(a)}**" + (f" (Provinsi {c.L(prov)})" if prov else "") + f" menjadi habitat {len(taxa)} satwa:\n"
    text += "\n".join(f"- {c.L(t)}" + (f" — {code}" if code else "") for t, code in taxa)
    if any("prio" in r for r in rows):
        facts.append(Fact(a, RDF_TYPE, E("PriorityProtectedArea")))
        cr = [c.L(t) for t, code in taxa if code == "CR"]
        text += f"\n\nKawasan ini disimpulkan sebagai **Kawasan Konservasi Prioritas (R6)** karena menjadi habitat takson CR: {fmt_list(cr)}."
    return HandlerResult(text, facts, [a, *(t for t, _ in taxa)])


def threat_taxa(c: Ctx, th: str) -> HandlerResult:
    rows = c.q(f"""SELECT ?t ?code WHERE {{ <{th}> ex:threatens ?t .
      OPTIONAL {{ ?t ex:hasCurrentIUCNStatus/ex:iucnCode ?code . }} }}""")
    if not rows:
        return HandlerResult("", empty=True)
    taxa = sorted({(val(r, "t"), val(r, "code")) for r in rows}, key=lambda x: (IUCN_ORDER.get(x[1], 9), c.L(x[0])))
    facts = [Fact(th, E("threatens"), t) for t, _ in taxa]
    text = f"Ancaman **{c.L(th)}** berdampak pada {len(taxa)} satwa:\n" + "\n".join(
        f"- {c.L(t)}" + (f" — {code}" if code else "") for t, code in taxa)
    return HandlerResult(text, facts, [th, *(t for t, _ in taxa)])


def law_taxa(c: Ctx, law: str) -> HandlerResult:
    prop = "ex:listedInCITES" if c.cat.category(law) == "cites" else "ex:protectedBy"
    rows = c.q(f"""SELECT ?t ?newer ?older WHERE {{
      {{ ?t {prop} <{law}> . ?t ex:commonNameId ?n . }}
      UNION {{ <{law}> ex:amendedBy ?newer . }} UNION {{ ?older ex:amendedBy <{law}> . }}
    }}""")
    if not rows:
        return HandlerResult("", empty=True)
    taxa = sorted({val(r, "t") for r in rows if "t" in r}, key=c.L)
    newer = sorted({val(r, "newer") for r in rows if "newer" in r})
    older = sorted({val(r, "older") for r in rows if "older" in r})
    facts = [Fact(t, E(prop.split(":")[1]), law) for t in taxa]
    facts += [Fact(law, E("amendedBy"), n) for n in newer] + [Fact(o, E("amendedBy"), law) for o in older]
    parts = []
    if taxa:
        parts.append(f"**{c.L(law)}** mencakup {len(taxa)} satwa di KG: {fmt_list([c.L(t) for t in taxa])}.")
    if newer:
        parts.append(f"Telah diubah oleh: {fmt_list([c.L(n) for n in newer])}.")
    if older:
        parts.append(f"Merupakan perubahan atas: {fmt_list([c.L(o) for o in older])}.")
    return HandlerResult("\n\n".join(parts), facts, [law, *taxa, *newer, *older])


def status_taxa(c: Ctx, st: str) -> HandlerResult:
    rows = c.q(f"SELECT ?t WHERE {{ ?t ex:hasCurrentIUCNStatus <{st}> ; ex:commonNameId ?n . }}")
    if not rows:
        return HandlerResult(f"Tidak ada satwa di Knowledge Graph yang berstatus **{c.L(st)}**.",
                             [], [st])
    taxa = sorted({val(r, "t") for r in rows}, key=c.L)
    facts = [Fact(t, E("hasCurrentIUCNStatus"), st) for t in taxa]
    return HandlerResult(f"Ada {len(taxa)} satwa berstatus **{c.L(st)}**: {fmt_list([c.L(t) for t in taxa])}.",
                         facts, [st, *taxa])


def province_info(c: Ctx, p: str) -> HandlerResult:
    if c.cat.category(p) == "realm":
        rows = c.q(f"SELECT ?t WHERE {{ ?t ex:inhabitsRealm <{p}> ; ex:commonNameId ?n . }}")
        taxa = sorted({val(r, "t") for r in rows}, key=c.L)
        if not taxa:
            return HandlerResult("", empty=True)
        return HandlerResult(f"Satwa di **{c.L(p)}** ({len(taxa)}): {fmt_list([c.L(t) for t in taxa])}.",
                             [Fact(t, E("inhabitsRealm"), p) for t in taxa], [p, *taxa])
    rows = c.q(f"""SELECT ?a ?t ?prio WHERE {{ ?a ex:locatedInProvince <{p}> .
      OPTIONAL {{ ?t ex:occursIn ?a ; ex:commonNameId ?n . }}
      OPTIONAL {{ ?a a ex:PriorityProtectedArea . BIND(true AS ?prio) }} }}""")
    if not rows:
        return HandlerResult("", empty=True)
    areas: dict[str, dict] = OrderedDict()
    for r in rows:
        d = areas.setdefault(val(r, "a"), {"taxa": set(), "prio": False})
        if "t" in r:
            d["taxa"].add(val(r, "t"))
        d["prio"] |= "prio" in r
    facts, lines = [], []
    for a, d in areas.items():
        facts.append(Fact(a, E("locatedInProvince"), p))
        facts += [Fact(t, E("occursIn"), a) for t in d["taxa"]]
        if d["prio"]:
            facts.append(Fact(a, RDF_TYPE, E("PriorityProtectedArea")))
        lines.append(f"- {c.L(a)}" + (" — **prioritas (R6)**" if d["prio"] else "")
                     + (f": {fmt_list(sorted(c.L(t) for t in d['taxa']))}" if d["taxa"] else ""))
    return HandlerResult(f"Kawasan konservasi di Provinsi **{c.L(p)}**:\n" + "\n".join(lines), facts,
                         [p, *areas, *(t for d in areas.values() for t in d["taxa"])])


# ============================================================ handler daftar (tanpa entitas)
def list_threatened(c: Ctx) -> HandlerResult:
    rows = c.q("SELECT ?t ?code WHERE { ?t a ex:ThreatenedTaxon ; ex:hasCurrentIUCNStatus/ex:iucnCode ?code . }")
    if not rows:
        return HandlerResult("", empty=True)
    by: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        by[val(r, "code")].append(val(r, "t"))
    facts = [Fact(val(r, "t"), RDF_TYPE, E("ThreatenedTaxon")) for r in rows]
    lines = [f"- **{code}** ({len(ts)}): {fmt_list(sorted(c.L(t) for t in ts))}"
             for code, ts in sorted(by.items(), key=lambda x: IUCN_ORDER.get(x[0], 9))]
    return HandlerResult(f"Terdapat **{len(rows)} Takson Terancam Punah** (R4: status CR/EN/VU):\n" + "\n".join(lines),
                         facts, [val(r, "t") for r in rows])


def list_urgent(c: Ctx) -> HandlerResult:
    rows = c.q("""SELECT ?t ?a1 ?a2 WHERE { ?t a ex:UrgentConservationPriorityTaxon ;
        ex:threatenedBy ?a1, ?a2 . ?a1 a ex:DirectExploitationThreat . ?a2 a ex:SmallPopulationEffect . }""")
    if not rows:
        return HandlerResult("", empty=True)
    by: dict[str, dict[str, set]] = defaultdict(lambda: {"x": set(), "s": set()})
    for r in rows:
        by[val(r, "t")]["x"].add(val(r, "a1"))
        by[val(r, "t")]["s"].add(val(r, "a2"))
    facts, lines = [], []
    for t, d in by.items():
        facts += [Fact(t, RDF_TYPE, E("UrgentConservationPriorityTaxon")), Fact(t, E("hasCurrentIUCNStatus"), E("IUCN_CR"))]
        facts += [Fact(t, E("threatenedBy"), a) for a in d["x"] | d["s"]]
        lines.append(f"- {c.name(t)}: CR + eksploitasi langsung ({fmt_list([c.L(a) for a in sorted(d['x'])])}) "
                     f"+ efek populasi kecil ({fmt_list([c.L(a) for a in sorted(d['s'])])})")
    return HandlerResult(f"**{len(by)} satwa** disimpulkan sebagai **Prioritas Konservasi Mendesak** (R7):\n" + "\n".join(lines),
                         facts, list(by))


def list_trade(c: Ctx) -> HandlerResult:
    rows = c.q("""SELECT ?t ?a WHERE { ?t a ex:TradeSensitiveTaxon ; ex:threatenedBy ?a .
        ?a a ex:IllegalWildlifeTrade . }""")
    if not rows:
        return HandlerResult("", empty=True)
    taxa = sorted({val(r, "t") for r in rows}, key=c.L)
    facts = []
    for r in rows:
        facts += [Fact(val(r, "t"), RDF_TYPE, E("TradeSensitiveTaxon")), Fact(val(r, "t"), E("listedInCITES"), E("CITES_Appendix_I")),
                  Fact(val(r, "t"), E("threatenedBy"), val(r, "a"))]
    return HandlerResult(
        f"**{len(taxa)} satwa Rentan Perdagangan Ilegal** (R8: Apendiks I CITES + ancaman perdagangan ilegal, Target SDG 15.7): "
        + fmt_list([c.name(t) for t in taxa]) + ".", facts, taxa)


def list_priority_area(c: Ctx) -> HandlerResult:
    rows = c.q("""SELECT ?a ?t WHERE { ?a a ex:PriorityProtectedArea . ?t ex:occursIn ?a ;
        ex:hasCurrentIUCNStatus ex:IUCN_CR . }""")
    if not rows:
        return HandlerResult("", empty=True)
    by: dict[str, set] = defaultdict(set)
    for r in rows:
        by[val(r, "a")].add(val(r, "t"))
    facts = []
    for a, ts in by.items():
        facts.append(Fact(a, RDF_TYPE, E("PriorityProtectedArea")))
        facts += [Fact(t, E("occursIn"), a) for t in ts] + [Fact(t, E("hasCurrentIUCNStatus"), E("IUCN_CR")) for t in ts]
    lines = [f"- {c.L(a)} — habitat takson CR: {fmt_list(sorted(c.L(t) for t in ts))}" for a, ts in sorted(by.items(), key=lambda x: c.L(x[0]))]
    return HandlerResult(f"**{len(by)} Kawasan Konservasi Prioritas** (R6):\n" + "\n".join(lines), facts, list(by))


def list_conflicts(c: Ctx) -> HandlerResult:
    rows = c.q("""SELECT ?e1 ?e2 ?t ?y ?min1 ?max1 ?min2 ?max2 ?s1 ?s2 WHERE {
        ?e1 ex:potentialConflictWith ?e2 ; ex:estimatesTaxon ?t ; ex:estimateYear ?y ;
            ex:populationMin ?min1 ; ex:populationMax ?max1 .
        ?e2 ex:populationMin ?min2 ; ex:populationMax ?max2 .
        OPTIONAL { ?e1 ex:populationScope ?s1 . } OPTIONAL { ?e2 ex:populationScope ?s2 . }
        FILTER(?max1 < ?min2) }""")
    if not rows:
        return HandlerResult("", empty=True)
    facts, lines = [], []
    for r in rows:
        e1, e2 = val(r, "e1"), val(r, "e2")
        facts += [Fact(e1, E("potentialConflictWith"), e2), Fact(e1, E("estimatesTaxon"), val(r, "t"))]
        lines.append(f"- {c.L(val(r, 't'))} {val(r, 'y')}: {val(r, 'min1')}–{val(r, 'max1')} ({val(r, 's1', '-')}) "
                     f"vs {val(r, 'min2')}–{val(r, 'max2')} ({val(r, 's2', '-')})")
    return HandlerResult(f"Ditemukan **{len(rows)} pasangan estimasi populasi berpotensi konflik** (R9):\n" + "\n".join(lines)
                         + "\n\nPerbedaan bisa berasal dari sumber berbeda atau cakupan berbeda (mis. individu dewasa vs seluruh populasi); "
                         "ditandai untuk verifikasi, bukan dianggap salah.", facts, [val(r, "t") for r in rows])


# ============================================================ rekomendasi & ringkasan
THREAT_ACTION = {
    "Poaching": "Perkuat patroli anti-perburuan dan pemantauan kamera jebak di {areas}.",
    "IllegalWildlifeTrade": "Tingkatkan pengawasan dan penegakan hukum perdagangan satwa (bea cukai, siber) berdasarkan {laws}.",
    "HabitatLoss": "Cegah alih fungsi lahan dan pulihkan koridor habitat di sekitar {areas}.",
    "SmallPopulationEffect": "Jalankan manajemen genetik, penangkaran, atau pembentukan populasi kedua (translokasi).",
    "Disease": "Pantau kesehatan satwa dan cegah penularan penyakit dari ternak di zona penyangga.",
    "Overfishing": "Atur alat tangkap dan kurangi bycatch; perluas zona larang tangkap di {areas}.",
    "MarinePollution": "Kendalikan sampah plastik dan pencemaran di perairan {areas}.",
    "ClimateChangeImpact": "Lindungi habitat pesisir/peneluran dari kenaikan muka laut (adaptasi iklim).",
    "InfrastructureDevelopment": "Terapkan AMDAL ketat dan jalur lintas satwa pada pembangunan di habitat.",
}


def recommendation(c: Ctx, t: str) -> HandlerResult:
    if c.cat.category(t) == "area":
        base = area_taxa(c, t)
        if base.empty:
            return base
        crit = c.q(f"""SELECT DISTINCT ?th WHERE {{ <{t}> ex:hostsTaxon ?x . ?x ex:criticallyThreatenedBy ?th . }}""")
        recs = [{"aksi": f"Fokuskan sumber daya pada ancaman kritis: {fmt_list([c.L(val(r, 'th')) for r in crit])}.",
                 "dasar": "ex:criticallyThreatenedBy (R5) pada satwa di kawasan ini"}] if crit else []
        base.recommendations = recs
        return base
    rows = c.q(f"""SELECT ?th ?cls ?a ?law ?role ?code WHERE {{
      OPTIONAL {{ <{t}> ex:hasCurrentIUCNStatus/ex:iucnCode ?code . }}
      OPTIONAL {{ <{t}> ex:threatenedBy ?th . ?th a ?cls . }}
      OPTIONAL {{ <{t}> ex:occursIn ?a . }}
      OPTIONAL {{ <{t}> ex:protectedBy ?law . }}
      OPTIONAL {{ <{t}> a ?role . VALUES ?role {{ {' '.join(f'<{r}>' for r in ROLE_CLASSES)} }} }}
    }}""")
    conf = c.q(f"SELECT ?e WHERE {{ ?e ex:estimatesTaxon <{t}> ; ex:potentialConflictWith ?o . }}")
    if not rows or all(len(r) == 0 for r in rows):
        return HandlerResult("", empty=True)
    code = next((val(r, "code") for r in rows if "code" in r), "")
    areas = sorted({val(r, "a") for r in rows if "a" in r}, key=c.L)
    laws = sorted({val(r, "law") for r in rows if "law" in r}, key=c.L)
    roles = {val(r, "role") for r in rows if "role" in r}
    th_cls: dict[str, set] = defaultdict(set)
    for r in rows:
        if "th" in r:
            th_cls[val(r, "th")].add(local(val(r, "cls")))
    fill = {"areas": fmt_list([c.L(a) for a in areas]) or "habitatnya",
            "laws": fmt_list([c.L(x) for x in laws]) or "regulasi yang berlaku"}
    facts = [Fact(t, E("threatenedBy"), th) for th in th_cls] + [Fact(t, E("occursIn"), a) for a in areas]
    facts += [Fact(t, E("protectedBy"), x) for x in laws] + [Fact(t, RDF_TYPE, r) for r in roles]
    recs = []
    if E("UrgentConservationPriorityTaxon") in roles:
        recs.append({"aksi": "Tetapkan sebagai prioritas utama alokasi anggaran dan personel konservasi.",
                     "dasar": "UrgentConservationPriorityTaxon (R7)"})
    for th, classes in th_cls.items():
        for cls, tmpl in THREAT_ACTION.items():
            if cls in classes:
                recs.append({"aksi": tmpl.format(**fill), "dasar": f"ex:threatenedBy {local(th)} ({cls})"})
                break
    if E("TradeSensitiveTaxon") in roles:
        recs.append({"aksi": "Koordinasikan dengan otoritas CITES untuk pelacakan perdagangan lintas negara.",
                     "dasar": "TradeSensitiveTaxon (R8) — Target SDG 15.7"})
    if conf:
        recs.append({"aksi": "Lakukan survei populasi ulang terstandar; estimasi yang ada saling bertentangan.",
                     "dasar": "ex:potentialConflictWith (R9)"})
        facts += [Fact(val(r, "e"), E("estimatesTaxon"), t) for r in conf]
    text = f"Rekomendasi konservasi untuk {c.name(t)}" + (f" (IUCN {code})" if code else "") + \
           ", diturunkan dari fakta graf (aturan rekomendasi berbasis jenis ancaman):"
    text += "\n" + "\n".join(f"{i}. {r['aksi']}" for i, r in enumerate(recs, 1))
    return HandlerResult(text, facts, [t, *th_cls, *areas], recommendations=recs)


DESCRIBE_SKIP = {"search_terms", "hasAssessment", "hasThreatRecord", "hasLegalProtectionRecord", "hasOccurrenceRecord",
                 "hasEvidenceRecord", "supportedBySource", "sameAs", "label", "verificationStatus", "aboutTaxon",
                 "recordsThreat", "recordsProtectedArea", "recordsLegalInstrument", "recordsCITESAppendix",
                 "assessesTaxon", "comment", "notes", "affectedBy", "regulatedBy", "associatedWithLocation",
                 "hasConservationStatus", "hasTaxonomicRelation", "alignedWithSDG"}


def overview(c: Ctx, e: str) -> HandlerResult:
    if c.cat.category(e) == "taxon":
        parts = [h(c, e) for h in (taxon_status, taxon_threats, taxon_habitat)]
        parts = [p for p in parts if not p.empty]
        if not parts:
            return HandlerResult("", empty=True)
        return HandlerResult("\n\n".join(p.text for p in parts), [f for p in parts for f in p.facts],
                             list(OrderedDict.fromkeys(u for p in parts for u in p.focus)))
    rows = c.q(f"""SELECT ?p ?o ?dir WHERE {{
      {{ <{e}> ?p ?o . BIND("out" AS ?dir) }} UNION {{ ?o ?p <{e}> . BIND("in" AS ?dir) }} }}""")
    facts, lines = [], []
    for r in rows:
        p, o = val(r, "p"), val(r, "o")
        lp = local(p)
        if lp in DESCRIBE_SKIP or (p == RDF_TYPE and (not o.startswith(EX) or local(o) in ("ConservationDomainEntity",))):
            continue
        if r["o"]["type"] == "literal":
            if lp in ("areaNameId", "commonNameId", "instrumentTitle", "scientificName"):
                continue
            facts.append(Fact(e, p, o, o_literal=True))
            lines.append(f"- {PRED_LABEL.get(lp, lp)}: {o}")
        elif val(r, "dir") == "out":
            facts.append(Fact(e, p, o))
            lines.append(f"- {PRED_LABEL.get(lp, lp)}: {c.L(o)}")
        else:
            facts.append(Fact(o, p, e))
            lines.append(f"- {c.L(o)} {PRED_LABEL.get(lp, lp)} ini")
    if not lines:
        return HandlerResult("", empty=True)
    lines = list(OrderedDict.fromkeys(lines))[:25]
    return HandlerResult(f"{c.name(e)} ({c.cat.get(e).to_dict()['category_label'] if c.cat.get(e) else ''}):\n" + "\n".join(lines),
                         facts, [e])


ENTITY_HANDLERS: dict[str, Callable[[Ctx, str], HandlerResult]] = {
    "taxon_status": taxon_status, "taxon_threats": taxon_threats, "taxon_habitat": taxon_habitat,
    "taxon_regulation": taxon_regulation, "taxon_taxonomy": taxon_taxonomy, "taxon_population": taxon_population,
    "recommendation": recommendation, "area_taxa": area_taxa, "threat_taxa": threat_taxa, "law_taxa": law_taxa,
    "status_taxa": status_taxa, "province_info": province_info, "overview": overview,
}
LIST_HANDLERS: dict[str, Callable[[Ctx], HandlerResult]] = {
    "list_threatened": list_threatened, "list_urgent": list_urgent, "list_trade": list_trade,
    "list_priority_area": list_priority_area, "list_conflicts": list_conflicts,
}
