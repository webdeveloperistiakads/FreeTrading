# UI and Design System

> Visual rules for every screen: color tokens (light + dark), typography, spacing, components, motion.
> **Brand colors are placeholders** until Freya Trading's final palette arrives — only the values in
> section 2 change; token names stay the same, so no component code changes.

---

## 1. Design direction

- **Deep and matte.** Low-saturation, dark-leaning colors; no neon, no glossy gradients, no glassmorphism.
  Surfaces are slightly toned (never pure `#FFFFFF` page backgrounds, never pure `#000000`).
- **Trust over flash.** Calm surfaces, clear prices, consistent badges. Urgency (sale, countdown, stock)
  uses one accent color only.
- **Dense but readable.** Marketplace screens show many products; use tight grids with generous text contrast.
- **Mobile first.** Design at 360 px, then scale up.
- Both themes are first-class: every component must be checked in light and dark before merge.

---

## 2. Color tokens

Defined as CSS variables in `src/styles/tokens.css`, switched by `.dark` on `<html>`.
Tailwind maps them (`bg-surface`, `text-muted`, `bg-primary`…). **Components use tokens only — no raw hex.**

### Base

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--bg` | `#F4F3EF` | `#0F1214` | Page background (matte, warm in light, near-black in dark) |
| `--surface` | `#FBFAF7` | `#171B1E` | Cards, sheets, header |
| `--surface-2` | `#EEECE6` | `#1F2427` | Inputs, table stripes, chips, skeletons |
| `--surface-3` | `#E4E1D9` | `#283034` | Hover on surface-2, pressed states |
| `--border` | `#DAD6CC` | `#2C3337` | Card borders, dividers |
| `--border-strong` | `#BDB7AA` | `#3E474C` | Input borders, focused dividers |
| `--text` | `#1A1D21` | `#E8E6E1` | Main text |
| `--text-muted` | `#5C626B` | `#9AA0A6` | Secondary text, captions, struck prices |
| `--text-subtle` | `#8A8F96` | `#6E757B` | Placeholders, disabled (not for important text) |
| `--overlay` | `rgba(15,18,20,0.55)` | `rgba(0,0,0,0.65)` | Modal backdrop |

### Brand (placeholder — replace when brand colors arrive)

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--primary` | `#1F4D45` (deep pine) | `#5FA894` | Primary buttons, links, active nav, focus |
| `--primary-hover` | `#183D37` | `#72B7A3` | |
| `--primary-soft` | `#DCE7E2` | `#1C3530` | Selected chips, soft backgrounds |
| `--on-primary` | `#FFFFFF` | `#0F1214` | Text on primary |
| `--secondary` | `#3A3F4B` (deep slate) | `#B9BEC6` | Secondary buttons, icons |
| `--on-secondary` | `#FFFFFF` | `#0F1214` | |

### Status and commerce

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--sale` | `#A3262E` (deep matte red) | `#E0686D` | Discount badge, flash sale, countdown, "selling fast" |
| `--sale-soft` | `#F3DEDF` | `#3A1E21` | Sale badge background |
| `--success` | `#2F6B3F` | `#6DB07E` | Delivered, in stock, verified tick |
| `--success-soft` | `#DDEBE0` | `#1D3324` | |
| `--warning` | `#8A5A12` | `#D9A548` | Low stock, pending |
| `--warning-soft` | `#F2E6CF` | `#3A2E17` | |
| `--danger` | `#9B1C1C` | `#E35D5D` | Errors, destructive actions |
| `--danger-soft` | `#F4DCDC` | `#3B1C1C` | |
| `--info` | `#2A4E7A` | `#7FA6D6` | Info banners, links in admin |
| `--rating` | `#9A6B12` | `#E0B04F` | Stars |
| `--tier-official` | `#2A4E7A` | `#7FA6D6` | "Official" badge |
| `--tier-verified` | `#2F6B3F` | `#6DB07E` | "Verified" badge |

### Contrast (WCAG AA = 4.5:1 for text)

Measured for the placeholder palette:

| Pair | Light | Dark |
| --- | --- | --- |
| text on bg | 15.2 | 15.1 |
| muted on bg | 5.5 | 7.1 |
| on-primary on primary | 9.5 | 6.7 |
| primary on bg | 8.6 | 6.7 |
| sale on surface | 7.0 | 5.3 |
| success on surface | 6.1 | 6.7 |
| warning on surface | 5.7 | 7.8 |

**When the brand colors arrive:** keep `--primary` dark and desaturated (HSL lightness ~25–35% for light
theme, ~55–65% for dark), then re-check every pair above stays ≥ 4.5.

