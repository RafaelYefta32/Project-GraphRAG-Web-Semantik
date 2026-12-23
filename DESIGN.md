---
name: GraphRAG Konservasi Satwa Terancam Punah
description: Answers from a conservation knowledge graph, issued like an annex to a decree, with every rule-derived conclusion stamped.
colors:
  paper: "#fbfbf8"
  sheet: "#ffffff"
  wash: "#f1f2ee"
  ink: "#16181c"
  ink-2: "#41474f"
  rule: "#c9ccd1"
  rule-soft: "#e3e5e8"
  stamp-cobalt: "#2346b8"
  stamp-wash: "#e9edf9"
  void-grey: "#6a7078"
  iucn-cr: "#b3261e"
  iucn-en: "#b85a0a"
  iucn-vu: "#8a6d00"
  iucn-nt: "#5c7d4a"
  iucn-lc: "#1d6b3f"
typography:
  display:
    fontFamily: "Atkinson Hyperlegible Next, Segoe UI, system-ui, sans-serif"
    fontSize: "3rem"
    fontWeight: 800
    lineHeight: 1
    letterSpacing: "-0.02em"
  headline:
    fontFamily: "Atkinson Hyperlegible Next, Segoe UI, system-ui, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 800
    lineHeight: 1.2
    letterSpacing: "-0.01em"
  title:
    fontFamily: "Atkinson Hyperlegible Next, Segoe UI, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 800
    lineHeight: 1.2
  body:
    fontFamily: "Atkinson Hyperlegible Next, Segoe UI, system-ui, sans-serif"
    fontSize: "18px"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "tnum"
  label:
    fontFamily: "Atkinson Hyperlegible Next, Segoe UI, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 600
    lineHeight: 1.2
  mono:
    fontFamily: "Atkinson Hyperlegible Mono, ui-monospace, Consolas, monospace"
    fontSize: "0.86em"
    fontWeight: 400
rounded:
  none: "0px"
  stamp: "999px"
spacing:
  xs: "0.35rem"
  sm: "0.6rem"
  md: "1rem"
  gap: "1.5rem"
  section: "1.75rem"
  page-inline: "2rem"
components:
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.sheet}"
    typography: "{typography.label}"
    rounded: "{rounded.none}"
    padding: "0.7rem 1.2rem"
  button-primary-hover:
    backgroundColor: "#2d3239"
  button-secondary:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "0.7rem 1.2rem"
  button-secondary-hover:
    backgroundColor: "{colors.wash}"
  input-ask:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "0.85rem 1rem"
  chip-example:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "0.45rem 0.7rem"
  chip-example-hover:
    backgroundColor: "{colors.wash}"
  tab:
    textColor: "{colors.ink-2}"
    padding: "0.95rem 1.2rem 0.8rem"
  tab-selected:
    textColor: "{colors.ink}"
  rule-stamp:
    textColor: "{colors.stamp-cobalt}"
    rounded: "{rounded.stamp}"
    height: "2.6rem"
  rule-stamp-void:
    textColor: "{colors.void-grey}"
    rounded: "{rounded.stamp}"
    height: "2.3rem"
  iucn-badge-cr:
    backgroundColor: "{colors.iucn-cr}"
    textColor: "{colors.sheet}"
    rounded: "{rounded.none}"
    padding: "0.25rem 0.4rem"
  letterhead:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    padding: "1.1rem 2rem"
---

# Design System: GraphRAG Konservasi Satwa Terancam Punah

## Overview

**Creative North Star: "Lampiran Keputusan" (the decree annex)**

The interface is an official document, not a dashboard. White document stock, black ink, hairline grey rulings and a black letterhead band: every answer reads like an annex attached to a decree, with numbered findings, a ruled table of grounds, and each conclusion that a rule (R1 to R9) derived pressed with a cobalt double-ring stamp carrying the rule number. The one thing the product must show at a glance, explicit versus inferred knowledge, is carried by that stamp layer and nothing else.

Density is that of a working register: ruled tables, tabular numerals, sections divided by a 2px ink rule and a bold caption rather than by boxes. Size and contrast are tuned for a classroom projector first (18px root, ink at roughly 17:1, secondary ink at 9.5:1). Layout is identical with Reasoning on and off; only the stamp layer changes, and when Reasoning is off a rule-dependent conclusion becomes a voided dashed "butuh R#" stamp instead of a silent zero. The world refuses the dark SaaS dashboard with teal accent and glowing cards.

