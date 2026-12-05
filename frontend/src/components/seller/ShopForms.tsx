"use client";

import { useEffect, useState } from "react";
import { getDistricts } from "@/lib/api";
import { registerShop, updateShop, uploadShopLogo, type ShopUpdate } from "@/lib/api/seller";
import { normalizeBdPhone } from "@/lib/place-order";
import { BD_PHONE } from "@/lib/pricing";
import { useAuth } from "@/lib/auth/AuthProvider";
import { Checkbox, Field, FilePick, PhoneInput, TextArea, TextInput } from "@/components/forms";
import { AreaCombobox, DistrictCombobox } from "@/components/ui/location-fields";
import { Button } from "@/components/ui/button";
import { Photo } from "@/components/ui/photo";
import { toPath } from "@/lib/api/catalog";
import type { District } from "@/types";
import { useShop } from "./SellerShell";
import { Card, PageHead, useAction } from "./parts";

function useDistricts() {
  const [districts, setDistricts] = useState<District[]>([]);
  useEffect(() => void getDistricts().then(setDistricts), []);
  return districts;
}

export function RegisterShopView() {
  const { setShop } = useShop();
  const { user } = useAuth();
  const districts = useDistricts();
  const [name, setName] = useState("");
  const [phone, setPhone] = useState(user?.phone ?? "");
  const [district, setDistrict] = useState("Dhaka");
  const [description, setDescription] = useState("");
  const [agreed, setAgreed] = useState(false);
  const [errors, setErrors] = useState<{ name?: string; phone?: string; agreed?: string }>({});
  const { busy, run } = useAction();

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const next = {
      name: name.trim().length < 3 ? "Enter at least 3 letters" : undefined,
      phone: BD_PHONE.test(phone) ? undefined : "Enter a Bangladesh mobile number, like 01712345678",
      agreed: agreed ? undefined : "Please accept the seller policy",
    };
    setErrors(next);
    if (next.name || next.phone || next.agreed) return;
    await run("register", async () => {
      // the Seller Center frame then opens the documents page
      setShop(await registerShop({ shop_name: name.trim(), phone, district, description: description.trim() }));
    }, "Your shop is created. Now send your documents.");
  };

  return (
    <div className="mx-auto max-w-xl space-y-6">
      <PageHead title="Open your shop" text="It takes a minute. After this you send your documents for checking." />
      <Card label="Shop details">
        <form onSubmit={submit} noValidate className="grid gap-4">
          <TextInput label="Shop name" required value={name} onChange={(e) => setName(e.target.value)} maxLength={80} error={errors.name} />
          <PhoneInput label="Shop phone" required hint="New orders are sent to this number by SMS" value={phone} onChange={(d) => setPhone(normalizeBdPhone(d))} error={errors.phone} />
          <Field id="register-district" label="District"><DistrictCombobox districts={districts} value={district} onValueChange={setDistrict} /></Field>
          <TextArea label="About your shop" optional maxLength={2000} value={description} onChange={(e) => setDescription(e.target.value)} />
          <div>
            <Checkbox checked={agreed} onChange={(e) => setAgreed(e.target.checked)} label={<span>I agree to the <a href="/seller/policy" target="_blank" className="au-link">seller policy</a></span>} />
            {errors.agreed && <p role="alert" className="ff-err">{errors.agreed}</p>}
          </div>
          <Button type="submit" size="lg" loading={busy === "register"} disabled={busy !== null}>Create my shop</Button>
        </form>
      </Card>
    </div>
  );
}

