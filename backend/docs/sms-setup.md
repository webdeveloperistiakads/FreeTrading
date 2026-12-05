# Setting up SMS

The site sends login codes and order texts through any SMS company that has an HTTP API. You change
settings only, no code. Until you do, `SMS_PROVIDER=fake` sends nothing.

Put real values in your own `.env` file (on a server, the server's env file). Never put a key into
Git, a chat or an email.

## 1. Open the account

1. Compare two or three Bangladesh SMS companies (for example SSL Wireless, Alpha SMS, BulkSMSBD):
   price per SMS, price of a Bangla SMS, delivery of login codes, support hours.
2. Open the account with your trade licence and NID. Buy a small credit first.

## 2. Ask the company for

- [ ] **Sender ID approval** (the name or number the customer sees). A name needs approval and can
  take some days.
- [ ] The **API document** (address, method, field names, an example answer for success and for an
  error).
- [ ] A **test credit** of a few messages.
- [ ] The API key or token (or user name and password).
- [ ] Whether they must allow your server's IP address first.
- [ ] Whether login codes need a "transactional" or "OTP" route or label.

## 3. The settings

| Setting | What it is | Empty means |
|---|---|---|
| `SMS_PROVIDER` | `fake` or `http` | `fake` |
| `SMS_HTTP_URL` | The full address from the API document. `https://` on a server | required |
| `SMS_HTTP_METHOD` | `GET` or `POST` | `POST` |
| `SMS_HTTP_AUTH_STYLE` | How the key is sent: `body`, `query`, `header_bearer`, `basic` | `body` |
| `SMS_HTTP_BODY_FORMAT` | For POST: `form` or `json` | `form` |
| `SMS_FIELD_API_KEY` | Their name for the key field (`body` and `query` styles) | `api_key` |
| `SMS_FIELD_TO` | Their name for the phone number | `to` |
| `SMS_FIELD_MESSAGE` | Their name for the text | `message` |
| `SMS_FIELD_SENDER` | Their name for the sender ID | `sender_id` |
| `SMS_FIELD_REFERENCE` | If they require your own unique id per message: its field name | not sent |
| `SMS_EXTRA_FIELDS` | Fixed fields they require, written `type=text&label=otp` | none |
| `SMS_API_KEY` | The key or token | required unless `basic` |
| `SMS_SENDER_ID` | The approved sender ID | not sent |
| `SMS_USERNAME`, `SMS_PASSWORD` | Only for `basic` | |
| `SMS_SUCCESS_MATCH` | What an answer must hold to count as sent (below) | required |
| `SMS_MESSAGE_ID_FIELD` | Where their answer holds the message id, e.g. `data.0.id` | not saved |
| `SMS_PHONE_FORMAT` | `880` (8801…), `plus880` (+8801…) or `local01` (01…) | `880` |
| `SMS_TIMEOUT_SECONDS` | How long to wait for an answer | `10` |

### The success match

Most gateways answer "200 OK" even when they refuse a message, so you must say what success looks
like. Two ways:

- A JSON field: `SMS_SUCCESS_MATCH=status=SUCCESS` or `response_code=202` or `data.ok=true`.
- A text the answer contains: `SMS_SUCCESS_MATCH=SMS SUBMITTED`.

Copy it from their example of a **successful** answer, and check that their error example does not
contain it.

## 4. Common shapes

These are patterns, not any company's real values. Take every name from the API document.

**A. POST a form, key inside** (very common)

```
SMS_PROVIDER=http
SMS_HTTP_URL=https://<their address>
SMS_FIELD_API_KEY=api_key
SMS_FIELD_TO=number
SMS_FIELD_MESSAGE=message
SMS_FIELD_SENDER=senderid
SMS_SUCCESS_MATCH=<field>=<value>
```

**B. GET, everything in the address**: as A, plus `SMS_HTTP_METHOD=GET` and
`SMS_HTTP_AUTH_STYLE=query`. If they also offer POST, prefer POST: addresses end up in logs on the
way.

**C. POST JSON with a token header**: `SMS_HTTP_BODY_FORMAT=json`,
`SMS_HTTP_AUTH_STYLE=header_bearer`.

**D. JSON with a token, a sender code and your own message id**: `SMS_HTTP_BODY_FORMAT=json`,
`SMS_FIELD_API_KEY=<token field>`, `SMS_FIELD_SENDER=<sender code field>`,
`SMS_FIELD_REFERENCE=<unique id field>` (we send 20 characters).

**E. User name and password**: `SMS_HTTP_AUTH_STYLE=basic`, `SMS_USERNAME`, `SMS_PASSWORD`. A
gateway that wants them as ordinary fields can have them in `SMS_EXTRA_FIELDS`.

## 5. Test

```
cd backend
uv run python -m scripts.sms_check --to 01XXXXXXXXX --yes
```

It sends **one real SMS** and costs credit. It prints either "The gateway accepted..." or "NOT sent:"
with their answer (keys and numbers blanked). Then look at the phone.

1. "settings are not complete" or the program refuses to start: fill the named setting.
2. "NOT sent: gateway answered 401" or "invalid key": check the key and the auth style.
3. The answer shows success but the script says NOT sent: fix `SMS_SUCCESS_MATCH`.
4. Accepted but nothing arrives: see section 7.

Then restart the API and the worker, ask for a login code on the site, place a test order, and open
**Admin panel → SMS log**.

## 6. A second company (optional)

Set `SMS_FALLBACK_PROVIDER=http_fallback` and fill the same settings with the prefix `SMS_FALLBACK_`
(`SMS_FALLBACK_HTTP_URL`, `SMS_FALLBACK_API_KEY`, `SMS_FALLBACK_SUCCESS_MATCH`, ...). Test it with
`--fallback`.

After 3 failures in a row of the first company, texts go to the second. The first is tried again
once it has been left alone for 10 minutes. The worker log says
`switching to the fallback sms provider`.

## 7. If a text does not arrive

1. **Admin panel → SMS log.**
   - `queued`: the company cannot be reached; it is tried 3 more times within a minute. Still queued
     much later: is the worker running?
   - `failed`: read the reason. Common causes: no credit, wrong key, sender ID not approved, your
     server's IP not allowed.
   - "no clear answer ... may have gone out": we did not send it again, so nobody gets two. Ask the
     company whether it went out.
   - `sent`: the company accepted it. Ask them for the delivery report, using the message id.
2. Not in the log at all: the worker is not running or Redis is down.
3. One phone only: wrong number, phone off, or the number blocks marketing senders.
4. Customer says "too many codes": a number gets at most 1 code a minute, 3 in 15 minutes and 5 an
   hour; one internet connection 20 an hour. Wait.

## Length and cost

An English text holds 160 characters in one SMS; a text with any Bangla letter (or the ৳ sign) holds
70. Longer texts are split (153 or 67 each) and cost one SMS per part. The SMS log shows the parts.
Login and order texts are written to fit one.

## My values

Fill this in. **Do not write the key or password here.**

| Item | Value |
|---|---|
| Company name | |
| Account or client id | |
| Support phone / email | |
| API document link | |
| `SMS_HTTP_URL` | |
| `SMS_HTTP_METHOD` | |
| `SMS_HTTP_AUTH_STYLE` | |
| `SMS_HTTP_BODY_FORMAT` | |
| `SMS_FIELD_API_KEY` | |
| `SMS_FIELD_TO` | |
| `SMS_FIELD_MESSAGE` | |
| `SMS_FIELD_SENDER` | |
| `SMS_FIELD_REFERENCE` | |
| `SMS_EXTRA_FIELDS` | |
| `SMS_SENDER_ID` (approved on ...) | |
| `SMS_SUCCESS_MATCH` | |
| `SMS_MESSAGE_ID_FIELD` | |
| `SMS_PHONE_FORMAT` | |
| Price per SMS (English / Bangla) | |
| Where the key is kept | |