### Theme switching

- `next-themes` with `attribute="class"`, default `system`, options Light / Dark / System in the header menu
  and account settings.
- Set `color-scheme: light dark` and `<meta name="theme-color">` per theme.
- Product images sit on `--surface` with a 1 px `--border` so white-background photos don't glow in dark mode.

---

## 3. Typography

| Script | Font | Why | Weights loaded |
| --- | --- | --- | --- |
| Latin (English, numbers, prices) | **Inter** (variable) | Excellent on small screens, clear tabular numbers for prices | 400, 500, 600, 700 |
| Bangla | **Noto Sans Bengali** (variable) | Complete conjunct support, matches Inter's proportions, many weights | 400, 500, 600, 700 |

- Self-host both with `next/font/local` (subset Latin and Bengali separately), `display: swap`.
- Font stack: `font-family: var(--font-inter), var(--font-bengali), system-ui, sans-serif;` — Latin glyphs
  render in Inter, Bangla glyphs fall through to Noto Sans Bengali automatically, so mixed text works.
- `৳` (U+09F3) is in the Bengali block and missing from Inter. A 1 KB subset (`--font-taka`) sits between the
  two families, so English pages never download the Bengali font just to draw a price.
- The English-page language toggle uses system fonts on the **whole button**, including its hidden
  screen-reader label. Keep that label inside the override so `/` never fetches Noto Sans Bengali.
- Prices and counters use `font-variant-numeric: tabular-nums` so countdowns don't jitter.

### Type scale (mobile → desktop)

| Token | Size / line height | Weight | Use |
| --- | --- | --- | --- |
| `display` | 28/34 → 40/48 | 700 | Hero headline |
| `h1` | 22/28 → 30/38 | 700 | Page title, product title |
| `h2` | 18/24 → 22/28 | 600 | Section titles |
| `h3` | 16/22 → 18/24 | 600 | Card group titles |
| `body` | 15/22 → 16/24 | 400 | Default text |
| `body-sm` | 13/18 → 14/20 | 400 | Card titles, secondary info |
| `caption` | 12/16 | 500 | Badges, labels, meta |
| `price-lg` | 24/28 → 30/36 | 700 | Product page price |
| `price` | 16/20 | 700 | Card price |

Bangla (`:lang(bn)`) uses line-height ×1.15 on body sizes (see `lang.md`).

---

## 4. Spacing, radius, elevation, layout

| Token | Value |
| --- | --- |
| Spacing scale | 4 px base: 4, 8, 12, 16, 20, 24, 32, 40, 48, 64 |
| `--radius-sm` | 6 px (badges, chips) |
| `--radius` | 10 px (buttons, inputs, cards) |
| `--radius-lg` | 16 px (sheets, modals, hero banners) |
| `--radius-full` | 999 px (pills, avatars) |
| `--shadow-1` | `0 1px 2px rgba(15,18,20,.06)` light / none in dark (use border) |
| `--shadow-2` | `0 6px 20px rgba(15,18,20,.10)` light / `0 6px 20px rgba(0,0,0,.45)` dark |

Matte rule: prefer **borders over shadows**; shadows only on floating elements (dropdowns, sheets, sticky bars).

### Breakpoints and grid

| Name | Min width | Product grid columns | Page padding |
| --- | --- | --- | --- |
| base | 0 | 2 | 12 px |
| `sm` | 480 | 2 | 16 px |
| `md` | 768 | 3 | 20 px |
| `lg` | 1024 | 4 (5 without sidebar) | 24 px |
| `xl` | 1280 | 5 (6 without sidebar) | 24 px |
| Max content width | 1320 px | | |

---

## 5. Components

Each primitive lives in `components/ui/` and supports both themes, focus states, disabled state, and RTL-safe
spacing (logical properties).

### Buttons

| Variant | Look | Use |
| --- | --- | --- |
| `primary` | `--primary` fill, `--on-primary` text | Main action per screen (Add to cart, Place order) |
| `secondary` | `--surface-2` fill, `--text` | Secondary actions |
| `outline` | 1 px `--border-strong`, transparent | Tertiary (Visit store) |
| `ghost` | Transparent, `--text-muted` | Icon buttons, toolbar |
| `danger` | `--danger` fill | Destructive (Cancel order) |
| `buy` | `--sale` fill | "Buy now" only |

Sizes: `sm` 32 px, `md` 40 px, `lg` 48 px (mobile primary CTAs are `lg`). Loading state keeps width and
shows a spinner. One `primary` button per view.

