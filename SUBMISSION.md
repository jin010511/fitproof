# Devpost submission — HackTheFashion Global'26

**Project name:** FitProof
**Track:** Try-On Commerce
**One line:** A virtual try-on that also tells you, size by size, whether the garment will actually fit — and shows the arithmetic.

> Status: the code, the live API runs, the screenshots and the 2:20 video are done. Two
> fields are still open — the **video URL** (after the upload to YouTube) and a **public
> demo URL** (optional; the repository plus the video satisfy "a link or build").

---

## Inspiration

Two questions decide an online clothing purchase: *what will this look like on me*, and
*will it fit*. Try-on answers the first. Nothing answers the second, so shoppers order
two sizes, keep one, and the brand pays for the return.

The information needed to answer the second question already exists — brands publish
measurement charts, and shoppers know their own measurements. It is just never put
side by side at the moment of decision. FitProof puts it there, next to the try-on
image, and states its reasoning.

## What it does

A shopper picks a garment, enters five measurements (chest, waist, hip, inseam,
height), and chooses how they like clothes to sit — close, regular, relaxed. FitProof
returns:

- **A recommended size**, with the ease at every landmark for **every** size in the
  range, so a size up is a checkable decision rather than a guess.
- **A confidence level and a return-risk label**, derived from the same numbers and
  explained in the interface as a heuristic, not a prediction from return data.
- **A try-on** of the recommended size on their own photo, and the option to try
  another size and compare.
- **A lookbook** where a saved look gets a share link that carries the verdict but
  never the measurements.

Three things it refuses to do:

1. Run a try-on without an explicit adult confirmation and consent.
2. Spend a credit on a photo and size it has already rendered (the result is cached by
   content hash).
3. Present a demo-mode composite as if it were a real try-on — the words "not a
   Clothsy try-on" are drawn into the image itself.

## How the Clothsy AI try-on API is used

| Step | Endpoint | Notes |
| --- | --- | --- |
| Shopper photo | `POST /api/v1/images` | The photo is re-encoded to JPEG first, which strips EXIF (including GPS); max 1600 px |
| Garment image | `POST /api/v1/images` | The catalogue illustration is uploaded once per request and reused for the 24-hour id lifetime |
| Try-on | `POST /api/v1/tryons` | `consent: true`, a `title` that names the garment and size, and an `Idempotency-Key` that is **reused on every retry** |
| Result | `GET /api/v1/tryons/{id}` | Polled every 2.5 s, gives up after 180 s instead of polling forever |
| Copy | result URL → local file | The result URL expires in 24 h, so the app copies the image to its own storage |

Credit discipline, because the team gets 100 try-ons:

- **Content-hash cache.** Key = SHA-256 of the prepared photo + garment + size +
  provider. A repeat request returns the stored result and writes a `cache_hit` row
  with 0 credits.
- **Hard budget cap.** `MAX_CREDITS` (default 100) is enforced before any request; the
  app returns a clear page instead of a 402 from the API.
- **A ledger, not a counter.** Every spend, cache hit, mock render, error and deletion
  is a row on `/admin/credits`, so the numbers on screen are the numbers that happened.
- **Retries cost nothing.** The same idempotency key on a retry means the API returns
  the original try-on rather than starting — and charging — a second one.

