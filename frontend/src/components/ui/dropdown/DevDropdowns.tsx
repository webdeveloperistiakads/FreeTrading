"use client";

import { useThemeChoice } from "@/components/theme/useThemeChoice";
import { useEffect, useState } from "react";
import {
  ArrowCounterClockwise, Backpack, Bell, Buildings, ChevronDown, CookingPot, DeviceMobile, DotsThree, DownloadSimple, GlobeHemisphereEast, Headphones, Heart, MapPin, Package,
  Question, Receipt, SignOut, SquaresFour, TShirt, Truck, Trash, UserCircle,
} from "@/components/ui/icons";
import {
  Dropdown, DropdownCombobox, DropdownItem, DropdownLabel, DropdownRow, DropdownSelect, DropdownSeparator, MegaMenu, setMotionScale,
  type ComboOption, type MegaCategory, type SelectOption,
} from "@/components/ui/dropdown";

const Tag = ({ ok, children }: { ok?: boolean; children: React.ReactNode }) => <span className={ok ? "dd-tag-ok" : "dd-meta"}>{children}</span>;

const sortOptions: SelectOption[] = ["Recommended", "Best selling", "Newest first", "Price: low to high", "Price: high to low", "Top rated"].map((n) => ({ value: n, label: n }));

const scopeOptions: SelectOption[] = [
  { value: "all", label: "All categories", icon: <SquaresFour size="1rem" />, meta: "2,400+" },
  { value: "electronics", label: "Electronics", icon: <Headphones size="1rem" />, meta: "248" },
  { value: "mobiles", label: "Mobiles", icon: <DeviceMobile size="1rem" />, meta: "186" },
  { value: "fashion", label: "Fashion", icon: <TShirt size="1rem" />, meta: "412" },
  { value: "home", label: "Home & kitchen", icon: <CookingPot size="1rem" />, meta: "330" },
  { value: "bags", label: "Bags & shoes", icon: <Backpack size="1rem" />, meta: "164" },
];

const deliveryOptions: SelectOption[] = [
  { value: "inside", label: "Inside Dhaka", description: "Dhaka city · arrives in 1–2 days", icon: <Buildings size="1rem" />, meta: <b style={{ color: "var(--ink)" }}>৳60</b> },
  { value: "outside", label: "Outside Dhaka", description: "All other districts · arrives in 3–5 days", icon: <GlobeHemisphereEast size="1rem" />, meta: <b style={{ color: "var(--ink)" }}>৳120</b> },
];

const swatch = (c: string) => <span className="dd-swatch" style={{ background: c }} />;
const variantOptions: SelectOption[] = [
  { value: "black", label: "Midnight black", description: "৳1,290", lead: swatch("#15181d"), meta: <span className="dd-tag-ok">In stock</span> },
  { value: "white", label: "Pearl white", description: "৳1,290", lead: swatch("#f3f1ec"), meta: <span className="dd-tag-warn">Only 3 left</span> },
  { value: "blue", label: "Ocean blue", description: "৳1,350", lead: swatch("#2f6fb5"), meta: <span className="dd-tag-ok">In stock</span> },
  { value: "red", label: "Coral red", description: "Sold out", lead: swatch("#e5484d"), meta: "Notify me", disabled: true },
];

const cats: MegaCategory[] = [
  ["electronics", "Electronics", <Headphones key="a" size="1rem" />, "248", ["Audio", ["Earbuds", "Headphones", "Speakers", "Soundbars"]], ["Computers", ["Laptops", "Monitors", "Keyboards", "Accessories"]]],
  ["mobiles", "Mobiles", <DeviceMobile key="b" size="1rem" />, "186", ["Phones", ["Android", "iPhone", "Feature phones", "Refurbished"]], ["Accessories", ["Cases", "Chargers", "Power banks", "Cables"]]],
  ["fashion", "Fashion", <TShirt key="c" size="1rem" />, "412", ["Men", ["Panjabi", "Shirts", "T-shirts", "Shoes"]], ["Women", ["Saree", "Salwar kameez", "Kurti", "Bags"]]],
  ["home", "Home & kitchen", <CookingPot key="d" size="1rem" />, "330", ["Kitchen", ["Rice cookers", "Kettles", "Blenders", "Cookware"]], ["Home", ["Bedsheets", "Curtains", "Storage", "Decor"]]],
].map(([id, label, icon, count, c1, c2]) => ({
  id: id as string,
  label: label as string,
  href: `/c/${id as string}`,
  icon: icon as React.ReactNode,
  count: count as string,
  columns: [c1, c2].map((c) => ({ heading: (c as [string, string[]])[0], links: (c as [string, string[]])[1].map((l) => ({ label: l, href: "#" })) })),
  promo: { kicker: "FLASH SALE", title: `${label as string} up to 40% off`, href: "#", cta: "Shop now" },
}));

