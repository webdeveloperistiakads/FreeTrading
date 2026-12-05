# Hosting guide for the owner

How to put Freya Trading on a real server, step by step, in plain English.

**Be aware before you start:** nothing in this guide has been run on a real server. The files it uses
are in the project, but the Docker setup, the server commands and the certificate steps are untested.
Do the [staging copy](#3-staging-first) first, and do it with someone who has used a Linux server
if you can. Prices are rough estimates: check them on the company's website before you buy.

Words used here: a **server** is a rented computer that is always on. The **terminal** is the black
window where you type commands. `example.com` means **your domain**: replace it everywhere. Text in
`CAPITALS_LIKE_THIS` is a **setting** (one line in a settings file).

**Not ready yet, whatever you host on** (see [backend-status.md](backend-status.md)):

- **Email is not written.** No email leaves the site. Customers who ask for an email reply get none,
  so answer support tickets by SMS.
- **Courier connections (Pathao, Steadfast, RedX) have never talked to the real companies.**
- **Online payments** (bKash, Nagad) are built but **switched off** and never tried with the real
  companies. Keep them off: cash on delivery only ([payments.md](../backend/docs/payments.md)).
- Some pages still show **made-up figures and quotes**, and the photos are temporary. Remove them
  before real customers (list in [launch-checklist.md](../backend/docs/launch-checklist.md)).

---

## 1. What the finished setup looks like

```
                    Customers, sellers, staff (phone or computer)
                                       |
                       DOMAIN  example.com  (with HTTPS)
                                       |
   +------------------------- ONE SERVER --------------------------+
   |                        nginx (the front door)                 |
   |                  www.example.com   api.example.com            |
   |                        |                   |                  |
   |                    WEBSITE ------------>  API (2 copies)      |
   |                                            |                  |
   |            DATABASE      REDIS       SEARCH      WORKER + BEAT|
   +---------------------------------------------------|-----------+
                                                       |
        FILE STORAGE (Cloudflare R2)      SMS COMPANY      COURIERS
```

| Piece | What it does, in one sentence |
|---|---|
| Domain | The name people type, pointed at your server. |
| nginx | The front door that provides HTTPS and passes each visitor to the website or the API. |
| Website | The pages people see. |
| API | The brain: logins, products, orders, money, and the rules for all of them. |
| Worker | Does slow jobs in the background: texts, invoices, photo resizing, courier booking. |
| Beat | The alarm clock that starts timed jobs such as weekly payouts; there must be exactly one. |
| Database (PostgreSQL) | Keeps everything that must never be lost. |
| Redis | A fast notepad for login codes, limits and the waiting list of background jobs. |
| Search (Meilisearch) | Finds products when someone types in the search box. |
| File storage (R2) | Keeps product photos (public) and prescriptions and documents (private). |
| SMS company | Delivers login codes and order texts to phones. |
| Courier companies | Pick up and deliver the parcels. |

---

## 2. Two ways to host it

| | A. One server runs everything | B. Managed services |
|---|---|---|
| What you rent | One server in Singapore or Mumbai (4 CPU, 8 GB memory, 80 GB disk or more) | Managed PostgreSQL, managed Redis, one or two container hosts, the website on its own host |
| Rough cost per month (US$) | **30 to 70** (server 25 to 55, server backups 5 to 10, file storage 0 to 5) | **100 to 250** |
| Plus, in both | Domain about 10 to 15 a year; SMS charged per text by the SMS company | |
| Easy | One bill, one place to look, same commands for everything | Database backups and repairs are done for you; one broken server does not lose data |
| Hard | **Backups are your job.** If the server breaks, the shop is down until you rebuild it | More accounts and settings to connect; costs more |

**Recommendation for the first 3 months: option A.** It is the cheapest, it is the simplest to
understand, and you will not have much traffic yet. The price of that choice: you must set up the
backups in step 15 and **test a restore** before the first real customer. With backups every 6 hours
you could lose up to 6 hours of orders in a disaster. Move the database to a managed service
(option B) when that loss would hurt, for example at more than about 30 orders a day.

For option B later, the project already has the pieces: `backend/docker-compose.production.yml`
expects a managed database and Redis, and `.github/workflows/deploy.yml` with
`backend/docker/deploy.sh` updates a server automatically. See
[runbook.md](../backend/docs/runbook.md). Option A uses the same compose file plus one small extra
file that you create in step 9.

File storage is **Cloudflare R2 in both options**. Running your own file storage on the server is
not worth it.

---

## 3. Staging first

**Staging** is a second, small copy of the whole shop for testing, so mistakes never reach customers.
Build it first, as your practice run. Follow section 4 from the start with these differences:

| Item | Staging | Live |
|---|---|---|
| Server | Smaller: 2 CPU, 4 GB (about US$ 12 to 25 a month) | 4 CPU, 8 GB |
| Website address | `staging.example.com` | `www.example.com` (and `example.com`) |
| API address | `api.staging.example.com` | `api.example.com` |
| Picture address | `cdn-staging.example.com` | `cdn.example.com` |
| File buckets | `freya-staging-public`, `freya-staging-private` | `freya-public`, `freya-private` |
| `ENV` | `staging` | `production` |
| `COOKIE_DOMAIN` | `staging.example.com` | `example.com` |
| Passwords and keys | **All different** from live | |
| `COURIERS_MODE` | `fake` (nothing is really booked) | `live` |
| `SMS_PROVIDER` | `http` with your real gateway, testing with your own phone | `http` |
| Demo products | Allowed: `freya exec api1 python -m scripts.seed` | **Never** run the full seed |

About SMS on staging: `SMS_PROVIDER=fake` is allowed there, but then no code reaches any phone and
the code is hidden in the logs, so customer sign up cannot be tested.

Test staging in a private browser window, so that logins from the live site do not get mixed in.
You can switch the staging server off or delete it when you are not testing, but then you must set it
up again.

---

## 4. From zero to a live site

Write down every password in a password manager as you create it. Never send passwords or keys by
chat or email, and never save them in the project on GitHub.

### Step 1. Open the accounts

**Do:** open accounts with: a domain seller, [Cloudflare](https://www.cloudflare.com) (free plan,
for DNS and R2), a server company with a Singapore or Mumbai region, a Bangladesh SMS company
([sms-setup.md](../backend/docs/sms-setup.md)), Pathao, Steadfast and RedX merchant accounts, and
optionally Sentry and an uptime checker. Ask the SMS company early: approving a sender name can take
days. Turn on two-step login everywhere.
**You should see:** a login for each, and an SMS price and sender name from the SMS company.
**If not:** you can continue to step 8 while waiting. The live API will not start without SMS settings.

### Step 2. Put the code on GitHub

**Do:** ask your developer to push the latest code to your GitHub repository and tell you the
**branch name** to use.
**You should see:** the folders `backend`, `frontend` and `docs` on GitHub, with a recent date.
**If not:** do not continue; the server copies the code from there.

### Step 3. Buy the domain

**Do:** buy the domain. Add it to Cloudflare ("Add a site") and, at the domain seller, replace the
nameservers with the two that Cloudflare shows.
**You should see:** Cloudflare says the site is "Active" (can take up to a day).
**If not:** check the nameservers are typed exactly; wait; ask the domain seller.

### Step 4. Create the server

**Do:** create a server with **Ubuntu 24.04**, 4 CPU, 8 GB, in Singapore or Mumbai. Turn on the
company's weekly backups. Log in with an **SSH key** (the company's help page explains how to make
one on Windows), not a password. Note the server's IP address. Then in the Windows terminal:
`ssh root@SERVER_IP`
**You should see:** a prompt ending in `#`.
**If not:** check the IP address and the key; use the company's web console.

