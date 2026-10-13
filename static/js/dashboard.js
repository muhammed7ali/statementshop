/* STATEMND — owner dashboard helpers: add formset rows, preview uploads. */
(() => {
  "use strict";

  // "+ Add row" for Django inline formsets.
  document.querySelectorAll("[data-add-row]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const prefix = btn.dataset.addRow;
      const total = document.getElementById(`id_${prefix}-TOTAL_FORMS`);
      const tpl = document.getElementById(`${prefix}-template`);
      const rows = document.getElementById(`${prefix}-rows`);
      if (!total || !tpl || !rows) return;
      const index = parseInt(total.value, 10);
      const html = tpl.innerHTML.replace(/__prefix__/g, String(index));
      rows.insertAdjacentHTML("beforeend", html);
      total.value = String(index + 1);
      const first = rows.lastElementChild.querySelector("input[type=text]");
      if (first) first.focus();
    });
  });

  // Local previews for newly chosen photos (nothing is uploaded until you save).
  const input = document.getElementById("new-images");
  const preview = document.getElementById("new-images-preview");
  if (input && preview) {
    input.addEventListener("change", () => {
      preview.replaceChildren();
      Array.from(input.files).forEach((file) => {
        const wrap = document.createElement("div");
        wrap.className = "aspect-square bg-surface-container overflow-hidden";
        const img = document.createElement("img");
        img.className = "w-full h-full object-cover";
        img.alt = "";
        img.src = URL.createObjectURL(file);
        wrap.appendChild(img);
        preview.appendChild(wrap);
      });
    });
  }
})();
