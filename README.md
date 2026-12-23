# STATEMND — Django storefront

A complete online shop for the STATEMND menswear brand: catalogue, bag, checkout, Razorpay + UPI payments,
customer accounts, and an owner dashboard. Python 3.12 · Django 5.2 · PostgreSQL (SQLite locally) · Tailwind CSS.

**Features** — categories & products with per-size/colour stock · multi-photo upload · session cart · INR pricing with
free-shipping threshold · Razorpay (UPI/cards/netbanking, signature-verified + webhook) with a manual-UPI-QR fallback ·
stock reserved at checkout and released on cancel/expiry · order lifecycle (pending → paid → shipped → delivered / cancelled) ·
customer accounts, order history, password reset by email · owner dashboard (sales, orders, products, categories) ·
order emails · SEO (sitemap, robots, product schema) · brand-collaboration pages with an interactive hanging rail (§9) · 157 automated tests.

Owner-facing instructions: [`docs/OWNER_GUIDE.md`](docs/OWNER_GUIDE.md) · Before selling/launching: [`docs/LAUNCH_CHECKLIST.md`](docs/LAUNCH_CHECKLIST.md)

---

## 1. Run it on your Windows PC

1. Install **Python 3.12** from python.org — tick **"Add python.exe to PATH"**. Restart PowerShell.
2. Unzip the project, open PowerShell in the folder, then:

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env          # then open .env and set DEBUG=True and any SECRET_KEY text
python manage.py migrate
python manage.py seed_demo      # 32 demo products (placeholder photos)
python manage.py createsuperuser   # your owner login (email + password)
python manage.py runserver
```

3. Open http://127.0.0.1:8000 — the shop. Sign in at `/account/login/` with the owner login, then open
   **/dashboard/** (owner dashboard). The advanced Django admin is at `/admin/`.

To test checkout locally, set `UPI_VPA=yourname@bank` in `.env` (shows the UPI QR flow). For Razorpay see §4.
Emails print in the terminal until you configure SMTP.

Run the tests any time: `python manage.py test`

## 2. Configuration (`.env` locally, environment variables in production)

See `.env.example` for every setting. The important ones:

| Variable | Purpose |
|---|---|
| `DEBUG` | `True` locally, **`False` in production** |
| `SECRET_KEY` | Long random string (the app refuses to start in production without it) |
| `DATABASE_URL` | Postgres URL. Empty = local SQLite |
| `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` | Your domain(s), e.g. `www.shop.com` / `https://www.shop.com` |
| `ADMIN_URL` | Move the Django admin, e.g. `owner-portal/` |
| `SHOP_NAME / SHOP_EMAIL / SHOP_PHONE / SHOP_ADDRESS` | Shown in footer, contact page, emails |
| `FREE_SHIPPING_THRESHOLD`, `SHIPPING_FLAT_RATE` | INR |
| `RAZORPAY_*`, `UPI_VPA` | Payments (§4) |
| `EMAIL_*`, `DEFAULT_FROM_EMAIL` | Order emails (e.g. Brevo/SendGrid/Gmail SMTP) |
| `CLOUDINARY_URL` | Product photo storage in production |
| `OWNER_EMAIL`, `OWNER_PASSWORD` | First-deploy bootstrap of the owner login (then delete `OWNER_PASSWORD`) |

## 3. Starting with a clean shop

`python manage.py seed_demo --clear` removes the demo products and categories. Then use the dashboard to add real ones.

## 4. Payments

**Razorpay (primary).** Create an account → complete KYC → Settings → API Keys. Use `rzp_test_…` keys while testing.
Set `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET`. Then Razorpay Dashboard → Webhooks → add
`https://YOURDOMAIN/payments/razorpay/webhook/`, enable events **payment.captured** and **order.paid**, choose a secret and set it as
`RAZORPAY_WEBHOOK_SECRET`. The webhook is what confirms an order if a customer closes the tab right after paying.
Browser confirmations are signature-verified on the server; the amount is checked against the order total.

**UPI QR (fallback).** Set `UPI_VPA` to the shop's UPI ID. Customers scan, pay, and enter their transaction ID; the owner
verifies it against the bank statement and clicks *Mark as paid* in the dashboard. If both are configured, customers choose.
If neither is set, checkout is disabled (deliberately — there is no default payee).

## 5. Deploy (free to start → paid for go-live)

**Free demo stack:** Render (app) + Neon (Postgres) + Cloudinary (photos). All have free tiers.

