# What only you can do (HackTheFashion Global'26)

Deadline: **2027-01-01 07:00 KST** (Dec 31, 22:00 UTC). The code, tests, demo assets
and submission text are done; the items below need your Devpost account, your Google
form, your API key, your face or your browser.

Suggested order, with the API-key waiting time in mind.

| # | Task | When | Time |
| --- | --- | --- | --- |
| 1 | Join the hackathon on Devpost (student) | today | 2 min |
| 2 | Request the Clothsy API key via the Google form | today — it takes 24–96 h | 5 min |
| 3 | Run the app locally in demo mode and click through it | today | 15 min |
| 4 | When the key arrives: set it, run 2–3 live try-ons, check the ledger | day the key lands | 20 min |
| 5 | Deploy publicly (Render + disk) or prepare the local build for testing access | same day | 40 min |
| 6 | Take the five screenshots | after 4 | 10 min |
| 7 | Record the 1–3 minute video and upload it public on YouTube | after 5 | 60 min |
| 8 | Fill the Devpost form and submit | 2 days before the deadline | 20 min |

## 1. Join

https://hackthefashion-global-26.devpost.com/ → **Join Hackathon**. You are a student,
which is the eligibility condition; the rules exclude companies, not students.

## 2. API key

Form: https://forms.gle/2vWGy3oZnfDJRQwv8

- One team, one key, **100 try-ons**, delivered by email within 24–96 hours.
- The key is a bearer secret: never commit it, never put it in the browser.
- If it ever lands in a commit, ask the organisers for a new key and remove it from
  history before submitting.

Where it goes:

```bash
export CLOTHSY_API_KEY="clothsy_live_..."
```

Nothing else changes. `GET /api/health` will report `"live": true`.

## 3. Demo mode first

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 tools/make_demo_assets.py
FLASK_APP=app python3 -m flask run --port 5055
python3 -m pytest tests -q               # expect 58 passed
PYTHONPATH=. python3 tools/smoke_test.py # expect 14 PASS
```

Walk the journey: a garment → measurements → verdict → upload
`app/static/demo/figure.png` → try-on → save look → ledger. Demo composites are
watermarked; that is intended.

## 4. First live try-ons (this is the moment of truth)

Two things are unverified until you do this, because they need the real service:

1. **Does Clothsy accept the garment illustrations?** The API expects a product photo;
   a flat vector illustration may come back as `GARMENT_REJECTED`. If it does, photograph
   two or three real garments flat on a plain background and point the catalogue's
   `image` field at those photos. Afterwards the demo uses real garments — which is
   better for the video anyway.
2. **How long does a try-on take here?** The docs say most finish under 30 s. Note the
   actual latency on `/admin/credits`; it is one of the judging criteria.

Watch the ledger after each run: a live success writes one row with 1 credit, a failure
writes a row with 0 and the error code.

## 5. Deploy or hand over a build

See `docs/DEPLOY.md`. Judges need "testing access: a link or build, plus login details
if private". There is no login, so a public URL is the whole answer.

If you would rather not deploy, a recorded local demo plus the repository is weaker but
allowed; the rules say "a link or build". A Render web service with a 1 GB disk takes
about 15 minutes.

## 6. Screenshots

`screenshots/README.md` lists the five captures and what each must show. Take them from
the running app, not from a mockup.

## 7. Video

`docs/DEMO-SCRIPT.md` has the shot list and timings. Must:

- be 1–3 minutes and public on YouTube (Vimeo accepted);
- explain **how the Clothsy API is used** — the four calls;
- show the app running on the device it was built for (a browser is fine);
- contain no third-party trademarks or copyrighted music. The demo garments are
  fictional and logo-free, so this is already satisfied.

## 8. Submit

Use `SUBMISSION.md`. Fields: name, one line, track (**Try-On Commerce**), video URL,
repository URL, demo URL, screenshots, built-with tags, and the long description
sections. If the repository is private, share it with **hackthefashion@fabricvton.com**.

## One thing worth asking the organisers

The Devpost page lists prizes as $2,500 / $2,000 / $500 ($5,000 total) while the Rules
page's prize table lists $5,000 / $3,000 / $2,000 ($10,000 total). The submission does not
state an amount, so this does not block anything — but it is worth a Discord question
before the deadline, because the answer changes how the two prizes below first place are
described.

## What to send back

- The public demo URL (or "local only").
- Confirmation of how many live try-ons worked, with the latency the ledger recorded.
- Whether the garment illustrations were accepted, or you replaced them with photos.
- The video URL.
- Any error code the app showed, so the handling can be tightened.
