"""Pipeline GraphRAG end-to-end.

pertanyaan
  -> [1] entity linking (leksikal + SBERT)           linker.py
  -> [2] klasifikasi intent (SBERT + kata kunci)     intents.py
  -> [3] retrieval SPARQL via SPARQLWrapper          handlers.py -> kg.py
  -> [4] tandai fakta implisit (diff raw vs reasoned) + atribusi aturan R1-R9
  -> [5] jawaban template (+ opsional LLM yang lolos grounding check)  llm.py
  -> [6] subgraf bukti untuk Vis.js                  graph.py
Jika entitas tidak tertaut / fakta kosong -> sistem menolak menjawab (tanpa halusinasi).
"""

from __future__ import annotations

import time
from collections import OrderedDict

from ..config import INTENT_THRESHOLD
from ..kg import get_kg
from . import llm
from .catalog import get_catalog
from .graph import GraphBuilder
from .handlers import ENTITY_HANDLERS, LIST_HANDLERS, PRED_LABEL, RDF_TYPE, Ctx, Fact, HandlerResult, local, rule_for
from .intents import BY_NAME, get_classifier, top_k
from .linker import get_linker

MAX_TARGETS = 4


def warmup() -> None:
    get_kg(), get_catalog(), get_linker(), get_classifier()


def _fact_dict(f: Fact, cat) -> dict:
    p = "type" if f.p == RDF_TYPE else local(f.p)
    return {
        "s": f.s, "p": f.p, "o": f.o,
        "s_label": cat.label(f.s),
        "p_label": PRED_LABEL.get(f.p if f.p == RDF_TYPE else p, p),
        "o_label": f.o if f.o_literal else cat.label(f.o),
        "triple": f"ex:{local(f.s)} {'rdf:type' if f.p == RDF_TYPE else 'ex:' + p} "
                  + (f'"{f.o}"' if f.o_literal else f"ex:{local(f.o)}"),
        "literal": f.o_literal,
        "inferred": f.inferred,
        "rule": f.rule,
    }


def _run(intent: str, targets: list[str], ctx: Ctx) -> list[tuple[str | None, HandlerResult]]:
    if intent in LIST_HANDLERS:
        return [(None, LIST_HANDLERS[intent](ctx))]
    return [(t, ENTITY_HANDLERS[intent](ctx, t)) for t in targets]


def ask(question: str, reasoning: bool = True, use_llm: bool | None = None) -> dict:
    t0 = time.perf_counter()
    kg, cat, linker, clf = get_kg(), get_catalog(), get_linker(), get_classifier()
    mentions = linker.link(question)
    intent, iscore, scores = clf.classify(question, mentions, cat)

    resp: dict = {
        "question": question,
        "mode": "reasoning" if reasoning else "raw",
        "endpoint": kg.endpoint(reasoning),
        "entities": [m.to_dict(cat) for m in mentions],
        "intent": {"name": intent, "title": BY_NAME[intent].title if intent in BY_NAME else "-",
                   "score": round(iscore, 3), "top": top_k(scores)},
        "facts": [], "recommendations": [], "table": [], "graph": {"nodes": [], "edges": [], "stats": {}},
        "suggestions": [],
    }

    def finish(status: str, answer: str) -> dict:
        resp.update(status=status, answer=answer, latency_ms=round((time.perf_counter() - t0) * 1000))
        return resp

    spec = BY_NAME.get(intent)
    has_entity = any(cat.category(m.uri) not in ("iucn", "cites") or intent == "status_taxa" for m in mentions)
    # Pertanyaan jelas tentang satu entitas (mis. "status harimau jawa") tetapi entitasnya
    # tidak ada di KG -> tolak, jangan dialihkan ke intent daftar yang kebetulan mirip.
    best_any = max(scores, key=scores.get)
    if not mentions and BY_NAME[best_any].needs and scores[best_any] >= iscore:
        resp["suggestions"] = linker.suggest(question)
        return finish("out_of_scope", _out_of_scope(question, resp["suggestions"]))
    if spec is None or (iscore < INTENT_THRESHOLD and not has_entity):
        resp["suggestions"] = linker.suggest(question)
        return finish("out_of_scope", _out_of_scope(question, resp["suggestions"]))
    if iscore < INTENT_THRESHOLD and has_entity and "overview" in BY_NAME:
        intent, spec = "overview", BY_NAME["overview"]
        resp["intent"].update(name="overview", title=spec.title)

    targets = list(OrderedDict.fromkeys(m.uri for m in mentions if cat.category(m.uri) in spec.needs))[:MAX_TARGETS]
    if spec.needs and not targets:
        resp["suggestions"] = linker.suggest(question)
        return finish("out_of_scope", _out_of_scope(question, resp["suggestions"]))

    ctx = Ctx(kg, cat, reasoning)
    results = [(t, r) for t, r in _run(intent, targets, ctx) if not r.empty]
    if not results:
        if not reasoning:
            alt = [(t, r) for t, r in _run(intent, targets, Ctx(kg, cat, True)) if not r.empty]
            if alt:
                n = sum(len(r.facts) for _, r in alt)
                return finish("needs_reasoning",
                              "Mode **Tanpa Reasoning** tidak menemukan fakta eksplisit untuk pertanyaan ini. "
                              f"Dengan Reasoning aktif tersedia {n} fakta (sebagian besar implisit hasil aturan "
                              f"{', '.join(sorted({rule_for(f.p, f.o) for _, r in alt for f in r.facts}))}). "
                              "Aktifkan **Reasoning Toggle** untuk melihatnya.")
        names = ", ".join(cat.label(t) for t in targets) or "pertanyaan ini"
        return finish("no_facts", f"Knowledge Graph tidak memiliki fakta untuk menjawab **{spec.title.lower()}** "
                                  f"tentang {names}. Sistem tidak menebak jawaban di luar data graf.")

    facts: dict[tuple, Fact] = OrderedDict()
    for _, r in results:
        for f in r.facts:
            facts.setdefault(f.key(), f)
    if reasoning:
        explicit = kg.ask_many([k for k, f in facts.items() if not f.o_literal], False)
        for k, f in facts.items():
            if not f.o_literal and k not in explicit:
                f.inferred, f.rule = True, rule_for(f.p, f.o)

    answer = "\n\n---\n\n".join(r.text for _, r in results)
    focus = list(OrderedDict.fromkeys(u for _, r in results for u in r.focus))
    resp["facts"] = [_fact_dict(f, cat) for f in facts.values()]
    resp["recommendations"] = [x for _, r in results for x in r.recommendations]
    resp["table"] = [x for _, r in results for x in r.table]
    resp["graph"] = GraphBuilder(kg, cat).from_facts(list(facts.values()), focus)
    resp["template_answer"] = answer

    resp["llm"] = {"used": False}
    if llm.enabled() and use_llm is not False:
        polished, info = llm.polish(question, answer, resp["facts"])
        resp["llm"] = info
        if polished:
            answer = polished
    return finish("answered", answer)


def _out_of_scope(question: str, suggestions: list[dict]) -> str:
    msg = ("Maaf, pertanyaan ini tidak dapat dijawab dari Knowledge Graph konservasi: tidak ada entitas "
           "(satwa, kawasan, ancaman, atau regulasi) yang cocok dengan data graf. Sistem tidak mengarang jawaban "
           "di luar fakta graf.")
    if suggestions:
        msg += " Mungkin maksud Anda: " + ", ".join(f"**{s['label']}**" for s in suggestions) + "?"
    return msg
