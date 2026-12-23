// Komponen antarmuka ala shadcn/ui (Select, Combobox, Tooltip) dalam JS biasa.
// Perilaku dan anatomi mengikuti shadcn (Radix): peran ARIA, navigasi keyboard,
// light-dismiss lewat Popover API. Gaya mengikuti DESIGN.md (sudut tegas, tanpa bayangan).

const ICON = {
  chevron: `<svg class="ui-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>`,
  check: `<svg class="ui-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>`,
  search: `<svg class="ui-icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>`,
};
const HAS_POPOVER = typeof HTMLElement !== "undefined" && "showPopover" in HTMLElement.prototype;
let uid = 0;
const nextId = (p) => `${p}-${++uid}`;

// Lapisan mengambang: diletakkan di bawah (atau di atas bila tak muat) elemen jangkar.
function placeBelow(panel, anchor, { matchWidth = true } = {}) {
  const r = anchor.getBoundingClientRect();
  if (matchWidth) panel.style.minWidth = `${r.width}px`;
  const h = panel.offsetHeight, w = panel.offsetWidth;
  const below = innerHeight - r.bottom, gap = 4;
  const top = below < h + gap && r.top > below ? r.top - h - gap : r.bottom + gap;
  const left = Math.min(Math.max(8, r.left), innerWidth - w - 8);
  panel.style.top = `${Math.round(top)}px`;
  panel.style.left = `${Math.round(left)}px`;
}

function makeFloating(cls) {
  const el = document.createElement("div");
  el.className = `ui-float ${cls}`;
  if (HAS_POPOVER) el.popover = "auto";
  else el.hidden = true;
  document.body.append(el);
  return el;
}
const openFloat = (el) => (HAS_POPOVER ? el.showPopover() : (el.hidden = false));
const closeFloat = (el) => { if (HAS_POPOVER) { if (el.matches(":popover-open")) el.hidePopover(); } else el.hidden = true; };
const isOpen = (el) => (HAS_POPOVER ? el.matches(":popover-open") : !el.hidden);

// Navigasi daftar bersama untuk Select dan Combobox.
function listNav(list, getActive, setActive) {
  return (e) => {
    const opts = [...list.querySelectorAll('[role="option"]:not([hidden])')];
    if (!opts.length) return false;
    const i = opts.indexOf(getActive());
    const go = { ArrowDown: Math.min(i + 1, opts.length - 1), ArrowUp: Math.max(i - 1, 0), Home: 0, End: opts.length - 1 }[e.key];
    if (go === undefined) return false;
    e.preventDefault();
    setActive(opts[i < 0 && e.key === "ArrowUp" ? opts.length - 1 : go]);
    return true;
  };
}

