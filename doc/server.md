# Server and Deployment

> How the marketplace runs on **cPanel shared hosting**: requirements, domain layout, deploying
> Laravel and Next.js, cron, environment variables, backups, and the plan for outgrowing shared hosting.

---

## 1. Hosting requirements (check BEFORE buying or building)

Ask the host to confirm every line. If any **Must** item is missing, choose another plan.

| Requirement | Level | Why |
| --- | --- | --- |
| PHP 8.3+ with `bcmath, ctype, curl, fileinfo, gd or imagick, intl, mbstring, openssl, pdo_mysql, tokenizer, xml, zip` | Must | Laravel 12 + image conversion |
| MySQL 8.0+ (or MariaDB 10.6+) | Must | JSON columns, functional indexes |
| **"Setup Node.js App"** in cPanel with **Node 20 LTS or newer** | Must | Runs the Next.js server (SSR/ISR) |
| SSH (terminal) access | Must | `composer`, `artisan`, `npm`, deployment |
| Cron jobs (every minute allowed) | Must | Laravel scheduler + queue worker |
| Composer available | Must | Install PHP dependencies |
| Git Version Control in cPanel | Should | Pull code instead of uploading zips |
| AutoSSL / Let's Encrypt | Must | HTTPS on all subdomains |
| PHP `memory_limit` ≥ 256M, `upload_max_filesize` ≥ 12M, `max_execution_time` ≥ 60 | Must | Image uploads, PDF generation |
| Node app RAM ≥ 1 GB | Should | `next start` + image optimisation |
| Entry processes ≥ 30, inodes ≥ 300k | Should | Traffic spikes, many image files |
| Daily backups by host | Should | Second safety net |

> **Risk:** many shared plans allow Node apps but throttle CPU/RAM. Watch the cPanel "Resource Usage"
> page after launch. Section 10 lists when to move to a VPS.

---

## 2. Domain layout

| Host | Points to | Serves |
| --- | --- | --- |
| `example.com` (+ `www` → redirect) | cPanel Node.js App (Next.js) | Storefront, account, seller center, admin |
| `api.example.com` | `~/apps/backend/current/public` | Laravel API |
| `cdn.example.com` (optional, later) | Same as API storage or Cloudflare | Images |

- Both on the same root domain so Sanctum cookies work (`SESSION_DOMAIN=.example.com`).
- Put **Cloudflare** (free plan) in front: DNS, caching of `/storage/*` images and `/_next/static/*`,
  DDoS protection, HTTPS. Do **not** cache HTML or `/api/*`.

---

## 3. Server folder layout

```
/home/<cpanel-user>/
├── apps/
│   ├── backend/
│   │   ├── releases/2026-11-04_1630/     # each deploy is a new folder
│   │   ├── shared/
│   │   │   ├── .env                      # real secrets, NOT in git
│   │   │   └── storage/                  # uploads, logs — survives deploys
│   │   └── current -> releases/2026-11-04_1630   # symlink
│   └── frontend/
│       ├── releases/…
│       ├── shared/.env.production
│       └── current -> releases/…
├── backups/                               # DB dumps (also copied off-server)
└── public_html/                           # left empty / redirect only
```

Nothing except `backend/current/public` is web-accessible on the API domain. `.env` is never inside a
public folder.

---

## 4. Deploying the backend (Laravel)

### First-time setup

1. cPanel → **Subdomains**: create `api.example.com`, document root `apps/backend/current/public`.
2. cPanel → **MySQL Databases**: create DB + user, grant all privileges on that DB only.
3. cPanel → **MultiPHP Manager**: set PHP 8.3 for `api.example.com`. **MultiPHP INI Editor**: set limits
   from section 1.
4. SSH: clone the repo, create `shared/.env` from `.env.example`, `php artisan key:generate`.
5. `php artisan migrate --force && php artisan db:seed --class=ProductionSeeder --force`
6. `php artisan storage:link`
7. Add the cron jobs in section 6.
8. Run AutoSSL for the subdomain.

### Every deploy (scripted in `backend/deploy.sh`)