Then update it and close every door except the three needed:

```
apt update && apt upgrade -y
ufw allow 22 && ufw allow 80 && ufw allow 443 && ufw enable
```

Answer `y` when asked. **You should see:** "Firewall is active".

### Step 5. Point the domain at the server

**Do:** in Cloudflare, under DNS, add three records of type **A** with the server's IP:
`example.com` (name `@`), `www`, and `api`. Set each to **DNS only** (grey cloud).
**You should see:** after a few minutes, `ping api.example.com` on your computer shows the server's IP.
**If not:** wait 30 minutes; check for typing mistakes; check the cloud is grey.

### Step 6. Create the file storage

**Do:** in Cloudflare R2:

1. Create the buckets `freya-public` and `freya-private`.
2. On `freya-public` only, add the **custom domain** `cdn.example.com`. Never give `freya-private`
   any public address.
3. On **both** buckets set the CORS policy (browsers upload photos straight to storage):

```json
[{"AllowedOrigins": ["https://www.example.com"], "AllowedMethods": ["PUT"], "AllowedHeaders": ["Content-Type"]}]
```

4. Create an API token with "Object Read & Write" on these two buckets. Save the **Access Key ID**,
   the **Secret Access Key** and the **endpoint address**.

**You should see:** two buckets; `cdn.example.com` marked active.
**If not:** the domain must be Active in Cloudflare first (step 3).

