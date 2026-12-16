# Demo video shot list (1–3 minutes)

> The video is made: `fitproof-demo-1080p.mp4`, 2:27, 1080p, English narration. The
> narration actually spoken is in `docs/video/narration.md`, with the timings, and the
> upload text is in `YOUTUBE.md`. This file is the plan it was made from; keep it for the
> next recording.

The rules cap the video at 1–3 minutes and say judges may not watch past 3:00. Plan for
2:30 so nothing important lands after the cut.

| Time | On screen | Say |
| --- | --- | --- |
| 0:00–0:15 | Collection page | "Online, you can't tell two things: how it looks on you, and whether it fits. FitProof answers both. Here's a linen dress and a shopper's measurements." |
| 0:15–0:40 | Garment page, measurements entered, verdict appears | "Chest 98, waist 82, hip 100, and a regular fit. It recommends M — chest ease 6 cm, waist 6, hip 12. Here's every size's ease, so I can see why L is too roomy and S is too close." |
| 0:40–1:05 | Upload photo, consent checkboxes, run try-on | "The try-on runs on my photo. The photo is re-encoded first, which strips the metadata, and it needs my explicit consent — the button doesn't work without it." |
| 1:05–1:30 | Result page with try-on image and the fit block | "That's the Clothsy AI try-on — one credit. Next to it, the verdict for the size I tried. If I want to compare, I try a size up; that's a second credit, and the ledger shows both." |
| 1:30–1:50 | Save look, share link | "Save it and I get a share link that carries the size and the verdict — not my measurements." |
| 1:50–2:10 | `/admin/credits` | "Every try-on, every cache hit, every error is a row. The same photo and size twice is served from the cache and costs nothing. The app refuses to start a try-on past the 100-credit budget." |
| 2:10–2:25 | Terminal: the four API calls in the log, or `docs/API-USAGE.md` | "Four calls: upload the photo, upload the garment, create the try-on with an idempotency key, poll until it finishes. Retries reuse the key, so a retry can never be charged twice." |
| 2:25–2:30 | Collection page | "FitProof. See it on you, know it fits." |

## Before recording

1. Decide live or demo mode. Live is stronger for the "tryon result" criterion — the
   judges are the API vendor. Use live for the try-on segment and keep a demo-mode
   fallback in case the key is exhausted or a try-on fails during recording.
2. Use `app/static/demo/figure.png` or your own photo. Never anyone else's.
3. Run one live try-on beforehand so the timing is known (most results are under 30 s;
   cut the wait in the edit).
4. Pre-fill the measurements so the verdict appears in one click.
5. Record at 1080p; the pages are designed for it.

## What must be visible

- [ ] The measurements going in and the verdict coming out.
- [ ] The per-size table with real numbers.
- [ ] The consent checkboxes and the fact that the try-on will not run without them.
- [ ] The try-on image on screen.
- [ ] How the API is used (the four calls, said out loud or shown).
- [ ] The credit ledger, because it proves the credits were not wasted.

## What not to claim

- No accuracy percentages and no latency numbers that were not measured on screen.
- Do not call the demo composite a real try-on; if you show demo mode, say so.
- Do not describe the return-risk label as a prediction model.
