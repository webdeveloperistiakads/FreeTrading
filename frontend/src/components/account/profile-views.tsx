"use client";

/** My account: saved addresses, profile, password and logged in devices. */
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/overlays";
import { EmptyState, StatusChip } from "@/components/ui/primitives";
import { AreaCombobox, DistrictCombobox } from "@/components/ui/location-fields";
import { Checkbox, Field, PasswordInput, PhoneInput, TextArea, TextInput } from "@/components/forms";
import { useAction, useLoad } from "@/components/seller/parts";
import { changePassword, deleteAddress, endDevice, fetchDevices, fetchMe, makeDefaultAddress, saveProfile, updateAddress, type Me } from "@/lib/api/account";
import { createAddress, listAddresses, type AddressOut } from "@/lib/api/cart";
import { getDistricts } from "@/lib/api";
import { useAuthStore } from "@/lib/auth/store";
import { toUser } from "@/lib/auth/api";
import { normalizeBdPhone } from "@/lib/place-order";
import type { District } from "@/types";

const when = (iso: string) => new Date(iso).toLocaleString("en-GB", { timeZone: "Asia/Dhaka", dateStyle: "medium", timeStyle: "short" });
const Title = ({ children, text }: { children: string; text: string }) => (
  <div>
    <h1 className="text-[1.875rem] md:text-[2.25rem]">{children}</h1>
    <p className="text-muted">{text}</p>
  </div>
);

/* ---------------------------------------------------------------- addresses */
function AddressForm({ address, districts, onDone }: { address: AddressOut | null; districts: District[]; onDone: () => void }) {
  const [label, setLabel] = useState(address?.label ?? "Home");
  const [name, setName] = useState(address?.recipient_name ?? "");
  const [phone, setPhone] = useState(address ? normalizeBdPhone(address.phone) : "");
  const [districtName, setDistrict] = useState(districts.find((d) => d.id === address?.district_id)?.name ?? "Dhaka");
  const [area, setArea] = useState(address?.area ?? "");
  const [line, setLine] = useState(address?.address_line ?? "");
  const [asDefault, setDefault] = useState(address?.is_default ?? false);
  const [tried, setTried] = useState(false);
  const { busy, run } = useAction();
  const district = districts.find((d) => d.name === districtName);
  const errors = {
    label: label.trim() ? undefined : "Give this address a name",
    name: name.trim().length >= 2 ? undefined : "Please enter the full name",
    phone: /^01[3-9]\d{8}$/.test(phone) ? undefined : "Enter an 11 digit number starting with 01",
    area: area ? undefined : "Choose an area",
    line: line.trim().length >= 3 ? undefined : "Enter the house, road and landmark",
  };
  const shown = (key: keyof typeof errors) => (tried ? errors[key] : undefined);

  return (
    <form noValidate className="grid max-h-[70vh] gap-4 overflow-y-auto p-0.5" onSubmit={(e) => {
      e.preventDefault();
      setTried(true);
      if (Object.values(errors).some(Boolean) || !district?.id || !district.divisionId) return;
      const body = {
        label: label.trim(),
        recipient_name: name.trim(),
        phone,
        division_id: district.divisionId,
        district_id: district.id,
        upazila_id: district.upazilaIds?.[area] ?? null,
        area,
        address_line: line.trim(),
      };
      void run("save", async () => {
        if (address) {
          await updateAddress(address.id, body);
          if (asDefault && !address.is_default) await makeDefaultAddress(address.id);
        } else await createAddress({ ...body, is_default: asDefault });
        onDone();
      }, "Address saved");
    }}>
      <TextInput label="Name of this address" required value={label} onChange={(e) => setLabel(e.target.value)} placeholder="Home, Office" maxLength={40} error={shown("label")} />
      <TextInput label="Full name" required autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} error={shown("name")} />
      <PhoneInput label="Mobile number" required value={phone} onChange={(v) => setPhone(normalizeBdPhone(v))} error={shown("phone")} />
      <Field id="address-district" label="District">
        <DistrictCombobox districts={districts} value={districtName} onValueChange={(v) => { setDistrict(v); setArea(""); }} />
      </Field>
      <Field id="address-area" label="Area / thana" error={shown("area")}>
        <AreaCombobox areas={district?.areas ?? []} value={area} onValueChange={setArea} />
      </Field>
      <TextArea label="House, road and landmark" required maxLength={255} value={line} onChange={(e) => setLine(e.target.value)} error={shown("line")} />
      <Checkbox label="Use as my default delivery address" checked={asDefault} disabled={address?.is_default} onChange={(e) => setDefault(e.target.checked)} />
      <Button type="submit" loading={busy !== null} disabled={!district?.id}>Save address</Button>
    </form>
  );
}

