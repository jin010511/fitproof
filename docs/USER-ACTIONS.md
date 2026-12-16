# What only you can do (HackTheFashion Global'26)

Deadline: **2027-01-01 07:00 KST** (Dec 31, 22:00 UTC).

Status on 2026-12-16: the code, the live API runs, the screenshots and the 2:27 English
video are done. Six live try-ons have been rendered and recorded in the ledger;
94 of the 100 credits are left. What remains needs your YouTube account and your Devpost
account.

| # | Task | When | Time |
| --- | --- | --- | --- |
| 1 | Upload `fitproof-demo-1080p.mp4` to YouTube as **Public** with the text in `YOUTUBE.md` | now | 10 min |
| 2 | Join the hackathon on Devpost (student — the rules exclude companies, not students) | now | 2 min |
| 3 | Fill the Devpost form from `SUBMISSION.md` and paste the video URL | after 1 | 20 min |
| 4 | Optional: deploy publicly for the "testing access" field | before the deadline | 40 min |
| 5 | Ask the organisers which prize table is right (see the bottom of this file) | before the deadline | 2 min |

## 1 · YouTube

The file is `fitproof-demo-1080p.mp4` (1920×1080, H.264/AAC, 2:27, English narration, no
music, no third-party logos). Upload it, set **Public**, and copy the watch URL into
`SUBMISSION.md` → *Try it out* → *Video*. Title, description, tags and chapters are in
`YOUTUBE.md`, ready to paste.

Unlisted and private do not satisfy the rule: the organisers ask for a public video on
YouTube or Vimeo.

## 2 · Devpost

https://hackthefashion-global-26.devpost.com/ → **Join Hackathon**, then *Submit*.

Fields and where each value comes from:

| Field | Value |
| --- | --- |
| Project name | FitProof |
| Elevator pitch | A virtual try-on that also tells you, size by size, whether the garment will actually fit — and shows the arithmetic. |
| Track | Try-On Commerce |
| Video demo | the YouTube URL from step 1 |
| Repository | https://github.com/jin010511/fitproof (public, MIT) |
| Try it out / demo URL | optional: a deployed URL, or leave the repository as the build |
| Built with | flask, jinja, python, pillow, sqlite, requests, clothsy-ai-tryon-api, pytest, css |
| Screenshots | `screenshots/01-collection.png` … `05-credit-ledger.png` |

The long description sections (Inspiration → What's next) are in `SUBMISSION.md`, in the
order Devpost asks for them.

## 3 · Deploying (optional)

`docs/DEPLOY.md` has the Render recipe: a web service, a 1 GB disk at `/data`, and the
environment variables. Two things to know before putting it on a public URL:

- the app has **no login**, so anyone with the URL can spend the remaining 94 credits.
  Set `MAX_CREDITS` to a number you are willing to lose, and keep an eye on
  `/admin/credits`;
- `/admin/credits` should not stay public on a long-lived deployment — it reveals garment
  ids and timings (no personal data), but it is the ledger.

The rules allow "a link **or** build", so the public repository plus the video already
satisfy the testing-access field. Deploying is the stronger answer, not the only one.

## 4 · How to check things yourself

```bash
python3 -m pytest tests -q                       # 60 passed
PYTHONPATH=. python3 tools/smoke_test.py         # 14 PASS, demo mode, no credits
python3 tools/live_check.py --garment atelier-nine-linen-dress --size M   # needs the key
python3 tools/capture_screenshots.py --live --photo app/static/demo/model.png
python3 tools/record_demo_video.py --photo app/static/demo/model-c.png --size S \
    --timings ../fitproof-video/timings.json --out-dir ../fitproof-video/take2
```

A repeat of a photo, garment and size that the app already rendered is served from the
content-hash cache, so re-running the checks costs no credits.

## What was verified on 2026-12-16 (the day the key arrived)

- `GET /api/health` → `"live": true`, provider "Clothsy AI try-on".
- The first call with the flat synthetic figure was rejected:
  `PERSON_PHOTO_REJECTED — We couldn't see a face clearly`. It cost nothing, and it is
  why the demo now uses synthetic model **photographs**. The garment side needed the same
  treatment: a flat illustration is not a product photo, so each garment carries both
  (`image` for the storefront and the demo composite, `photo` for the API).
- Live try-ons: 17.5 s, 17.7 s, 18.0 s, 19.5 s, 19.7 s, 20.5 s — one credit each, six
  rows in `/admin/credits`, 94 credits left.
- The screenshots and the video in this repository come from those live runs, not from
  demo mode.

## One thing worth asking the organisers

The Devpost page lists prizes as $2,500 / $2,000 / $500 ($5,000 total) while the Rules
page's prize table lists $5,000 / $3,000 / $2,000 ($10,000 total). The submission does not
state an amount, so this does not block anything — but it is worth a Discord question
before the deadline, because the answer changes how the two prizes below first place are
described.
