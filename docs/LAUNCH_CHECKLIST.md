# Launch & handover checklist (for the developer / whoever sells this)

## Must change before real customers
- [ ] **Hero image** (`static/img/hero-main.jpg`) is a mock-up from the design stage and shows a plaque reading "LUMEN" (another brand). Replace with the client's own photo.
- [ ] **Remove all demo data:** `python manage.py seed_demo --clear`, then add real products. The demo photos are random stock images, not product shots.
- [ ] **Home page copy** (`templates/core/home.html`): "Architecture, Worn." and the intro line came from the design mock-up — confirm or replace with the client's brand voice.
- [ ] **Logo / favicon:** the wordmark is plain text. Add the client's logo (`templates/partials/_header.html`) and a favicon.
- [ ] **Legal pages** (`templates/core/privacy.html`, `terms.html`, `shipping.html`) are *templates*, not legal advice. Client must supply/approve real policies (returns window, refunds, grievance officer details).
- [ ] **Payments:** client completes Razorpay KYC; set live keys; add the webhook; make one real ₹1–₹10 test purchase and one test refund. Set `UPI_VPA` only to the client's own UPI ID.
- [ ] **Email:** configure SMTP (Brevo/SendGrid/Zoho) and verify the sending domain (SPF + DKIM) so order emails don't land in spam. Set `SHOP_EMAIL` so the owner is notified of new orders.
- [ ] **Secrets & access:** unique `SECRET_KEY`; `DEBUG=False`; `ADMIN_URL` changed; delete `OWNER_PASSWORD` after first deploy; owner changes password.
- [ ] **Hosting:** switch off the free plan (no sleeping); custom domain + HTTPS; `ALLOWED_HOSTS`/`CSRF_TRUSTED_ORIGINS` set.
- [ ] **Backups:** nightly database dump stored off-platform; restore tested once.
- [ ] **Tax:** prices are tax-inclusive with no GST line. Ask the client's accountant whether GST invoices (with GSTIN, HSN, tax breakup) are required for their turnover/products — that is **not** built.

## stowers collaboration page (specific items)
- [ ] **Written permission from Stowers** to use their name, ™ mark, logo and product photos on this site, and agreement on how long the collaboration page runs, who supplies photos, and how sales/fulfilment/margins are handled.
- [ ] **Replace the demo content:** `seed_stowers` loads placeholder products. Three of the six colourways are *recoloured copies* of three supplied photos — they are not real product shots. Swap every photo for Stowers' real studio images, and correct names, prices and stock.
- [ ] **Verify every product claim** on the page with the brand before launch — "organic combed cotton", "0% synthetic blends", "280–320 GSM", "Est. 2024" and the philosophy text came from the design mock-up, not from Stowers. Unverified fabric/sustainability claims can be misleading advertising.
- [ ] **Logo:** the script logo was cleaned up from a small low-resolution image and is used only as a faint watermark. Ask Stowers for a vector/high-resolution logo (upload it under *logo image*).
- [ ] **Editorial photo:** the philosophy-section picture is a crop of the ocean backdrop. Upload the real editorial/lookbook image.
- [ ] The design's "wishlist", "drape guide" and sustainable-packaging lines were **not** built or copied (no content/feature behind them) — add them only if the brand supplies real information.

## Business/contract points to settle in writing
- Who owns the **domain, hosting, Razorpay, Cloudinary, email accounts and the GitHub repo** (best practice: client owns them; you are added as a collaborator).
- Ongoing support/maintenance terms and hosting cost responsibility (~$7/month app + database/photo storage growth).
- Licence/ownership of the code, and that product photos/brand assets are supplied by the client.
- Fonts (Google Fonts, open licence) and the Tailwind/Django stack are open source; the Stitch design export was supplied by you — confirm you may reuse it commercially.

## Acceptance test (do on the live site before handover)
1. Browse, search, filter, open a product, pick colour/size, add to bag, change quantity, remove.
2. Checkout as guest with Razorpay (test mode first) → order shows Paid, emails arrive.
3. Checkout with UPI QR → submit UTR → owner marks paid → customer emailed.
4. Ship + deliver an order; cancel an unpaid and a paid order; confirm stock returns.
5. Register, log in, view orders, reset password by email.
6. Add a product with 3 photos from a phone; edit stock; hide it.
7. Check on a real phone (small screen) and a slow connection.

## Not included (scope for future work)
Coupons · GST invoices · return/refund workflow · reviews · wishlist · abandoned-cart emails · bulk import · analytics · login rate-limiting (`django-axes`) · multi-staff roles.
