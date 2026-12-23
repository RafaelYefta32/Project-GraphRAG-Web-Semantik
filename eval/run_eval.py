"""Evaluasi end-user GraphRAG (subbab 4.3 laporan).

Jalankan dari root proyek:
    .venv\\Scripts\\python.exe -m eval.run_eval            # mode Dengan Reasoning
    .venv\\Scripts\\python.exe -m eval.run_eval --both     # + bandingkan Tanpa Reasoning

Metrik:
  - status_acc      : terjawab vs ditolak (out-of-scope) sesuai harapan
  - intent_acc      : klasifikasi intent SBERT (pertanyaan dalam cakupan)
  - el_precision/recall : entity linking terhadap URI yang diharapkan
  - answer_recall   : proporsi kata kunci jawaban benar yang muncul pada jawaban
  - grounding       : proporsi fakta jawaban yang benar-benar ada di KG (cek ulang via SPARQL)
  - hallucination   : jawaban yang memuat fakta tidak terverifikasi (target 0)
  - refusal_acc     : pertanyaan di luar KG yang ditolak dengan benar
  - latency p50/p95
Hasil ditulis ke eval/results/eval_<mode>.json dan .md (tabel siap tempel ke laporan).
"""

from __future__ import annotations

import argparse
import json
import logging
import statistics
from pathlib import Path

logging.disable(logging.WARNING)

from app.kg import get_kg  # noqa: E402
from app.rag import pipeline  # noqa: E402

HERE = Path(__file__).parent
EX = "http://example.org/konservasi#"
XSD_LIT = """SELECT ?o WHERE {{ <{s}> <{p}> ?o }}"""


def verify_facts(kg, facts: list[dict], reasoning: bool) -> tuple[int, int]:
    """(terverifikasi, total) - fakta URI dicek via ask_many, fakta literal via SELECT nilai."""
    uri = [(f["s"], f["p"], f["o"]) for f in facts if not f["literal"]]
    found = kg.ask_many(uri, reasoning) if uri else set()
    ok = sum(1 for t in uri if t in found)
    for f in facts:
        if f["literal"]:
            rows = kg.select(XSD_LIT.format(s=f["s"], p=f["p"]), reasoning)
            ok += any(str(r["o"]["value"]) == str(f["o"]) for r in rows)
    return ok, len(facts)


def run(reasoning: bool) -> dict:
    kg = get_kg()
    cases = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    rows, lat = [], []
    for c in cases:
        r = pipeline.ask(c["q"], reasoning, use_llm=False)
        lat.append(r["latency_ms"])
        expected_status = c["status"]
        if c.get("reasoning_only") and not reasoning:
            expected_status = "needs_reasoning"
        linked = {e["id"] for e in r["entities"]}
        exp_ent = set(c["entities"])
        ver, tot = verify_facts(kg, r["facts"], reasoning)
        ans = r["answer"].lower()
        hits = [k for k in c["expect"] if k.lower() in ans]
        rows.append({
            "id": c["id"], "q": c["q"], "status": r["status"], "status_ok": r["status"] == expected_status,
            "expected_status": expected_status,
            "intent": r["intent"]["name"], "intent_ok": (c["intent"] is None) or r["intent"]["name"] == c["intent"],
            "linked": sorted(linked), "el_tp": len(linked & exp_ent), "el_pred": len(linked), "el_gold": len(exp_ent),
            "kw_hit": len(hits), "kw_total": len(c["expect"]),
            "facts": tot, "facts_verified": ver,
            "inferred_facts": sum(f["inferred"] for f in r["facts"]),
            "latency_ms": r["latency_ms"],
        })

    inscope = [x for x in rows if x["id"].startswith("T")]
    oos = [x for x in rows if x["id"].startswith("O")]
    tp = sum(x["el_tp"] for x in inscope)
    pred = sum(x["el_pred"] for x in inscope)
    gold = sum(x["el_gold"] for x in inscope)
    kw_t = sum(x["kw_total"] for x in inscope if x["status"] == "answered")
    tot_f = sum(x["facts"] for x in rows)
    ver_f = sum(x["facts_verified"] for x in rows)
    lat_sorted = sorted(lat)
    summary = {
        "mode": "reasoning" if reasoning else "raw",
        "n_questions": len(rows),
        "status_acc": round(sum(x["status_ok"] for x in rows) / len(rows), 3),
        "intent_acc": round(sum(x["intent_ok"] for x in inscope) / len(inscope), 3),
        "el_precision": round(tp / pred, 3) if pred else None,
        "el_recall": round(tp / gold, 3) if gold else None,
        "answer_recall": round(sum(x["kw_hit"] for x in inscope if x["status"] == "answered") / kw_t, 3) if kw_t else None,
        "facts_total": tot_f,
        "facts_inferred": sum(x["inferred_facts"] for x in rows),
        "grounding": round(ver_f / tot_f, 3) if tot_f else None,
        "hallucinated_answers": sum(1 for x in rows if x["facts_verified"] < x["facts"]),
        "refusal_acc": round(sum(x["status"] == "out_of_scope" for x in oos) / len(oos), 3) if oos else None,
        "latency_p50_ms": statistics.median(lat),
        "latency_p95_ms": lat_sorted[int(0.95 * (len(lat_sorted) - 1))],
        "kg_backend": kg.backend,
    }
    return {"summary": summary, "rows": rows}


def to_markdown(res: dict) -> str:
    s = res["summary"]
    out = [f"## Hasil evaluasi - mode {s['mode']} ({s['kg_backend']})", "", "| Metrik | Nilai |", "|---|---|"]
    out += [f"| {k} | {v} |" for k, v in s.items()]
    out += ["", "| ID | Pertanyaan | Status | Intent | Entitas | Kata kunci | Fakta (verif/total, implisit) | ms |",
            "|---|---|---|---|---|---|---|---|"]
    for x in res["rows"]:
        mark = "OK" if x["status_ok"] and x["intent_ok"] else "X"
        out.append(f"| {x['id']} | {x['q']} | {x['status']} {mark} | {x['intent']} | {', '.join(x['linked']) or '-'} | "
                   f"{x['kw_hit']}/{x['kw_total']} | {x['facts_verified']}/{x['facts']}, {x['inferred_facts']} | {x['latency_ms']} |")
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--both", action="store_true", help="jalankan juga mode Tanpa Reasoning")
    args = ap.parse_args()
    pipeline.warmup()
    outdir = HERE / "results"
    outdir.mkdir(exist_ok=True)
    for reasoning in ([True, False] if args.both else [True]):
        res = run(reasoning)
        name = res["summary"]["mode"]
        (outdir / f"eval_{name}.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        (outdir / f"eval_{name}.md").write_text(to_markdown(res), encoding="utf-8")
        print(json.dumps(res["summary"], ensure_ascii=False, indent=2))
        for x in res["rows"]:
            if not (x["status_ok"] and x["intent_ok"]) or x["kw_hit"] < x["kw_total"] or x["el_tp"] < x["el_gold"]:
                print("  !", x["id"], x["q"], "|", x["status"], "(harap", x["expected_status"] + ")", x["intent"],
                      x["linked"], f"kw {x['kw_hit']}/{x['kw_total']}")


if __name__ == "__main__":
    main()
