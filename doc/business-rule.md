# Business Rules

> The marketplace rules in plain language, with the edge cases. Numbers marked **(setting)** are
> admin-editable defaults stored in `settings` (see `backend.md` §8). Open values are marked **TBD**.

---

## 1. Customers and accounts

- Login by phone + OTP. A phone number = one account.
- Guests can browse, add to cart and track orders; **placing an order requires a verified phone** (OTP at
  checkout if not logged in — this logs them in).
- Customers must be 18+ (stated in Terms).
- Blocked customers can browse but not order.

## 2. Products and listings

- Only `active` products from `active` stores are visible.
- New sellers' first **10 products** (setting) go to the admin review queue; after that, products publish
  instantly unless the category requires review (setting per category, e.g. medicine, cosmetics).
- Each product: at least 1 image (max 8), title, leaf category, price, stock, description.
  Brand required for electronics, appliances, mobiles (setting per category).
- **Compare price** (struck price) must be higher than price, and can only be shown if the seller confirms it
  was a real previous price. Admin can remove fake discounts.
- Prohibited items: anything illegal in Bangladesh, counterfeit goods, weapons, drugs, prescription
  medicine without licence, adult content, live animals. Listings are removed and the seller warned;
  repeat → suspension.
- Duplicate listing of the same product by the same seller is not allowed (merge into variants).

## 3. Pricing and display

- Prices in whole taka, VAT-inclusive (seller is responsible for VAT on their sales).
- Discount % shown = `round((compare − price) / compare × 100)`; hide if < 5%.
- Delivery fee and ETA shown on cards and product pages are for the customer's chosen zone
  (default: Inside Dhaka until they choose).

## 4. Cart and checkout

- One cart, many stores. Grouped by store; each store = one **parcel**.
- Max **10** units per item, max **50** items per order (settings).
- At checkout, prices and stock are re-checked. If anything changed, the customer sees what changed
  and confirms again.
- Payment: **Cash on Delivery only** (Phase 1). Customer pays `total` to the courier and may inspect the
  parcel (open the box with the courier) before paying.
- Delivery fee: per parcel, by zone **(setting)**:

| Zone | Fee | ETA text |
| --- | --- | --- |
| Inside Dhaka | ৳60 (TBD) | 1–2 days |
| Dhaka suburbs (Savar, Gazipur, Narayanganj, Keraniganj) | ৳100 (TBD) | 2–3 days |
| Outside Dhaka | ৳120 (TBD) | 3–5 days |

  Extra charge per kg above 1 kg (setting). Free delivery can be set per campaign or per store promotion.
- Freya Points can pay up to **20%** of the order subtotal (setting).
- **COD anti-fraud:** max **3** open (not delivered/cancelled) COD orders per phone (setting); orders over
  ৳20,000 (setting) need a confirmation call from support before sellers ship; repeated refused deliveries
  (2+ in 30 days) → COD blocked for that phone.

## 5. Order and parcel handling

| Step | Rule |
| --- | --- |
| Seller confirms | Within **48 h** (setting) or the parcel auto-cancels; seller performance score −5 |
| Seller ships | Within **2 business days** after confirm (target); late shipments −2 score |
| Customer cancels | Any time before `packed`; after that, only by refusing delivery or via support |
| Seller cancels | Only with a reason (out of stock, etc.); counts against performance score |
| Failed delivery | Courier tries **2 times**; then parcel returns to seller, stock restored, order cancelled. No penalty for the customer the first time |
| Delivered | When courier confirms delivery and COD collection |
| Completed | **7 days** after delivery (return window) with no open return |

Partial orders are normal: one parcel can be delivered while another is cancelled.

## 6. Returns and refunds

- Window: **7 days** after delivery (setting; category override, e.g. 3 days for fashion if needed).
- Valid reasons: damaged, defective, wrong item, not as described. "Changed my mind" is **not** accepted
  in Phase 1 (setting to allow later).
- Non-returnable: opened hygiene/beauty/intimate items, food and perishables, digital goods, gift cards,
  custom/made-to-order items, items marked non-returnable on the product page.
- Customer submits photos. Seller responds within **24 h**; no response in **48 h** → admin decides.
- If approved: courier picks up; refund issued after the seller receives the item (or immediately if the
  seller says "keep the item").