export function DevDropdowns({ districts }: { districts: { name: string; dhaka: boolean }[] }) {
  const { resolved, apply } = useThemeChoice();
  const theme: "dark" | "light" = resolved;
  const [slow, setSlow] = useState(false);
  const [sort, setSort] = useState("Recommended");
  const [scope, setScope] = useState("all");
  const [delivery, setDelivery] = useState("inside");
  const [variant, setVariant] = useState("black");
  const [district, setDistrict] = useState("");

  const applyTheme = (t: "dark" | "light") => apply(t, { toast: false });
  useEffect(() => { setMotionScale(slow ? 4 : 1); return () => setMotionScale(1); }, [slow]);

  const districtOptions: ComboOption[] = districts.map((d) => ({ value: d.name, label: d.name, meta: d.dhaka ? <Tag ok>৳60</Tag> : <Tag>৳120</Tag> }));
  const toggle = "inline-flex items-center gap-2.5 rounded-xl border border-line bg-surface px-3.5 h-[2.625rem] text-[0.8125rem] font-semibold";

  return (
    <div className="container-page space-y-8 py-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[2.125rem]">Dropdown system</h1>
          <p className="mt-1 max-w-xl text-muted">One system for every dropdown: menu, select, combobox, mega menu. Open each one, use the keyboard, switch theme, slow it down ×4.</p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <button type="button" className={toggle} aria-pressed={slow} onClick={() => setSlow((v) => !v)}>
            <span className="inline-block h-5 w-9 rounded-full border border-line p-0.5" style={{ background: slow ? "var(--brand)" : undefined }}>
              <span className="block size-3.5 rounded-full bg-white transition-transform" style={{ transform: slow ? "translateX(16px)" : undefined, background: slow ? "#fff" : "var(--muted)" }} />
            </span>
            Slow motion ×4
          </button>
          <button type="button" className={toggle} aria-pressed={theme === "light"} onClick={() => applyTheme(theme === "dark" ? "light" : "dark")}>
            {theme === "dark" ? "Switch to Light" : "Switch to Dark"}
          </button>
        </div>
      </div>

      <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
        <Demo title="Menu" where="Account menu" text="Header block, counts, a Theme row that does not close the menu, a danger item.">
          <Dropdown
            align="end"
            width={290}
            trigger={<button type="button" className="dd-trigger dd-pill"><span className="grid size-7 place-items-center rounded-full bg-brand-soft text-xs font-extrabold text-brand">RH</span>Rafiq<span className="sr-only"> account menu</span></button>}
          >
            <DropdownRow className="dd-acc-h">
              <span className="dd-avatar">RH</span>
              <div><b>Rafiq Hasan</b><small>+880 1712 345 678</small></div>
              <span className="dd-tag-ok" style={{ marginLeft: "auto" }}>Verified</span>
            </DropdownRow>
            <DropdownSeparator />
            <DropdownItem icon={<Package size="1rem" />} label="My orders" meta={<span className="dd-badge">6</span>} />
            <DropdownItem icon={<Receipt size="1rem" />} label="Invoices" meta={<span className="dd-badge dd-badge-soft">6</span>} />
            <DropdownItem icon={<Heart size="1rem" />} label="Wishlist" meta="3" />
            <DropdownItem icon={<MapPin size="1rem" />} label="Addresses" />
            <DropdownSeparator />
            <DropdownItem
              icon={<UserCircle size="1rem" />}
              label="Theme"
              onSelect={(e) => e.preventDefault()}
              meta={
                <span className="dd-seg" role="group" aria-label="Theme">
                  <button type="button" aria-pressed={theme === "dark"} onClick={(e) => { e.stopPropagation(); applyTheme("dark"); }}>Dark</button>
                  <button type="button" aria-pressed={theme === "light"} onClick={(e) => { e.stopPropagation(); applyTheme("light"); }}>Light</button>
                </span>
              }
            />
            <DropdownItem icon={<Question size="1rem" />} label="Help centre" kbd="?" />
            <DropdownSeparator />
            <DropdownItem danger icon={<SignOut size="1rem" />} label="Sign out" />
          </Dropdown>
        </Demo>

        <Demo title="Select" where="Sort by" text="Check mark draws itself, then the panel closes 120ms later.">
          <DropdownSelect aria-label="Sort by" prefix="Sort:" value={sort} onValueChange={setSort} options={sortOptions} />
        </Demo>

        <Demo title="Select · radio style" where="Delivery area" text="The two delivery areas, with a radio dot and the fee on the right.">
          <DropdownSelect aria-label="Delivery area" variant="field" width="trigger" radio value={delivery} onValueChange={setDelivery} options={deliveryOptions} />
        </Demo>

        <Demo title="Select · search scope" where="Header search" text="Icon tiles, product counts, a check on the selected one.">
          <DropdownSelect aria-label="Search in" variant="pill" value={scope} onValueChange={setScope} options={scopeOptions} />
        </Demo>

        <Demo title="Select · variants" where="Product page" text="Swatches, price under the name, stock tags, sold-out disabled.">
          <DropdownSelect aria-label="Colour" variant="field" width="trigger" value={variant} onValueChange={setVariant} options={variantOptions} />
        </Demo>

        <Demo title="Combobox" where="District / area" text="Type to filter, matching letters in bold orange, the highlight jumps to the first match.">
          <DropdownCombobox
            aria-label="District"
            icon={<MapPin size="1.125rem" className="text-brand" />}
            placeholder="Choose a district"
            searchPlaceholder="Search district"
            emptyText="No district found"
            value={district}
            onValueChange={setDistrict}
            options={districtOptions}
          />
        </Demo>

        <Demo title="Mega menu" where="All categories" text="Hover or click. Hover another category: the right side cross-fades.">
          <MegaMenu categories={cats} className="dd-pill">All categories<ChevronDown size="0.875rem" className="dd-chev" aria-hidden="true" /></MegaMenu>
        </Demo>
      </div>

      <div className="flex min-h-[48vh] items-end">
        <Demo title="Opens upward" where="Order action menu" text="Near the bottom of the screen the panel flips up and grows out of its trigger the other way.">
          <Dropdown
            align="start"
            trigger={<button type="button" aria-label="More actions" className="dd-trigger dd-icon-btn"><DotsThree size="1.25rem" weight="bold" /></button>}
          >
            <DropdownItem icon={<Truck size="1rem" />} label="Track order" />
            <DropdownItem icon={<DownloadSimple size="1rem" />} label="Download invoice" />
            <DropdownItem icon={<ArrowCounterClockwise size="1rem" />} label="Buy again" />
            <DropdownItem icon={<Bell size="1rem" />} label="Remind me" disabled />
            <DropdownSeparator />
            <DropdownItem danger icon={<Trash size="1rem" />} label="Cancel order" />
          </Dropdown>
        </Demo>
      </div>
    </div>
  );
}

function Demo({ title, where, text, children }: { title: string; where: string; text: string; children: React.ReactNode }) {
  return (
    <section className="flex min-h-[10.625rem] flex-col gap-3.5 rounded-[1.25rem] border border-line bg-surface p-5">
      <div className="text-[0.6875rem] font-bold uppercase tracking-[.08em] text-brand">{where}</div>
      <h2 className="text-[0.9375rem] font-extrabold">{title}</h2>
      <p className="text-[0.7812rem] leading-relaxed text-muted">{text}</p>
      <div className="mt-auto">{children}</div>
    </section>
  );
}

export { DropdownLabel };
