# Prompt for Person 3: product, deploy and pitch

Paste everything below into your AI coding assistant, opened in the root of this repo.

---

You are working in the TariffProof repo during a hackathon. We have about 3 hours. Read
`README.md`, `SECURITY.md`, `docs/CHALLENGE.md`, `contract/schema.json`, `web/index.html`,
`web/app.js` and `pitch/submission.md` first.

**Product:** 6-digit HS customs codes for small sellers shipping low-value parcels into the EU,
each backed by cited precedent rulings. The demo runs on a stage computer from a hosted URL, so the
deployed web app IS the demo. I own the web app, the deployment and everything the judges read.

**My folders:** `web/`, `pitch/`, `docs/`, `render.yaml`. Do not edit `agent/`, `api/`, `core/`,
`contract/`, `shared/`. The web app talks to `/api/health`, `/api/classify`, `/api/batch` and
`/api/eval`; the response shape is in `contract/schema.json` and is frozen.

**Tasks, in this order:**

1. **Deploy now (by minute 20), in mock mode.** Any Python host works (Render with `render.yaml`,
   or similar). Build: `pip install -r requirements.txt`. Start:
   `uvicorn api.main:app --host 0.0.0.0 --port $PORT`. Environment: `TARIFFPROOF_MODE=mock`,
   `TRUST_PROXY=1`. Auto-deploy from `main`. Open the public URL in a private window on another
   device and click through all tabs. Post the URL to the team.
2. **Polish the three working tabs.** Single product (code, status, confidence, reasoning, cited
   rulings, clarifying question flow), catalogue (CSV upload, summary tiles, table, CSV export),
   benchmark (table from `/api/eval`). Make the "needs review" state impossible to miss. It must
   read well on a projector: large code, high contrast, no clutter.
3. **Confirm the EU rule.** Find the official European Commission / Council text on the customs
   duty for parcels under EUR 150 that applies from 1 July 2026. Confirm exactly what the EUR 3 is
   charged per (item, tariff subheading, parcel). Tell Person 2 if `DUTY_RULE_NOTE` or the formula
   in `api/main.py` needs to change, and use the confirmed wording in the pitch.
4. **Demo script.** Three single products (one confident, one that triggers a question, one that
   abstains) and one catalogue CSV in `web/sample.csv` with about 20 realistic rows. Write the
   90-second click path into `pitch/demo_script.md`. Rehearse it from the hosted URL.
5. **Submission texts.** Fill every field in `pitch/submission.md`. Benchmark numbers come only from
   `eval/results.json` (Person 1). Responsible design comes from `SECURITY.md`. Write the Nemotron
   bounty explanation with Person 2.
6. **Slides.** Problem and why now, product (one screenshot), proof (the benchmark table), business
   (who pays, price against incumbents such as Zonos at $0.05 per classification), responsible
   design, team and next steps. Put the link into `pitch/submission.md`.
7. **Go live.** When Person 2 says live mode works: set `NEBIUS_API_KEY` in the host's dashboard
   (never in the repo), set `TARIFFPROOF_MODE=live`, add Person 1's index build step to the build
   command, and re-test. If anything is shaky 20 minutes before the deadline, switch back to mock.

**Security rules for `web/` (non-negotiable):**
- No `innerHTML`, `insertAdjacentHTML` or `document.write`. Server data goes in with `textContent`.
- No inline scripts, no inline styles, no CDN or third-party scripts or fonts: the CSP blocks them.
- No analytics, no cookies, no local storage of user input.
- Every exported CSV cell goes through `csvSafe()`.
- Do not claim "EU-hosted" or "zero data retention" unless the team has confirmed it for our setup.
- Do not present mock answers as real: the MOCK DATA badge stays visible in mock mode.

**Working rules:** before every push `pytest -q` green, then `git pull --rebase`, then push to
`main`. Never commit a key.

Start with task 1 now. Keep me updated in one line per finished task.