- COD refunds: **Freya Points** (instant on approval) or bKash/bank transfer on request within
  **5 working days**.
- Return shipping cost: paid by the seller when the seller is at fault; otherwise by the platform at
  admin's discretion.
- Disputes (seller rejects the returned item): admin decides within 3 working days; decision is final.

## 7. Reviews and Q&A

- Only customers with a delivered item can review it; one review per purchased item.
- Rating 1–5, optional text and up to 5 photos.
- Reviews are not edited by sellers; sellers can reply once. Admin can hide reviews only for: abuse,
  personal data, spam, off-topic. Low ratings are **not** a reason to hide.
- Anyone logged in can ask a question; the seller answers; questions with contact details are hidden.

## 8. Sellers

### Onboarding
- Required: owner NID (front/back), trade licence (or TIN for individuals), payout account (bKash/Nagad/bank)
  in the business or owner's name, pickup address, contact phone.
- Admin review target: **2 working days**. Rejected applications get a reason and can re-apply.

### Tiers
| Tier | Who | Badge |
| --- | --- | --- |
| Verified | Approved seller with valid documents | ✔ Verified |
| Official | Brand owner or authorised distributor (proof required) | Official Store |

### Performance score (starts at 100)
- −5 auto-cancel, −3 seller cancel, −2 late ship, −5 valid return due to seller fault; +1 per 10 on-time
  completed parcels (max 100).
- Below **70**: warning. Below **50**: products hidden from campaigns and homepage. Below **30**: review for
  suspension.

## 9. Seller fees

### Subscription (monthly, TBD prices)

| Plan | Price / month | Product limit | Staff accounts | Extras |
| --- | --- | --- | --- | --- |
| Starter | TBD | 100 | 1 | — |
| Growth | TBD | 1,000 | 3 | Reduced commission (−1%) |
| Pro | TBD | Unlimited | 10 | Reduced commission (−2%), featured-store eligibility |

- First month free trial (setting).
- Invoice on the same date each month; **7-day grace** (setting). After that: store hidden, Seller Center
  read-only, but open parcels must still be fulfilled.
- Phase 1: sellers pay by bKash/bank and admin marks the invoice paid. Optionally deduct unpaid
  subscription from the next payout (setting).

### Commission
- Charged as % of the item price (excluding delivery fee) on **completed** items only.
- Default **10%** (TBD); category rates and seller overrides as in `backend.md` §4.6.
- Plan discount applied after the rule is resolved, never below 0%.

## 10. Payouts

- Weekly, generated Sunday 02:00, paid by Tuesday (target).
- Includes only parcels that reached `completed` in the period.
- `net = item sales − commission − return reversals − other fees ± adjustments`.
- Minimum payout ৳500 (setting); smaller balances roll over.
- Payout account changes need admin approval and are frozen for 48 h before the next payout (fraud protection).

## 11. Delivery money flow (COD)

1. Courier collects cash from the customer.
2. Courier remits to the **platform** (not to sellers) on its own schedule.
3. Admin records the remittance in COD Collections and reconciles against delivered parcels.
4. Sellers are paid via weekly payouts.

## 12. Freya Points

| Rule | Default (setting) |
| --- | --- |
| Earn | 1 point per ৳100 of completed item value (TBD) |
| Value | 10 points = ৳1 (TBD) |
| Max use per order | 20% of subtotal |
| Expiry | 12 months after earning |
| Refund credit | Instant on return approval |
| Cash out | Not allowed (except refunds converted on request) |

## 13. Campaigns (flash sales)

- Admin creates a campaign with start/end time; sellers apply products with a campaign price and stock cap;
  admin approves.
- Campaign price must be at least **10%** below the product's lowest price in the previous 30 days (prevents
  fake discounts).
- When the cap is sold or the campaign ends, the normal price returns automatically.
- Countdown and "x/y sold" bars must always reflect real data.

## 14. Communication

- SMS to customer on: order placed, parcel shipped (with tracking link), delivered, return approved, refund done.
- Sellers get in-app + SMS for new orders and returns; email for invoices and payouts.
- No marketing SMS without opt-in.