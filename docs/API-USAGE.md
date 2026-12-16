# How FitProof uses the Clothsy API

Everything here is what the code actually does, with the file it lives in, so the claim
can be checked against the source.

Sources read on 2026-12-11:

- API introduction: https://clothsyai.fabricvton.com/docs/api
- Upload: `/docs/api/endpoints/upload-image`
- Create try-on: `/docs/api/endpoints/create-try-on`
- Get try-on: `/docs/api/endpoints/get-try-on`
- Errors and limits: `/docs/api/errors`

## The four calls

| # | Call | When | Cost |
| --- | --- | --- | --- |
| 1 | `POST /api/v1/images` (shopper photo) | at the start of a try-on | free |
| 2 | `POST /api/v1/images` (garment) | same request | free |
| 3 | `POST /api/v1/tryons` | after both uploads | 1 credit only when it finishes |
| 4 | `GET /api/v1/tryons/{id}` | every 2.5 s until `success` or `failed` | free |

`app/providers.py` (`ClothsyProvider.render`) performs them in that order and then copies
`resultUrl` to `data/results/<tryon_id>.jpg`, because the URL expires after 24 hours.

## The details the docs ask for, and where they are implemented

| Requirement | Implementation |
| --- | --- |
| `Authorization: Bearer` on every call | `ClothsyClient._headers` |
| Key never in the browser | the key is read from the environment in `create_app`; no template or JavaScript receives it |
| `Idempotency-Key`, 8–128 chars, reused on retry | `create_tryon`; the key is passed into `_request`, which retries the same request object |
| `consent: true` required | `create_tryon` refuses (`CONSENT_REQUIRED`) before any HTTP call if consent is not exactly true; the route also refuses without the checkbox |
| JPEG/PNG, ≤ 4 MB | `images.prepare_photo` re-encodes and enforces the limit before upload |
| Resize ~1600 px | `images.MAX_SIDE = 1600` |
| Poll every 2–3 s | `poll_interval = 2.5` |
| Give up rather than poll forever | `poll_timeout = 180` raises `POLL_TIMEOUT` with a message the shopper can act on |
| Retry 429/500/502/503/network with backoff | `_request`, backoff 1, 2, 4 s, honouring `Retry-After` |
| Never retry 400/401/402/403/413/422 | `NON_RETRYABLE_CODES` overrides the status-based rule |
| Branch on `code`, not on the message | every error path reads `code`; the UI shows the code next to the message |
| Titles help placement | `title = "<garment name> · <brand> · size <size>"` (≤120 chars) |
| Attack surface: one key per account | one key, from the environment |

## Credits: 100 for the team, spent on purpose

Budget envelope for the demo and the video:

| Use | Try-ons |
| --- | --- |
| Development (mock mode, no credits) | 0 |
| First real runs per garment (6 garments × 2 sizes) | 12 |
| Screenshots and video takes | 20 |
| Judges testing the live demo | 60 |
| Reserve for retakes | 8 |
| **Total** | **100** |

Mechanisms, in `app/store.py` and `app/routes.py`:

- `cache_key = sha256(prepared_photo_hash : garment_id : size : provider)`; a hit returns
  the stored row and writes a `cache_hit` ledger row with 0 credits.
- `MAX_CREDITS` is checked before a live render; at 0 the app returns a 402 page that
  explains itself instead of letting the API reject the call.
- Failed try-ons are not charged by the API and the app records 0 credits with the
  failure code, so the ledger and the API agree.

## What the live runs changed (2026-12-16)

Everything above was written against the docs. The day the key arrived it was checked
against the service, and two things came back that the docs do not say:

- A flat synthetic **figure** (`app/static/demo/figure.png`, geometric shapes) is rejected
  with `PERSON_PHOTO_REJECTED — We couldn't see a face clearly`. A photograph of a person,
  full length and well lit, is accepted. The demo now ships synthetic model photographs
  (`app/static/demo/model*.png`), and the first rejection stays in the ledger as a row with
  0 credits — the proof that a failure is not charged.
- A flat garment **illustration** is not a product photo, so the catalogue carries both:
  `image` (the logo-free illustration, used by the storefront and the demo composite) and
  `photo` (the product photograph, uploaded to the API). `routes.py` → `_garment_for_api()`
  picks the photo and its content type.

Measured latency for a finished try-on: 17.5–20.5 s over six runs. Each one cost exactly
one credit and each one is a row on `/admin/credits`.

## What the app does not do

- No account, no shopper identity stored: the measurements live in the signed session
  cookie, and the only persistent reference to a person is a SHA-256 of the prepared
  photo, used for the cache.
- No third-party scripts, fonts or analytics on any page.
- No write to the Teamwork-style graph or any other service. The only outbound requests
  are the four Clothsy calls above and the result-image download.
