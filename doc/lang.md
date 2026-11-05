# Language (i18n)

> How English and Bangla work across the frontend, backend and database.
> **English is the default.** Bangla must be complete before launch for the storefront, customer account,
> Seller Center, SMS and emails. The Admin Panel is English only.

---

## 1. Scope

| Area | English | Bangla |
| --- | --- | --- |
| Storefront | ✔ (default) | ✔ |
| Customer account, checkout | ✔ | ✔ |
| Seller Center | ✔ | ✔ |
| Admin Panel | ✔ | — |
| API messages and validation errors | ✔ | ✔ |
| SMS and email templates | ✔ | ✔ |
| Product content (title, description, specs) | Required | Optional (falls back to English) |
| Category, brand, CMS, FAQ content | Required | Required for categories and core pages |

---

## 2. URLs and locale detection

| Locale | URL | Example |
| --- | --- | --- |
| English | No prefix | `/product/xiaomi-keyboard-a70f` |
| Bangla | `/bn` prefix | `/bn/product/xiaomi-keyboard-a70f` |

- Slugs are **English-only and shared** by both locales (no Bangla slugs) to keep URLs short and stable.
- Detection order: URL prefix → `NEXT_LOCALE` cookie → **English**. We do **not** auto-redirect by browser
  language (it surprises users and confuses search engines).
- The header toggle `EN / বাংলা` switches the prefix on the same page and sets the cookie.
- Logged-in users' choice is also saved to `users.preferred_locale` (used for SMS/email language).
- Every page outputs `hreflang` links for `en`, `bn` and `x-default` (= English). See `seo.md`.

---

## 3. Frontend (next-intl)

### Message files

```
src/i18n/messages/
├── en/
│   ├── common.json        # buttons, nav, footer, generic labels
│   ├── product.json
│   ├── listing.json
│   ├── cart.json
│   ├── checkout.json
│   ├── account.json
│   ├── seller.json
│   ├── errors.json        # one key per API error `code` from api.md
│   └── validation.json
└── bn/                    # identical file names and keys
```

### Key naming

- `namespace.section.item` in `camelCase`: `checkout.address.addNew`, `product.tabs.specifications`.
- Keys describe **meaning, not wording**: `cart.empty.title`, not `cart.yourCartIsEmpty`.
- Never build sentences by joining strings. Use ICU placeholders:
  `"soldCount": "{count, plural, one {# sold} other {# sold}}"` / `"soldCount": "{count} টি বিক্রি হয়েছে"`.
- Rich text uses tags: `"terms": "I agree to the <link>Terms</link>"`.

### Rules

1. No user-visible string in a component. ESLint rule `no-literal-string` (JSX) is on.
2. Adding a key to `en` **requires** the same key in `bn` in the same commit. CI runs
   `npm run i18n:check` which fails on missing or extra keys.
3. If a Bangla translation is not ready, copy the English text and add the key to
   `docs/assets/i18n-todo.md` — never leave a key missing.
4. Admin Panel strings live in plain English inside `components/admin/` (no message files).

---

## 4. Numbers, money, dates

All formatting goes through `lib/format.ts`. Never format inline.

| Thing | English | Bangla |
| --- | --- | --- |
| Digits | 0–9 | ০–৯ (Bengali digits) |
| Money | `৳1,190` | `৳১,১৯০` |
| Large money | `৳1,25,000` (South Asian grouping) | `৳১,২৫,০০০` |
| Date | `4 Nov 2026` | `৪ নভেম্বর ২০২৬` |
| Date + time | `4 Nov 2026, 4:22 PM` | `৪ নভেম্বর ২০২৬, বিকাল ৪:২২` |
| Relative | `2 hours ago` | `২ ঘণ্টা আগে` |
| Percent | `-76%` | `-৭৬%` |

- Use `Intl.NumberFormat('bn-BD')` / `('en-IN')` for South Asian grouping (lakh/crore).
- Order numbers, SKUs, phone numbers, tracking codes stay in **ASCII digits** in both locales
  (customers copy and paste them).
- Inputs accept both digit sets; `lib/format.toAsciiDigits()` normalises before sending to the API.

---

## 5. Backend (Laravel)

### Request locale

`SetLocale` middleware reads `Accept-Language` (`en` | `bn`, default `en`) and calls `App::setLocale()`.

### Static messages

- `lang/en/*.php` and `lang/bn/*.php`: `validation.php`, `messages.php` (API messages), `notifications.php`.
- Validation attribute names translated in `validation.php` → `attributes`.

### Translatable database content

- Stored as JSON `{"en": "...", "bn": "..."}` (see `db.md`).
- Use `spatie/laravel-translatable` on models: `$translatable = ['title', 'description', ...]`.
- API Resources return the **current locale's value**, falling back to English if Bangla is empty.
  Admin/Seller edit endpoints return the full object so both languages can be edited.
- Search indexes both languages (the `search_text` column contains EN + BN).

### Notifications

- Templates have `en` and `bn` bodies. Send in `users.preferred_locale`; guests get the locale they used
  at checkout (stored on the order).
- Bangla SMS uses Unicode (70 chars per part). Keep templates short; count parts in the template editor.

---

## 6. Writing style

### English
- Plain, short, friendly. Sentence case for buttons and headings ("Add to cart", not "Add To Cart").
- Use "you". Avoid jargon ("parcel" is fine; "consignment" is not for customers).

### Bangla
- Standard, natural Bangla (চলিত ভাষা) in **Bengali script only — never Banglish/romanised Bangla**.
- Keep widely used English loanwords that customers search for: কার্ট, অর্ডার, ডেলিভারি, ক্যাশ অন ডেলিভারি,
  রিটার্ন, স্টোর.
- Brand and product names stay in their original spelling (Xiaomi, Walton).
- Use আপনি (formal "you").
- Have every new Bangla string reviewed by a native speaker before release; machine translation is
  only a first draft.

### Glossary (use these exact words everywhere)

| English | Bangla |
| --- | --- |
| Add to cart | কার্টে যোগ করুন |
| Buy now | এখনই কিনুন |
| Cash on Delivery | ক্যাশ অন ডেলিভারি |
| Checkout | চেকআউট |
| Order | অর্ডার |
| Parcel | পার্সেল |
| Delivery charge | ডেলিভারি চার্জ |
| Return | রিটার্ন |
| Refund | রিফান্ড |
| Store / Seller | স্টোর / বিক্রেতা |
| Verified seller | ভেরিফাইড বিক্রেতা |
| Official store | অফিশিয়াল স্টোর |
| Flash sale | ফ্ল্যাশ সেল |
| Wishlist | উইশলিস্ট |
| Freya Points | ফ্রেয়া পয়েন্টস |
| Track order | অর্ডার ট্র্যাক করুন |
| In stock / Out of stock | স্টকে আছে / স্টকে নেই |
| Advance payment | অগ্রিম পেমেন্ট |
| Flash deal | ফ্ল্যাশ ডিল |
| Delivery area (zone) | ডেলিভারি এলাকা |

Add new shared terms here before using them.

---

## 7. Layout and fonts

- Bangla text is taller and often longer. Never fix button widths; allow 2-line wrapping on cards.
- Bangla uses its own font (see `ui.md`); `<html lang="bn">` switches the font stack via CSS.
- Line height for Bangla body text is larger (`1.7` vs `1.5`) to keep conjuncts readable.

---

## 8. Checklist for any text change

- [ ] Key added in `en` and `bn`
- [ ] Placeholders/plurals use ICU, no string joining
- [ ] Checked the page in Bangla at 360 px width (no overflow)
- [ ] Glossary terms used
- [ ] `npm run i18n:check` passes