# FitProof — see it on you, know if it fits

A virtual try-on that does not stop at the picture. FitProof pairs the Clothsy AI
try-on API with a measured fit verdict: the brand's own size chart, your own
measurements, and the arithmetic laid out per size so the answer can be checked
rather than trusted.

Built for **HackTheFashion Global'26** — track: **Try-On Commerce**.

> The brands, garments and measurement charts are fictional. The try-on, when a key
> is configured, is the real Clothsy API.

---

## Why this is not a wrapper around one API call

The try-on is the visible part; the work is around it.

| What | Where |
| --- | --- |
| **Fit engine** — ease per landmark per size, hard "too tight" bounds that respect fabric stretch, recommended size, confidence, return-risk label, all deterministic and testable | `app/fit.py` |
| **Consent and privacy** — adult + consent required before any request, photo re-encoded to strip EXIF, photo not retained after the request, delete button, policy page | `app/routes.py`, `app/images.py`, `app/templates/privacy.html` |
| **Credit discipline** — content-hash cache so the same photo and size is never charged twice, a hard budget cap, and a ledger of every spend that the admin page reads | `app/store.py`, `/admin/credits` |
| **A client that follows the docs** — one idempotency key across retries, retry only 429/5xx/network, honour `Retry-After`, poll at 2.5 s, give up instead of polling forever, never retry a 402 | `app/clothsy.py` |
| **Honest demo mode** — with no key, a local composite with the words "not a Clothsy try-on" baked into the image, so the app can be developed and shown without pretending | `app/providers.py` |
| **Lookbook** — saved looks with a share link that carries the verdict but never the measurements | `/looks`, `/look/<token>` |

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 tools/make_demo_assets.py          # garment illustrations + synthetic figure
FLASK_APP=app python3 -m flask run --port 5055
```

Open http://127.0.0.1:5055. Without `CLOTHSY_API_KEY` the app runs in demo mode and
says so.

With a key:

```bash
export CLOTHSY_API_KEY="clothsy_live_..."
export MAX_CREDITS=100                     # the team's allowance; the app will not exceed it
FLASK_APP=app python3 -m flask run --port 5055
```

### Environment

| Variable | Default | Purpose |
| --- | --- | --- |
| `CLOTHSY_API_KEY` | empty | empty means demo mode |
| `MAX_CREDITS` | `100` | hard cap; the app refuses to start a try-on beyond it |
| `FITPROOF_DB` | `data/fitproof.sqlite3` | SQLite file |
| `FITPROOF_RESULTS_DIR` | `data/results` | where result images are stored |
| `PHOTO_RETENTION_DAYS` | `30` | shown on the privacy page |
| `SECRET_KEY` | dev value | session signing; set it in a deployment |

## Tests

```bash
python3 -m pytest tests -q          # 60 tests
PYTHONPATH=. python3 tools/smoke_test.py   # real HTTP journey, 14 checks
```

What the 60 cover: the fit engine against hand-checked numbers (16), photo
validation and the EXIF strip (10), the API client against a fake transport
including retry and idempotency behaviour (14), storage and ledger (4), and the
routes end to end with the mock renderer (16, including which garment image goes to
the API).

What they do not cover: a real call to the Clothsy API (needs the key) and the browser's
rendering (needs a browser). Both were run by hand on 2026-12-16 and are reproducible with
`tools/live_check.py` and `tools/capture_screenshots.py`.

### Live runs, measured

Six try-ons against the real API, one credit each, recorded in `/admin/credits`:
17.5 s, 17.7 s, 18.0 s, 19.5 s, 19.7 s and 20.5 s. One photograph came back as
`PERSON_PHOTO_REJECTED` and cost nothing. 94 of the 100 credits are left.

Two things only the real service could teach, and what changed because of them:

- a flat synthetic **figure** is not a shopper photo — the API rejects it, so the demo
  uses synthetic model **photographs** (`app/static/demo/model*.png`);
- a flat garment **illustration** is not a product photo — the catalogue now carries both
  (`image` for the storefront and the demo composite, `photo` for the API upload).

## Tools

| Tool | What it does |
| --- | --- |
| `tools/make_demo_assets.py` | garment illustrations and the synthetic figure |
| `tools/smoke_test.py` | the shopper journey over real HTTP, demo mode, 14 checks |
| `tools/live_check.py` | one real try-on through the app, then prints the health payload, the latency and the ledger |
| `tools/capture_screenshots.py` | the five Devpost screenshots from the running app (`--live` for real try-ons) |
| `tools/record_demo_video.py` | records the 1920×1080 walkthrough and writes the narration marks |
| `tools/assemble_demo_video.py` | cuts, narrates and encodes the final mp4 |

## The fit verdict, precisely

Ease is `garment measured around − your body measured around`, in centimetres.

- **Target ease** depends on your preference: close 2 cm, regular 7 cm, relaxed 13 cm.
- A size is a **hard violation** when ease is below `−stretch tolerance` (0 cm for a
  woven, 2 cm low stretch, 6 cm high stretch). Violating sizes are never recommended.
- Each size scores `weight × |ease − target|` summed over the landmarks the garment
  declares; the lowest score wins, ties go to the smaller size.
- **Confidence** is high when the winning size beats the runner-up by 2 or more and
  nothing is tight; medium otherwise; low when no size fits.
- **Return risk** is a label derived from those same numbers, and the app says so. It
  is a heuristic, not a model trained on returns.

Every number is visible in the per-size table, so a shopper (or a judge) can check
the recommendation by hand.

## Deploy

See `docs/DEPLOY.md` (Render, Fly.io, or any container host with a persistent disk
for the SQLite file and the results directory).

## Licence

MIT — see `LICENSE`.
