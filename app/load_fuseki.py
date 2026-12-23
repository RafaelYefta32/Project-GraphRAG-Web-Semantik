"""Unggah T-Box + A-Box ke Fuseki (Graph Store Protocol) lalu cek jumlah triple.

    .venv\\Scripts\\python.exe -m app.load_fuseki

Setelah unggah pertama, restart Fuseki agar endpoint /konservasi_reasoned
(ja:InfModel) menghitung ulang inferensi di atas data baru.
"""

from __future__ import annotations

import urllib.request

from rdflib import Graph

from . import config


def main() -> None:
    g = Graph()
    g.parse(config.TBOX_PATH)
    g.parse(config.ABOX_PATH)
    data = g.serialize(format="turtle").encode("utf-8")
    req = urllib.request.Request(
        f"{config.GSP_RAW}?default",
        data=data,
        method="PUT",  # PUT = ganti isi default graph (idempoten)
        headers={"Content-Type": "text/turtle; charset=utf-8"},
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        print("Upload:", r.status, r.reason, f"({len(g)} triple dikirim)")

    from .kg import KnowledgeGraph

    kg = KnowledgeGraph()
    for mode in (False, True):
        n = kg.select("SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }", mode, cache=False)[0]["n"]["value"]
        print(f"{'reasoned' if mode else 'raw':8s} {kg.endpoint(mode)} -> {n} triple")
    print("Target laporan Tahap 4: raw 3774, reasoned 5864. Restart Fuseki jika reasoned belum sesuai.")


if __name__ == "__main__":
    main()