Error handling follows the documented codes: retry `429 / 500 / 502 / 503` and network
errors with backoff and `Retry-After`, never retry `400 / 401 / 402 / 403 / 413 / 422`,
and show the shopper a sentence they can act on (`PERSON_PHOTO_REJECTED` becomes "use a
clear photo of one adult, full length").

## How it was built

- **Flask + Jinja, no front-end framework.** Server-rendered pages so the whole
  experience is one request away and works on a phone; ~300 lines of CSS, no build step,
  no third-party scripts (which is also the privacy story).
- **The fit engine is pure functions** (`app/fit.py`): ease, hard violations that
  respect fabric stretch, weighted scoring, tie-breaking, confidence, notes. It has no
  I/O, so it is tested against numbers calculated by hand.
- **Pillow** for the pipeline: validation, orientation, resize, EXIF-stripping
  re-encode, thumbnails, and the mock composite.
- **Two garment images per item**: the storefront and the demo composite use the flat
  logo-free illustration; the API upload uses the product photograph. A real try-on
  service rejects a flat illustration ("no garment visible"), which is exactly what
  happened on the first live call, so the catalogue carries both.
- **SQLite** for try-ons, the ledger and looks — one file, easy to inspect, no service
  to run for a prototype.
- **Two renderers behind one interface** (`app/providers.py`): the live Clothsy provider
  and a local mock. The rest of the app does not know which one it is talking to, which
  is why the demo works before the API key arrives and why the tests never call the
  network.
- **60 pytest tests plus a real-HTTP smoke test** (14 checks) that walks the shopper
  journey against a running server.

## Challenges

- **Making the verdict checkable.** A "fit score" out of 100 would have looked smarter
  and meant less. The design that survived is the one where a size's number can be
  recalculated by hand from the brand's chart.
- **Stretch, without pretending.** A rib knit can sit at −4 cm ease; a linen dress
  cannot. The engine takes a per-garment stretch tolerance and treats negative ease
  below it as a hard violation — simple, and honest about being a rule.
- **Not lying in demo mode.** The temptation is a placeholder image that looks like a
  try-on. Instead the mock composite is watermarked in the pixels and labelled in the
  UI, and the health endpoint says `live: false`.
- **Keeping the credits.** With 100 credits for the whole competition, a demo that
  re-renders the same photo for each screenshot would burn them. The cache and the
  ledger were built for that, and they turned out to be the most demo-able engineering
  in the app.

## Accomplishments

- A complete shopper journey — measure, verdict, try-on, save, share, delete — with no
  dead ends.
- **Six live try-ons against the real Clothsy API**, each recorded in the ledger: 17.5 s,
  17.7 s, 18.0 s, 19.5 s, 19.7 s and 20.5 s, one credit each. One rejected photo came back
  as `PERSON_PHOTO_REJECTED` and cost nothing — that is the row the ledger shows in the
  video.
- Consent and deletion that are enforced in code, not just described in a policy.
- 60 tests, including an API client tested for the retry and idempotency behaviour the
  docs require, and a bug they caught (a retry losing its idempotency header).
- A demo that runs and is honest with no API key at all.

## What's next

- **Size availability per colour** and a "fits like" comparison between two garments,
  using the same ease table.
- **Brand dashboard:** aggregate which landmark is the deciding one for each garment —
  that is the number that tells a brand its size chart is off.
- **Return capture:** ask the shopper why a return happened, and show the prediction
  against the outcome. That is the only honest route to a real return model, and it
  should come after the measurement logic, not instead of it.

## Built with

`flask` · `jinja` · `python` · `pillow` · `sqlite` · `requests` · `clothsy-ai-tryon-api` · `pytest` · `css`

## Try it out

- **Demo:** no public host yet — the repository and the video are the testing access the
  rules allow ("a link or build"). `python3 tools/make_demo_assets.py && FLASK_APP=app
  python3 -m flask run` runs it in demo mode in under a minute; with `CLOTHSY_API_KEY` set
  it is live.
- **Repository:** https://github.com/jin010511/fitproof (MIT)
- **Video:** `TODO — YouTube URL after upload` (2:20, 1080p, English narration)
- **Login:** none needed; the app stores nothing that identifies a shopper.
- **Demo assets:** `app/static/demo/model*.png` are synthetic model photographs and
  `figure.png` is a synthetic figure — safe to use in the demo video and screenshots.

## Screenshots

`screenshots/` — see `screenshots/README.md` for the five captures and what each must
show (collection, fit verdict, try-on, saved look, credit ledger).

## Video (2:20, 1080p, English)

`fitproof-demo-1080p.mp4` — a screen recording of the running app, narrated. The shot list
and the exact narration are in `docs/video/narration.md`; the upload text is in
`YOUTUBE.md`. Every number spoken is visible on screen in that shot.

## Honest notes for the judge

- Every brand, garment and measurement chart is fictional; the logo-free illustrations
  are generated from the catalogue's own colour data, and the garment photographs are
  synthetic images generated for the prototype.
- The shopper photographs used in the video and the screenshots are synthetic images
  generated for the prototype. No real person's photo appears anywhere.
- The try-on images in demo mode are local composites and are labelled as such on the
  image. Live images come from the Clothsy API and carry its AI label.
- The return-risk label is a rule applied to the measurement comparison. The app never
  presents it as a prediction learned from return data.
