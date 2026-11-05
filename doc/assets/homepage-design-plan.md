# Homepage design plan

Working notes for the homepage build. Token names come from `ui.md`; nothing here defines new ones.

## Page job

A cautious shopper on a mid-range Android phone decides in one screen whether Freya is safe, then starts
browsing. Market context from `project.md` §9: prepaid schemes burned people here, so the fear to answer is
"will I lose money before I see the product?".

## Palette roles (this page)

| Role | Token | Rule |
| --- | --- | --- |
| Page ground | `--bg` | Everything sits on it; sections are not boxed unless they hold products |
| Catalogue sheets | `--surface` + `--border` | Rails and grids are one joined sheet of hairline cells |
| Quiet fills | `--surface-2` | Search, chips, skeletons |
| Action | `--primary` | One filled button per view: the seller CTA. Links and active nav use the text colour |
| Urgency | `--sale` | Flash module and discount badges only. Nothing else on the page is red |
| Trust | `--success`, `--tier-*` | Verified tick and tier badges only |
| Ratings | `--rating` | Stars only |

## Type roles

| Role | Token | Note |
| --- | --- | --- |
| Hero promise | `h1` tag at `display` scale on desktop, `h2` scale at 360 px | First screen height is the constraint |
| The ৳0 figure | `price-lg` | The single largest number on the page |
| Section titles | `h2` | Left aligned, sentence case, no eyebrow |
| Card title | `body-sm` | 2 lines, 3 never |
| Prices, countdown | `price`, tabular | |

## Layout

Mobile 360 x 640

```
+--------------------------------+
| Freya  [Inside Dhaka v] বাংলা ◐ 🛒|  52
| [ Search products            ] |  52
| +----------------------------+ |
| |   banner 800x600 (4:3)     | | 252
| +----------------------------+ |
| |  Pay when your parcel arrives |
| |  Advance payment       ৳0  | |
| | - - - perforation - - - -  | | ~170
| |  COD         | Verified    | |
| |  7-day       | 64 districts| |
| +----------------------------+ |
|=================================| 56 bottom nav
```

Desktop 1440

```
+--------------------------------------------------------------------+
| Deliver to: Inside Dhaka v      Sell  Track  Help  EN/বাংলা  theme  |
| Freya   [All v | Search ............ ]             wish  acct  cart |
| Electronics  Mobiles  Home  Fashion  Beauty  Grocery ...            |
+--------------------------------------------------------------------+
| +--- banner 1600x500 -------------------+ +--- COD slip ---------+ |
| |                                       | | Pay when it arrives  | |
| |                                       | | Advance payment   ৳0 | |
| |                                       | | - - - - - - - - - -  | |
| +---------------------------------------+ | four promises        | |
|                                           +----------------------+ |
| category tiles: 8 columns x 2 rows                                 |
| Flash sale   [02:14:09]                          Shop flash deals  |
| [card][card][card][card][card][card] joined sheet, scrolls sideways |
```

## Principles specific to this marketplace

1. Say the money part first. The first thing read is how much you pay before the parcel arrives.
2. Catalogue, not showroom. Products are hairline cells in one sheet, so a phone screen shows more goods and
   fewer boxes.
3. One urgency colour. Red means a real timer or a real discount and is never used as decoration.
4. Bangla is designed for, not translated into. Every row is checked with Bangla copy, which is longer and
   taller, before it is called done.

## Review against the brief

First draft, and what changed:

| First draft | Problem | Change |
| --- | --- | --- |
| Four icon pills under the slider | Same trust bar as every shop template | Trust became a COD slip with a ৳0 advance payment line, styled like the label on a parcel |
| "Why shop with us" heading over the promises | Marketing voice | The heading is the promise itself |
| Separate rounded product cards with a soft shadow | Listed tell; loses density | One joined sheet with hairline dividers, and no shadow |
| Red full-width flash sale band | Competes with the slip, which is the one bold move | Flash stays on the sheet, with red limited to timer digits, badges and bars |
| Section reveal on scroll | Listed tell, and no value on slow phones | No reveal animation at all. Motion exists only on the digit flip and sheet-like controls |
| "View all →" on every rail | Listed tell | Buttons and links say what happens, with no arrow glyph |
| Circular category icons | Template look | Square catalogue tiles that share the placeholder plate language |

## The one memorable element

**The Cash on Delivery slip in the hero.** It is a perforated parcel label whose biggest line reads
"Advance payment ৳0", followed by the four promises. It is true by the COD-only rule in `business-rule.md` §4,
it answers the prepaid-scheme fear directly, and it can only belong to this market.