### Step 7. Install Docker on the server

Docker runs each piece of the shop in its own box.

```
curl -fsSL https://get.docker.com | sh
docker compose version
```

**You should see:** a version number.
**If not:** copy the error and search Docker's "Install on Ubuntu" page.

### Step 8. Copy the project to the server

On GitHub make a **fine-grained access token** that can only **read** this one repository. Then
(replace the names):

```
git clone --branch BRANCH_NAME https://github.com/YOUR_ACCOUNT/YOUR_REPOSITORY.git /opt/freya
cd /opt/freya/backend
ls
```

When asked for a password, paste the token.
**You should see:** files including `docker-compose.production.yml` and `.env.production.example`.
**If not:** check the branch name and that the token can read the repository.

### Step 9. Add the file for the database, Redis and website

Run `nano /opt/freya/backend/docker-compose.vps.yml`, paste exactly this (the spaces at the start of
lines matter), then press Ctrl+O, Enter, Ctrl+X.

```yaml
# One server runs everything: adds PostgreSQL, Redis and the website to the production file.
x-local: &local
  pull_policy: never # these images are built on this server
  depends_on:
    postgres:
      condition: service_healthy
    redis:
      condition: service_healthy

x-logging: &logging
  driver: json-file
  options:
    max-size: "20m"
    max-file: "5"

services:
  migrate: *local
  api1: *local
  api2: *local
  worker: *local
  beat: *local

  postgres:
    image: postgres:16
    restart: unless-stopped
    logging: *logging
    environment:
      POSTGRES_USER: freya
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD in .env}
      POSTGRES_DB: freya
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U freya -d freya"]
      interval: 5s
      timeout: 5s
      retries: 10

  redis:
    image: redis:7
    restart: unless-stopped
    logging: *logging
    command: ["redis-server", "--appendonly", "yes", "--requirepass", "${REDIS_PASSWORD:?set REDIS_PASSWORD in .env}"]
    volumes:
      - redisdata:/data
    healthcheck:
      test: ["CMD-SHELL", "redis-cli -a '${REDIS_PASSWORD}' ping | grep PONG"]
      interval: 5s
      timeout: 3s
      retries: 10

  web:
    image: node:22-bookworm-slim
    restart: unless-stopped
    logging: *logging
    working_dir: /site
    command: npm run start
    volumes:
      - ../frontend:/site

volumes:
  pgdata:
  redisdata:
```

Then make a short command named `freya`, so you do not have to type the long one:

```
echo "alias freya='docker compose -f /opt/freya/backend/docker-compose.production.yml -f /opt/freya/backend/docker-compose.vps.yml'" >> ~/.bashrc
source ~/.bashrc
```

Never run `freya down -v`: the `-v` deletes the database.

### Step 10. Fill in the settings

```
cd /opt/freya/backend
cp .env.production.example .env
chmod 600 .env
nano .env
```

Make each random key with this command (run it once per key, in a second terminal window):
`openssl rand -hex 32`