```bash
set -e
REL=~/apps/backend/releases/$(date +%Y-%m-%d_%H%M)
git clone --depth 1 --branch main <repo> "$REL-src" && mv "$REL-src/backend" "$REL" && rm -rf "$REL-src"
cd "$REL"
ln -s ~/apps/backend/shared/.env .env
rm -rf storage && ln -s ~/apps/backend/shared/storage storage
composer install --no-dev --optimize-autoloader --no-interaction
php artisan migrate --force
php artisan config:cache && php artisan route:cache && php artisan event:cache && php artisan view:cache
ln -sfn "$REL" ~/apps/backend/current          # switch traffic
php artisan queue:restart                        # workers pick up new code
# keep last 5 releases
ls -1dt ~/apps/backend/releases/*/ | tail -n +6 | xargs -r rm -rf
```

Rollback: `ln -sfn ~/apps/backend/releases/<previous> ~/apps/backend/current && php artisan queue:restart`
(only safe if the failed release had no destructive migration — see `rules.md`).

---

## 5. Deploying the frontend (Next.js)

Shared hosts are often too weak to run `next build` (it needs 2+ GB RAM). **Build on your computer or in
GitHub Actions, upload the result.**

### Build and package (local or CI)

Set these build-time values in the shell before packaging (they override `.env.local`):

```powershell
cd frontend
$env:NEXT_PUBLIC_SITE_URL = 'https://freyatradingbd.com'
$env:NEXT_PUBLIC_API_URL = 'https://api.freyatradingbd.com'
$env:NEXT_PUBLIC_USE_MOCKS = 'true'
$env:NEXT_PUBLIC_DEFAULT_LOCALE = 'en'
$env:NEXT_PUBLIC_NOINDEX = 'false'
$env:NEXT_PUBLIC_GTM_ID = ''
npm.cmd run package:release
```

The script runs `npm ci` then `npm run build`; `output: 'standalone'` stays enabled. It copies
`.next/static` to `.next/standalone/.next/static` and `public` to `.next/standalone/public`.
The zip is `frontend/release/release-YYYY-MM-DD_HHmm.zip`, with no enclosing `standalone` folder.
The stage is `frontend/release/YYYY-MM-DD_HHmm/`. It excludes local `.env*`, sharp and @img packages.
The upload has a minimal runtime `package.json` and `release-info.json` listing baked public values.
Windows uses its bundled `tar.exe`; Linux/macOS use `zip`. No application dependency is added.

`NEXT_PUBLIC_*` values are baked in at build time. Entering different values in cPanel cannot change
finished HTML or JavaScript: rebuild the zip if the domain, API URL or mocks mode changes.
`api.freyatradingbd.com` is reserved for the future backend; this release uses mocks and does not need it live.
GTM is intentionally unset; `REVALIDATE_SECRET` is not needed for a mock homepage deployment.

Local archive smoke test: extract the zip into a new directory, open a terminal in that directory,
set `PORT=3000`, remove any inherited `HOSTNAME`, and run `node server.js`.
Confirm `http://localhost:3000/` and `http://localhost:3000/bn` return 200 and load assets.
Do not use `next start` for this standalone archive.

### Click-by-click upload and application setup

Current verified release: `release-2026-11-05_1010.zip` (10,439,121 bytes).
For the steps below, `<stamp>` is **`2026-11-05_1010`**. Full evidence and screenshots are in
[the release report](assets/homepage-release/README.md).

1. Log in to cPanel. Open **Files > File Manager**, choose **Home Directory**, then **Go**.
2. Use **+ Folder** to create `apps`, then `frontend` inside it, then `releases` inside `frontend`,
   then `<stamp>` inside `releases`. Open `apps/frontend/releases/<stamp>/`.
3. Click **Upload > Select File**, select `release-<stamp>.zip`, wait for 100%, then click **Go Back**.
4. Select the zip and click **Extract**. Set the destination to
   `/home/<cpanel-user>/apps/frontend/releases/<stamp>/`, then click **Extract Files** and **Close**.
   Use File Manager **Settings > Show Hidden Files**. Verify `server.js`, `node_modules`, `public`
   and `.next` sit directly inside this release directory.
