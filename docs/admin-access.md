# Getting into the admin panel

For the owner of the shop. Plain words, no programming needed, except where it says "ask your
technical person".

## The private link

The admin panel has no public address. It lives at a link only your staff know, for example
`https://your-shop.com/` followed by 32 random letters and digits.

- Anyone who is not signed in sees the ordinary "page not found" of the shop everywhere under that
  link. The one exception is the link itself, which shows the staff sign-in.
- Old guesses such as `/admin` or `/wp-admin` are ordinary missing pages.
- The link is a second lock, not the only one. Every account still needs its password and the six
  digit code from its authenticator app.

**Keep a copy of the link** in your password manager. Do not post it in group chats, screenshots,
emails to customers or support tickets.

## What you can do in "Access and security"

Only the owner can. The screen itself is not built yet; the server part is ready.

| Action | What happens |
| --- | --- |
| Show the link | You see the whole link. It is written in the audit log that you looked. |
| Change the link | Needs a fresh code, a reason, and typing `CHANGE PATH`. The old link stops at once. Nobody is signed out. Other staff are told that the link changed; send them the new one privately. At most 3 changes in 24 hours. |
| Session limits | How long a member of staff may be idle (10 to 120 minutes) and signed in at all (1 to 24 hours). |
| Office allow-list | Only the internet addresses on the list can open the admin. See below. |

If a staff member's open page stops working after a change, they open the **new** link. Their
session is still valid, so they usually do not have to sign in again.

Because the website remembers the link for up to 30 seconds, a shop that runs on several web
servers may take that long to show the new link everywhere. The old link stops immediately.

## The office allow-list

When it is on, the whole admin, including the sign-in, answers "page not found" to every other
internet address.

- You can only turn it on, or save it, while the address you are using is on the list.
- You cannot remove the entry that lets you in, unless another entry also covers you.
- One address or a small range (`/24` or smaller for ordinary addresses, `/64` or smaller for the
  newer long ones). "Everyone" (`0.0.0.0/0`) is refused.
- **Home and mobile internet addresses often change.** Use the list only if your office has a
  fixed address (ask your internet provider). If the address changes, you are locked out until
  somebody with access to the server turns the list off.

## If you are locked out

| Problem | What to do |
| --- | --- |
| I lost the link, but I am still signed in on some device | Open the panel on that device and show the link. |
| I lost the link and I am not signed in anywhere | Server command 1 below. |
| I think somebody else knows the link | Change it in the panel, or server command 1 with `--reset`. |
| The allow-list shuts me out | Server command 2 below. |
| I lost my phone | Use one of your recovery codes instead of the six digits. Then set the app up again. Another owner-level reset of your own two-factor is not possible from outside: keep the codes safe. |
| My account is locked after wrong tries | Wait 15 minutes. |

Recovery codes replace your **phone** only. They do not tell you the link.

### The two server commands

**These need access to the server.** Whoever can run them controls the admin's front door, so keep
server access to as few people as possible. If you do not manage the server yourself, ask your
technical person, in the `backend` folder of the running application:

1. Show the private link, or make a new one:

   ```
   python -m scripts.show_admin_path
   python -m scripts.show_admin_path --reset
   ```

   `--reset` makes a new random link. The old one stops working and every member of staff signs in
   again.

2. Turn the office allow-list off (the entries are kept):

   ```
   python -m scripts.admin_allowlist_off
   ```

Both are written in the audit log. Neither writes the link there.

## For the technical person: before launch

| Setting | Where | What it must be |
| --- | --- | --- |
| `ADMIN_PATH_DEFAULT` | backend | Empty (a random one is made) or 24 or more random small letters and digits. Read once, on a fresh database. A guessable link keeps the admin shut outside development; `staff-desk` works on a development computer only. |
| `ADMIN_GATE_KEY` | backend **and** website server | The same random value, 32 or more characters. Never in anything public (no `NEXT_PUBLIC_`). |
| `API_INTERNAL_URL` | website server | How the website's server reaches the backend, if not at `NEXT_PUBLIC_API_URL`. |
| `ADMIN_CSP_UPLOAD_ORIGIN` | website server | The address of the storage staff upload pictures to. Without it the panel's security policy blocks uploads. |
| `SITE_URL` | backend | The public address of the website. Staff requests from any other site are refused, and links are made from it. |
| `TRUSTED_PROXY_HEADER`, `TRUSTED_PROXY_COUNT` | backend | See below. |
| HTTPS | in front of the website | Required. Staff cookies are only sent over HTTPS. |

### Which address is "the visitor's address"

The allow-list judges the visitor's internet address. The backend sees only the website's server,
so the address comes from a header written by your proxy (nginx, a load balancer, a CDN):

- `TRUSTED_PROXY_COUNT` is the number of proxies **in front of the website** that add to the
  header. nginx only: 1. A CDN in front of nginx: 2. The backend takes that many places from the
  right-hand end and ignores whatever the visitor wrote before it.
- `0` means "use the connection's own address". Right on a development computer. Outside
  development the allow-list cannot be turned on with 0.
- **Too small** and every visitor looks like your proxy: you are locked out, or if the proxy is on
  the list, everybody is let in. **Too large** and a visitor can write any address into the header
  and pass the list.
- The website must be reachable **only** through those proxies.
- After setting it, open "Access and security": "your address" must be the one a "what is my IP"
  website shows you.

(`TRUSTED_PROXY_HOPS` is a separate, older setting used for rate limits.)

## How it is built, in short

The link is stored in the database. The website's server asks the backend for it (and remembers it
for at most 30 seconds), then serves the admin pages and passes the staff calls on. The staff API
has its own random name, so changing the link does not end sessions. Nothing in the website's
code or build contains either, so a change needs no rebuild. On a server that is not in
development the API documents (`/docs`, `/openapi.json`) are not served at all.