**Key Characteristics:**
- Paper ground, ink type, grey hairline rulings; square corners everywhere except the round stamp.
- Cobalt means "inferred by a rule" and is used for nothing else.
- IUCN status colours appear only on IUCN status marks.
- Sections are annex sections: a 2px ink top rule and a caption, never a floating card.
- Mono face only for codes, counts, URIs and entity identifiers.

## Colors

A monochrome document palette with one signature colour (stamp cobalt) and a reserved status set (IUCN).

### Primary
- **Stamp Cobalt** (stamp-cobalt): the rule stamp ring and text, inferred graph edges (dashed) and inferred-class nodes, "with Reasoning" chart series, inferred KPI numerals, the Reasoning switch when on, and the focus ring. Its meaning is fixed: a rule produced this.
- **Stamp Wash** (stamp-wash): background of inferred rows in fact tables, and text selection.

### Neutral
- **Ink** (ink): all primary text, the letterhead band, primary buttons, section rules, the selected-tab underline, explicit graph nodes.
- **Secondary Ink** (ink-2): secondary text, captions, unselected tabs, explicit graph edges and their labels, the explicit chart series.
- **Document Paper** (paper): the page ground and letterhead text.
- **Sheet White** (sheet): fields, table headers, graph canvas, secondary buttons, the Reasoning slip.
- **Wash** (wash): hover fill for rows, chips and secondary buttons; inline code ground.
- **Rule Grey** (rule): hairline dividers under the tabs, answer meta and KPI rows; chip and ghost-button strokes.
- **Soft Rule** (rule-soft): table row dividers, chart gridlines, graph frame.
- **Void Grey** (void-grey): the voided "butuh R#" stamp and voided KPI numerals when Reasoning is off.

### IUCN status (reserved)
- **Critically Endangered** (iucn-cr), **Endangered** (iucn-en), **Vulnerable** (iucn-vu), **Near Threatened** (iucn-nt), **Least Concern** (iucn-lc): IUCN badges, IUCN status nodes in the graph, the IUCN doughnut and "Takson CR" series. CR red also marks out-of-scope / no-facts answer status; LC green doubles as the "grounded" answer status and the backend-ok check.

### Named Rules
**The One Meaning Rule.** Cobalt marks rule-inferred knowledge and nothing else. Category, emphasis, links and decoration never use it; the focus ring and the on-state of the Reasoning switch are the only interface uses, and both belong to the reasoning story.

**The Reserved Status Rule.** IUCN colours appear only where an IUCN status is the thing shown. Graph categories are ink and greys told apart by shape; the Ekosistem doughnut is ink plus grey.

**The Not-Colour-Alone Rule.** Every inferred mark also differs in form: dashed and thicker edges, a stamp with the rule number, a labelled row tag. Every voided mark is dashed and labelled "butuh R#".

## Typography

**Display Font:** Atkinson Hyperlegible Next (with Segoe UI, system-ui)
**Body Font:** Atkinson Hyperlegible Next (with Segoe UI, system-ui)
**Label/Mono Font:** Atkinson Hyperlegible Mono (with ui-monospace, Consolas)

**Character:** One legibility-first humanist family carries the whole UI in four weights; its mono sibling is the register's typewriter, used for codes and counts. The root is 18px, so 1rem = 18px throughout.

### Hierarchy
- **Display** (800, 3rem = 54px, line-height 1, -0.02em): KPI numerals only.
- **Headline** (800, 1.75rem = 31.5px, 1.2): the product name in the letterhead.
- **Title** (800, 1.25rem = 22.5px, 1.2): annex section captions.
- **Body** (400, 18px, 1.5, tabular numerals): answers (max 72ch), table cells at 0.875rem, form text. The ask field runs at title size (1.25rem).
- **Label** (600 to 700, 0.875rem = 15.75px): tabs (600 at 1rem), meta captions, chips, legends, toolbar labels.
- **Mono** (400 to 700, 0.86em; stamps 700 at 0.9rem): rule codes in stamps, IUCN badges, triple counts, entity codes under table labels, SPARQL text, the ON/OFF state.

