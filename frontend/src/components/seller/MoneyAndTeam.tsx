"use client";

import { useState } from "react";
import {
  addMember, addPayoutAccount, changePayoutAccount, listMembers, listPayoutAccounts, removeMember, removePayoutAccount,
  type PayoutAccount, type PayoutInput, type Permissions,
} from "@/lib/api/seller";
import { normalizeBdPhone } from "@/lib/place-order";
import { Checkbox, PhoneInput, Select, TextInput } from "@/components/forms";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/overlays";
import { StatusChip } from "@/components/ui/primitives";
import { Card, PageHead, useAction, useLoad } from "./parts";

const EMPTY = { type: "bkash", account_name: "", account_number: "", bank_name: "", branch: "", routing_number: "", is_default: false };
const TYPES = [
  { value: "bkash", label: "bKash" },
  { value: "nagad", label: "Nagad" },
  { value: "bank", label: "Bank account" },
];

export function PayoutsView() {
  const { data, reload, placeholder } = useLoad(listPayoutAccounts);
  const [form, setForm] = useState(EMPTY);
  const [editing, setEditing] = useState<string | null>(null);
  const [removing, setRemoving] = useState<PayoutAccount | null>(null);
  const { busy, run } = useAction();
  const bank = form.type === "bank";

  const reset = () => { setForm(EMPTY); setEditing(null); };
  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    const body: PayoutInput = {
      type: form.type as PayoutInput["type"],
      account_name: form.account_name.trim(),
      account_number: form.account_number.trim(),
      bank_name: bank ? form.bank_name.trim() || null : null,
      branch: bank ? form.branch.trim() || null : null,
      routing_number: bank ? form.routing_number.trim() || null : null,
      is_default: form.is_default,
    };
    const ok = await run("save", async () => { await (editing ? changePayoutAccount(editing, body) : addPayoutAccount(body)); await reload(); }, "Saved");
    if (ok) reset();
  };

  return (
    <>
      <PageHead title="Payout accounts" text="Where we send your money. Freya checks an account before the first payout to it." />
      {placeholder}
      {data && (
        <Card title="Saved accounts">
          {data.length === 0 ? <p className="text-sm text-muted">No account yet.</p> : (
            <ul className="divide-y divide-line">
              {data.map((a) => (
                <li key={a.id} data-account={a.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                  <div>
                    <div className="font-semibold">{TYPES.find((t) => t.value === a.type)?.label} {a.account_number_masked}</div>
                    <div className="text-xs text-muted">{a.account_name}{a.bank_name && ` · ${a.bank_name}, ${a.branch}`}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    {a.is_default && <StatusChip tone="success">Default</StatusChip>}
                    <StatusChip>{a.verified ? "Verified" : "Not verified"}</StatusChip>
                    <Button variant="outline" size="sm" onClick={() => { setEditing(a.id); setForm({ ...EMPTY, type: a.type, account_name: a.account_name, bank_name: a.bank_name ?? "", branch: a.branch ?? "", routing_number: a.routing_number ?? "", is_default: a.is_default }); }}>Change</Button>
                    <Button variant="ghost" size="sm" onClick={() => setRemoving(a)}>Remove</Button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}
      <Card title={editing ? "Change account" : "Add an account"}>
        <form onSubmit={save} noValidate className="grid gap-4 sm:grid-cols-2">
          <Select label="Type" value={form.type} onValueChange={(type) => setForm((f) => ({ ...f, type }))} options={TYPES} />
          <TextInput label="Account holder name" required value={form.account_name} onChange={(e) => setForm((f) => ({ ...f, account_name: e.target.value }))} />
          <TextInput label={bank ? "Account number" : "Mobile number"} required inputMode="numeric" hint={editing ? "Type the full number again" : undefined} value={form.account_number} onChange={(e) => setForm((f) => ({ ...f, account_number: e.target.value }))} />
          {bank && (
            <>
              <TextInput label="Bank name" required value={form.bank_name} onChange={(e) => setForm((f) => ({ ...f, bank_name: e.target.value }))} />
              <TextInput label="Branch" required value={form.branch} onChange={(e) => setForm((f) => ({ ...f, branch: e.target.value }))} />
              <TextInput label="Routing number" optional hint="9 digits" value={form.routing_number} onChange={(e) => setForm((f) => ({ ...f, routing_number: e.target.value }))} />
            </>
          )}
          <div className="sm:col-span-2"><Checkbox checked={form.is_default} onChange={(e) => setForm((f) => ({ ...f, is_default: e.target.checked }))} label="Use this account by default" /></div>
          <div className="flex gap-3 sm:col-span-2">
            <Button type="submit" loading={busy === "save"} disabled={busy !== null || !form.account_name.trim() || !form.account_number.trim()}>{editing ? "Save changes" : "Add account"}</Button>
            {editing && <Button type="button" variant="outline" onClick={reset}>Stop changing</Button>}
          </div>
        </form>
      </Card>
      <Modal open={Boolean(removing)} onOpenChange={(open) => !open && setRemoving(null)} title="Remove this account?">
        <p className="text-sm text-muted">{removing?.account_name} {removing?.account_number_masked}</p>
        <div className="mt-5 flex justify-end gap-3">
          <Button variant="outline" onClick={() => setRemoving(null)}>Keep it</Button>
          <Button variant="dark" loading={busy === "remove"} onClick={() => void run("remove", async () => { await removePayoutAccount(removing!.id); await reload(); }, "Removed").then(() => setRemoving(null))}>Remove</Button>
        </div>
      </Modal>
    </>
  );
}

const PERMISSIONS: { key: keyof Permissions; label: string }[] = [
  { key: "orders", label: "Orders (confirm, pack, book couriers)" },
  { key: "products", label: "Products and stock" },
  { key: "money", label: "Money (sales figures, payout accounts)" },
];

export function TeamView() {
  const { data, reload, placeholder } = useLoad(listMembers);
  const [phone, setPhone] = useState("");
  const [permissions, setPermissions] = useState<Permissions>({ orders: true, products: false, money: false });
  const { busy, run } = useAction();

  const invite = async (e: React.FormEvent) => {
    e.preventDefault();
    const ok = await run("add", async () => { await addMember(phone, permissions); await reload(); }, "Added to your team");
    if (ok) setPhone("");
  };

  return (
    <>
      <PageHead title="Team" text="People who help run your shop. They need a Freya account first." />
      {placeholder}
      {data && (
        <Card title="Members">
          <ul className="divide-y divide-line">
            {data.map((m) => (
              <li key={m.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div>
                  <div className="font-semibold">{m.name}</div>
                  <div className="text-xs text-muted">{m.phone} · {m.role === "owner" ? "Everything" : PERMISSIONS.filter((p) => m.permissions[p.key]).map((p) => p.key).join(", ") || "No permissions"}</div>
                </div>
                {m.role === "owner" ? <StatusChip tone="brand">Owner</StatusChip> : <Button variant="ghost" size="sm" loading={busy === m.id} onClick={() => void run(m.id, async () => { await removeMember(m.id); await reload(); }, "Removed")}>Remove</Button>}
              </li>
            ))}
          </ul>
        </Card>
      )}
      <Card title="Add a person">
        <form onSubmit={invite} noValidate className="grid gap-4">
          <PhoneInput label="Their phone number" required value={phone} onChange={(d) => setPhone(normalizeBdPhone(d))} />
          <fieldset className="grid gap-2">
            <legend className="mb-1 text-sm font-semibold">They may manage</legend>
            {PERMISSIONS.map((p) => <Checkbox key={p.key} checked={Boolean(permissions[p.key])} onChange={(e) => setPermissions((x) => ({ ...x, [p.key]: e.target.checked }))} label={p.label} />)}
          </fieldset>
          <Button type="submit" className="justify-self-start" loading={busy === "add"} disabled={busy !== null || phone.length !== 11}>Add to team</Button>
        </form>
      </Card>
    </>
  );
}
