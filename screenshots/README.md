# Screenshots

The Devpost submission needs screenshots of the working project. They are not
committed here because they must come from a real render of the running app on the
machine or host you demo from.

## How to capture them (5 minutes)

1. Run the app locally:

   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   python3 tools/make_demo_assets.py
   FLASK_APP=app python3 -m flask run --port 5055
   ```

2. Open http://127.0.0.1:5055 and take these five, in order:

   | File name to use | Screen | What it must show |
   | --- | --- | --- |
   | `01-collection.png` | `/` | The hero line, the collection grid, the demo-mode notice (or the live badge if a key is set) |
   | `02-fit-verdict.png` | a garment after submitting measurements | Recommended size, confidence, return risk, per-size ease table |
   | `03-try-on.png` | the result page | The try-on image, the size, "Does it fit?" |
   | `04-look.png` | a saved look | The share link and the verdict behind the look |
   | `05-credit-ledger.png` | `/admin/credits` | Credits spent, remaining, the ledger rows |

3. If you have Playwright working locally, `python3 tools/capture_screenshots.py`
   does all five automatically.

Use the synthetic figure in `app/static/demo/figure.png` for the try-on screenshots,
or your own photo if you are comfortable publishing it. Do not publish anyone else's
photo.