export function ShopProfileView() {
  const { shop, setShop } = useShop();
  const districts = useDistricts();
  const owner = shop.my_role === "owner";
  const [form, setForm] = useState({
    shop_name: shop.shop_name,
    description: shop.description,
    phone: normalizeBdPhone(shop.phone ?? ""),
    email: shop.email ?? "",
    pickup_name: shop.pickup_name ?? "",
    pickup_phone: normalizeBdPhone(shop.pickup_phone ?? ""),
    pickup_district: shop.pickup_district ?? "",
    pickup_area: shop.pickup_area ?? "",
    pickup_address: shop.pickup_address ?? "",
  });
  const [logo, setLogo] = useState("");
  const { busy, run } = useAction();
  const set = (key: keyof typeof form) => (value: string) => setForm((f) => ({ ...f, [key]: value }));
  const areas = districts.find((d) => d.name === form.pickup_district)?.areas ?? [];

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    // only what is filled in: an empty box leaves the saved value as it is
    const body = Object.fromEntries(Object.entries(form).filter(([key, v]) => v.trim() !== "" || key === "description")) as ShopUpdate;
    await run("save", async () => setShop(await updateShop(body)), "Saved");
  };

  return (
    <>
      <PageHead title="Shop profile" text={owner ? "What buyers see, and where couriers collect your parcels." : "Only the shop owner can change this."} />
      <form onSubmit={save} noValidate className="space-y-6">
        <Card title="Your shop">
          <div className="grid gap-4 sm:grid-cols-2">
            <TextInput label="Shop name" required disabled={!owner} value={form.shop_name} onChange={(e) => set("shop_name")(e.target.value)} />
            <PhoneInput label="Shop phone" required disabled={!owner} value={form.phone} onChange={(d) => set("phone")(normalizeBdPhone(d))} />
            <TextInput label="Email" optional type="email" disabled={!owner} value={form.email} onChange={(e) => set("email")(e.target.value)} />
            <div className="sm:col-span-2"><TextArea label="About your shop" optional maxLength={2000} disabled={!owner} value={form.description} onChange={(e) => set("description")(e.target.value)} /></div>
            {owner && (
              <div className="flex items-center gap-4 sm:col-span-2">
                {shop.logo_url && <Photo src={toPath(shop.logo_url)} alt="Shop logo" sizes="64px" className="size-16 shrink-0 rounded-xl" />}
                <div className="flex-1">
                  <FilePick label="Logo" optional accept={["image/jpeg", "image/png", "image/webp"]} maxMB={5} file={logo} busy={busy === "logo"} done={Boolean(logo) && busy !== "logo"}
                    onPick={(file) => void run("logo", async () => { setShop(await uploadShopLogo(file)); setLogo(file.name); }, "Logo uploaded")} />
                </div>
              </div>
            )}
          </div>
        </Card>
        <Card title="Pickup address">
          <p className="text-sm text-muted">Needed before a courier can be booked.</p>
          <div className="grid gap-4 sm:grid-cols-2">
            <TextInput label="Contact person" disabled={!owner} value={form.pickup_name} onChange={(e) => set("pickup_name")(e.target.value)} />
            <PhoneInput label="Contact phone" disabled={!owner} value={form.pickup_phone} onChange={(d) => set("pickup_phone")(normalizeBdPhone(d))} />
            <Field id="pickup-district" label="District"><DistrictCombobox districts={districts} value={form.pickup_district} onValueChange={(v) => setForm((f) => ({ ...f, pickup_district: v, pickup_area: "" }))} /></Field>
            <Field id="pickup-area" label="Area / thana"><AreaCombobox areas={areas} value={form.pickup_area} onValueChange={set("pickup_area")} disabled={!owner || !form.pickup_district} /></Field>
            <div className="sm:col-span-2"><TextInput label="House, road and landmark" disabled={!owner} value={form.pickup_address} onChange={(e) => set("pickup_address")(e.target.value)} /></div>
          </div>
        </Card>
        <Card title="Terms">
          <p className="text-sm">Freya keeps a commission of <b>{shop.commission_bps / 100}%</b> on the goods you sell.</p>
        </Card>
        {owner && <Button type="submit" size="lg" loading={busy === "save"} disabled={busy !== null}>Save changes</Button>}
      </form>
    </>
  );
}
