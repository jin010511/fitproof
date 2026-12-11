# Deploying FitProof

The app is a standard Flask WSGI application with two pieces of local state: the SQLite
file and the results directory. Any host that gives you a persistent disk will do.

## Local

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 tools/make_demo_assets.py
FLASK_APP=app python3 -m flask run --port 5055
```

## A container, anywhere

`gunicorn` is in `requirements.txt`.

```bash
gunicorn --workers 2 --threads 4 --bind 0.0.0.0:8000 "app:create_app()"
```

Environment:

```bash
SECRET_KEY=<random 32+ chars>
CLOTHSY_API_KEY=clothsy_live_...
MAX_CREDITS=100
FITPROOF_DATA_DIR=/data
PHOTO_RETENTION_DAYS=30
```

Mount a persistent volume at `/data` so `fitproof.sqlite3` and `results/` survive a
restart. On a host with an ephemeral filesystem, looks and the ledger disappear on every
deploy — which will look like a bug during judging.

### Render

1. New → Web Service → connect the repository.
2. Build: `pip install -r requirements.txt`
3. Start: `gunicorn --workers 2 --threads 4 --bind 0.0.0.0:$PORT "app:create_app()"`
4. Add a Disk mounted at `/data`, and set `FITPROOF_DATA_DIR=/data`.
5. Add the environment variables above, with `CLOTHSY_API_KEY` marked secret.

### Fly.io

```bash
fly launch --no-deploy
fly volumes create fitproof_data --size 1
fly secrets set SECRET_KEY=... CLOTHSY_API_KEY=...
fly deploy
```

Mount the volume at `/data` and set `FITPROOF_DATA_DIR=/data`.

### Hugging Face Spaces (Docker)

Works the same way; note that Spaces storage is ephemeral unless you mount a dataset or
use its persistent storage. For a hackathon demo, the simplest reliable option is Render
with a 1 GB disk.

## Health check

`GET /api/health` returns:

```json
{"ok": true, "provider": "Clothsy AI try-on", "live": true, "garments": 6,
 "credits_spent": 3, "credits_remaining": 97, "tryons": 3}
```

Point the host's health check at it. `live: false` means the key is missing — the app
still works, in demo mode.

## Security notes for the deployment

- Set `SECRET_KEY`; the default is a development placeholder and sessions are signed
  with it.
- `MAX_CONTENT_LENGTH` is 6 MB by default (the API limit is 4 MB; the extra room is for
  re-encoding). Do not raise it without also raising the resize target.
- The app has no login: anyone with the URL can spend credits. For a public demo, set
  `MAX_CREDITS` to a number you are willing to lose, and watch `/admin/credits`.
- Do not expose `/admin/credits` publicly on a long-lived deployment without adding auth;
  it reveals garment ids and timings but no personal data.