export function MyAddresses() {
  const { data, placeholder, reload } = useLoad(listAddresses);
  const [districts, setDistricts] = useState<District[]>([]);
  const [editing, setEditing] = useState<AddressOut | "new" | null>(null);
  const { busy, run } = useAction();
  useEffect(() => void getDistricts().then(setDistricts).catch(() => setDistricts([])), []);
  const add = <Button onClick={() => setEditing("new")}>Add an address</Button>;
  return (
    <div className="space-y-6">
      <Title text="Used at checkout. The default one is filled in for you.">Addresses</Title>
      {placeholder ?? (data!.length === 0 ? <EmptyState title="No saved address yet" body="Add one now, or type it at checkout." action={add} /> : (
        <>
          <ul className="grid gap-4 sm:grid-cols-2">
            {data!.map((a) => (
              <li key={a.id} className="grid content-between gap-3 rounded-card border border-line bg-surface p-4 text-sm">
                <div>
                  <b className="flex items-center gap-2">{a.label}{a.is_default && <StatusChip tone="brand">Default</StatusChip>}</b>
                  <p>{a.recipient_name} · {normalizeBdPhone(a.phone)}</p>
                  <p className="text-muted">{a.address_line}, {a.area}, {districts.find((d) => d.id === a.district_id)?.name}</p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" variant="outline" onClick={() => setEditing(a)}>Edit</Button>
                  {!a.is_default && <Button size="sm" variant="ghost" loading={busy === `default-${a.id}`} onClick={() => void run(`default-${a.id}`, async () => { await makeDefaultAddress(a.id); await reload(); })}>Make default</Button>}
                  <Button size="sm" variant="ghost" loading={busy === `delete-${a.id}`} onClick={() => void run(`delete-${a.id}`, async () => { await deleteAddress(a.id); await reload(); }, "Address removed")}>Remove</Button>
                </div>
              </li>
            ))}
          </ul>
          {add}
        </>
      ))}
      <Modal open={editing !== null} onOpenChange={(o) => !o && setEditing(null)} title={editing === "new" ? "Add an address" : "Edit address"}>
        {editing !== null && <AddressForm key={editing === "new" ? "new" : editing.id} address={editing === "new" ? null : editing} districts={districts} onDone={() => { setEditing(null); void reload(); }} />}
      </Modal>
    </div>
  );
}

/* ---------------------------------------------------------------- profile */
function ProfileForm({ me }: { me: Me }) {
  const [name, setName] = useState(me.name);
  const [email, setEmail] = useState(me.email ?? "");
  const [sms, setSms] = useState(me.marketing_sms);
  const setUser = useAuthStore((s) => s.setUser);
  const { busy, run } = useAction();
  return (
    <form noValidate className="grid max-w-md gap-4" onSubmit={(e) => {
      e.preventDefault();
      void run("profile", async () => setUser(toUser(await saveProfile({ name: name.trim(), email: email.trim() || null, marketing_sms: sms }))), "Profile saved");
    }}>
      <TextInput label="Name" required autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} />
      <TextInput label="Email" optional type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
      <p className="text-sm text-muted">Mobile number: {normalizeBdPhone(me.phone ?? "")}</p>
      <Checkbox label="Send me offers by SMS" checked={sms} onChange={(e) => setSms(e.target.checked)} />
      <Button type="submit" className="justify-self-start" loading={busy !== null}>Save profile</Button>
    </form>
  );
}

function PasswordForm() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const { busy, run } = useAction();
  return (
    <form noValidate className="grid max-w-md gap-4" onSubmit={(e) => {
      e.preventDefault();
      void run("password", async () => {
        await changePassword({ current_password: current || null, new_password: next });
        setCurrent("");
        setNext("");
      }, "Password saved. Your other devices were logged out.");
    }}>
      <PasswordInput label="Current password" hint="Leave empty if you never set one" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} />
      <PasswordInput label="New password" required showStrength autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} />
      <Button type="submit" variant="outline" className="justify-self-start" loading={busy !== null} disabled={next.length < 8}>Save password</Button>
    </form>
  );
}

function Devices() {
  const { data, placeholder, reload } = useLoad(fetchDevices);
  const { busy, run } = useAction();
  return placeholder ?? (
    <ul className="divide-y divide-line rounded-card border border-line bg-surface">
      {data!.map((d) => (
        <li key={d.id} className="flex flex-wrap items-center justify-between gap-3 p-4 text-sm">
          <span className="min-w-0"><b className="block break-words">{d.user_agent ?? "Unknown device"}</b><span className="text-muted">Last used {when(d.last_used_at)}</span></span>
          {d.is_current ? <StatusChip tone="success">This device</StatusChip> : <Button size="sm" variant="ghost" loading={busy === d.id} onClick={() => void run(d.id, async () => { await endDevice(d.id); await reload(); }, "That device was logged out")}>Log out</Button>}
        </li>
      ))}
    </ul>
  );
}

export function MyProfile() {
  const { data, placeholder } = useLoad(fetchMe);
  return (
    <div className="space-y-8">
      <Title text="Your name, password and the devices you are logged in on.">Profile &amp; security</Title>
      {placeholder ?? <ProfileForm me={data!} />}
      <section aria-labelledby="password" className="space-y-3">
        <h2 id="password" className="text-[1.25rem]">Password</h2>
        <PasswordForm />
      </section>
      <section aria-labelledby="devices" className="space-y-3">
        <h2 id="devices" className="text-[1.25rem]">Where you are logged in</h2>
        <Devices />
      </section>
    </div>
  );
}
