---
version: 1
slug: "frontend-index-html"
primary_target: "frontend/index.html"
related_targets: ["frontend/style.css","frontend/app.js"]
---

# Surface: GraphRAG Konservasi app shell (frontend/index.html)

Mode: Operate. Audience: examiners in a live 10-minute demo and general conservation users, viewed mostly on a classroom projector (bright room). Task: ask, flip Reasoning, explore graph, read KPIs, run SPARQL. Constraint: every existing function keeps working; layout, nav and controls stay standard web components.

## Direction contract

THESIS: Every answer is issued like an annex to a decree: numbered findings, cited grounds, and each rule-derived conclusion stamped with its rule number. Refuses the dark SaaS dashboard with teal accent and glowing cards.

OWN-WORLD: White document stock ground, black ink, hairline grey rulings, a black letterhead band closed by a double rule. Stamp cobalt is the one signature colour and means "inferred by a rule" everywhere; IUCN red/orange only for status. Atkinson Hyperlegible Next for all UI, its Mono for codes, URIs and numbers in tables. Square corners, ruled tables, no shadows-as-cards.

STORY: The viewer sees a question answered from the graph, sees which lines are explicit and which carry a cobalt rule stamp, flips the switch and watches the stamps appear or the conclusions drop to a voided "butuh R7" state, then trusts the KPIs because the same marks run through the dashboard.

FIRST VIEWPORT: Letterhead across the top: product name left, backend status and triple count under it, Reasoning switch at right as a bordered labelled control. Tabs under the double rule. Ask tab: question field full width with the black submit button, example questions below as plain ruled list chips; answer column left, "Dasar fakta" ruled table right with a stamp column.

FORM: Indonesian decree annex (lampiran), 6th on the ordered list (herbarium label, IUCN red data book, Rupabumi map legend, park signage, field notebook, decree annex, Wallace plates). seed:ac9af9c468462d7a. Signature move: the cobalt double-ring rule stamp, pressed onto inferred rows, edges and KPIs when Reasoning turns on (scale 1.12 to 1, 180 ms). Raises: KPI numerals at display size with small labels (from variable-font-specimen); identical layout in both modes so only the stamp layer differs (from botanical folio); stable mono entity code under every label (from Saville catalog); voided "butuh R#" state instead of silent zeros when Reasoning is off (from ticket wallet).

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
