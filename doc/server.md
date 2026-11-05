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

### Build (local or CI)

```bash
cd frontend
npm ci
npm run build          # next.config.ts has output: 'standalone'
# Result to upload:
#   .next/standalone/        (server.js + minimal node_modules)
#   .next/static/   → copy into .next/standalone/.next/static
#   public/         → copy into .next/standalone/public
```

Zip `.next/standalone` and upload to `~/apps/frontend/releases/<date>/`, then repoint `current`.
`npm run package:release` does the copying and zipping in `frontend/release/`. It strips local `.env*` files
and, on a Windows or macOS build machine, swaps in the Linux x64 `sharp` binaries.

If cPanel refuses the app because `node_modules` is a real folder (CloudLinux wants a symlink into its
virtual environment), click **Run NPM Install** once to create the environment, then move the release's
`node_modules` contents into the path that screen shows.

### cPanel → Setup Node.js App

| Field | Value |
| --- | --- |
| Node.js version | 20.x (or newest LTS offered) |
| Application mode | Production |
| Application root | `apps/frontend/current` |
| Application URL | `example.com` |
| Startup file | `server.js` |
| Environment variables | From section 7 (frontend) — enter in the UI |

After each upload: click **Restart** in the Node.js App screen (or `touch ~/apps/frontend/current/tmp/restart.txt`
if the host uses Passenger).

### Image optimisation

`next/image` optimisation needs `sharp`. If the host cannot run it, set `images.unoptimized = true` and rely
on the WebP `sm/md/lg` sizes the backend already creates (see `frontend.md` §9). Decide after the first
test deploy and record it in `decisions.md`.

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
| `REVALIDATE_SECRET` | same as backend `FRONTEND_REVALIDATE_SECRET` |
| `NEXT_PUBLIC_GTM_ID` | `GTM-XXXXXXX` |
| `NEXT_PUBLIC_DEFAULT_LOCALE` | `en` |
| `NEXT_PUBLIC_USE_MOCKS` | `true` until the Laravel API is live, then `false` |
| `NEXT_PUBLIC_NOINDEX` | `false` in production, `true` on staging |
| `HOSTNAME` | `0.0.0.0` (a loopback value such as `127.0.0.1` causes a redirect loop on every page) |

`NEXT_PUBLIC_*` values are baked in at **build time** — rebuild after changing them. Entering them in the
cPanel screen has no effect on a finished build; put them in `frontend/.env.production` before `npm run build`.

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