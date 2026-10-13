/* STATEMND — site behaviour: bag drawer, mobile menu, flash messages, toasts. No dependencies. */
(() => {
  "use strict";
  const $ = (sel, root = document) => root.querySelector(sel);
  const csrf = () => ($('meta[name="csrf-token"]') || {}).content || "";

  async function post(url, data) {
    const res = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "X-CSRFToken": csrf(), "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams(data),
    });
    return res.json();
  }

  function toast(message, isError) {
    let el = $("#sm-toast");
    if (!el) {
      el = document.createElement("div");
      el.id = "sm-toast";
      el.setAttribute("role", "status");
      el.className = "fixed bottom-6 left-1/2 -translate-x-1/2 z-[999] px-6 py-3 text-xs tracking-[0.12em] uppercase transition-opacity duration-300 opacity-0 pointer-events-none max-w-[90vw] text-center";
      document.body.appendChild(el);
    }
    el.textContent = message;
    el.classList.toggle("bg-primary", !isError);
    el.classList.toggle("text-on-primary", !isError);
    el.classList.toggle("bg-error", !!isError);
    el.classList.toggle("text-on-error", !!isError);
    el.classList.remove("opacity-0");
    clearTimeout(el._t);
    el._t = setTimeout(() => el.classList.add("opacity-0"), 3000);
  }

  /* ---- slide-over panels (bag + mobile menu) ---- */
  function slideOver(panelId, backdropId, hiddenClass) {
    const panel = document.getElementById(panelId);
    const backdrop = document.getElementById(backdropId);
    let lastFocus = null;
    if (!panel || !backdrop) return null;
    return {
      get isOpen() { return !panel.hasAttribute("inert"); },
      open() {
        lastFocus = document.activeElement;
        backdrop.classList.remove("hidden");
        panel.removeAttribute("inert");
        requestAnimationFrame(() => {
          backdrop.classList.remove("opacity-0");
          panel.classList.remove(hiddenClass);
        });
        document.body.classList.add("overflow-hidden");
        const first = panel.querySelector("button, a[href]");
        if (first) setTimeout(() => first.focus(), 50);
      },
      close() {
        backdrop.classList.add("opacity-0");
        panel.classList.add(hiddenClass);
        panel.setAttribute("inert", "");
        document.body.classList.remove("overflow-hidden");
        setTimeout(() => { if (panel.hasAttribute("inert")) backdrop.classList.add("hidden"); }, 400);
        if (lastFocus && lastFocus.focus) lastFocus.focus();
      },
    };
  }

  const cartPanel = slideOver("cart-drawer-panel", "cart-drawer-backdrop", "translate-x-full");
  const menuPanel = slideOver("mobile-menu-panel", "mobile-menu-backdrop", "-translate-x-full");
  const drawerEl = document.getElementById("cart-drawer-panel");

  function setBadge(count) {
    document.querySelectorAll(".js-cart-badge").forEach((b) => {
      b.textContent = count > 99 ? "99+" : count;
      b.classList.toggle("hidden", !count);
    });
  }

  function renderDrawer(data) {
    const target = document.getElementById("cart-drawer-content");
    if (target && data.html !== undefined) target.innerHTML = data.html;
    if (typeof data.count === "number") setBadge(data.count);
  }

  async function loadDrawer() {
    try {
      const res = await fetch(drawerEl.dataset.drawerUrl, { credentials: "same-origin" });
      renderDrawer(await res.json());
    } catch (e) {
      toast("Couldn't load your bag. Please try again.", true);
    }
  }

  function openCart() {
    if (!cartPanel) return;
    if (!cartPanel.isOpen) cartPanel.open();
    loadDrawer();
  }

  async function cartMutation(url, data) {
    try {
      const out = await post(url, data);
      renderDrawer(out);
      if (!out.ok && out.message) toast(out.message, true);
    } catch (e) {
      toast("Something went wrong. Please try again.", true);
    }
  }

  document.addEventListener("click", (e) => {
    const t = e.target.closest("[data-cart-open],[data-cart-close],[data-cart-qty],[data-cart-remove],[data-menu-open],[data-menu-close],[data-flash-close]");
    if (!t) return;
    if (t.hasAttribute("data-cart-open")) { e.preventDefault(); openCart(); }
    else if (t.hasAttribute("data-cart-close")) { cartPanel && cartPanel.close(); }
    else if (t.hasAttribute("data-cart-qty")) {
      cartMutation(drawerEl.dataset.updateUrl, { variant_id: t.dataset.cartQty, quantity: t.dataset.qty });
    } else if (t.hasAttribute("data-cart-remove")) {
      cartMutation(drawerEl.dataset.removeUrl, { variant_id: t.dataset.cartRemove });
    } else if (t.hasAttribute("data-menu-open")) { menuPanel && menuPanel.open(); }
    else if (t.hasAttribute("data-menu-close")) { menuPanel && menuPanel.close(); }
    else if (t.hasAttribute("data-flash-close")) { const f = t.closest("[data-flash]"); if (f) f.remove(); }
  });

  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (cartPanel && cartPanel.isOpen) cartPanel.close();
    if (menuPanel && menuPanel.isOpen) menuPanel.close();
  });

  // Success flashes fade away on their own; errors stay until dismissed.
  document.querySelectorAll("[data-flash].bg-secondary-container").forEach((el) => setTimeout(() => el.remove(), 7000));

  window.SM = { post, toast, openCart, renderDrawer, setBadge };
})();

/* Confirmation prompt for forms marked data-confirm="…" (dashboard delete/cancel/mark-paid). */
document.addEventListener("submit", (e) => {
  const message = e.target.dataset && e.target.dataset.confirm;
  if (message && !window.confirm(message)) e.preventDefault();
});
