/* STATEMND — product page: colour/size selection and add-to-bag. */
(() => {
  "use strict";
  const dataEl = document.getElementById("variants-data");
  const addBtn = document.getElementById("pd-add");
  if (!dataEl || !addBtn) return;

  const variants = JSON.parse(dataEl.textContent);
  const colorWrap = document.getElementById("pd-color-wrap");
  const colorBox = document.getElementById("pd-colors");
  const colorName = document.getElementById("pd-color-name");
  const sizeBox = document.getElementById("pd-sizes");
  const hint = document.getElementById("pd-hint");

  const colors = [];
  variants.forEach((v) => { if (!colors.find((c) => c.name === v.color)) colors.push({ name: v.color, hex: v.hex }); });
  const hasColors = colors.some((c) => c.name);
  const anyStock = variants.some((v) => v.stock > 0);

  const firstInStock = colors.find((c) => variants.some((v) => v.color === c.name && v.stock > 0));
  let color = (firstInStock || colors[0] || { name: "" }).name;
  let size = null;

  const current = () => variants.find((v) => v.color === color && v.size === size);
  const setHint = (text, error) => {
    hint.textContent = text || "";
    hint.className = "text-[12px] font-sans mt-3 min-h-[18px] " + (error ? "text-error" : "text-on-surface-variant");
  };

  function renderColors() {
    if (!hasColors) return;
    colorWrap.classList.remove("hidden");
    colorName.textContent = color;
    colorBox.replaceChildren();
    colors.forEach((c) => {
      const b = document.createElement("button");
      b.type = "button";
      b.setAttribute("aria-label", c.name);
      b.setAttribute("aria-pressed", String(c.name === color));
      b.title = c.name;
      b.style.background = c.hex;
      b.className = "w-9 h-9 border " + (c.name === color ? "border-primary ring-2 ring-offset-2 ring-primary" : "border-outline-variant");
      b.addEventListener("click", () => {
        color = c.name;
        const still = variants.find((v) => v.color === color && v.size === size && v.stock > 0);
        if (!still) size = null;
        render();
      });
      colorBox.appendChild(b);
    });
  }

  function renderSizes() {
    sizeBox.replaceChildren();
    variants.filter((v) => v.color === color).forEach((v) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = v.size;
      const out = v.stock <= 0;
      b.className = "chip" + (v.size === size ? " is-active" : "") + (out ? " is-disabled" : "");
      b.disabled = out;
      b.setAttribute("aria-pressed", String(v.size === size));
      b.addEventListener("click", () => { size = v.size; setHint(""); render(); });
      sizeBox.appendChild(b);
    });
  }

  function render() {
    renderColors();
    renderSizes();
    const v = current();
    if (!anyStock) setHint("Currently sold out.", true);
    else if (v && v.stock > 0 && v.stock <= 3) setHint(`Only ${v.stock} left in this size.`, false);
    else if (!v) setHint("", false);
  }

  // A one-size product with stock needs no extra click.
  const inColor = variants.filter((v) => v.color === color && v.stock > 0);
  if (inColor.length === 1) size = inColor[0].size;
  render();

  if (!anyStock) { addBtn.disabled = true; addBtn.textContent = "Sold out"; }

  addBtn.addEventListener("click", async () => {
    const v = current();
    if (!v) { setHint("Please select a size.", true); sizeBox.querySelector("button:not(:disabled)")?.focus(); return; }
    addBtn.disabled = true;
    try {
      const out = await SM.post(addBtn.dataset.addUrl, { variant_id: v.id, quantity: 1 });
      SM.renderDrawer(out);
      if (out.ok) { SM.openCart(); } else { SM.toast(out.message || "Couldn't add that item.", true); }
    } catch (e) {
      SM.toast("Something went wrong. Please try again.", true);
    } finally {
      addBtn.disabled = false;
    }
  });

  // Image gallery
  const main = document.getElementById("pd-main");
  document.querySelectorAll("[data-thumb]").forEach((t) => {
    t.addEventListener("click", () => {
      if (main) main.src = t.dataset.thumb;
      document.querySelectorAll("[data-thumb]").forEach((o) => {
        o.classList.toggle("border-primary", o === t);
        o.classList.toggle("border-transparent", o !== t);
      });
    });
  });
})();
