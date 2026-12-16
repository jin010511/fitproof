# Screenshots

The five captures the Devpost submission uses. They were taken from the running app with a
real Clothsy API key, so every try-on image in them came from the service, and the numbers
in the ledger are the credits that were actually spent.

| File | Screen | What it shows |
| --- | --- | --- |
| `01-collection.png` | `/` | The hero line, the collection grid, the live badge ("Clothsy live · 94 credits left") |
| `02-fit-verdict.png` | a garment after submitting measurements | Recommended size, confidence, return risk, the per-size ease table |
| `03-try-on.png` | the result page | A real Clothsy try-on image, the size, "Does it fit?" |
| `04-look.png` | a saved look | The share link and the verdict behind the look |
| `05-credit-ledger.png` | `/admin/credits` | Credits spent, remaining, every ledger row including the rejected photo |

## How they were captured

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt playwright && playwright install chromium
export SECRET_KEY=any-long-random-string
export CLOTHSY_API_KEY="clothsy_live_..."
python3 tools/capture_screenshots.py --live --photo app/static/demo/model-b.png \
    --garment northwind-oxford-shirt --size S
```

Without `--live` the same script captures the same five screens in demo mode into a
temporary data directory (a local composite with "not a Clothsy try-on" drawn into the
image), which is the right choice before a key exists.

A try-on that the data directory has already rendered is served from the content-hash
cache, so re-capturing the same photo, garment and size costs no credit; a new combination
spends one.

## What may appear in a screenshot

- The synthetic model photographs in `app/static/demo/` (no real person) and the
  fictional garments in `app/static/garments/`.
- A photo hash such as `bc1c954d1e1…` — that is a SHA-256 prefix, not a person.

Do not capture or publish anyone else's photo.
