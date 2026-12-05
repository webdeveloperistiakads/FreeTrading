"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { TextInput } from "@/components/forms";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/overlays";
import { onStepUpRequired } from "@/lib/api/client";
import { stepUp } from "@/lib/api/staff";

/**
 * TEMPORARY until the new admin screens: asks for a fresh authenticator code when the server wants
 * one before a dangerous action, then lets the action go on. The proof lasts 10 minutes.
 */
export function StepUpPrompt() {
  const [open, setOpen] = useState(false);
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const waiting = useRef<((proven: boolean) => void)[]>([]);

  const answer = useCallback((proven: boolean) => {
    waiting.current.splice(0).forEach((resolve) => resolve(proven));
    setOpen(false);
    setCode("");
    setError("");
  }, []);

  useEffect(() => {
    onStepUpRequired(() => new Promise<boolean>((resolve) => { waiting.current.push(resolve); setOpen(true); }));
    return () => { onStepUpRequired(null); answer(false); };
  }, [answer]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await stepUp(code.trim());
      answer(true);
    } catch (x) {
      setError((x as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open={open} onOpenChange={(next) => { if (!next) answer(false); }} title="Confirm it is you">
      <form onSubmit={submit} noValidate className="grid gap-4">
        <p className="text-sm text-muted">Enter the code from your authenticator app to go on.</p>
        <TextInput label="Six digit code" required inputMode="numeric" autoComplete="one-time-code" value={code} onChange={(e) => setCode(e.target.value)} />
        {error && <p role="alert" className="ff-err">{error}</p>}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="ghost" onClick={() => answer(false)}>Cancel</Button>
          <Button type="submit" loading={busy} disabled={busy || !code.trim()}>Confirm</Button>
        </div>
      </form>
    </Modal>
  );
}