// ------------------------------------------------------------------ Select
// Membungkus <select> asli: tetap jadi sumber nilai & event "change".
function enhanceSelect(select) {
  const listId = nextId("lb");
  const trigger = document.createElement("button");
  trigger.type = "button";
  trigger.className = "ui-select";
  trigger.setAttribute("role", "combobox");
  trigger.setAttribute("aria-haspopup", "listbox");
  trigger.setAttribute("aria-expanded", "false");
  trigger.setAttribute("aria-controls", listId);
  const label = document.querySelector(`label[for="${select.id}"]`);
  if (label) { label.id ||= nextId("lbl"); trigger.setAttribute("aria-labelledby", `${label.id} ${trigger.id = nextId("sel")}`); label.htmlFor = trigger.id; }
  trigger.innerHTML = `<span class="ui-value"></span>${ICON.chevron}`;
  select.hidden = true;
  select.tabIndex = -1;
  select.after(trigger);

  const list = makeFloating("ui-listbox");
  list.id = listId;
  list.setAttribute("role", "listbox");
  if (label) list.setAttribute("aria-labelledby", label.id);
  let active = null, typed = "", typedAt = 0;

  const render = () => {
    list.innerHTML = [...select.options].map((o, i) =>
      `<div role="option" id="${listId}-${i}" data-i="${i}" aria-selected="${o.selected}">${ICON.check}<span>${o.textContent}</span></div>`).join("");
    trigger.querySelector(".ui-value").textContent = select.selectedOptions[0]?.textContent ?? "";
  };
  const setActive = (opt) => {
    list.querySelectorAll(".is-active").forEach((o) => o.classList.remove("is-active"));
    active = opt;
    if (!opt) return trigger.removeAttribute("aria-activedescendant");
    opt.classList.add("is-active");
    trigger.setAttribute("aria-activedescendant", opt.id);
    opt.scrollIntoView({ block: "nearest" });
  };
  const open = () => {
    render(); openFloat(list); placeBelow(list, trigger);
    trigger.setAttribute("aria-expanded", "true");
    setActive(list.querySelector('[aria-selected="true"]') || list.querySelector('[role="option"]'));
  };
  const close = () => { closeFloat(list); trigger.setAttribute("aria-expanded", "false"); setActive(null); };
  const choose = (opt) => {
    const i = +opt.dataset.i;
    if (select.selectedIndex !== i) { select.selectedIndex = i; select.dispatchEvent(new Event("change", { bubbles: true })); }
    render(); close(); trigger.focus();
  };
  const nav = listNav(list, () => active, setActive);

  trigger.addEventListener("click", () => (isOpen(list) ? close() : open()));
  trigger.addEventListener("keydown", (e) => {
    if (!isOpen(list)) {
      if (["ArrowDown", "ArrowUp", "Enter", " "].includes(e.key)) { e.preventDefault(); open(); }
      return;
    }
    if (nav(e)) return;
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); if (active) choose(active); }
    else if (e.key === "Escape") { e.preventDefault(); close(); }
    else if (e.key === "Tab") close();
    else if (e.key.length === 1) { // typeahead
      typed = Date.now() - typedAt > 600 ? e.key.toLowerCase() : typed + e.key.toLowerCase();
      typedAt = Date.now();
      const hit = [...list.querySelectorAll('[role="option"]')].find((o) => o.textContent.toLowerCase().startsWith(typed));
      if (hit) setActive(hit);
    }
  });
  list.addEventListener("pointermove", (e) => { const o = e.target.closest('[role="option"]'); if (o && o !== active) setActive(o); });
  list.addEventListener("click", (e) => { const o = e.target.closest('[role="option"]'); if (o) choose(o); });
  list.addEventListener("toggle", (e) => { if (e.newState === "closed") { trigger.setAttribute("aria-expanded", "false"); setActive(null); } });
  addEventListener("resize", () => isOpen(list) && placeBelow(list, trigger));
  addEventListener("scroll", () => isOpen(list) && placeBelow(list, trigger), true);

  // Opsi diisi ulang oleh kode lain: cukup panggil refresh().
  const refresh = render;
  render();
  return { refresh };
}

// ------------------------------------------------------------------ Combobox
// Input teks + daftar saran yang tersaring dan dikelompokkan (pengganti <datalist>).
function enhanceCombobox(input, { onPick } = {}) {
  const listId = nextId("cb");
  input.setAttribute("role", "combobox");
  input.setAttribute("aria-autocomplete", "list");
  input.setAttribute("aria-expanded", "false");
  input.setAttribute("aria-controls", listId);
  input.autocomplete = "off";
  input.removeAttribute("list");
  const wrap = document.createElement("span");
  wrap.className = "ui-combobox";
  input.before(wrap);
  wrap.insertAdjacentHTML("afterbegin", ICON.search);
  wrap.append(input);

  const list = makeFloating("ui-listbox ui-command");
  list.id = listId;
  list.setAttribute("role", "listbox");
  let items = [], active = null;

  const setActive = (opt) => {
    list.querySelectorAll(".is-active").forEach((o) => o.classList.remove("is-active"));
    active = opt;
    if (!opt) return input.removeAttribute("aria-activedescendant");
    opt.classList.add("is-active");
    input.setAttribute("aria-activedescendant", opt.id);
    opt.scrollIntoView({ block: "nearest" });
  };
  const render = () => {
    const q = input.value.trim().toLowerCase();
    const hits = items.filter((it) => !q || it.label.toLowerCase().includes(q) || it.hint?.toLowerCase().includes(q)).slice(0, 60);
    const groups = new Map();
    hits.forEach((it, i) => { if (!groups.has(it.group)) groups.set(it.group, []); groups.get(it.group).push([it, i]); });
    list.innerHTML = hits.length
      ? [...groups].map(([g, rows]) => `<div role="group" aria-label="${g}"><div class="ui-group" aria-hidden="true">${g}</div>${
          rows.map(([it, i]) => `<div role="option" id="${listId}-${i}" data-v="${it.label.replace(/"/g, "&quot;")}" aria-selected="false"><span>${it.label}</span></div>`).join("")}</div>`).join("")
      : `<div class="ui-empty">Tidak ada entitas yang cocok.</div>`;
    setActive(null);
  };
  const open = () => { render(); openFloat(list); placeBelow(list, input.closest(".ui-combobox") || input); input.setAttribute("aria-expanded", "true"); };
  const close = () => { closeFloat(list); input.setAttribute("aria-expanded", "false"); setActive(null); };
  const choose = (opt) => { input.value = opt.dataset.v; close(); onPick?.(opt.dataset.v); };
  const nav = listNav(list, () => active, setActive);

  input.addEventListener("input", () => (isOpen(list) ? (render(), placeBelow(list, wrap)) : open()));
  input.addEventListener("focus", () => { if (!isOpen(list)) open(); });
  input.addEventListener("click", () => { if (!isOpen(list)) open(); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" && !isOpen(list)) { e.preventDefault(); open(); return; }
    if (isOpen(list) && nav(e)) return;
    if (e.key === "Enter") { if (isOpen(list) && active) { e.preventDefault(); e.stopImmediatePropagation(); choose(active); } else close(); }
    else if (e.key === "Escape") { if (isOpen(list)) { e.preventDefault(); close(); } else input.value = ""; }
    else if (e.key === "Tab") close();
  });
  // Mencegah input kehilangan fokus saat opsi diklik.
  list.addEventListener("pointerdown", (e) => e.preventDefault());
  list.addEventListener("pointermove", (e) => { const o = e.target.closest('[role="option"]'); if (o && o !== active) setActive(o); });
  list.addEventListener("click", (e) => { const o = e.target.closest('[role="option"]'); if (o) choose(o); });
  list.addEventListener("toggle", (e) => { if (e.newState === "closed") input.setAttribute("aria-expanded", "false"); });
  addEventListener("resize", () => isOpen(list) && placeBelow(list, wrap));
  addEventListener("scroll", () => isOpen(list) && placeBelow(list, wrap), true);

  return { setItems: (next) => { items = next; if (isOpen(list)) render(); }, close };
}