Change or add these lines. Everything is explained in [section 7](#7-every-setting).

```
ENV=production
API_IMAGE=freya-api
WORKER_IMAGE=freya-worker
IMAGE_TAG=v1
API_BASE_URL=https://api.example.com
FRONTEND_URL=https://www.example.com
SITE_URL=https://www.example.com
CORS_ORIGINS=https://www.example.com
COOKIE_DOMAIN=example.com
SERVER_RENDER_KEY=<random key 1>
JWT_SECRET=<random key 2>
STAFF_SECRET_KEY=<random key 6>
MEILI_MASTER_KEY=<random key 3>
POSTGRES_PASSWORD=<random key 4>
REDIS_PASSWORD=<random key 5>
DATABASE_URL=postgresql+asyncpg://freya:<random key 4>@postgres:5432/freya
REDIS_URL=redis://:<random key 5>@redis:6379/0
CELERY_BROKER_URL=redis://:<random key 5>@redis:6379/1
CELERY_RESULT_BACKEND=redis://:<random key 5>@redis:6379/2
WEB_CONCURRENCY=2
S3_ENDPOINT=<R2 endpoint>
S3_ACCESS_KEY=<R2 access key id>
S3_SECRET_KEY=<R2 secret access key>
CDN_BASE_URL=https://cdn.example.com
EMAIL_PROVIDER=fake
```

Then fill the `SMS_*` lines ([sms-setup.md](../backend/docs/sms-setup.md)), the courier lines, and
the `COMPANY_*` lines.

**You should see:** no `change-me` and no `example.com` left. Check with:
`grep -nE "change-me|example\.(com|internal)|<" .env` (it should print nothing).
**If not:** edit the lines it prints.

### Step 11. Build and start the API, and run the migrations

"Migrations" create the tables in the database.

```
cd /opt/freya/backend
docker build -f docker/api.Dockerfile -t freya-api:v1 .
docker build -f docker/worker.Dockerfile -t freya-worker:v1 .
freya run --rm migrate
freya up -d api1 api2 worker beat meilisearch
freya ps
```

**You should see:** the builds end without "ERROR"; the migrate step ends quietly; `freya ps` shows
`api1`, `api2` **healthy** after a minute, and the others running.
**If not:** read the reason with `freya logs --tail 50 api1`. A line naming a setting (for example
`JWT_SECRET` or `SMS_*`) means that setting is missing or wrong in `.env`. After a change run the
`freya up -d ...` line again.

Then load the districts and the footer pages:

```
freya exec api1 python -m scripts.import_locations
freya exec api1 python -m scripts.seed --pages-only
```

**You should see:** counts of districts, and "Wrote 14 footer pages".

### Step 12. Get the HTTPS certificate and open the front door

```
apt install -y certbot
certbot certonly --standalone -d example.com -d www.example.com -d api.example.com
mkdir -p /opt/freya/backend/docker/certs
cp -L /etc/letsencrypt/live/example.com/fullchain.pem /etc/letsencrypt/live/example.com/privkey.pem /opt/freya/backend/docker/certs/
```

**You should see:** "Successfully received certificate".
**If not:** step 5 is not finished, or port 80 is closed. (nginx must not be running yet.)

Make the certificate renew itself (it lasts 90 days). The site pauses for a few seconds when it does:

```
cd /etc/letsencrypt/renewal-hooks
printf '#!/bin/sh\ndocker stop $(docker ps -q --filter name=nginx)\n' > pre/stop-nginx
printf '#!/bin/sh\ncp -L /etc/letsencrypt/live/example.com/fullchain.pem /etc/letsencrypt/live/example.com/privkey.pem /opt/freya/backend/docker/certs/\n' > deploy/copy-certs
printf '#!/bin/sh\ndocker start $(docker ps -aq --filter name=nginx)\n' > post/start-nginx
chmod +x pre/stop-nginx deploy/copy-certs post/start-nginx
```

Now set up nginx:

```
cd /opt/freya/backend
cp docker/nginx.production.conf.example docker/nginx.production.conf
sed -i 's/api\.example\.com/api.YOURDOMAIN.com/g' docker/nginx.production.conf
nano docker/nginx.production.conf
```

In the `sed` line write your real API address. In the editor, go to the **end** of the file and add
the website (replace `example.com`):

```nginx
# The website. The two lines "resolver" and "set" let nginx start even while the website is off.
limit_req_zone $binary_remote_addr zone=freya_web:10m rate=10r/s;

server {
    listen 80;
    server_name example.com www.example.com;
    return 301 https://www.example.com$request_uri;
}

server {
    listen 443 ssl;
    http2 on;
    server_name example.com;
    ssl_certificate     /etc/nginx/certs/fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/privkey.pem;
    return 301 https://www.example.com$request_uri;
}

server {
    listen 443 ssl;
    http2 on;
    server_name www.example.com;
    ssl_certificate     /etc/nginx/certs/fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    server_tokens off;
    access_log /var/log/nginx/access.log freya;
    resolver 127.0.0.11 valid=10s;
    set $website http://web:3000;

    location /_next/ {
        proxy_pass $website;
        proxy_set_header Host $host;
    }
    location / {
        limit_req zone=freya_web burst=60 nodelay;
        proxy_pass $website;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```
freya up -d nginx
curl https://api.example.com/health/ready
certbot renew --dry-run
```

**You should see:** `"status":"ready"` with `database` and `redis` `ok`. The `storage` check may not
say `ok` with R2; that is expected. The dry run reports success.
**If not:** `freya logs --tail 30 nginx` names the wrong line of the file. After the dry run, run
`freya ps` and check nginx is running.

### Step 13. Build and start the website

The website must be built **after** the API answers.

```
nano /opt/freya/frontend/.env.production.local
```

```
NEXT_PUBLIC_API_URL=https://api.example.com
SITE_URL=https://www.example.com
CDN_BASE_URL=https://cdn.example.com
SERVER_RENDER_KEY=<random key 1, the same as in step 10>
ADMIN_GATE_KEY=<random key, 32 or more characters, the same as the backend's>
API_INTERNAL_URL=
ADMIN_CSP_UPLOAD_ORIGIN=<the address of the storage that takes uploads>
SENTRY_DSN=
NEXT_PUBLIC_SENTRY_DSN=
NEXT_PUBLIC_SENTRY_ENVIRONMENT=production
```

```
chmod 600 /opt/freya/frontend/.env.production.local
freya run --rm --no-deps web sh -c "npm ci && npm run build"
freya up -d web
```

**You should see:** "Compiled successfully" and a long list of pages, then `https://www.example.com`
opens in your browser with a padlock.
**If not:** if the build says it cannot reach the API, check step 12. If it still cannot from the
server, add these two lines under `web:` in `docker-compose.vps.yml` and build again:
`    extra_hosts:` then `      - "api.example.com:host-gateway"`. If the build stops with
"Killed", the server needs more memory.

### Step 14. Create the first admin and set up the shop

```
freya exec api1 python -m scripts.create_admin --phone 01XXXXXXXXX --name "Your Name"
freya exec worker celery -A app.workers.celery_app call search_index.reindex_all
```

It asks for a password twice; nothing shows as you type. Then open
the private admin link (`freya exec api1 python -m scripts.show_admin_path` prints it;
keep it in your password manager, see [admin-access.md](admin-access.md)), sign in, and add your **categories**
and **banners**, and read the footer pages.
**You should see:** the admin panel.
**If not:** check `ADMIN_GATE_KEY` is the same for the backend and the website.

### Step 15. Daily backups and a restore test

A backup holds customers' phone numbers and addresses, so it is locked with a password. Create a
**third** private R2 bucket, `freya-backups`, with its own API token.

```
apt install -y rclone gnupg
openssl rand -hex 32 > /root/.freya-backup-pass
chmod 600 /root/.freya-backup-pass
cat /root/.freya-backup-pass
```

**Save that password in your password manager now.** Without it a backup cannot be opened.

Run `rclone config` and answer: new remote, name `backup`, storage `s3`, provider `Cloudflare`, the
backup token's key and secret, the R2 endpoint. Then open `nano /root/.config/rclone/rclone.conf`
and add the line `no_check_bucket = true` under `[backup]`.

Run `nano /usr/local/bin/freya-backup` and paste:

```bash
#!/usr/bin/env bash
set -euo pipefail
mkdir -p /var/backups/freya
chmod 700 /var/backups/freya
file=/var/backups/freya/freya-$(date +%F-%H%M).dump.gpg
docker compose -f /opt/freya/backend/docker-compose.production.yml -f /opt/freya/backend/docker-compose.vps.yml \
  exec -T postgres pg_dump -U freya -Fc --no-owner freya \
  | gpg --batch --pinentry-mode loopback --passphrase-file /root/.freya-backup-pass --symmetric -o "$file"
rclone copy "$file" backup:freya-backups/
find /var/backups/freya -name '*.gpg' -mtime +30 -delete
echo "$(date) backup done: $file"
```

```
chmod 700 /usr/local/bin/freya-backup
/usr/local/bin/freya-backup
rclone ls backup:freya-backups
echo "0 */6 * * * root /usr/local/bin/freya-backup >> /var/log/freya-backup.log 2>&1" > /etc/cron.d/freya-backup
```

**You should see:** "backup done", and the file listed in R2.
**If not:** read the error. "Access denied" means the rclone key, secret or endpoint is wrong.

In R2, set a rule on `freya-backups` to delete files older than 30 days. Also keep a copy of the
`.env` files in your password manager.

**Restore test (now, then every month).** It opens the newest backup in a separate test database
and never touches the live one:

```
latest=$(ls -t /var/backups/freya/*.gpg | head -1)
gpg --batch --pinentry-mode loopback --passphrase-file /root/.freya-backup-pass -d "$latest" > /root/check.dump
freya exec -T postgres createdb -U freya freya_restore_check
freya exec -T postgres pg_restore -U freya -d freya_restore_check --no-owner --exit-on-error < /root/check.dump
freya exec -T postgres psql -U freya -d freya_restore_check -c "select count(*) from users;" -c "select count(*) from orders;"
freya exec -T postgres dropdb -U freya freya_restore_check
rm /root/check.dump
```

**You should see:** no errors and sensible counts (at least 1 user).
**If not:** your backups cannot be trusted yet. Do not launch. Get help.

### Step 16. Uptime checks and error reports

**Do:** in an uptime checker (for example UptimeRobot), watch `https://api.example.com/health/ready`
and `https://www.example.com` every minute, with alerts to your phone, and turn on certificate expiry
warnings. In Sentry create two projects (Python and Next.js). Put the first address in `SENTRY_DSN`
in `backend/.env`; put the second in both `SENTRY_DSN` and `NEXT_PUBLIC_SENTRY_DSN` in the website
file. Then restart the API (`freya up -d --force-recreate api1 api2 worker beat`, then
`freya exec nginx nginx -s reload`) and rebuild the website (step 13). The full list of alerts is
in [monitoring.md](../backend/docs/monitoring.md).
**You should see:** both monitors green. Run `freya stop web` for two minutes, check your phone gets
an alert, then run `freya up -d web`.
**If not:** check the alert contact in the checker.

### Step 17. The final live test

**Do**, with your own money and phone:

1. `freya exec api1 python -m scripts.sms_check --to 01XXXXXXXXX --yes` (costs one text).
2. Sign up as a new customer: the code arrives by SMS.
3. Register a test shop, upload documents, approve it in Admin, add one product **with a photo**.
4. Order it as the customer, cash on delivery. Download the invoice and read every line.
5. In the Seller Center book the courier; check the parcel appears in the courier's own panel.
6. Let it be delivered. Check the money in the seller ledger and in Admin.
7. Delete or hide the test product and shop.

**You should see:** every text, the photo, a correct invoice (Bangla too), and the courier status
changing by itself.
**If not:** do not open the shop. Note which step failed and the time, and give your developer the
output of `freya logs --since 30m api1 worker`.

---

## 5. Updating the shop later

Take a backup first, and try the change on staging first. Choose the next tag (`v2`, `v3`, ...).

```
/usr/local/bin/freya-backup
cd /opt/freya && git pull
cd backend
docker build -f docker/api.Dockerfile -t freya-api:v2 .
docker build -f docker/worker.Dockerfile -t freya-worker:v2 .
nano .env            # change IMAGE_TAG=v1 to IMAGE_TAG=v2
freya run --rm migrate
freya up -d api1 && sleep 40 && freya up -d api2 worker beat
freya exec nginx nginx -s reload
freya run --rm --no-deps web sh -c "npm ci && npm run build"
freya up -d --force-recreate web
```

Do this at a quiet hour: the website can misbehave for a few minutes while it is rebuilt.
**To go back:** set `IMAGE_TAG` to the old tag and run the two `freya up` and `reload` lines again.
The database is never turned back; ask your developer before undoing an update that changed data.
Do not use `docker/deploy.sh` with option A (it is for option B).

---

## 6. Day one after launch

### What to watch (every few hours on the first day)

| Look at | Good | Command or place |
|---|---|---|
| Uptime alerts | None | Your phone |
| All pieces running | Everything "running" or "healthy" | `freya ps` |
| Texts | Almost all "sent" | Admin panel > SMS log; the SMS company's balance |
| New orders | Shops see and pack them | Admin panel, Seller Center |
| Courier bookings | No "failed" | Seller Center; the courier panels |
| Errors | None new | Sentry; `freya logs --since 1h api1 api2 worker` |
| Disk space | Under 80 % | `df -h` |
| Last backup | Today, under 7 hours old | `tail -3 /var/log/freya-backup.log` |

### What usually goes wrong first

| Problem | Likely cause and fix |
|---|---|
| Login codes do not arrive | SMS balance empty, sender name not approved, or a wrong key. The SMS log shows the reason. |
| Photos do not show | `CDN_BASE_URL` wrong or missing in either settings file (rebuild the website after fixing), or the custom domain is not active. |
| Photo upload fails | The bucket CORS rule (step 6) does not name your website address exactly. |
| People are logged out or cannot log in | `COOKIE_DOMAIN`, `FRONTEND_URL` or `CORS_ORIGINS` wrong, or someone opened `http://` instead of `https://`. |
| No texts, invoices or bookings at all | The worker stopped: `freya up -d worker beat`, then `freya logs --tail 50 worker`. |
| Search finds nothing | Run the reindex command in step 14. |
| "502" page | A piece is down or was just replaced: `freya ps`, then `freya exec nginx nginx -s reload`. |
| Courier booking fails | Wrong courier keys or store ID. Book with another courier meanwhile. |

More, including restoring after a disaster: [runbook.md](../backend/docs/runbook.md). On option A
the database runs in the `postgres` box, so run its database commands with `freya exec postgres ...`.

### Who to call (fill this in before launch)

| For | Company | Phone or support page | Account or customer number |
|---|---|---|---|
| SMS | | | |
| Pathao | | | |
| Steadfast | | | |
| RedX | | | |
| Server | | | |
| Domain and Cloudflare | | | |
| Your developer | | | |

When you ask for help, send: what you did, what you saw, the time, and the log lines. **Never send
your `.env` file, passwords or keys.**

---

## 7. Every setting

**Secret** means: never share it, never put it on GitHub. "Keep" means: leave the value from the
example file (or leave the line out).

### Backend file: `/opt/freya/backend/.env`

| Setting | What it is | Secret | Where it comes from |
|---|---|---|---|
| `ENV` | `staging` or `production` | | You |
| `API_IMAGE`, `WORKER_IMAGE`, `IMAGE_TAG` | Names and version of what you built | | Step 10 |
| `API_BASE_URL` | Address of the API | | Your domain |
| `FRONTEND_URL` | Address of the website | | Your domain |
| `SITE_URL` | Address printed in texts, invoices and emails | | Your domain |
| `CORS_ORIGINS` | Websites allowed to call the API (yours only) | | Your domain |
| `COOKIE_DOMAIN` | The domain logins belong to | | Your domain |
| `COOKIE_SECURE`, `CSRF_ENABLED` | Login protection; both `true` | | Keep |
| `TRUSTED_PROXY_HOPS` | `1`; `2` only if you turn on Cloudflare's orange cloud | | Keep |
| `SERVER_RENDER_KEY` | Lets the website build pages without limits; same in both files | Yes | You make it |
| `JWT_SECRET` | Signs logins; changing it logs everyone out | Yes | You make it |
| `STAFF_SECRET_KEY` | Locks away staff two-factor secrets; changing it means every member of staff sets two-factor up again | Yes | You make it |
| `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS` | How long logins last | | Keep |
| `DEV_FIXED_OTP`, `DEBUG` | For developers; empty and `false` | | Keep |
| `POSTGRES_PASSWORD`, `REDIS_PASSWORD` | Passwords of the database and Redis (option A) | Yes | You make them |
| `DATABASE_URL` | How the API reaches the database (holds the password) | Yes | Step 10 |
| `DATABASE_READ_URL` | A second read-only database; empty | Yes | Keep |
| `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_STATEMENT_TIMEOUT_MS`, `WEB_CONCURRENCY`, `CELERY_CONCURRENCY` | How hard the server works; see the runbook before raising | | Keep (`WEB_CONCURRENCY=2` on option A) |
| `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | How to reach Redis (hold the password) | Yes | Step 10 |
| `MEILI_MASTER_KEY` | Password of the search engine | Yes | You make it |
| `MEILI_URL`, `SEARCH_PROVIDER`, `SEARCH_INDEX_NAME`, `STORAGE_BACKEND`, `PDF_RENDERER`, `CHROME_PATH`, `API_PORT` | Set by the compose file or unused on a server | | Keep |
| `S3_ENDPOINT` | Address of your R2 storage | | Cloudflare |
| `S3_ACCESS_KEY`, `S3_SECRET_KEY` | R2 keys | Yes | Cloudflare |
| `S3_REGION` | `auto` | | Keep |
| `S3_PUBLIC_BUCKET`, `S3_PRIVATE_BUCKET`, `S3_BUCKET` | Bucket names (`S3_BUCKET` is unused on a server) | | You (step 6) |
| `CDN_BASE_URL` | Public address of the pictures | | You (step 6) |
| `SIGNED_URL_SECONDS`, `UPLOAD_MAX_BYTES` | Download link life, largest upload | | Keep |
| `SMS_PROVIDER` | `http` | | You |
| `SMS_HTTP_URL`, `SMS_HTTP_METHOD`, `SMS_HTTP_AUTH_STYLE`, `SMS_HTTP_BODY_FORMAT`, `SMS_FIELD_*`, `SMS_EXTRA_FIELDS`, `SMS_SUCCESS_MATCH`, `SMS_MESSAGE_ID_FIELD`, `SMS_PHONE_FORMAT`, `SMS_TIMEOUT_SECONDS` | How to talk to the SMS company | | **SMS company's** documents; [sms-setup.md](../backend/docs/sms-setup.md) |
| `SMS_API_KEY`, `SMS_USERNAME`, `SMS_PASSWORD` | Your SMS login | Yes | **SMS company** |
| `SMS_SENDER_ID` | The name texts come from | | **SMS company** (approved) |
| `SMS_FALLBACK_PROVIDER`, `SMS_FALLBACK_*` | An optional second SMS company, same meanings | Keys: yes | Second SMS company |
| `EMAIL_PROVIDER`, `EMAIL_FROM` | `fake` until email is written | | Keep |
| `COURIERS_MODE` | `live` (staging may use `fake`) | | You |
| `PATHAO_BASE_URL`, `PATHAO_STORE_ID` | Pathao address and your store number | | **Pathao** |
| `PATHAO_CLIENT_ID`, `PATHAO_CLIENT_SECRET`, `PATHAO_WEBHOOK_SECRET` | Pathao keys | Yes | **Pathao** |
| `STEADFAST_BASE_URL` | Steadfast address | | **Steadfast** |
| `STEADFAST_API_KEY`, `STEADFAST_SECRET`, `STEADFAST_WEBHOOK_TOKEN` | Steadfast keys | Yes | **Steadfast** |
| `REDX_BASE_URL`, `REDX_PICKUP_STORE_ID` | RedX address and pickup store | | **RedX** |
| `REDX_TOKEN`, `REDX_WEBHOOK_SECRET` | RedX keys | Yes | **RedX** |
| `LOW_STOCK_THRESHOLD` | When a product counts as low stock | | Keep |
| `GOOGLE_ENABLED`, `GOOGLE_CLIENT_ID` | Not usable yet; `false` | | Keep |
| `ONLINE_PAYMENTS_ENABLED`, `PAYMENT_PROVIDER`, `PAYMENT_HOLD_MINUTES` | The online payment switch: `false`, `live`, `15` | | Keep |
| `BKASH_BASE_URL`, `BKASH_USERNAME`, `BKASH_PASSWORD`, `BKASH_APP_KEY`, `BKASH_APP_SECRET` | Empty until payments are tested | Yes | **bKash** |
| `NAGAD_BASE_URL`, `NAGAD_MERCHANT_ID`, `NAGAD_MERCHANT_PRIVATE_KEY`, `NAGAD_PG_PUBLIC_KEY` | Empty until payments are tested | Yes | **Nagad** |
| `RETURN_WINDOW_DAYS`, `MIN_PAYOUT_POISHA`, `PAYOUT_WEEKDAY`, `INSIDE_DHAKA_FEE_POISHA`, `OUTSIDE_DHAKA_FEE_POISHA`, `COMMISSION_RATE_BPS`, `PLANS_ENABLED` | **Your business decisions.** Money is in poisha (6000 = Tk 60); commission 1000 = 10 %, plans `false` | | You |
| `TIMEZONE`, `CURRENCY` | `Asia/Dhaka`, `BDT` | | Keep |
| `SENTRY_DSN` | Where error reports go; empty = off | Treat as secret | Sentry |
| `COMPANY_NAME`, `COMPANY_LEGAL_NAME`, `COMPANY_ADDRESS`, `COMPANY_HOTLINE`, `COMPANY_WHATSAPP`, `COMPANY_SUPPORT_EMAIL`, `COMPANY_SELLER_EMAIL`, `COMPANY_PRIVACY_EMAIL`, `COMPANY_DBID`, `COMPANY_TRADE_LICENCE`, `COMPANY_TIN`, `COMPANY_BIN` | Your company details; an empty one is hidden | | You |
| `VAT_ENABLED`, `VAT_RATE_BPS` | VAT line on invoices (1500 = 15 %) | | Your accountant |

Courier webhooks: each courier panel asks for an address that receives parcel news, and for the
secret or token above. The addresses are listed in [api.md](../backend/docs/api.md).

### Website file: `/opt/freya/frontend/.env.production.local`

Any change needs a rebuild (step 13). Anything starting with `NEXT_PUBLIC_` is visible to visitors.

| Setting | What it is | Secret |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | Address of the API | |
| `SITE_URL` | Address of the website | |
| `CDN_BASE_URL` | Address of the pictures, same as the backend | |
| `SERVER_RENDER_KEY` | Same value as the backend | Yes |
| `ADMIN_GATE_KEY` | Same value as the backend | Yes |
| `API_INTERNAL_URL`, `ADMIN_CSP_UPLOAD_ORIGIN` | How the website reaches the API; the upload storage | |
| `SENTRY_DSN`, `NEXT_PUBLIC_SENTRY_DSN`, `NEXT_PUBLIC_SENTRY_ENVIRONMENT` | Error reports | |
