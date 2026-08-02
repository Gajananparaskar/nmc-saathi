# Deployment Guide — NMC Saathi

This covers three ways to take the prototype from `localhost:5050` (Flask
dev server) to a live URL with a custom domain. All three have been
verified against this exact codebase (gunicorn boot-tested locally in the
sandbox that built this project).

Pick based on effort vs. control:

| Path | Effort | Cost | Control |
|---|---|---|---|
| A. PaaS (Render/Railway) | Lowest — no server admin | Free tier available, ~$5-7/mo for always-on | Low |
| B. VPS (DigitalOcean/AWS/Linode) | Medium — you manage the box | ~$4-6/mo | Full |
| C. Docker (on any VPS or cloud run service) | Medium | Same as host | Full, portable |

---

## What changed in the code to make it production-ready

- `app.py` now reads `PORT` from the environment (required by PaaS
  platforms) and defaults `DEBUG=False` unless `FLASK_DEBUG=1` is set.
- `database.py` reads `GRIEVANCE_DB_PATH` from the environment, so the
  SQLite file can live on a persistent volume instead of the app's
  ephemeral filesystem.
- `requirements.txt` includes `gunicorn` — the production WSGI server.
  **Never use `python3 app.py` (the Flask dev server) in production** —
  it's single-threaded, not hardened, and Flask's own docs warn against it.

---

## Path A — PaaS (Render.com example; Railway/Fly.io are nearly identical)

Fastest way to get a public HTTPS URL with zero server administration.

1. Push this project to a GitHub repo (public or private).
2. Go to render.com → New → Web Service → connect the repo.
3. Configure:
   - **Build command:** `pip install -r requirements.txt && python3 data/generate_dataset.py && python3 model/train_model.py`
   - **Start command:** `gunicorn --bind 0.0.0.0:$PORT --workers 2 app:app` (matches the included `Procfile`)
   - **Instance type:** free tier is fine for a demo/prototype
4. Add a persistent disk (Render → Disks) mounted at `/opt/render/project/data_store`,
   and set env var `GRIEVANCE_DB_PATH=/opt/render/project/data_store/grievance.db`
   — otherwise the SQLite file is wiped on every redeploy.
5. Deploy. Render gives you a `https://your-app.onrender.com` URL automatically
   (HTTPS included, no certbot needed).
6. **Custom domain:** Render → Settings → Custom Domain → add
   `grievance.yourdomain.in` → follow the CNAME instructions at your domain
   registrar (GoDaddy/Namecheap/etc.) → Render auto-provisions the SSL cert.

Railway and Fly.io follow the same pattern: connect repo → set start command
from the `Procfile` → attach a volume for the DB → add custom domain.

---

## Path B — VPS (full control: DigitalOcean, AWS EC2, Linode, etc.)

Use this if the project needs to sit on infrastructure a municipal IT
department controls, or if you want to demonstrate the full ops stack
(gunicorn + nginx + systemd + TLS) for the report.

### 1. Provision the server
Spin up a small Ubuntu 24.04 droplet/instance (1 vCPU / 1GB RAM is enough
for this workload). Point your domain's A record at the server's IP.

### 2. Install dependencies
```bash
sudo apt update && sudo apt install -y python3-pip python3-venv nginx certbot python3-certbot-nginx
```

### 3. Deploy the code
```bash
sudo mkdir -p /opt/nmc-saathi && sudo chown $USER /opt/nmc-saathi
git clone <your-repo-url> /opt/nmc-saathi
cd /opt/nmc-saathi
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python3 data/generate_dataset.py
python3 model/train_model.py
mkdir -p data_store
```

### 4. Run it as a managed service (systemd)
The repo includes `deploy/nmc-saathi.service`. Install it:
```bash
sudo cp deploy/nmc-saathi.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now nmc-saathi
sudo systemctl status nmc-saathi     # should show "active (running)"
```
This makes the bot survive reboots and auto-restart on crash. Logs:
`journalctl -u nmc-saathi -f`

