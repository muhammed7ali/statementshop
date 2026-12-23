/*
 * STATEMND — collaboration rail.
 * Garments hang from a sagging cable and slide along it as you scroll, swinging from their hooks.
 * The scroll/sway physics are the same as the original "django-hanging-rail" app.
 * Selling goes through the shop's real cart (SM.post → /cart/add/) so stock, sizes and prices are always real.
 */
(() => {
  "use strict";
  const root = document.getElementById("rail");
  const dataEl = document.getElementById("rail-data");
  if (!root || !dataEl) return;

  const data = JSON.parse(dataEl.textContent);
  const reduce = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const $ = (sel, scope = document) => scope.querySelector(sel);

  /* =====================================================================================
   * 1. The rail
   * ===================================================================================== */
  const scroller = $(".rail-scroll", root);
  const stage = $(".rail-stage", root);
  const cable = stage && $(".rail-cable", stage);
  const items = [...root.querySelectorAll(".rail-item")];
  const hangs = items.map((li) => li.querySelector(".rail-hang"));
  const swings = items.map((li) => li.querySelector(".rail-swing"));
  const dots = [...root.querySelectorAll("[data-dot]")];
  const nameEl = $("#rail-current-name");
  const subEl = $("#rail-current-sub");
  let active = -1;

  // Same numbers as the <path> in the template: a quadratic curve that sags in the middle.
  const VB_W = 1600, VB_H = 200, P0 = [-50, 40], P1 = [800, 110], P2 = [1650, 35];
  const HOOK_REST = 4; // px the hook sits into the cable

  /** y (in SVG units) of the cable at horizontal position frac (0..1) across the stage. */
  function cableY(frac) {
    const t = Math.min(1, Math.max(0, (frac * VB_W - P0[0]) / (P2[0] - P0[0])));
    const u = 1 - t;
    return u * u * P0[1] + 2 * u * t * P1[1] + t * t * P2[1];
  }

  function setActive(i) {
    if (i === active) return;
    active = i;
    items.forEach((li, n) => li.classList.toggle("is-active", n === i));
    dots.forEach((d, n) => d.setAttribute("aria-current", String(n === i)));
    if (data[i]) {
      if (nameEl) nameEl.textContent = data[i].name;
      if (subEl) subEl.textContent = data[i].tagline || data[i].colour || "";
    }
  }

  /** Each garment rides the cable: its vertical position follows the curve under it. */
  function layout() {
    if (!stage || !items.length) return;
    const sr = stage.getBoundingClientRect();
    const W = sr.width || 1;
    const k = ((cable && cable.getBoundingClientRect().height) || VB_H) / VB_H;
    const rects = items.map((li) => li.getBoundingClientRect()); // read everything first…
    let best = 0, bestDist = Infinity;
    rects.forEach((r, i) => {
      const cx = (r.left + r.width / 2 - sr.left) / W;
      hangs[i].style.transform = `translateY(${(cableY(cx) * k - HOOK_REST).toFixed(1)}px)`; // …then write
      const d = Math.abs(cx - 0.5);
      if (d < bestDist) { bestDist = d; best = i; }
    });
    setActive(best);
  }

  // Sway physics (unchanged from the original rail): scrolling pushes the hangers, a spring pulls them back.
  const SWAY = 1;
  let last = scroller ? scroller.scrollLeft : 0, angle = 0, vel = 0, swaying = false;
  function tick() {
    const x = scroller.scrollLeft;
    vel += -(x - last) * 0.09 * SWAY; last = x;
    vel += -angle * 0.06; vel *= 0.92; angle += vel;
    angle = Math.max(-24, Math.min(24, angle));
    swings.forEach((s, i) => { s.style.transform = `rotate(${(angle * (1 + 0.14 * Math.sin(i * 1.7))).toFixed(2)}deg)`; });
    if (Math.abs(angle) > 0.01 || Math.abs(vel) > 0.01) requestAnimationFrame(tick); else swaying = false;
  }
  function startSway() {
    if (reduce || swaying) return;
    swaying = true;
    requestAnimationFrame(tick);
  }

  let queued = false;
  function onScroll() {
    if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; layout(); }); }
    startSway();
  }

  function goTo(i) {
    if (!scroller || !items.length) return;
    i = Math.max(0, Math.min(items.length - 1, i));
    const li = items[i];
    const left = li.offsetLeft + li.offsetWidth / 2 - scroller.clientWidth / 2;
    if (typeof scroller.scrollTo === "function") scroller.scrollTo({ left, behavior: reduce ? "auto" : "smooth" });
    else scroller.scrollLeft = left;
  }

  if (scroller) {
    scroller.addEventListener("scroll", onScroll, { passive: true });

    // Mouse drag to scroll (touch already scrolls natively). A drag must not count as a click.
    let down = false, sx = 0, sl = 0, moved = false;
    scroller.addEventListener("pointerdown", (e) => {
      if (e.pointerType !== "mouse") return;
      down = true; moved = false; sx = e.clientX; sl = scroller.scrollLeft;
    });
    window.addEventListener("pointermove", (e) => {
      if (!down) return;
      const d = e.clientX - sx;
      if (Math.abs(d) > 5) { moved = true; scroller.classList.add("is-drag"); }
      scroller.scrollLeft = sl - d;
    });
    window.addEventListener("pointerup", () => { down = false; scroller.classList.remove("is-drag"); });
    scroller.addEventListener("click", (e) => { if (moved) { e.stopPropagation(); e.preventDefault(); moved = false; } }, true);
  }

  dots.forEach((d) => d.addEventListener("click", () => goTo(Number(d.dataset.dot))));
  const prev = $("#rail-prev"), next = $("#rail-next");
  if (prev) prev.addEventListener("click", () => goTo(Math.max(0, active) - 1));
  if (next) next.addEventListener("click", () => goTo(Math.max(0, active) + 1));

  layout();
  window.addEventListener("resize", layout);
  window.addEventListener("load", layout);
  if (window.ResizeObserver && stage) new ResizeObserver(layout).observe(stage);

  /* =====================================================================================
   * 2. Inspector panel (garment details + add to bag)
   * ===================================================================================== */
  const insp = $("#inspector");
  const backdrop = $("#insp-backdrop");
  if (!insp) return;
  const E = {
    img: $("#insp-img"), badge: $("#insp-badge"), views: $("#insp-views"), name: $("#insp-name"),
    tagline: $("#insp-tagline"), price: $("#insp-price"), blurb: $("#insp-blurb"), specs: $("#insp-specs"),
    colorsWrap: $("#insp-colors-wrap"), colors: $("#insp-colors"), sizes: $("#insp-sizes"),
    hint: $("#insp-hint"), add: $("#insp-add"), link: $("#insp-link"), close: $("#insp-close"),
  };
  let cur = null, view = "rail", colour = "", size = null, lastFocus = null;

  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  };
  const setHint = (text, isError) => {
    E.hint.textContent = text || "";
    E.hint.className = "text-[12px] font-sans mt-3 min-h-[18px] " + (isError ? "text-error" : "text-on-surface-variant");
  };
  const currentVariant = () => cur.variants.find((v) => v.color === colour && v.size === size);

  function renderViews() {
    const keys = Object.keys(cur.views);
    E.views.replaceChildren();
    E.views.classList.toggle("hidden", keys.length < 2);
    const labels = { rail: "On the rail", front: "Front", back: "Back" };
    keys.forEach((k) => {
      const b = el("button", "chip" + (k === view ? " is-active" : ""), labels[k] || k);
      b.type = "button";
      b.setAttribute("aria-pressed", String(k === view));
      b.addEventListener("click", () => { view = k; E.img.src = cur.views[k]; renderViews(); });
      E.views.appendChild(b);
    });
  }

  function renderColours() {
    const names = [];
    cur.variants.forEach((v) => { if (!names.includes(v.color)) names.push(v.color); });
    const show = names.length > 1;
    E.colorsWrap.classList.toggle("hidden", !show);
    E.colors.replaceChildren();
    if (!show) return;
    names.forEach((n) => {
      const hex = (cur.variants.find((v) => v.color === n) || {}).hex || "#1a1a1a";
      const b = el("button", "w-9 h-9 border " + (n === colour ? "border-primary ring-2 ring-offset-2 ring-primary" : "border-outline-variant"));
      b.type = "button"; b.title = n; b.style.background = hex;
      b.setAttribute("aria-label", n); b.setAttribute("aria-pressed", String(n === colour));
      b.addEventListener("click", () => {
        colour = n;
        if (!cur.variants.find((v) => v.color === colour && v.size === size && v.stock > 0)) size = null;
        renderColours(); renderSizes();
      });
      E.colors.appendChild(b);
    });
  }

  function renderSizes() {
    E.sizes.replaceChildren();
    cur.variants.filter((v) => v.color === colour).forEach((v) => {
      const out = v.stock <= 0;
      const b = el("button", "chip" + (v.size === size ? " is-active" : "") + (out ? " is-disabled" : ""), v.size);
      b.type = "button"; b.disabled = out;
      b.setAttribute("aria-pressed", String(v.size === size));
      b.addEventListener("click", () => { size = v.size; setHint(""); renderSizes(); });
      E.sizes.appendChild(b);
    });
    const v = size ? currentVariant() : null;
    if (cur.soldOut) setHint("Currently sold out.", true);
    else if (v && v.stock > 0 && v.stock <= 3) setHint(`Only ${v.stock} left in this size.`, false);
    else if (!size) setHint("");
  }

  function fill(i) {
    cur = data[i];
    view = "rail";
    E.img.src = cur.views.rail;
    E.img.alt = cur.name;
    E.badge.textContent = cur.badge || "";
    E.badge.classList.toggle("hidden", !cur.badge);
    E.name.textContent = cur.name;
    E.tagline.textContent = [cur.colour, cur.tagline].filter(Boolean).join(" · ");
    E.price.textContent = cur.price;
    E.blurb.textContent = cur.blurb || "";
    E.blurb.classList.toggle("hidden", !cur.blurb);
    E.link.href = cur.url;

    E.specs.replaceChildren();
    E.specs.classList.toggle("hidden", !cur.specs.length);
    cur.specs.forEach((s) => {
      const cell = el("div", "bg-surface-container-lowest p-4");
      cell.appendChild(el("dt", "font-sans text-[10px] tracking-[0.12em] uppercase text-on-surface-variant", s.label));
      cell.appendChild(el("dd", "font-sans text-[14px] text-on-surface mt-1", s.value));
      E.specs.appendChild(cell);
    });

    const inStockColour = cur.variants.find((v) => v.stock > 0);
    colour = (inStockColour || cur.variants[0] || { color: "" }).color;
    size = null;
    const free = cur.variants.filter((v) => v.color === colour && v.stock > 0);
    if (free.length === 1) size = free[0].size; // one-size items need no extra click
    renderViews(); renderColours(); renderSizes();
    E.add.disabled = cur.soldOut;
    E.add.textContent = cur.soldOut ? "Sold out" : "Add to bag";
  }

  function openInspector(i, trigger) {
    if (!data[i]) return;
    fill(i);
    lastFocus = trigger || document.activeElement;
    backdrop.classList.remove("hidden");
    insp.removeAttribute("inert");
    requestAnimationFrame(() => { backdrop.classList.remove("opacity-0"); insp.classList.remove("-translate-x-full"); });
    document.body.classList.add("overflow-hidden");
    setTimeout(() => E.close && E.close.focus(), 60);
  }

  function closeInspector() {
    if (insp.hasAttribute("inert")) return;
    backdrop.classList.add("opacity-0");
    insp.classList.add("-translate-x-full");
    insp.setAttribute("inert", "");
    document.body.classList.remove("overflow-hidden");
    setTimeout(() => { if (insp.hasAttribute("inert")) backdrop.classList.add("hidden"); }, 400);
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }

  E.add.addEventListener("click", async () => {
    if (!cur || cur.soldOut) return;
    const v = size ? currentVariant() : null;
    if (!v) {
      setHint("Please select a size.", true);
      const first = E.sizes.querySelector("button:not(:disabled)");
      if (first) first.focus();
      return;
    }
    E.add.disabled = true;
    try {
      const out = await SM.post(root.dataset.addUrl, { variant_id: v.id, quantity: 1 });
      SM.renderDrawer(out);
      if (out.ok) { closeInspector(); SM.openCart(); }
      else SM.toast(out.message || "Couldn't add that item.", true);
    } catch (e) {
      SM.toast("Something went wrong. Please try again.", true);
    } finally {
      E.add.disabled = !!(cur && cur.soldOut);
    }
  });

  document.addEventListener("click", (e) => {
    const open = e.target.closest("[data-open]");
    if (open) { openInspector(Number(open.dataset.open), open); return; }
    if (e.target.closest("#rail-inspect")) { openInspector(Math.max(0, active), e.target.closest("#rail-inspect")); return; }
    if (e.target.closest("[data-insp-close]")) closeInspector();
  });

  document.addEventListener("keydown", (e) => {
    if (insp.hasAttribute("inert")) return;
    if (e.key === "Escape") { closeInspector(); return; }
    if (e.key === "Tab") { // keep keyboard focus inside the open panel
      const f = [...insp.querySelectorAll("button:not([disabled]), a[href]")].filter((n) => !n.closest(".hidden"));
      if (!f.length) return;
      const first = f[0], lastEl = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); lastEl.focus(); }
      else if (!e.shiftKey && document.activeElement === lastEl) { e.preventDefault(); first.focus(); }
    }
  });

  /* =====================================================================================
   * 3. Archive filter chips
   * ===================================================================================== */
  const chips = [...document.querySelectorAll("[data-filter]")];
  const cards = [...document.querySelectorAll(".archive-card")];
  chips.forEach((chip) => chip.addEventListener("click", () => {
    const tag = chip.dataset.filter;
    chips.forEach((c) => { c.classList.toggle("is-active", c === chip); c.setAttribute("aria-pressed", String(c === chip)); });
    cards.forEach((card) => {
      const tags = (card.dataset.tags || "").split(",").filter(Boolean);
      card.classList.toggle("hidden", !!tag && !tags.includes(tag));
    });
  }));
})();
