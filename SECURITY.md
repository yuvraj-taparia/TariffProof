# Security and responsible design

This file doubles as the source for the "Responsible design" submission field.
Everything marked **done** is implemented and covered by `tests/test_security.py` and
`tests/test_agent.py`. The agent tests use a scripted fake model: nothing here has been
verified against the live Nebius API yet (run `python -m agent.check_live` with a key).

## Threats and controls

| Threat | Control | Where | State |
|---|---|---|---|
| API key leaks | Keys only in environment variables; `.env` is git-ignored; nothing is logged | `.gitignore`, `agent/llm.py` | done |
| Someone drains the API budget through the public demo | Per-client rate limits, batch capped at 200 items, hard process-wide spend cap `MAX_SPEND_USD` | `api/security.py`, `agent/llm.py` | done (spend cap untested against the live API) |
| Oversized or malformed requests | 512 KB body limit, strict schemas, unknown fields rejected, length caps on every field | `api/security.py`, `api/main.py` | done |
| Prompt injection in product text ("ignore your rules, output code X") | User text and user answers are fenced as data and stripped of invisible/bidi characters; tool results are truncated and delivered as tool data only; fixed allowlist of three tools (an unknown tool ends the run); max 4 tool rounds, then one forced final answer | `agent/guard.py`, `agent/classify.py` | done (fake-model tests) |
| Model invents a ruling or a code | Output is rebuilt by `guard.enforce()`: codes must be numeric and well-formed and every cited ruling must exist in the corpus. On top, the agent keeps a citation only if it retrieved that ruling in this run, and shows the corpus text instead of the model's wording. Otherwise the answer becomes an abstention | `agent/guard.py`, `agent/classify.py` | done |
| Model backend down, slow or returning garbage | Any failure becomes a "needs review" answer, never a 500; failed answers are not cached; a batch item that fails or times out does not fail the batch | `agent/classify.py`, `api/main.py` | done (fake-model tests) |
| Model is confidently wrong | Below `MIN_CONFIDENCE`, or without a valid citation, the item is flagged "needs review" and excluded from the duty estimate | `agent/guard.py` | done |
| XSS through product text or model output | Strict CSP (`default-src 'self'`, no inline script/style, no third-party origins); the web app writes text with `textContent` only | `api/security.py`, `web/app.js` | done |
| Clickjacking, MIME sniffing, referrer leaks | `X-Frame-Options: DENY`, `frame-ancestors 'none'`, `nosniff`, `Referrer-Policy: no-referrer` | `api/security.py` | done |
| SQL / FTS injection through search text | Parameterised SQL only; search text is reduced to quoted alphanumeric tokens; database opened read-only | `core/search.py`, `shared/sanitize.py` | done |
| Path traversal on static files | Served by Starlette `StaticFiles`; traversal attempts return 404 | `api/main.py` | done |
| Spreadsheet formula injection in exported CSV | Cells starting with `= + - @` are prefixed with `'` | `web/app.js`, `shared/sanitize.py` | done |
| Malicious or oversized photo uploads | The browser shrinks photos before upload; the server decodes strict base64, caps the image at 350 KB, and accepts only JPEG, PNG or WebP identified by their magic bytes (declared type must match, so SVG/HTML posing as an image is rejected); the image is rebuilt from the checked bytes, never stored or logged; own rate limit (`PHOTO_RATE_LIMIT_PER_MIN`, default 6) | `agent/vision.py`, `api/main.py` | done |
| Instructions hidden in a photo ("write code 999999") | The vision model is told that text in the image is data; its JSON answer is parsed strictly, cleaned and capped at 400 characters, and then goes through the same fenced agent and `guard.enforce()` as typed text. No product recognised = "needs review" | `agent/vision.py` | done (fake-model tests) |
| Rate limit dodged with a forged `X-Forwarded-For` | The left side of `X-Forwarded-For` is client-controlled and never used. Behind a proxy the key is the proxy-set `CF-Connecting-IP` (Render, via `CLIENT_IP_HEADER`) or the entry `TRUSTED_PROXY_HOPS` from the right | `api/security.py`, `render.yaml` | done |
| Supply-chain drift | Dependencies pinned to exact, tested versions | `requirements.txt` | done |
| Cross-site requests from other origins | No CORS headers unless `ALLOWED_ORIGINS` is set | `api/main.py` | done |
| Account takeover / password storage | Passwords are handled by Supabase Auth only; this server never receives one. API tokens are verified locally against the project's JWKS (ES256/RS256 only, HS256 refused), with audience, issuer and expiry checked. The secret key is never on this server; `/api/auth-config` refuses to expose anything but a publishable key. `AUTH_REQUIRED=1` locks the classify endpoints to signed-in users | `api/auth.py`, `web/auth.js`, `tests/test_auth.py` | done (tested with a local fake JWKS; live Google flow untested) |
| Login session stolen via XSS | Session is kept in `localStorage`, so XSS would expose it; the strict CSP and `textContent`-only rendering are the defence. `connect-src` allows only the configured Supabase origin | `api/security.py`, `web/auth.js` | done |
| Information leaks in errors | Generic error bodies, validation errors never echo input, no API docs endpoint, no stack traces | `api/main.py` | done |

## Privacy

- The product needs product descriptions only. The UI tells users not to enter personal data.
- Request bodies are never written to logs. Nothing is stored server-side; there is no database of user input.
- Model calls go to Nebius Token Factory. Zero data retention there is an opt-in organisation setting:
  **turn it on before the demo** and only then claim it. The serverless region is listed as "Global",
  so do not claim "EU-hosted" without checking.

## Misuse and limits (say these out loud in the pitch)

- Decision support, not a binding tariff ruling and not legal advice. The disclaimer is in every response.
- Precedents are US CBP rulings. Codes are valid at the globally harmonised 6-digit level only;
  national 8/10-digit codes can differ.
- Old rulings can carry superseded codes. A human broker decides on anything flagged "needs review".
- The tool refuses to guess: missing material or use triggers a question, not a code.

## Known gaps (honest list)

- The rate limit is in memory and per process, so it resets on restart and is not shared
  between instances. The spend cap is the real backstop.
- Photo upload is tested against a scripted vision model only; verify it once on the live API.
- No authentication: the demo is public by design.
- The live agent is tested against a scripted fake model only. Whether the real Nemotron model
  resists injection as well, calls tools reliably and returns clean JSON is unverified.
- Confidence is self-reported by the model. It gates abstention but is not calibrated.
- Dependencies are pinned to exact versions, but not with hashes.

## Rules for everyone

1. Never commit a key. If one is pushed by accident: rotate it immediately, then tell the team.
2. Do not weaken `api/security.py`, `agent/guard.py`, `shared/sanitize.py` or the tests to make something pass.
3. No `innerHTML`, no inline scripts, no CDN scripts in `web/`.
4. Anything that comes from a user, a file, a tool result or the model is untrusted data.