### Product card (`ProductCard`)

```
┌─────────────────────────┐
│ [-69%]          [♡]     │  ← sale badge (top-left), wishlist (top-right)
│        image 1:1        │
├─────────────────────────┤
│ Store · ✔Verified        │  caption, muted
│ Title up to two lines…   │  body-sm, text
│ ৳2,990  ৳9,500           │  price (bold) + struck muted
│ ★ 4.8 (12) · 51 sold     │  or "New"
│ ▓▓▓▓▓░░░ 18/50 Selling fast │  flash variant only
│ 🚚 ৳60 · 1–2 days         │  default variant
└─────────────────────────┘
```

- Image area always square, `object-contain` on `--surface`.
- Hover (desktop): border becomes `--border-strong`, image scales 1.03, "Add to cart" button slides up.
- No hover effects on touch devices.

### Badges

Discount (`--sale-soft` bg, `--sale` text), Official/Verified (tier colors with a small icon), New, Low stock
(`--warning`), Out of stock (`--surface-3` + muted). Max two badges on an image.

### Forms

- Inputs 44 px tall, `--surface-2` fill, `--border` 1 px, focus ring 2 px `--primary` with 2 px offset.
- Label above input, helper/error text below. Error border and text `--danger`.
- Phone input shows a fixed `+88` prefix.

### Other primitives

Modal (centered on desktop, bottom sheet on mobile), Sheet/Drawer, Tabs, Accordion, Toast (`sonner`, themed),
Tooltip (desktop only), Skeleton (`--surface-2` with subtle shimmer), Pagination / Load more, Breadcrumb,
Stepper (checkout, seller onboarding), Status timeline, Rating stars, Qty stepper, Countdown, Empty state,
Data table (admin).

### Homepage carousel

- Centre the slideshow dots along the bottom edge. Keep them clear of the outlined banner CTA at
  360, 768, 1024 and 1440 px in both locales. Playback and arrow controls stay at the end.

### Navigation

- **Header (mobile):** logo, search bar row, cart icon with count. **Desktop:** utility bar (delivery chip,
  Sell on Freya, Track order, Help, language, theme) → main bar (logo, search with category scope, wishlist,
  account, cart) → category bar.
- **Bottom nav (mobile only):** Home · Categories · Cart · Orders · Account; active item uses `--primary`.
- **Sticky buy bar** on mobile product pages: price + Add to cart + Buy now.

---

## 6. Iconography and imagery

- `lucide-react`, stroke 1.75, sizes 16 / 20 / 24. Icons inherit `currentColor`.
- Illustrations for empty states: simple, monochrome using `--text-subtle` + one `--primary` accent.
- Banners: admins upload desktop (1600×500) and mobile (800×600) versions; text inside banners must be in
  the image's language, so banners are per-locale.

---

## 7. Motion (Framer Motion)

| Token | Duration | Easing | Use |
| --- | --- | --- | --- |
| `fast` | 120 ms | `easeOut` | Hover, press, toggles |
| `base` | 200 ms | `[0.2, 0, 0, 1]` | Dropdowns, tabs, badges |
| `slow` | 320 ms | `[0.2, 0, 0, 1]` | Sheets, modals, page sections |

Rules:
- Animate only `opacity` and `transform` (never `height`/`width`/`top` — use `layout` when needed).
- Use motion to explain change: item added to cart (fly-to-cart or cart icon bump), sheet opens from the
  edge it lives on, status timeline steps fill in.
- No motion on first paint of product grids (hurts LCP). Section reveal on scroll only below the fold,
  max 12 px translate, once.
- `useReducedMotion()` → replace movement with simple fades or nothing.
- Countdown digits flip with `AnimatePresence` (fast), not the whole block.
- Keep Framer Motion out of Server Components; wrap only the animated leaf in a client component, and use
  `LazyMotion` + `domAnimation` to keep the bundle small.

---

## 8. States checklist (every component)

- [ ] Default, hover (desktop), active/pressed, focus-visible, disabled
- [ ] Loading (skeleton or spinner)
- [ ] Empty
- [ ] Error
- [ ] Light and dark
- [ ] English and Bangla (longer text)
- [ ] 360 px and 1440 px

---

## 9. To update when brand arrives

1. Replace brand token values in section 2 (both themes).
2. Re-run the contrast table; adjust until all pairs ≥ 4.5.
3. Add logo files (SVG, light + dark versions) to `public/` and the PWA icons.
4. Update `manifest.webmanifest` and `theme-color` meta.
5. Log the change in `decisions.md`.