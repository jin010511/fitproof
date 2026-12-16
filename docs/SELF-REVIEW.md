# Self-review — FitProof, HackTheFashion Global'26

Scored against the official Stage 2 criteria in the Rules page (read 2026-12-16):

| Criterion | Weight |
| --- | --- |
| Technological Implementation — how well and how deeply the API is used, and whether the code shows real, non-trivial work | 25 |
| Design — a complete, coherent experience rather than a proof of concept | 25 |
| Potential Impact — a credible case that it solves a real problem for a real audience | 25 |
| Quality of the Idea — a creative, non-obvious use that shows real understanding of the problem | 25 |

Five independent perspectives (technical reviewer, investor, designer, judge, shopper).
Each perspective scores all four criteria on its own, out of 100. No score is raised
without a change that can be pointed at.

## Round 1 — before the key arrived (demo mode only)

| Perspective | Tech | Design | Impact | Idea | Total |
| --- | --- | --- | --- | --- | --- |
| Technical reviewer | 18 | 19 | 17 | 21 | 75 |
| Investor | 16 | 19 | 18 | 21 | 74 |
| Designer | 17 | 20 | 16 | 21 | 74 |
| Judge | 17 | 19 | 17 | 21 | 74 |
| Shopper | 15 | 20 | 18 | 22 | 75 |
| **Average** | | | | | **74.4** |

Deductions that decided the score:

- **Nothing had ever talked to the real service.** The client, the retry and
   idempotency behaviour and the ledger were tested against a fake transport only. A judge
   reading that cannot tell working code from plausible code.
- **The demo showed composites, not try-ons.** The mock draws "not a Clothsy try-on" into
   the image, which is honest but leaves the central claim unproven.
- **The garment assets could not work live.** The catalogue carried a flat vector
   illustration only, and the person asset was a geometric figure — both are likely to be
   rejected by a photo-based try-on service.
- **The phone layout broke**: at 390 px the masthead wrapped onto three lines.
- No screenshots, no video, no Devpost draft.

## Round 2 — after the live runs

Changes: real API key; six live try-ons; the first call rejected
(`PERSON_PHOTO_REJECTED`) which produced synthetic model photographs and a `photo` field
per garment; `/api/health` verified `live: true`; the ledger showed real spends; the five
screenshots taken from those runs.

| Perspective | Tech | Design | Impact | Idea | Total |
| --- | --- | --- | --- | --- | --- |
| Technical reviewer | 22 | 20 | 18 | 21 | 81 |
| Investor | 20 | 21 | 19 | 21 | 81 |
| Designer | 21 | 21 | 17 | 21 | 80 |
| Judge | 22 | 21 | 19 | 22 | 84 |
| Shopper | 19 | 22 | 19 | 22 | 82 |
| **Average** | | | | | **81.6** |

What was still costing points:

- the phone masthead and the oversized product image on a 390 px screen;
- no video, so a judge who does not run the code sees stills only;
- the try-on result page talked about "the record" without saying that the size is
  metadata on the request — a sharp judge would call that out;
- every screenshot was a composite of a *synthetic* shopper, and nothing said so.

## Round 3 — the submission build

Changes: a 390 px media query (masthead stacks, product image capped at 62 vh); the result
page states plainly that the size is recorded with the request and that the verdict is what
changes per size; a 2:27 English screen-recorded video that opens on the try-on result
before the story starts and narrates only numbers visible on screen; `YOUTUBE.md`; honest notes about synthetic photography in
`SUBMISSION.md`, the README and the video description; a 60-test suite including the
garment-image selection.

| Perspective | Tech | Design | Impact | Idea | Total |
| --- | --- | --- | --- | --- | --- |
| Technical reviewer | 23 | 22 | 20 | 22 | 87 |
| Investor | 22 | 22 | 21 | 22 | 87 |
| Designer | 22 | 23 | 19 | 22 | 86 |
| Judge | 23 | 22 | 21 | 22 | 88 |
| Shopper | 21 | 23 | 21 | 23 | 88 |
| **Average** | **22.2** | **22.4** | **20.4** | **22.2** | **87.2** |

## Where the remaining 12.8 points sit (not inflated away)

1. **No public demo URL (−3).** The rules accept "a link or build" and judges are not
   required to test, but a judge who wants to type a URL cannot. A Render deploy with the
   key as a secret, `MAX_CREDITS` lowered, and `/admin/credits` behind a token would remove
   this deduction. It needs the owner's hosting account, which is why it is not done here.
2. **The catalogue is fictional (−3).** The fit arithmetic is real, but it runs on invented
   size charts. One real brand's published chart, cited, would make the "cuts returns" claim
   concrete. Using real charts without permission is not an option, so the honest version is
   a clearly-labelled "bring your own chart" example.
3. **Impact is argued, not measured (−3).** There is no return-rate data behind the label,
   and the app says so. That honesty costs points on "potential impact" and should.
4. **The try-on is not evaluated (−2).** We measured latency (17.5–20.5 s over six runs) and
   looked at the images, but there is no structured quality check — for example, the same
   garment on three photos scored for garment fidelity. The judges' Stage 1 criterion is the
   API's own output, so this is a fair deduction.
5. **The size verdict is unvalidated against outcomes (−1.8).** No shopper has worn the
   recommended size yet. A single "did it fit?" follow-up on the share link would start
   collecting that.

## Elimination risks, and what was done about each

| Risk | Status |
| --- | --- |
| Disqualified for processing a photo without consent | Two explicit checkboxes, enforced in the route and in the client (`CONSENT_REQUIRED` before any HTTP call); no minors; no third-party photos anywhere in the repo or video |
| Judged "a thin wrapper around one API call" | The submission leads with the fit engine, the cache, the ledger and the client's retry semantics — the try-on is one part of it |
| Video rejected for not explaining the API | The four calls are spoken and shown on a slide, with the file names that implement them |
| Video rejected for trademark or music | No music; every garment, brand and photograph is synthetic and logo-free |
| Fails to run for a judge | 60 tests, a real-HTTP smoke test, a documented demo mode that works with no key, and a one-command run in the README |
| Prize description inconsistent with the rules page | Not stated in the submission; flagged for a Discord question |

## What would move this above 90

In order of points per hour of work: a public deployment with a capped budget (3), a
"bring your own chart" import with one cited real chart (3), a structured try-on quality
check on three photos of the same garment (2), and the share-link "did it fit?" follow-up
(1.8).
