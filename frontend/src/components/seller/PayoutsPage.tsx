"use client";

import { useCallback } from "react";
import { downloadStatement, fetchBalance, fetchLedger, fetchPayouts, listPayoutAccounts, type Balance, type LedgerEntry, type Payout, type PayoutAccount } from "@/lib/api/seller";
import { Link } from "@/lib/view-transitions";
import { Button, ButtonLink } from "@/components/ui/button";
import { formatDate } from "@/lib/format";
import { readPages, type Pages } from "@/lib/seller/fetch";
import { tk } from "@/lib/seller/format";
import { movementName, paidSoFar, PAYOUT_PILL, payoutDay, signed } from "@/lib/seller/money";
import { PageHead, useAction, useLoad } from "./parts";
import { ErrorState, Loading, Pill, Tile } from "./ui";

export interface Payouts {
  /** The server adds up the money: what can be paid, what is held, what is on its way, the schedule. */
  balance: Balance;
  /** The default account, else the first. Null when there is none. */
  account: PayoutAccount | null;
  /** Null when there are too many payouts to add them all up. */
  paid: number | null;
  movements: Pages<LedgerEntry>;
  payouts: Pages<Payout>;
}

export async function loadPayouts(): Promise<Payouts> {
  const [balance, accounts, movements, payouts] = await Promise.all([
    fetchBalance(),
    listPayoutAccounts(),
    readPages((c) => fetchLedger(undefined, c), { maxPages: 1 }),
    readPages(fetchPayouts, { maxPages: 25 }),
  ]);
  return {
    balance,
    account: accounts.find((a) => a.is_default) ?? accounts[0] ?? null,
    paid: payouts.next_cursor ? null : paidSoFar(payouts.items),
    movements,
    payouts,
  };
}

const ACCOUNT = { bkash: "bKash", nagad: "Nagad", bank: "Bank" } as const;
const orderCount = (n: number) => `${n} ${n === 1 ? "order" : "orders"} not yet delivered`;

