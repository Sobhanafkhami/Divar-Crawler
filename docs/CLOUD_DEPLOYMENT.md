# 24/7 Cloud VPS Deployment Guide (Docker + Nginx HTTPS)

This guide explains how to deploy the **HomeScope AI (Divar Crawler)** FastAPI backend, PostgreSQL 16 database, and built-in **24/7 Auto-Scheduler** onto a Linux VPS (including alongside existing websites on ports `80`/`443`) while keeping secrets out of Git.

---

## 1. Security & Public-Repository Rules

- **Never commit `.env`** — `.env` is listed in `.gitignore`. Only `.env.example` with safe placeholders is tracked.
- **Bind Docker ports to localhost (`127.0.0.1`)** — `docker-compose.yml` defaults `POSTGRES_BIND_HOST=127.0.0.1` and `API_BIND_HOST=127.0.0.1`, so neither PostgreSQL (`5433`) nor Uvicorn (`8000`) is directly reachable from the public internet.
- **Terminate TLS in Nginx** and enforce `X-API-Key` authentication via a strong `API_KEY`.

---

## 2. Server Preparation & `.env` Setup

On your VPS (Ubuntu/Debian with Docker, Docker Compose plugin, Nginx, and Certbot installed):

```bash
git clone <YOUR_REPO_URL> homescope-divar
cd "homescope-divar/Divar Crawler"
cp .env.example .env
chmod 600 .env
```

Generate strong credentials for PostgreSQL and `API_KEY`:

```bash
openssl rand -hex 24   # Use as POSTGRES_PASSWORD
openssl rand -hex 32   # Use as API_KEY
```

Edit `.env` on the server (using `crawler.example.com` as placeholder for your subdomain):

```ini
APP_ENV=production
LOG_JSON=true

POSTGRES_BIND_HOST=127.0.0.1
POSTGRES_PORT=5433
POSTGRES_DB=homescope_divar
POSTGRES_USER=homescope
POSTGRES_PASSWORD=<GENERATED_POSTGRES_PASSWORD>

API_BIND_HOST=127.0.0.1
API_PORT=8000
API_KEY=<GENERATED_API_KEY>
CORS_ORIGINS=["https://crawler.example.com"]

SCHEDULER_TICK_INTERVAL_SEC=20
SCHEDULER_MIN_INTERVAL_MINUTES=10
```

---

## 3. Start Database, Migrations & 24/7 Backend

```bash
docker compose up -d --build
docker compose logs -f backend
```

On container startup, `docker/backend.Dockerfile` automatically:
1. Runs `alembic upgrade head` (creating `crawler_schedules` and all core tables).
2. Runs `python scripts/seed_neighborhoods.py`.
3. Starts FastAPI + `CrawlerAutoScheduler` background loop in `Asia/Tehran` timezone.

Verify locally on the VPS:

```bash
curl -s http://127.0.0.1:8000/health
```

---

## 4. Nginx Reverse Proxy + HTTPS Alongside Existing Sites

Create a dedicated Nginx virtual host `/etc/nginx/sites-available/homescope-crawler.conf` so it coexists cleanly with your other websites on ports `80` and `443`:

```nginx
server {
    listen 80;
    server_name crawler.example.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Allow large Parquet/CSV dataset exports to stream without premature timeout
        proxy_read_timeout 120s;
        proxy_send_timeout 120s;
    }
}
```

Enable the site, test configuration, and issue an SSL certificate with Certbot:

```bash
sudo ln -s /etc/nginx/sites-available/homescope-crawler.conf /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
sudo certbot --nginx -d crawler.example.com
```

Verify firewall rules (`ufw`) only expose SSH (`22`), HTTP (`80`), and HTTPS (`443`):

```bash
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw status
```

---

## 5. Connecting Local Flet Desktop UI to Your Cloud Backend

On your local workstation, copy `.env.example` to `.env` and set **only** the frontend client variables:

```ini
API_BASE_URL=https://crawler.example.com
API_KEY=<SAME_API_KEY_AS_SERVER>
EXPORT_DIR=./exports
```

