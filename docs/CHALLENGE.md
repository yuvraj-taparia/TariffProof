# Hackathon brief (condensed)

**Future Founders: from open model to real product.** Build a working AI product for a clearly
defined customer using at least one approved open-weight model served through Nebius Token Factory.
Show a measurable advantage from the model choice (quality, speed, cost, control or adaptability)
against a reasonable baseline. It should be something someone would pay for.

**NVIDIA side challenge (optional):** an agent where Nemotron does the real work, plus a short
written explanation of what it does, why it matters and how we push it.

## Judging

| Criterion | Weight |
|---|---|
| Product and user value | 25% |
| Problem and company potential | 20% |
| Measurable model advantage | 20% |
| Technical execution and Token Factory use | 20% |
| Demo clarity | 10% |
| Responsible design | 5% |

## Submission (closes 15:00)

- Live product link (hosted URL)
- What you built and the problem it solves
- Models and Token Factory use
- Measurable model advantage (text + proof link)
- Responsible design
- Pitch slides (link)
- Nemotron explanation (optional, bounty only)

The live demo runs on the stage computer in a browser from the hosted link. Nothing installed, no own laptop.

## From the event dashboard (BuilderBase, read on the day)

- Event: Accel AI Innovate: Berlin, "Future Founders" hackathon, Factory Berlin Mitte, 2 December.
- Submissions close **15:00 GMT+1**. Seven fields; five are required. "Responsible design" and
  "NVIDIA Nemotron bounty" are marked optional. Submit unlocks once the five required are filled.
  Everything saves as you go and can be replaced until 15:00.
- Scoring: six criteria, each scored 1 to 5, weights as above.
- **Pitch slides field:** "This is a pitch, not just a demo." It needs a public link to the slides.
  Only the top 8 pitch. The link is opened on the stage computer: test it in an incognito window.
  **Cover all six judging criteria: a criterion you skip scores zero.** 5 minutes including the
  live demo. If the product needs a login, have a demo account ready.
- Teams: up to 5 people.
- Resources page: builder packs (PDF) from Nebius, Vercel, n8n, Tavily, Aiven and Stripe, plus
  personal credit codes for Supabase ($25), Claude API ($100) and OpenAI API ($50). The Nebius
  pack is where the Token Factory access is described. The OpenAI or Claude credits can pay for
  the closed-model baseline in the benchmark.
- Help: "Ask a mentor" on the dashboard for API-key problems.

## Nebius builder pack (read on the day)

- **$100 in Token Factory credits per builder**, each with their own unique code.
- Redeem: open nebius.com/promo-code (or scan the QR code in the pack), fill in the short form
  with the activation code printed in the pack, and the promo code arrives by email. Usually
  2 to 5 minutes, but "at peak times the email can take hours": **every team member should
  claim now.** Then follow the email to add the credits to a Token Factory account and create
  an API key there. The key goes into the host's environment variables, never into the repo.
- **Recommended models:** DeepSeek V4.1 Flash 1017, Kimi K3.1 Pro (reasoning and tool calls),
  Inkling 2 Small (screenshots and photos), Nemotron 3.5 Super VL.
- Consequence for us: Nemotron 3.5 Super VL is the safe Nemotron choice for the bounty and is
  our escalation model. Our cheap default (Nemotron 3.5 Lightning) is not on the recommended
  list, so confirm with a mentor that it is approved before the cost story relies on it.
- Unclaimed codes are blocked on 15 December 2026.

## Hosting (the "live product link")

No own domain is needed: a hosting service gives the app a public HTTPS URL.
The app is one Python web service (FastAPI serves the API and the static web app).

- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn api.main:app --host 0.0.0.0 --port $PORT`
- Environment: `TARIFFPROOF_MODE=mock` (later `live`), `TRUST_PROXY=1`, and `NEBIUS_API_KEY`
  set in the host's dashboard only.
- `render.yaml` in the repo root describes exactly this for Render (New > Blueprint > pick the repo).
- Free tiers usually sleep when idle: open the URL a few minutes before the pitch to wake it.

## Open questions to ask the organisers

- Is there a list of approved models, and are the Nemotron models on it? (Check the Nebius pack first.)
- Any rules on closed models as a baseline or on pre-existing code?