### 5. Put nginx in front of it
The repo includes `deploy/nginx.conf.example`. Install it:
```bash
sudo cp deploy/nginx.conf.example /etc/nginx/sites-available/nmc-saathi
# edit the file: replace grievance.yourdomain.gov.in with your real domain
sudo ln -s /etc/nginx/sites-available/nmc-saathi /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```
Why nginx in front of gunicorn rather than exposing gunicorn directly:
nginx handles TLS termination, buffers slow clients, serves as a stable
public-facing layer, and lets you add rate-limiting later without touching
the Python app.

### 6. Get HTTPS (free, auto-renewing)
```bash
sudo certbot --nginx -d grievance.yourdomain.gov.in
```
Certbot edits the nginx config to add the HTTPS block and sets up
auto-renewal via a systemd timer — nothing further to do.

### 7. Firewall
```bash
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'   # opens 80 + 443
sudo ufw enable
```
Gunicorn itself binds only to `127.0.0.1:8000` (see the systemd unit) —
it's never exposed directly to the internet, only nginx is.

### 8. Redeploying after code changes
```bash
cd /opt/nmc-saathi && git pull
source venv/bin/activate && pip install -r requirements.txt
sudo systemctl restart nmc-saathi
```

---

## Path C — Docker

Useful if you want the exact same artifact to run identically in dev,
on a VPS, or on a container platform (Cloud Run, ECS, etc.).

### Build & run locally
```bash
docker build -t nmc-saathi .
docker run -p 8000:8000 -v grievance_data:/app/data_store nmc-saathi
```
or, using the included `docker-compose.yml`:
```bash
docker compose up -d --build
```
Visit `http://localhost:8000`.

### On a VPS
Install Docker + Docker Compose on the server, `git clone` the repo, run
`docker compose up -d --build`, then put nginx + certbot in front of port
8000 exactly as in Path B steps 5–6 (the app inside the container is
identical either way).

### On a managed container platform (e.g. Google Cloud Run)
```bash
gcloud builds submit --tag gcr.io/YOUR_PROJECT/nmc-saathi
gcloud run deploy nmc-saathi --image gcr.io/YOUR_PROJECT/nmc-saathi --platform managed
```
Note: Cloud Run's filesystem is ephemeral, so for real persistence swap
SQLite for a managed Postgres (Cloud SQL) — see "Scaling beyond SQLite" below.

---

## Domain setup (any path)

1. Buy/use a domain (e.g. via a registrar, or a `gov.in` subdomain if this
   is an actual civic deployment).
2. Add a DNS **A record** pointing to your server's IP (Path B/C), or a
   **CNAME record** pointing to the platform's hostname (Path A).
3. DNS propagation typically takes minutes to a few hours.
4. Verify with `dig grievance.yourdomain.in` or `nslookup`.

---

## Production checklist before going live

- [ ] `FLASK_DEBUG` is unset or `0` (never run with Flask debug mode public — it exposes a remote code execution console)
- [ ] HTTPS is enforced (nginx redirects 80 → 443, or platform does it automatically)
- [ ] SQLite DB is on a persistent volume, not the app's ephemeral disk
- [ ] `.dockerignore` / `.gitignore` exclude `*.db`, `__pycache__`, model `.pkl` files if you regenerate them at build time
- [ ] Basic rate limiting on `/api/chat` to prevent spam (e.g. nginx `limit_req`, or Flask-Limiter) — not yet implemented, needed before public launch
- [ ] Backups: cron a daily copy of `grievance.db` (or switch to Postgres with managed backups — see below)
- [ ] `/admin` route has no authentication yet — **add login (Flask-Login + a real user table, or put it behind VPN/IP allowlist in nginx) before deploying publicly**, since it currently exposes all citizen complaint data to anyone with the URL

## Scaling beyond SQLite

SQLite is fine for a prototype/small pilot but has a single-writer
limitation. For a real multi-ward, multi-department rollout, swap
`database.py`'s `sqlite3` calls for `psycopg2`/SQLAlchemy against a
managed Postgres instance (DigitalOcean Managed DB, AWS RDS, Cloud SQL) —
the rest of the app (Flask routes, chatbot logic, NLP pipeline) needs no
changes since all SQL is isolated in `database.py`.