Then launch the desktop application:

```bash
python scripts/run_frontend.py
```

1. Open **Crawler Config**, configure districts/limits/delay (`>= 2.5s`), toggle **Enable 24/7 Auto-Schedule**, select **Interval (minutes)** or **Specific Daily Hours (Asia/Tehran)**, and click **Save Auto-Schedule**.
2. Switch to **Live Monitor** to view the persisted **24/7 Auto-Scheduler** status card, live **Next Run** countdown, active progress bar, and structured logs. Even if you close the desktop app, the VPS backend continues executing scheduled runs 24/7 and stores all data and snapshots in PostgreSQL.
3. Open **Dataset Export** at any time to preview schemas and download `ml_ready`, `cleaned`, or `raw` datasets (`CSV`, `JSON`, `Parquet`) directly to your local `EXPORT_DIR` over HTTPS.

---

## 6. Operations & Backups

Check live schedule status via REST:

```bash
curl -H "X-API-Key: $API_KEY" https://crawler.example.com/api/v1/crawler/schedule
```

Create a compressed PostgreSQL backup on the VPS:

```bash
docker exec homescope_divar_pg16 pg_dump -U homescope -d homescope_divar | gzip > backup_$(date +%Y%m%d).sql.gz
```

---

## 7. Automated Deployment with GitHub Actions (CI/CD + Private Registry)

The repository includes [`.github/workflows/deploy.yml`](../.github/workflows/deploy.yml), which automatically runs the backend test suite, builds and pushes the backend Docker image (and mirrors `postgres:16-alpine`) to your private Docker Registry, uploads `docker-compose.prod.yml` as `docker-compose.yml` to `DEPLOY_PATH`, and deploys via `docker compose pull && docker compose up -d` over SSH on pushes to `main` (or on demand via **Actions → Deploy to Server → Run workflow**).

### Required GitHub Repository Secrets

Configure these under **GitHub Repo → Settings → Secrets and variables → Actions**:

| Secret | Required | Description |
|---|---|---|
| `SSH_HOST` | Yes | VPS IP address or hostname |
| `SSH_USER` | Yes | Linux user on the VPS (must have permission to run `docker compose`) |
| `SSH_KEY` | Yes | Private SSH key authorized in `~/.ssh/authorized_keys` on the VPS |
| `DEPLOY_PATH` | Yes | Absolute path on the VPS where `.env` lives and `docker-compose.yml` will be deployed |
| `REGISTRY_HOST` | Yes | Private Docker Registry hostname (e.g. `registry.tickupapp.ir`) |
| `REGISTRY_USERNAME` | Yes | Username for private Docker Registry |
| `REGISTRY_PASSWORD` | Yes | Password or token for private Docker Registry |
| `SSH_PORT` | No | SSH port (defaults to `22`) |
| `SSH_KNOWN_HOSTS` | No | Optional `ssh-keyscan` output for strict host key pinning |

### What the Workflow Does

1. **Test & Validate (`test` job):** Installs backend dependencies on Python 3.12, runs `pytest` on backend unit & integration tests, and validates `docker-compose.yml` and `docker-compose.prod.yml`.
2. **Build & Push (`build_and_push` job):** Logs in to `REGISTRY_HOST`, mirrors `postgres:16-alpine` to `<REGISTRY_HOST>/homescope/postgres:16-alpine` if missing, builds `docker/backend.Dockerfile`, and pushes `<REGISTRY_HOST>/homescope/backend:sha-<short>` and `:latest`.
3. **Deploy (`deploy` job):** Renders `docker-compose.prod.yml` with the exact image tags, uploads it to `$DEPLOY_PATH/docker-compose.yml`, logs in to the registry on the VPS, runs `docker compose pull` and `docker compose up -d --remove-orphans`, verifies the `backend` container healthcheck (`/health`), and prunes dangling images. Existing `.env`, `exports/`, and PostgreSQL `pgdata` volume remain untouched.
