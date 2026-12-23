# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Two audiences, weighted equally:

- **Examiners (dosen penguji)** watching a 10-minute live demo of the Capstone project for IN264 Web Semantik, with the student operating the app. They judge whether answers are grounded in the knowledge graph, whether the Reasoning Toggle visibly changes results, and whether the graph and dashboard are readable.
- **General conservation users** (researchers, activists, students) asking natural-language questions about Indonesia's threatened species, protected areas, threats and regulations. The app is designed as if it were a real public tool, not only a demo.

## Product Purpose

A GraphRAG application over a conservation knowledge graph (SDG 14 and 15): Indonesian endangered taxa, IUCN status, taxonomy, threats, protected areas, CITES and national law. Questions are answered from SPARQL results only (no hallucination), with each answer citing the triples it used. Success means a viewer can see, within seconds, which facts are explicit in the data and which were inferred by the rules R1 to R9.

## Positioning

The answer is the graph itself: every sentence traces back to a triple, and one switch shows the same question answered with and without rule-based inference (Apache Jena GenericRuleReasoner). Explicit versus inferred knowledge is the product's core distinction.

## Operating Context

- Most often shown on a classroom projector: bright room, viewed from a distance, low-contrast and small text wash out.
- Operated live by the student during a 10-minute demo script: ask a question, flip the Reasoning Toggle, explore the graph neighbourhood of a national park, compare dashboard KPIs, open Linked Open Data enrichment (Wikidata, DBpedia).
- Screenshots are also captured for the report (BAB IV, sections 4.2 and 4.3).
- Backend: FastAPI with SPARQLWrapper to Fuseki 2.4.1 (two endpoints, raw and reasoned), local rdflib fallback.

## Capabilities and Constraints

- Four working areas: Ask (GraphRAG Q&A with facts table, pipeline trace, evidence subgraph, LOD panel), Graph Explorer (Vis.js), BI Dashboard (Chart.js KPIs and charts, rule comparison Q0 to Q9, watchlist), SPARQL Console (read-only, presets, raw vs reasoned compare).
- The Reasoning Toggle is global and re-runs the current view.
- Interface language is Indonesian; rule codes R1 to R9 and IUCN codes (CR, EN, VU, NT, LC) are domain terms.
- Frontend is vanilla HTML/CSS/JS with Vis.js and Chart.js from CDN; no build step.
- The user allows the whole look to change as long as every function keeps working.

## Evidence on Hand

- Ontology and data: `ontology/*.ttl` (3,774 explicit triples; 5,864 with reasoning).
- Evaluation: 31 test questions in `eval/questions.json`, results in `eval/results/`.
- No photographs, logos or brand assets exist. Do not invent institutional logos or partner claims.

## Product Principles

1. Grounded first: never show a claim the graph does not hold; cite the triples.
2. Explicit versus inferred must be distinguishable at a glance, everywhere (answers, tables, graph edges, KPIs).
3. Legible from the back of a classroom: contrast and size serve a projector before they serve taste.
4. The toggle is the demo: its state and its effect are always visible.

## Accessibility & Inclusion

Projector viewing raises the bar: strong text contrast, no meaning carried by colour alone (inferred items also differ in line style or label), keyboard-operable tabs and toggle.
