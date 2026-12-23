# Owner guide — running your shop

Sign in at **yourshop.com/account/login/** with your owner email, then open **/dashboard/** (or "Owner Dashboard" in the footer).
Everything below is done from there. Changes appear on the shop immediately.

## Add a product
1. **Products → Add product.**
2. Fill in the name, choose a category, set the **price in ₹ (including tax)**. Add a short description. Put each material/feature on its own line under *Details*.
3. **Sizes, colours & stock:** one row per size (and colour if it comes in several). Enter how many you have. Stock `0` shows that size as *Sold out*.
   Products without sizes → use the size **One Size**. Click **+ Add row** for more.
4. **Photos:** click *Upload photos* and pick several at once (JPG/PNG/WebP, up to 5 MB each). The image with the lowest **Order** number is the main photo.
5. Tick **Feature on the homepage** if you want it on the front page (the first four featured products show).
6. **Save.** To hide a product without deleting it, use the eye icon in the product list.

**Tips for photos:** portrait (4:5), plain light background, same style across the shop, 1200 px tall is plenty.

## Categories
**Categories** lets you add a category, rename it, change the order (lower number first) or hide it. The first three appear in the top menu.

## When an order comes in
You get an email for every paid order. In **Orders**:

* **Paid with Razorpay** — it arrives already *Paid*. Nothing to confirm.
* **Paid by UPI QR** — the customer enters their transaction ID, the order stays *Awaiting payment*. Check your bank/UPI app for that
  amount and ID, then open the order and click **Mark as paid**. They are emailed automatically.
* **Pack it, then Ship:** open the order → enter the courier and tracking number → **Mark as shipped** (the customer is emailed).
  Later click **Mark as delivered**.
* **Cancel:** returns the stock. If the customer had already paid, **you must refund them yourself** (Razorpay dashboard or UPI) — the page reminds you.

Orders marked with a red dot **need your attention** (e.g. a payment arrived after the order had expired and the item had sold out).
Read the notes, deal with it, then click *Mark as handled*.

Unpaid orders are released back to stock automatically after 24 hours.

## Overview page
Sales for the last 30 days / all time, orders waiting to ship, orders waiting for payment, a 7-day sales chart and a **low-stock** list.

## Good habits
* Check **Orders → Awaiting payment** daily if you use UPI QR.
* Keep stock numbers honest — the shop stops selling a size the moment it hits 0.
* Never share your owner login. Staff who only need to help with orders can be given their own account (ask your developer).

## The stowers collaboration page
The **stowers × STATEMND** page (`/collab/stowers/`) is managed from **Collab pages** in the dashboard sidebar (owner login required).

* **Change the words or photos:** open *stowers* and edit the headline, the philosophy text, the three highlight numbers, and the photos.
* **Put a garment on the rail:** first add it as a normal product (*Products → Add product*, with sizes and stock). Then in *Collab pages → stowers*
  click **Add another Rail item**, choose the product and upload a photo of the garment **on its hanger, on a plain white or light background**.
  Save — the background is removed for you. You can check the result in the small preview.
* **Order on the rail:** the *Position* number (lower = further left).
* **Take a garment off:** untick *Is active* on its rail item (the product stays in the shop), or hide the product itself.
* **Filter buttons** under "The Complete T-Shirt Archive" come from each garment's *Tags* (e.g. `heavyweight, boxy`).

Orders for these garments arrive like any other order.