### Named Rules
**The Typewriter Rule.** Mono is for codes, identifiers and counts (R#, CR/EN, triple totals, local names, SPARQL). Status prose and labels stay in the UI face.

**The Stable Code Rule.** Every subject/object label in a fact table carries its mono entity code beneath it (0.8rem, secondary ink), so the same entity reads the same in both modes.

## Layout

A full-width letterhead band and a ruled tab strip sit above a centered content column capped at 1560px with 2rem side padding (1rem below 960px). Panels pad 1.75rem 2rem 2.5rem. The Ask tab is a two-column grid (1.1fr answer column : 1fr evidence column, 2rem gap); Graph Explorer is 3fr canvas : 1fr detail (min 280px, 1.5rem gap). Both collapse to one column below 960px. The dashboard opens with a four-column KPI register (two columns below 720px) under a 2px ink rule, then a three-column chart grid (one column below 1080px) with full-span wide sections, 1.5rem column gap and 2.25rem row gap. Within a column, sections stack at 1.75rem. Rhythm is ruled: hairlines separate rows, 2px ink rules open sections.

## Elevation & Depth

Flat. There are no shadows anywhere. Depth is conveyed by rules and tone: the black letterhead band, 2px ink rules opening sections and table heads, 1px grey hairlines between rows, and wash or stamp-wash fills for hover and inferred rows. The only motion with weight is the stamp press (scale 1.14 to 1, opacity 0.55 to 1, 200ms, cubic-bezier(.2,.8,.2,1)) when Reasoning is on, disabled under reduced motion.

### Named Rules
**The Ruled Not Raised Rule.** Separate with a rule, never with a shadow or a floating card.

## Shapes

Square corners (0px) on every field, button, chip, badge, tab, switch and graph box node. The round form is reserved for the stamp (999px, a 4px double ring) and the small backend status dot. The Reasoning switch is a square track with a square thumb. The letterhead closes with a black band, a 3px paper gap and a 2px ink rule above the tabs.

## Components

### Buttons
- **Shape:** square (0px), 2px ink border, 700 weight at 1rem, padding 0.7rem 1.2rem.
- **Primary:** ink fill, white text; hover deepens to #2d3239. One per action group (Tanya, Tampilkan, Jalankan kueri).
- **Secondary:** sheet fill, ink text and border; hover fills wash. Active nudges down 1px.
- **Ghost:** as secondary with a rule-grey border, for alternate actions (overview, compare).
- **Disabled/busy:** wash fill, secondary ink, progress cursor.

### Chips
- **Style:** example questions as plain ruled chips: sheet fill, 1px rule-grey stroke, 0.875rem text, padding 0.45rem 0.7rem.
- **State:** hover strokes ink and fills wash; active nudges 1px.

### Annex Sections (in place of cards)
- **Corner Style:** none; no box.
- **Border:** 2px ink rule on top only.
- **Header:** title-size caption left, secondary meta (counts, sources) right, baseline-aligned, padding 0.7rem 0 0.8rem.
- **Shadow Strategy:** none (see Elevation).

### Inputs / Fields
- **Ask field:** a 2px ink frame enclosing a title-size input and the primary submit button flush right.
- **Other fields:** sheet fill, 1px secondary-ink stroke, square, padding 0.55rem 0.75rem. SPARQL textarea uses a 2px ink frame and mono at 0.9rem.
- **Focus:** 3px stamp-cobalt outline (inset -3px inside the ask frame, 2px offset elsewhere).

### Overlays and Disclosure (frontend/ui.js)
Browser-default controls are replaced by shadcn/ui-style components written in plain JS: same anatomy, ARIA roles and keyboard model as shadcn (Radix), styled in this world. Every overlay opens in the top layer through the Popover API with light dismiss, and stays flat: 1px ink stroke, square corners, no shadow.
- **Select:** wraps the native `<select>` (still the source of value and `change`). Trigger is a `role="combobox"` button with a chevron that turns 180° when open; the listbox marks the chosen option with a cobalt check. Keys: Enter, Space, arrows, Home, End, typeahead, Escape, Tab.
- **Combobox (entity search):** input with a search icon and a listbox of suggestions filtered as you type, grouped by category under small secondary-ink captions; replaces `<datalist>`. Arrow keys move, Enter picks and loads the graph, Escape closes then clears.
- **Tooltip:** one shared ink tooltip (paper text, 0.8rem/600) for every `[data-tip]`, replacing `title=`. Opens after 500ms hover (instantly when moving between triggers) and on keyboard focus; closes on pointer down, Escape, scroll, or when the trigger is hidden. Vis.js node tooltips take the same look.
- **Evidence view switch:** a segmented control (1px ink frame, selected segment filled ink) choosing Fakta, Subgraf or Linked Open Data; one view at a time.
- **Collapsible:** `<details>` with a drawn chevron in place of the default triangle, turning 90° when open. Used for the pipeline trace, extra example questions and the per-query table.
- Overlays fade in over 0.1–0.12s with a 3px drop, removed under reduced motion.

### Navigation
- **Tabs:** 600 weight at 1rem, secondary ink; hover and selected go to ink; selected carries a 4px ink underline. The mode banner sits right-aligned in the same strip. Tabs scroll horizontally on narrow screens with snap.

### Letterhead and Reasoning Switch
The letterhead is a black band with the product name (headline) and one status line (UI face; mono only for the triple count, which shows 5.864 with Reasoning and 3.774 without). The Reasoning switch is a white paper slip with a 2px border (cobalt on hover): label, mono sub-label, a square switch track that fills cobalt when on, and a mono ON/OFF state.

### Rule Stamp (signature)
A round 4px double ring in stamp cobalt with the rule code in mono 700 at 0.9rem (2.6rem ring; small 2.3rem at 0.85rem). It appears inline after numbered answer findings, in the "Asal" column of fact tables, beside KPI labels and in the rule-comparison table. When Reasoning is off, rule-dependent items show the **void stamp**: a 2px dashed void-grey ring, wide pill, reading "butuh R#".

### Fact Table
Ruled register table at 0.875rem: sticky sheet header with a 2px ink bottom rule, soft-rule row dividers, wash on hover, stamp-wash on inferred rows, mono entity codes under labels, right-aligned numerals, cobalt bold deltas.

### IUCN Badge
Square mono 700 badge at 0.8rem, white text on the status colour, min 2.6ch.

### KPI Register
Display-size numeral, label with its rule stamp, and a mono note giving the other mode's value. Inferred KPIs turn cobalt with Reasoning on and void grey with it off.

### Graph (Vis.js)
Nodes are ink and greys distinguished by shape (taxon dot, area and law box, threat triangle, province/realm ellipse, evidence square); IUCN colour only on IUCN status diamonds; cobalt only on inferred-class nodes (star shape) and inferred edges. Inferred edges are cobalt, 2.5px, dashed 8/6; explicit edges are 1px secondary ink at 0.7 opacity. Edge labels are mono 14px with a white halo; labels inside box and ellipse nodes are white. Selection and hover borders are cobalt.

### Charts (Chart.js)
UI face at 14px in secondary ink, soft-rule gridlines. Explicit series use secondary ink, "with Reasoning" series cobalt, "without Reasoning" a light void grey; IUCN charts use the status colours. Priority areas are marked "[R6]" in the label text.

## Do's and Don'ts

### Do:
- **Do** use stamp cobalt only for rule-inferred facts, edges, classes, KPIs and series, and pair it with a non-colour cue (stamp, dash, label).
- **Do** open every section with a 2px ink rule and a title-size caption; separate rows with 1px hairlines.
- **Do** keep the layout identical in both Reasoning modes and show "butuh R#" void stamps rather than silent zeros when Reasoning is off.
- **Do** set codes, counts and entity identifiers in Atkinson Hyperlegible Mono and everything else in Atkinson Hyperlegible Next, at an 18px root.
- **Do** keep every corner square except the stamp ring.

### Don't:
- **Don't** use cobalt for categories, links, emphasis or decoration.
- **Don't** colour graph categories or non-IUCN charts with IUCN status colours.
- **Don't** add shadows, floating cards, rounded containers or glows; this world refuses the dark SaaS dashboard with teal accent and glowing cards.
- **Don't** put glyph icons or emoji in text to carry meaning; use the stamp or a bracketed rule code such as "[R6]". (Vis.js node shapes, including the cobalt star for inferred classes, are graph geometry, not glyphs.)
- **Don't** set status prose in mono.

<!-- Known gap: Atkinson Hyperlegible Next/Mono (Google Fonts), Vis.js 9.1.9 and Chart.js 4.4.1 load from CDNs; offline the UI falls back to Segoe UI / Consolas and the graph and charts do not render. Self-hosting awaits user permission to download. -->