5. Open **Advanced > Terminal**. Switch the `current` symlink with:

   ```bash
   mkdir -p "$HOME/apps/frontend/releases"
   ln -sfnT "$HOME/apps/frontend/releases/<stamp>" "$HOME/apps/frontend/current"
   readlink -f "$HOME/apps/frontend/current"
   ```

   `-T` refuses to overwrite a real `current` directory. If one already exists, preserve it as a
   previous release before creating this symlink. The printed path must end in `releases/<stamp>`.
6. Return to cPanel. Open **Software > Setup Node.js App > Create Application**.
7. Select a **Node.js version of 20 or newer** (prefer a currently supported LTS if offered).
   Select **Production** for Application mode.
8. Set **Application root** to `apps/frontend/current`. For **Application URL**, select
   `freyatradingbd.com` and leave the path empty so it serves `/`. Set **Application startup file**
   to `server.js`, then click **Create**. For an existing app, click its pencil/**Edit** button instead.
9. In **Environment variables**, click **Add Variable** for each row below, then **Save**:

   | Name | Value |
   | --- | --- |
   | `NODE_ENV` | `production` |
   | `NEXT_PUBLIC_SITE_URL` | `https://freyatradingbd.com` |
   | `NEXT_PUBLIC_API_URL` | `https://api.freyatradingbd.com` |
   | `NEXT_PUBLIC_USE_MOCKS` | `true` |
   | `NEXT_PUBLIC_DEFAULT_LOCALE` | `en` |
   | `NEXT_PUBLIC_NOINDEX` | `false` |

   Leave `NEXT_PUBLIC_GTM_ID` and `REVALIDATE_SECRET` unset for this homepage-only release.
   Do **not** add `HOSTNAME`. Do not override the port managed by the host.
10. Click **Restart** in the app's row or edit screen. Open `https://freyatradingbd.com`.
    In **Security > SSL/TLS Status**, ensure AutoSSL covers the domain before accepting HTTPS traffic.
    After every later upload/symlink switch, open this app and click **Restart** again.
    Passenger alternative: `mkdir -p ~/apps/frontend/current/tmp && touch ~/apps/frontend/current/tmp/restart.txt`.

### If CloudLinux requires a node_modules symlink

Only use this branch if Setup Node.js App refuses a physical `node_modules` directory. In Terminal,
activate the Node environment using the exact command shown at the top of the app's edit screen.
Preserve the shipped modules before clicking **Run NPM Install**:

```bash
cd "$HOME/apps/frontend/current"
mv node_modules node_modules.shipped
```

Click **Run NPM Install** once in the app screen. The archive's minimal package manifest has no source
application dependencies to download. Confirm the host has created its virtual environment and
`node_modules` symlink. Then copy the shipped modules into that exact symlink target:

```bash
cd "$HOME/apps/frontend/current"
test -L node_modules && cp -a node_modules.shipped/. node_modules/
```

If the symlink was not created, use the node_modules target shown by the host's environment rather than
guessing a path. Retain `node_modules.shipped` until the live checks pass, then click **Restart**.

### Homepage live checks

- [ ] A fresh/private window opens `https://freyatradingbd.com/` in English with images and styles.
- [ ] `https://freyatradingbd.com/bn` displays Bangla with readable conjuncts and prices.
- [ ] Theme menu selects Light, Dark and System; the selected setting survives a reload.
- [ ] Language button switches `/` to `/bn` and back; selection survives reload.
- [ ] Open a coming-soon link such as `/stores` and `/bn/stores`: translated coming-soon content
      appears and DevTools Network's main document has status **404**. Terminal alternative:
      `curl -s -o /dev/null -w '%{http_code}\n' https://freyatradingbd.com/stores`.
- [ ] On a product card, hover on desktop or tap the visible mobile cart button: a toast appears and
      the header cart count increases. The count survives reload.
- [ ] Fresh English Network log has no full Bengali font request; `/bn` loads it.
- [ ] No browser console errors, missing assets or redirect loops.

Rollback: repoint `current` to the previous release with `ln -sfnT`, then click **Restart**.

### Image optimisation

For this SVG-only mock homepage, `images.unoptimized = true`; see `decisions.md` #19. Docker is
unavailable, WSL is not installed, and Linux sharp could not be downloaded in the build sandbox.
The zip excludes the unused native image packages. Revisit this before introducing real raster photos.

Official references: [cPanel Node.js application setup](https://support.cpanel.net/hc/en-us/articles/1500000004602-How-to-create-a-NodeJS-application-via-CloudLinux)
and [Next.js standalone output](https://nextjs.org/docs/app/api-reference/config/next-config-js/output).

### Fallback if the host has NO Node.js support

Pick one, in this order, and log it in `decisions.md`:
1. Move the frontend to a small VPS or a Node host, keep Laravel on cPanel.
2. Host the frontend on Vercel (Pro plan for commercial use), keep Laravel on cPanel.
3. Last resort: `output: 'export'` static site. **Loses** SSR/ISR, dynamic product/category pages need
   client-side rendering, and SEO suffers. Not acceptable for launch.

---

## 6. Cron jobs (cPanel → Cron Jobs)

| Schedule | Command | Purpose |
| --- | --- | --- |
| `* * * * *` | `cd ~/apps/backend/current && php artisan schedule:run >> /dev/null 2>&1` | Laravel scheduler (all tasks in `backend.md` §6) |
| `* * * * *` | `cd ~/apps/backend/current && php artisan queue:work --stop-when-empty --max-time=55 --tries=3 >> /dev/null 2>&1` | Process queued jobs (no Supervisor on shared hosting) |
| `30 4 * * *` | `~/apps/backend/current/scripts/backup-db.sh` | Daily DB backup |

Use the full PHP path if `php` is not the right version in cron
(e.g. `/opt/cpanel/ea-php83/root/usr/bin/php`).

Watch for overlapping workers: the `--max-time=55` keeps each run under a minute.
Urgent jobs (OTP SMS) are sent **synchronously**, not queued, so a slow queue never delays login.

---

## 7. Environment variables

### Backend `shared/.env`

| Variable | Example | Notes |
| --- | --- | --- |
| `APP_NAME` | `Freya Trading` | |
| `APP_ENV` | `production` | |
| `APP_KEY` | `base64:…` | `php artisan key:generate` |
| `APP_DEBUG` | `false` | **Never true in production** |
| `APP_URL` | `https://api.example.com` | |
| `APP_TIMEZONE` | `Asia/Dhaka` | |
| `FRONTEND_URL` | `https://example.com` | CORS + links in emails |
| `SANCTUM_STATEFUL_DOMAINS` | `example.com,www.example.com` | |
| `SESSION_DOMAIN` | `.example.com` | |
| `SESSION_SECURE_COOKIE` | `true` | |
| `DB_*` | — | From cPanel |
| `QUEUE_CONNECTION` | `database` | |
| `CACHE_STORE` | `file` | |
| `FILESYSTEM_DISK` | `public` | Seller docs use the `private` disk |
| `MAIL_*` | cPanel SMTP or transactional provider | |
| `SMS_DRIVER`, `SMS_API_KEY`, `SMS_SENDER_ID` | — | Chosen BD SMS provider |
| `STEADFAST_API_KEY`, `STEADFAST_SECRET` | — | |
| `PATHAO_CLIENT_ID`, `PATHAO_CLIENT_SECRET`, `PATHAO_USERNAME`, `PATHAO_PASSWORD`, `PATHAO_STORE_ID` | — | |
| `REDX_API_TOKEN` | — | |
| `COURIER_WEBHOOK_SECRET` | random 40 chars | |
| `FRONTEND_REVALIDATE_URL` | `https://example.com/api/revalidate` | |
| `FRONTEND_REVALIDATE_SECRET` | random 40 chars | Same value as frontend |
| `META_PIXEL_ID`, `META_CAPI_TOKEN` | — | Server-side purchase events |
| `SUPER_ADMIN_PHONE`, `SUPER_ADMIN_EMAIL` | — | Used once by seeder |

### Frontend (Node.js App variables)

| Variable | Example |
| --- | --- |
| `NODE_ENV` | `production` |
| `NEXT_PUBLIC_SITE_URL` | `https://example.com` |
| `NEXT_PUBLIC_API_URL` | `https://api.example.com` |
| `REVALIDATE_SECRET` | omit for this mock release; later match backend `FRONTEND_REVALIDATE_SECRET` |
| `NEXT_PUBLIC_GTM_ID` | omit until a real GTM container is configured |
| `NEXT_PUBLIC_DEFAULT_LOCALE` | `en` |
| `NEXT_PUBLIC_USE_MOCKS` | `true` until the Laravel API is live, then `false` |
| `NEXT_PUBLIC_NOINDEX` | `false` in production, `true` on staging |

Do not configure `HOSTNAME` in cPanel. A loopback value such as `127.0.0.1` causes a redirect loop.

`NEXT_PUBLIC_*` values are baked in at **build time** — rebuild after changing them. Entering them in the
cPanel screen has no effect on a finished build; set them in the build shell shown in section 5 so they
override any `.env.local` values before `npm run package:release`.

---

## 8. Backups

`scripts/backup-db.sh`:

```bash
#!/bin/bash
set -e
STAMP=$(date +%Y-%m-%d)
mysqldump --single-transaction --quick -u"$DB_USER" -p"$DB_PASS" "$DB_NAME" | gzip > ~/backups/db-$STAMP.sql.gz
find ~/backups -name 'db-*.sql.gz' -mtime +14 -delete
```

| What | How often | Kept | Where |
| --- | --- | --- | --- |
| Database | Daily 04:30 | 14 daily + 8 weekly | `~/backups` **and** off-server (Google Drive / S3 via rclone, or download weekly) |
| Uploads (`shared/storage/app`) | Weekly | 4 weeks | Off-server |
| `.env` files | On every change | Latest | Password manager, never in git |

**Test a restore every month** on a local machine. A backup that was never restored is not a backup.

---

## 9. Monitoring

| What | Tool |
| --- | --- |
| Uptime of `example.com`, `api.example.com/up` | UptimeRobot (free), alerts to email + phone |
| Laravel errors | Log + email on `critical`; optional Sentry (free tier) for both apps |
| Failed jobs | Daily scheduled check → email admins if `failed_jobs` not empty |
| Disk, CPU, RAM, entry processes | cPanel "Resource Usage" — weekly review |
| SSL expiry | AutoSSL + UptimeRobot SSL alert |

Laravel 12 has a built-in health route at `/up`; keep it enabled.

---

## 10. When to leave shared hosting

Move to a VPS (Ubuntu, Nginx, PHP-FPM, PM2, Redis, Supervisor) when **any** of these happen:

- cPanel shows CPU or entry-process limits hit on 3+ days in a week
- Average API response time > 800 ms, or Node app restarts by itself
- Queue backlog regularly over 5 minutes
- More than ~1,000 orders per day or ~5,000 active products with heavy search
- You need Redis, Meilisearch, or WebSockets

The code is already written to make this easy: drivers (`queue`, `cache`, `search`, storage) are switched
by `.env` only.

---

## 11. Go-live checklist

- [ ] `APP_DEBUG=false`, `APP_ENV=production`
- [ ] HTTPS on all hosts, `www` → root redirect
- [ ] Cron jobs running (check `php artisan schedule:list` and `jobs` table empties)
- [ ] `storage:link` done, uploads visible
- [ ] Super admin can log in with 2FA
- [ ] SMS OTP works on Grameenphone, Robi, Banglalink, Teletalk numbers
- [ ] Courier test consignment created and cancelled on each provider
- [ ] Revalidation works: edit a product in admin → storefront updates within seconds
- [ ] Backups run and a restore was tested
- [ ] UptimeRobot alerts arrive
- [ ] `robots.txt` allows production and blocks staging (see `seo.md`)
- [ ] Google Search Console + GTM + Meta Pixel verified