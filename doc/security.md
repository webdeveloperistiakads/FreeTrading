# Security

> How we protect accounts, money, seller documents and customer data. Applies to frontend, backend and
> server. Bangladesh's data-protection rules are still developing; we follow good international practice.

---

## 1. Authentication

### Customers
- Phone + 6-digit OTP. OTP stored **hashed**, valid **2 minutes**, max **5** wrong attempts, then burned.
- Resend after 60 s; max 5 OTPs per phone per hour, 20 per IP per hour.
- On verify success: regenerate the session ID (prevents session fixation).
- Session lifetime: 30 days sliding for customers.

### Sellers
- OTP login, or phone/email + password (min 8 chars, checked against common-password list).
- Staff accounts are separate users; never share the owner's login.
- Session lifetime: 7 days sliding.

### Admins
- Password **+ OTP on every login** (2FA required, cannot be turned off).
- Session lifetime: 8 hours, idle timeout 30 minutes.
- Optional IP allowlist for `/admin` API routes (setting).
- Every admin login, failed login and role change is written to the activity log.

### Sessions and cookies (Sanctum SPA)
- Cookies: `HttpOnly`, `Secure`, `SameSite=Lax`, domain `.example.com`.
- CSRF: `XSRF-TOKEN` cookie + `X-XSRF-TOKEN` header on every state-changing request.
- CORS: allow only `https://example.com` (and `www`) with credentials; staging has its own origin list.
- Logout invalidates the session server-side.

---

## 2. Authorization

- Roles and permissions per `backend.md` §5; checked in FormRequest `authorize()` + Policies.
- **Ownership comes from the logged-in user**, never from request input. A seller requesting another store's
  parcel gets `404` (not `403`, so IDs can't be probed).
- Admin "act as seller" is not allowed; admins use admin endpoints with their own audit trail.

---

## 3. Input and output

- Validate every field (type, length, format). Phone must match `^01[3-9]\d{8}$`.
- Rich text from sellers/admins is sanitised server-side with an allowlist (HTML Purifier):
  `p, br, strong, em, ul, ol, li, h2, h3, table, thead, tbody, tr, th, td, a[href], img[src|alt]`.
  Links get `rel="nofollow ugc noopener"`. No `style`, `script`, `iframe`, event handlers.
- Frontend renders sanitised HTML only through one `SafeHtml` component.
- Eloquent / query builder only; no raw SQL with user input.
- Mass assignment: every model declares `$fillable`.

---

## 4. File uploads

- Allowed types by **content sniffing** (not just extension): JPEG, PNG, WebP for images; PDF/JPEG/PNG for
  documents. Max sizes in `api.md` §8.
- Images are re-encoded to WebP (strips EXIF/GPS and any hidden payload).
- Stored with random UUID names; original names never used in paths.
- Seller documents (NID, licence, bank proof) on the **private** disk; admins view them through
  **signed URLs valid 5 minutes**. Never cached, never public, never sent by email.
- Uploads folder has PHP execution disabled (`.htaccess`: `php_flag engine off` / remove handler).

---

## 5. Sensitive data

| Data | Protection |
| --- | --- |
| Payout account numbers | Laravel `encrypted` cast; shown masked (`01••••••789`) except to super admin |
| Seller NID/licence files | Private disk + signed URLs |
| Customer phone/address | Visible only to: the customer, the seller of that parcel (for delivery), couriers, support/admin |
| OTP codes | Hashed |
| Passwords | `bcrypt` (Laravel default) |
| API keys, secrets | `.env` only; masked in logs |

- Logs must not contain OTPs, passwords, full payout details, or full card data (Phase 2).
- Account deletion: anonymise personal fields; keep order records needed for accounting/legal.
- Data export on request: customer data JSON within 30 days (Privacy Policy).

---

## 6. Rate limiting and abuse

- Limits in `api.md` §7 via Laravel `RateLimiter`.
- COD fraud rules in `business-rules.md` §4.
- Bot protection: Cloudflare (free) in front; enable Turnstile challenge on `otp/send` and `track` if abuse is seen.
- Seller registration: one store per NID; duplicate NID → manual review.
- Reviews: one per purchased item; rate-limited; profanity filter → moderation queue.

---

## 7. Payments (Phase 2 preparation)

- Never store card numbers. Use gateway-hosted pages (SSLCommerz, bKash, Nagad).
- Verify every payment callback **server-to-server** with the gateway before marking paid.
- Callbacks are idempotent and signed.

---

## 8. Infrastructure

- HTTPS everywhere; HSTS (`max-age=31536000; includeSubDomains`) once HTTPS is stable.
- Security headers (Next.js `headers()` + Laravel middleware):
  `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`,
  `X-Frame-Options: SAMEORIGIN` (DENY for admin), `Permissions-Policy` (camera, mic, geolocation off),
  Content-Security-Policy (start in report-only mode, then enforce).
- `APP_DEBUG=false` in production; error pages show no stack traces.
- `.env`, `storage/`, `vendor/`, `.git/` never web-accessible.
- File permissions: folders 755, files 644, `.env` 600.
- Keep dependencies updated: `composer audit` and `npm audit` monthly and before releases.
- Staging is password-protected and `noindex`.

---

## 9. Incident response (short version)

1. Contain: disable the affected feature (feature flag/setting) or put the site in maintenance mode.
2. Rotate any exposed secrets (`APP_KEY` rotation needs care — re-encrypt payout details).
3. Check activity log and server logs for scope.
4. Fix, test, deploy.
5. Inform affected users if personal data was exposed.
6. Write a short post-incident note in `decisions.md`.

---

## 10. Security checklist per release

- [ ] No secrets in the diff
- [ ] New endpoints have auth, authorization, validation, rate limit (if public)
- [ ] New uploads follow section 4
- [ ] `composer audit` / `npm audit` — no high/critical issues
- [ ] Admin actions logged