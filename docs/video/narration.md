# Narration — FitProof demo video (English, 1–3 minutes)

The video is a screen recording of the running app, narrated with these lines. Every
number spoken here was measured on the run that is on screen; nothing is estimated.

| # | On screen | Line |
| --- | --- | --- |
| 0 | Result page (teaser) | This is a shopper's own photo in a shirt she has not bought, with the size verdict beside it. Here is how it works. |
| 1 | Collection page | Online, two things decide whether you buy a garment: how it will look on you, and whether it will fit. Every shop answers the first with a picture, and the second with a size chart you have to interpret. FitProof puts both in one place, and shows its working. |
| 2 | Garment page, measurements, verdict | This is the oxford shirt. I put in two measurements, chest ninety-eight and waist eighty-two, and the fit I like. It recommends size S and shows why: ten centimetres of ease at the chest, twenty-two at the waist. The same arithmetic runs for every size, so the size up is a decision I can check instead of trust. |
| 3 | Photo upload and consent | Then the try-on. My photo is re-encoded before it leaves the server, which strips the metadata, location included. The button will not work without an adult confirmation and explicit consent. |
| 4 | Result page | That image comes from the Clothsy AI try-on API: one credit, and about twenty seconds on this run, as the record on the page says. Beside it, the fit verdict for the size I tried, worked out from the brand's own chart. |
| 5 | Saved look, share link | Save the look, and the share link carries the size and the verdict, never my measurements. If I want a second opinion I try the next size up; that is a second credit, and the ledger records both. |
| 6 | Credit ledger | This ledger keeps the demo honest. One row for every finished try-on, with the time it took, and one row for the photo the service rejected, at zero credits. Ninety-five of the hundred credits are still here, and at zero the app stops instead of overspending. |
| 7 | How the API is used (four calls) | Underneath there are four calls. Upload the shopper photo. Upload the garment photo. Create the try-on with an idempotency key and consent. Then poll until it finishes, and copy the result into our own storage because the result URL expires in a day. Retries reuse the idempotency key, so a network hiccup can never be charged twice. |
| 8 | Collection page | FitProof. See it on you, know it fits. |

## Honest notes

- The shopper photo and the garment photos are synthetic images generated for this
  prototype; no real person's photo is used.
- The only numbers spoken are the ones visible on screen in that shot.
- The return-risk label is described nowhere as a prediction model.

## How the video is built

1. `tools/record_demo_video.py` drives the running app in a headless browser at
   1920×1080, records it, and writes `marks.json` (the second each line should start).
2. The narration is generated once per line (an English voice), and the recorder holds
   each scene for the length of its line, so speech and screen cannot drift apart.
3. `tools/assemble_demo_video.py` cuts the ~20 s live try-on wait out of the recording
   (the browser sits on the previous frame for all of it), shifts the later marks by the
   same amount, lays the lines at their marks, and encodes one H.264/AAC mp4.
4. A 7 s teaser of the result page is prepended afterwards
   (`--prepend-from … --prepend-start 62.6 --prepend-length 7.2 --prepend-audio …`), so
   the first seconds show what the app produces; the body's audio shifts by the teaser
   length.

Re-recording costs nothing as long as the size being tried is already in the cache; a
new photo or size spends one credit.