export function PayoutsBody({ data, onMoreMovements, onMorePayouts, onStatement, busy }: { data: Payouts; onMoreMovements: () => void; onMorePayouts: () => void; onStatement: (payout: Payout) => void; busy: string | null }) {
  const { balance, account, paid, movements, payouts } = data;
  const next = balance.next_payout_date ? formatDate(balance.next_payout_date) : null;
  const statements = payouts.items.some((p) => p.has_statement);
  return (
    <>
      <div className="grid gap-3 md:grid-cols-3">
        <Tile
          name="available"
          dark
          label="Available to pay out"
          value={balance.available_display}
          note={
            <>
              {account ? <>To {ACCOUNT[account.type]} {account.account_number_masked}{account.verified ? "" : " (not verified yet)"}</> : <>No payout account yet</>}
              {next && <span className="block">Next payout {next}</span>}
              {balance.pending_poisha > 0 && <span className="block">{balance.pending_display} more when the return period ends</span>}
            </>
          }
        />
        <Tile name="on-the-way" label="On the way" value={balance.on_the_way_display} note={`${orderCount(balance.on_the_way_orders)}, after commission`} />
        {paid !== null && <Tile name="paid" label="Paid so far" value={tk(paid)} note="All payouts that reached you" />}
      </div>
      <p className="text-sm text-muted">
        Minimum payout: <b className="text-ink">{balance.minimum_payout_display}</b>.{" "}
        {balance.payout_weekday && <>Payouts are made every {payoutDay(balance.payout_weekday)}.{" "}</>}
        <Link href="/seller/payout-accounts" className="au-link sc-link">{account ? "Manage payout accounts" : "Add a payout account"}</Link>
      </p>
      {balance.available_poisha < 0 && <p role="status" className="rounded-card border border-danger/30 bg-danger-soft p-4 text-sm text-danger">Your balance is below zero, usually after a refund. The next payout happens once new sales cover it.</p>}

      <section aria-labelledby="movements" className="space-y-3">
        <h2 id="movements" className="text-[1.25rem]">Money movements</h2>
        {movements.items.length === 0 ? <p className="rounded-card border border-line bg-surface p-5 text-sm text-muted">Nothing yet. Money appears here when a parcel is delivered.</p> : (
          <div className="sc-table-box">
            <table className="sc-table">
              <thead><tr><th scope="col">Date</th><th scope="col">Order or return</th><th scope="col">What</th><th scope="col" className="sc-num">Amount</th></tr></thead>
              <tbody>
                {movements.items.map((e) => (
                  <tr key={e.id} data-row={e.id}>
                    <td data-label="Date" className="whitespace-nowrap">{formatDate(e.created_at)}</td>
                    <td data-label="Order"><span>{e.order_number ?? "–"}{e.return_number && <span data-return className="block text-xs font-semibold">Return {e.return_number}</span>}</span></td>
                    <td data-label="What"><span>{movementName(e)}{e.note && <span className="block text-xs text-muted">{e.note}</span>}</span></td>
                    <td data-label="Amount" className="sc-num"><b data-entry={e.type} className={e.amount_poisha < 0 ? "text-danger" : "text-success"}>{signed(e)}</b></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {movements.next_cursor && <Button variant="outline" loading={busy === "movements"} onClick={onMoreMovements}>Load more movements</Button>}
      </section>

      <section aria-labelledby="history" className="space-y-3">
        <h2 id="history" className="text-[1.25rem]">Payout history</h2>
        {payouts.items.length === 0 ? <p className="rounded-card border border-line bg-surface p-5 text-sm text-muted">No payouts yet.</p> : (
          <div className="sc-table-box">
            <table className="sc-table">
              <thead><tr><th scope="col">Date</th><th scope="col" className="sc-num">Amount</th><th scope="col">Status</th><th scope="col">Reference</th>{statements && <th scope="col">Statement</th>}</tr></thead>
              <tbody>
                {payouts.items.map((p) => (
                  <tr key={p.id} data-row={p.id}>
                    <td data-label="Date" className="whitespace-nowrap">{formatDate(p.run_date)}</td>
                    <td data-label="Amount" className="sc-num font-bold">{p.amount_display}</td>
                    <td data-label="Status"><Pill pill={PAYOUT_PILL[p.status]} /></td>
                    <td data-label="Reference">{p.reference ?? p.failure_reason ?? "–"}</td>
                    {statements && (
                      <td data-label="Statement">
                        {p.has_statement ? <button type="button" className="au-link sc-link whitespace-nowrap" disabled={busy !== null} aria-label={`Statement PDF of the payout of ${formatDate(p.run_date)}`} onClick={() => onStatement(p)}>{busy === p.id ? "Making the PDF…" : "Statement PDF"}</button> : "–"}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {payouts.next_cursor && <Button variant="outline" loading={busy === "payouts"} onClick={onMorePayouts}>Load older payouts</Button>}
      </section>
    </>
  );
}

export function PayoutsPage() {
  const load = useCallback(() => loadPayouts(), []);
  const { data, setData, error, reload } = useLoad(load);
  const { busy, run } = useAction();
  return (
    <>
      <PageHead title="Payouts" text="What you can be paid, what is on the way and what you have received." action={<ButtonLink href="/seller/ledger" variant="outline">Full ledger</ButtonLink>} />
      {data ? (
        <PayoutsBody
          data={data}
          busy={busy}
          onStatement={(payout) => void run(payout.id, () => downloadStatement(payout))}
          onMoreMovements={() => void run("movements", async () => {
            const next = await readPages((c) => fetchLedger(undefined, c), { maxPages: 1, from: data.movements.next_cursor! });
            setData({ ...data, movements: { items: [...data.movements.items, ...next.items], next_cursor: next.next_cursor } });
          })}
          onMorePayouts={() => void run("payouts", async () => {
            const next = await readPages(fetchPayouts, { from: data.payouts.next_cursor! });
            setData({ ...data, payouts: { items: [...data.payouts.items, ...next.items], next_cursor: next.next_cursor } });
          })}
        />
      ) : error ? <ErrorState message={error} onRetry={() => void reload()} /> : <Loading tiles={3} />}
    </>
  );
}
