"use client";

import { useEffect, useRef, useState } from "react";
import { fetchKyc, saveKyc, submitKyc, uploadDocument, type Kyc } from "@/lib/api/seller";
import { FilePick, TextInput } from "@/components/forms";
import { Button } from "@/components/ui/button";
import { StatusChip } from "@/components/ui/primitives";
import { useShop } from "./SellerShell";
import { Card, PageHead, useAction, useLoad } from "./parts";

const DOCUMENTS = [
  { key: "nid_front_key", label: "NID, front side" },
  { key: "nid_back_key", label: "NID, back side" },
  { key: "trade_licence_key", label: "Trade licence" },
] as const;
type DocumentKey = (typeof DOCUMENTS)[number]["key"];

const LABELS: Record<Kyc["status"], [string, "neutral" | "warning" | "success" | "danger"]> = {
  draft: ["Not sent", "neutral"],
  in_review: ["Being checked", "warning"],
  approved: ["Approved", "success"],
  rejected: ["Not approved", "danger"],
};

export function KycView() {
  const { reload: reloadShop } = useShop();
  const { data: kyc, setData, placeholder } = useLoad(fetchKyc);
  const [nid, setNid] = useState("");
  const [licence, setLicence] = useState("");
  const [tin, setTin] = useState("");
  const [names, setNames] = useState<Partial<Record<DocumentKey, string>>>({});
  const { busy, run } = useAction();

  // Fill the boxes once, when the saved documents arrive. A later upload must not wipe what was typed.
  const filledIn = useRef(false);
  useEffect(() => {
    if (!kyc || filledIn.current) return;
    filledIn.current = true;
    setNid(kyc.nid_number ?? "");
    setLicence(kyc.trade_licence_number ?? "");
    setTin(kyc.tin ?? "");
  }, [kyc]);

  if (!kyc) return <><PageHead title="Documents" />{placeholder}</>;
  const locked = kyc.status === "in_review" || kyc.status === "approved";
  const numbers = () => ({
    nid_number: nid.trim() || null,
    trade_licence_number: licence.trim() || null,
    tin: tin.trim() || null,
  });
  const filled = Object.fromEntries(Object.entries(numbers()).filter(([, v]) => v !== null));

  const pick = (key: DocumentKey) => (file: File) =>
    void run(key, async () => {
      const uploaded = await uploadDocument(file);
      setData(await saveKyc({ [key]: uploaded }));
      setNames((n) => ({ ...n, [key]: file.name }));
    }, "Uploaded");

  return (
    <>
      <PageHead title="Documents" text="We check these before your shop can sell. They are stored privately." action={<StatusChip tone={LABELS[kyc.status][1]}>{LABELS[kyc.status][0]}</StatusChip>} />
      {kyc.notes && kyc.status === "rejected" && <p role="alert" className="rounded-card border border-danger/30 bg-danger-soft p-4 text-sm text-danger">{kyc.notes}</p>}
      <Card title="Numbers">
        <div className="grid gap-4 sm:grid-cols-2">
          <TextInput label="NID number" required inputMode="numeric" hint="10 or 17 digits" disabled={locked} value={nid} onChange={(e) => setNid(e.target.value.replace(/\D/g, "").slice(0, 17))} />
          <TextInput label="Trade licence number" required disabled={locked} value={licence} onChange={(e) => setLicence(e.target.value)} maxLength={60} />
          <TextInput label="TIN" optional disabled={locked} value={tin} onChange={(e) => setTin(e.target.value)} maxLength={20} />
        </div>
      </Card>
      <Card title="Files">
        <div className="grid gap-4">
          {DOCUMENTS.map((d) => (
            <FilePick key={d.key} label={d.label} required accept={["image/jpeg", "image/png", "application/pdf"]} maxMB={8}
              file={names[d.key] ?? (kyc[d.key] ? "File saved" : "")} done={Boolean(kyc[d.key])} busy={busy === d.key || locked}
              onPick={pick(d.key)} />
          ))}
          {locked && <p className="text-sm text-muted">The files cannot be changed while they are being checked or after approval.</p>}
        </div>
      </Card>
      {!locked && (
        <div className="flex flex-wrap gap-3">
          <Button variant="outline" loading={busy === "save"} disabled={busy !== null} onClick={() => void run("save", async () => setData(await saveKyc(filled)), "Saved")}>Save</Button>
          <Button loading={busy === "submit"} disabled={busy !== null}
            onClick={() => void run("submit", async () => { await saveKyc(filled); setData(await submitKyc()); await reloadShop(); }, "Sent for checking")}>Send for checking</Button>
        </div>
      )}
    </>
  );
}
