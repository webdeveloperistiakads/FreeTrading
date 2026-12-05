# Online payments (bKash and Nagad)

Built and tested with a **pretend payment company** only. The bKash and Nagad adapters follow the
shapes of their public documentation and have **never talked to the real companies**. Online payments
are **off** (`ONLINE_PAYMENTS_ENABLED=false`): customers see cash on delivery only.

## How it works

1. Checkout sends `payment_method` `bkash` or `nagad`. The order is saved **unpaid**, its stock held
   for `PAYMENT_HOLD_MINUTES` (15), and the customer goes to the payment page. Shops do not see it.
2. Nothing the browser or a callback says is believed. Only our own call to the company
   (`verify`) marks it paid, and only when the amount is exactly the order's total.
3. Paid: the shops are told, the customer gets a text, the invoice says "Paid online" with the
   company's reference, and the rider collects nothing. Money reaches the shop's ledger on delivery,
   as for cash. (A shop that delivers a paid parcel itself gets its delivery fee added, since it
   kept no cash.)
4. Failed or cancelled: the customer can **Pay again** while the stock is held. After the hold the
   worker cancels the order and releases the stock (every minute, `payments.expire_holds`). If the
   company cannot be asked it waits up to 45 more minutes.
5. Money that does not fit goes to **Admin > Payment problems**, never accepted by itself: a wrong
   amount, money after a cancel or twice, and a paid parcel that was cancelled or came back. The
   admin sends it back there, or marks it reviewed with a note.
6. Returns: processing a refund of a paid order sends the money through the company, then writes the
   usual refund and commission entries. Cash orders stay manual.
7. Every day at 06:00 (`payments.reconcile`, or **Compare now**) our payments are compared with the
   company's, and differences are listed.

Switching off again stops new online payments and the customer endpoints (callbacks included). Unpaid
orders still expire, and admins can still refund and review.

## Try it on your own computer

In `backend/.env` set `ONLINE_PAYMENTS_ENABLED=true` and `PAYMENT_PROVIDER=fake`, restart the API,
the worker and beat, and start the website. It follows within about a minute. The test payment page
offers: pay, fail, cancel, pay with a doubled callback, pay with a lost callback, and pay Tk 1 too
little. Without beat, unpaid orders do not expire by themselves.

`fake` is refused in production when the switch is on.

## Before turning it on for real

- Merchant accounts with bKash and Nagad, and their sandbox access.
- Settings: `PAYMENT_PROVIDER=live`; `BKASH_BASE_URL`, `BKASH_USERNAME`, `BKASH_PASSWORD`,
  `BKASH_APP_KEY`, `BKASH_APP_SECRET`; `NAGAD_BASE_URL`, `NAGAD_MERCHANT_ID`,
  `NAGAD_MERCHANT_PRIVATE_KEY`, `NAGAD_PG_PUBLIC_KEY`. A company is offered only when all of its
  settings are filled.
- In each sandbox, check every path and field in `app/integrations/payments/`: start, pay, cancel,
  verify, refund. Nagad's refund is enabled per merchant and is the least certain part.
- Check how each company reports a refund: reconciliation compares refunds only where the company
  says what was refunded (bKash and Nagad adapters do not).
- Register the callback address `https://<api>/api/v1/webhooks/payments/bkash` (and `/nagad`) if the
  company sends callbacks.
- If a refund succeeds at the company but saving it here fails, the admin sees an error. Check the
  company's panel before pressing again.
- Rewrite the site texts that say "cash on delivery only" (help, terms, refund policy, home page),
  and have the refund policy checked.
