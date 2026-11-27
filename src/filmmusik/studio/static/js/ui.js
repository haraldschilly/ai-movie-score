// Small DOM helpers, number formats and the LCARS tooltip.

export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

/** el("div.block.grow#id", {onclick}, "Text", child) */
export function el(spec, attrs = {}, ...children) {
  const [head, id] = spec.split("#");
  const [tag, ...classes] = head.split(".");
  const node = document.createElement(tag || "div");
  if (classes.length) node.className = classes.join(" ");
  if (id) node.id = id;
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (k === "style" && typeof v === "object") Object.assign(node.style, v);
    else if (k === "dataset") Object.assign(node.dataset, v);
    else node.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return node;
}

export const pad = (n, w = 2) => String(Math.max(0, Math.floor(n))).padStart(w, "0");
export const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

/** 12.43 -> "00:12" and ".4" */
export function fmtTime(sec) {
  const s = Math.max(0, sec || 0);
  return { main: `${pad(s / 60)}:${pad(s % 60)}`, tenth: `.${Math.floor((s * 10) % 10)}` };
}

export const upper = (s) => (s || "").toLocaleUpperCase("de-DE");

/** Tooltips for every [data-tip] element, LCARS style. */
export function initTooltips() {
  const tip = $("#tooltip");
  let current = null;
  let timer = null;
  const hide = () => {
    clearTimeout(timer);
    tip.classList.remove("show");
    current = null;
  };
  document.addEventListener("mouseover", (e) => {
    const target = e.target.closest("[data-tip]");
    if (target === current) return;
    hide();
    if (!target) return;
    current = target;
    timer = setTimeout(() => {
      tip.textContent = target.dataset.tip;
      const r = target.getBoundingClientRect();
      tip.style.left = "0px";
      tip.style.top = "0px";
      tip.classList.add("show");
      const t = tip.getBoundingClientRect();
      let x = r.left + Math.min(r.width / 2, 40);
      let y = r.bottom + 8;
      if (y + t.height > innerHeight - 8) y = r.top - t.height - 8;
      if (x + t.width > innerWidth - 8) x = innerWidth - t.width - 8;
      tip.style.left = `${Math.max(8, x)}px`;
      tip.style.top = `${Math.max(8, y)}px`;
    }, 450);
  });
  document.addEventListener("mousedown", hide);
  document.addEventListener("keydown", hide);
}
