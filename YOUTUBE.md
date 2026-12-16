# YouTube upload — FitProof demo video

Upload `fitproof-demo-1080p.mp4` (1920×1080, 2:27, English narration, no music, no
third-party logos). Set it **Public** (unlisted does not satisfy the Devpost rule, which
asks for a public video on YouTube or Vimeo).

## Title (English)

```
FitProof — a virtual try-on that also tells you whether the size fits
```

## Description (copy as is)

```
FitProof pairs a real AI virtual try-on with a size verdict worked out from the brand's own measurement chart, so an online shopper can see the garment and check the fit at the same time.

Built for HackTheFashion Global '26, Try-On Commerce track.

How it works
- You enter your measurements (chest, waist, hip, inseam, height) and how you like clothes to sit.
- FitProof computes the ease at every landmark for every size in the range, recommends a size, and shows the arithmetic so the answer can be checked by hand.
- The try-on runs on your own photo through the Clothsy AI try-on API, and the result sits next to the verdict for the size you tried.

How the Clothsy AI API is used (four calls, app/clothsy.py):
1. POST /api/v1/images — the shopper photo, re-encoded to JPEG first, which strips EXIF and location data, max 1600 px
2. POST /api/v1/images — the garment product photo
3. POST /api/v1/tryons — consent:true plus an Idempotency-Key that is reused on every retry, so a retry can never be charged twice
4. GET /api/v1/tryons/{id} — polled every 2.5 s, giving up after 180 s, and the result is copied to local storage because its URL expires in 24 hours

Engineering notes
- Content-hash cache: the same photo, garment and size is served from disk and costs no credit.
- Hard budget cap, and a ledger that records every spend, cache hit, failure and deletion — nothing on screen is estimated.
- 60 pytest tests plus a real-HTTP smoke test (14 checks).
- No account and no third-party scripts; the photo is not kept after the request, and a delete button removes the result.

Repository: https://github.com/jin010511/fitproof (MIT)
Screenshots: in the repository under screenshots/

Honest notes
- Every brand, garment and measurement chart is fictional.
- The shopper and garment photographs are synthetic images generated for this prototype; no real person's photo is used.
- The try-on images are produced by the Clothsy AI try-on API and carry its AI label. In demo mode (no API key) the app draws "not a Clothsy try-on" into the image instead of pretending.
- The return-risk label is a rule applied to the measurement comparison, not a model trained on return data.

Chapters
0:00 The result, first
0:09 The problem
0:28 Measurements to a size verdict
0:52 The try-on, with consent
1:08 The result and the fit verdict
1:25 Saved look and share link
1:39 The credit ledger
1:59 The four API calls
2:23 Closing
```

## Tags / category

- Category: Science & Technology
- Tags: `virtual try-on`, `fashion tech`, `Clothsy AI`, `hackathon`, `fit`, `Flask`
- Visibility: Public · Not made for kids · No age restriction

## After uploading

1. Copy the watch URL (`https://youtu.be/XXXXXXXXXXX`).
2. Paste it into `SUBMISSION.md` → **Try it out → Video**, and into the Devpost form's
   **Video demo URL** field.
3. Check the video plays while signed out (private or unlisted fails the rule).
