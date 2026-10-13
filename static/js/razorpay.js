/* STATEMND — opens Razorpay Checkout and reports the result to our server for signature verification. */
(() => {
  "use strict";
  const cfgEl = document.getElementById("rzp-config");
  const btn = document.getElementById("rzp-pay");
  const err = document.getElementById("rzp-error");
  if (!cfgEl || !btn) return;
  const cfg = JSON.parse(cfgEl.textContent);

  const fail = (msg) => { err.textContent = msg; err.classList.remove("hidden"); btn.disabled = false; };

  btn.addEventListener("click", () => {
    err.classList.add("hidden");
    if (typeof Razorpay === "undefined") { fail("Couldn't load the payment window. Check your connection and try again."); return; }
    const rzp = new Razorpay({
      key: cfg.key,
      amount: cfg.amount,
      currency: "INR",
      name: cfg.name,
      description: cfg.description,
      order_id: cfg.order_id,
      prefill: cfg.prefill,
      theme: { color: "#1a1a1a" },
      handler: async (response) => {
        btn.disabled = true;
        btn.textContent = "Confirming payment…";
        try {
          const out = await SM.post(cfg.verify_url, response);
          if (out.ok) { window.location.href = out.redirect; return; }
          fail("We couldn't confirm the payment yet. If money was deducted, your order will be confirmed automatically within minutes.");
        } catch (e) {
          fail("Network problem while confirming. If money was deducted, your order will be confirmed automatically within minutes.");
        }
        btn.textContent = "Pay again";
      },
      modal: { ondismiss: () => { btn.disabled = false; } },
    });
    rzp.on("payment.failed", (r) => fail((r.error && r.error.description) || "Payment failed. Please try again."));
    btn.disabled = true;
    rzp.open();
  });
})();