1. Push the project to a **private** GitHub repo.
2. **Neon.tech** → create a project → copy the connection string (make sure it ends with `?sslmode=require`).
3. **Cloudinary.com** → copy the `CLOUDINARY_URL` from the dashboard.
4. **Render** → New → **Blueprint** → select the repo (uses `render.yaml`). Fill in the secrets it asks for:
   `DATABASE_URL`, `CLOUDINARY_URL`, `OWNER_EMAIL`, `OWNER_PASSWORD`, `SHOP_EMAIL`, payment keys, etc.
5. First deploy runs `build.sh`: installs, collects static files, migrates, creates the owner login.
6. Open the `*.onrender.com` URL, sign in, go to `/dashboard/`. **Delete `OWNER_PASSWORD`** in Render and change your password via
   *Forgot password* or the admin.
7. Custom domain: Render → Settings → Custom Domains, then add the domain to `ALLOWED_HOSTS` and `https://domain` to `CSRF_TRUSTED_ORIGINS`.

**Free-tier limits to know about:** Render's free service sleeps after ~15 min idle (first visit then takes 30–60 s) —
fine for a demo, **not for a live shop**. Switch the service plan to *Starter* (~$7/month) at launch; nothing else changes.
Free Render disks are ephemeral, which is why photos live on Cloudinary.

Any other host works too: it only needs `./build.sh` as the build step and `gunicorn config.wsgi:application` as the start command.

## 6. Housekeeping

* **Abandoned orders:** unpaid orders are cancelled and their stock returned after `PENDING_ORDER_EXPIRY_HOURS` (default 24). This happens
  automatically whenever anyone checks out; you can also run `python manage.py expire_orders` from a scheduler.
* **Backups:** Neon has point-in-time restore; for a paying client also schedule a nightly `pg_dump` and test restoring it.
* **Changing styles:** the compiled stylesheet `static/css/app.css` is committed. If you change Tailwind classes in templates, rebuild it:
  download the Tailwind standalone CLI v3.4.x (see `tools/build_css.bat` / `.sh`) and run the script.

## 7. Project layout

```
config/      settings, urls          catalog/   categories, products, variants (stock)
cart/        session cart + API      orders/    checkout, payments, order lifecycle, emails
accounts/    email-login users       dashboard/ owner dashboard
core/        home, contact, legal    templates/ + static/   the design (Tailwind)
```

## 8. Collaboration pages — the stowers × STATEMND rail

`/collab/stowers/` is a landing page for a partner brand: an ocean hero where garments hang from a sagging cable, a philosophy
section and a filterable archive grid. Visitors scroll or drag the rail (garments slide along the cable and swing from their
hooks), click a garment to inspect it, pick a size and add it to the **real shop bag** — so stock, sizes, prices and orders all
work exactly like the rest of the shop. Rail garments are ordinary products.

* **Load the demo:** `python manage.py seed_stowers` (add `--reset` to rebuild). It creates the page and 6 products in a "T-Shirts" category.
  Three of the six colourways are recoloured copies of the supplied photos so the rail looks full — replace them with real photos.
* **Manage it** (owner/superuser): dashboard → **Collab pages** (the Django admin). Open *stowers* to edit the headline, texts, photos and
  the garments on the rail. To add a garment: *Add another Rail item* → choose a product → upload a **normal studio photo of the garment
  on its hanger against a plain, light background**. The background is removed automatically and the hanger hook is aligned to the cable.
  * Untick *remove background automatically* if you upload an already-transparent PNG, or a white garment on a white background.
  * Optional **front/back views** appear as buttons in the inspector.
  * *Position* orders the rail left → right; *Tags* (e.g. `heavyweight, boxy`) create the filter chips; *Specs* fill the 2×2 grid.
* **Where it shows:** the header, mobile menu, footer and a home-page banner link to the active collaboration automatically.
* **Code:** `collabs/` (models, admin, `imaging.py` background removal) · `templates/collabs/detail.html` · `static/js/collab.js` · styles in `static/src/input.css`.
  The scroll/sway physics are ported from the supplied *django-hanging-rail* app; the cart integration is deliberately different (see below).

## 9. Known limits (not built)

Coupons/discount codes · GST invoice PDFs · returns/refund workflow (refunds are done by the owner in Razorpay/UPI, then the order is cancelled) ·
product reviews · wishlists · abandoned-cart emails · bulk product import · multiple currencies · login rate-limiting
(recommended next: `django-axes`). Prices are tax-inclusive; no separate GST line is calculated.
