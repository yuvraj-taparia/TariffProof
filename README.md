# TariffProof

6-digit customs codes for small sellers shipping low-value parcels into the EU, each one backed
by cited precedent rulings. An agent on NVIDIA Nemotron (served by Nebius Token Factory) searches
real customs rulings, asks when material or use is missing, and abstains instead of guessing.

**Status.** The app runs end to end in `mock` mode with canned answers. The live Nemotron agent
is implemented and passes its tests against a scripted fake model, but has **not been run against
the real Nebius API yet**: with a key, run `python -m agent.check_live` first. The real ruling
index and the benchmark are still placeholders (Person 1).

## Start in 60 seconds

```bash
python -m venv .venv && .venv/Scripts/activate      # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pytest -q                                            # must be green before every push
uvicorn api.main:app --reload                        # http://127.0.0.1:8000
```

No API key is needed in mock mode. For live mode copy `.env.example` to `.env`, fill in
`NEBIUS_API_KEY`, set `TARIFFPROOF_MODE=live` and export the variables in your shell.

## Who owns what

| Person | Folders | Prompt to paste into your AI coding assistant |
|---|---|---|
| 1. Data and proof | `core/`, `eval/` | [prompts/person1_data_and_proof.md](prompts/person1_data_and_proof.md) |
| 2. Agent and backend | `agent/`, `api/` | [prompts/person2_agent_and_backend.md](prompts/person2_agent_and_backend.md) |
| 3. Product, deploy, pitch | `web/`, `pitch/`, `docs/`, `render.yaml` | [prompts/person3_product_and_pitch.md](prompts/person3_product_and_pitch.md) |

Frozen, change only with all three agreeing: `contract/`, `shared/`, `tests/test_security.py`
(adding tests is always fine).

## How three people work at once

- Everyone pushes straight to `main` and edits **only their own folders**. No pull requests today.
- `git pull --rebase` before every push. Run `pytest -q` before every push.
- The contract is `contract/schema.json`. The API, the web app and the benchmark all speak it.
- Nobody waits: the agent runs against mock rulings until the real index exists, and the web app
  runs against mock answers until the real agent exists.
- Secrets live in environment variables only. Never in the repo, never in chat.

## Sync points

| Time | Checkpoint |
|---|---|
| 0:20 | Mock app is deployed on a public URL. Model IDs confirmed with `GET /v1/models`. |
| 0:45 | **Go/no-go**: 50-item smoke test of open model + retrieval (Person 1). |
| 1:30 | Live agent wired to the real index. Full benchmark running. |
| 2:15 | Feature freeze. Benchmark numbers on the Benchmark tab. |
| 2:45 | Submission texts and slides done. Demo rehearsed from the hosted URL. |

## API

| Route | Purpose |
|---|---|
| `GET /api/health` | `{status, mode, index}` |
| `POST /api/classify` | `{description, answers?}` -> ClassifyResponse (see `contract/schema.json`) |
| `POST /api/batch` | `{items: [{sku?, description}]}` (max 200) -> results + parcel duty estimate |
| `POST /api/classify-photo` | `{image: data URL (JPEG/PNG/WebP, max 350 KB)}` -> `{description, result}`: Super VL describes the photo, then the normal agent |
| `GET /api/eval` | contents of `eval/results.json` |
| `GET /api/auth-config` | public login settings `{enabled, required, url, key}` (publishable key only) |
| `GET /api/me` | `{signed_in, email?, provider?}` for the `Authorization: Bearer` token |

## Login (Google + email/password)

Supabase Auth handles accounts and passwords; this server never sees a password. The browser
talks to Supabase directly (`web/auth.js`, no SDK) and sends the access token to our API, which
verifies it against the project's public JWKS keys (`api/auth.py`). Set `SUPABASE_URL`,
`SUPABASE_PUBLISHABLE_KEY` and `AUTH_REQUIRED` (see `.env.example`). One-time setup in the dashboards:

1. **Google Cloud Console** -> APIs & Services -> Credentials -> OAuth client ID (Web). Authorized
   redirect URI: `https://kljxfrdjpgqjvipignql.supabase.co/auth/v1/callback`.
2. **Supabase** -> Authentication -> Providers -> Google: paste client ID + secret, enable.
3. **Supabase** -> Authentication -> URL Configuration: add `http://localhost:8000` and the Render
   URL as Site URL / redirect URLs, or Google sign-in fails on the way back.
4. For the demo, consider turning off "Confirm email" so judges can sign up instantly.

## Security

See [SECURITY.md](SECURITY.md). Short version: every input is size-limited, validated and
stripped of invisible characters; the model's output is never trusted (invented citations are
dropped, weak answers become abstentions); strict CSP; rate limits; a hard spend cap on the API key.

## Layout

```
contract/   response schema + example answers + mock rulings   (frozen)
shared/     text sanitising used everywhere                     (frozen)
core/       ruling search, index build, benchmark               (Person 1)
agent/      Nemotron agent, guardrails, LLM client              (Person 2)
api/        FastAPI app + HTTP security                         (Person 2)
web/        static web app, no build step                       (Person 3)
eval/       results.json = the proof link                       (Person 1)
pitch/      submission texts                                    (Person 3)
prompts/    one prompt per person
tests/      security + contract tests
```