// ------------------------------------------------------------------ Tooltip
// Satu tooltip bersama untuk semua elemen ber-atribut data-tip (pengganti title=).
// Muncul saat hover (jeda 500 ms, langsung bila berpindah antar pemicu) dan saat fokus keyboard.
function initTooltips(root = document) {
  const tip = document.createElement("div");
  tip.className = "ui-tooltip";
  tip.id = nextId("tip");
  tip.setAttribute("role", "tooltip");
  if (HAS_POPOVER) tip.popover = "manual"; else tip.hidden = true;
  document.body.append(tip);
  let timer = 0, current = null, warmUntil = 0;

  const show = (el) => {
    current = el;
    tip.textContent = el.dataset.tip;
    el.setAttribute("aria-describedby", tip.id);
    if (HAS_POPOVER) { if (!tip.matches(":popover-open")) tip.showPopover(); } else tip.hidden = false;
    const r = el.getBoundingClientRect(), h = tip.offsetHeight, w = tip.offsetWidth, gap = 6;
    const above = r.top > h + gap + 8;
    tip.dataset.side = above ? "top" : "bottom";
    tip.style.top = `${Math.round(above ? r.top - h - gap : r.bottom + gap)}px`;
    tip.style.left = `${Math.round(Math.min(Math.max(8, r.left + r.width / 2 - w / 2), innerWidth - w - 8))}px`;
  };
  const hide = () => {
    clearTimeout(timer);
    if (current) { current.removeAttribute("aria-describedby"); warmUntil = Date.now() + 300; }
    current = null;
    if (HAS_POPOVER) { if (tip.matches(":popover-open")) tip.hidePopover(); } else tip.hidden = true;
  };
  const target = (e) => e.target.closest?.("[data-tip]");

  root.addEventListener("pointerover", (e) => {
    const el = target(e);
    if (!el || el === current) return;
    clearTimeout(timer);
    timer = setTimeout(() => show(el), Date.now() < warmUntil || current ? 0 : 500);
  });
  root.addEventListener("pointerout", (e) => { const el = target(e); if (el && !el.contains(e.relatedTarget)) hide(); });
  root.addEventListener("focusin", (e) => { const el = target(e); if (el) show(el); });
  root.addEventListener("focusout", (e) => { if (target(e)) hide(); });
  addEventListener("keydown", (e) => e.key === "Escape" && current && hide());
  addEventListener("scroll", hide, true);
  // Klik, ganti tab, atau elemen pemicu hilang dari layar: tooltip ditutup.
  addEventListener("pointerdown", hide, true);
  document.addEventListener("visibilitychange", hide);
  new MutationObserver(() => { if (current && !current.isConnected || current?.closest("[hidden]")) hide(); })
    .observe(document.body, { subtree: true, attributes: true, attributeFilter: ["hidden"], childList: true });
}

window.UI = { enhanceSelect, enhanceCombobox, initTooltips };
