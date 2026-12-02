# Submission texts (owner: Person 3)

Ready to paste into the seven BuilderBase fields. Anything in `[[double brackets]]` must be
replaced with a measured value or removed before submitting. Benchmark numbers come from
`eval/results.json` only. Do not write a number we did not measure.

A criterion that is skipped scores zero, so fill "Responsible design" even though the form
marks it optional.

---

## 1. Live product link

https://tariffproof.onrender.com

## 2. What did you build, and what problem does it solve?

TariffProof gives small cross-border sellers the customs code for every product they ship into
the EU, together with the evidence for it.

The problem is new and acute. Since 1 July 2026 the EU charges a EUR 3 customs duty per item on
e-commerce consignments up to EUR 150 (Council Regulation (EU) 2026/382). An "item" is a distinct
tariff classification, not a unit or a parcel: five T-shirts cost EUR 3, T-shirts plus a watch
cost EUR 6. The customs declaration needs a 6-digit code for each item, so the code now decides
the bill. A seller with 2,000 products has 2,000 codes to get right. The options today are a
customs broker by the hour or classification tools sold in plans of hundreds of dollars a month.

With TariffProof the seller pastes a product description or uploads the whole catalogue as a CSV.
An agent searches real precedent customs rulings, reads the relevant ones and returns the 6-digit
HS code with a confidence score and the rulings it rests on, in their original wording. If
material or intended use is missing it asks one clarifying question, as a broker would. If it is
still unsure it says "needs review" and keeps the item out of the duty estimate. For a catalogue
it shows how many items were cleared, how many need a human, and the estimated EU duty.

Our user is the owner or operations lead of a small online shop or a 3PL. What they get is a
defensible code per product in seconds, and a clear list of the few items worth a broker's time.

## 3. Models and Token Factory use

All model calls go to Nebius Token Factory through its OpenAI-compatible API, from our backend
only. The key never reaches the browser.

- Agent model: `[[exact MODEL_FAST id confirmed by python -m agent.check_live]]` (NVIDIA Nemotron).
  It runs a tool-calling loop with three tools: `search_rulings` (full-text search over the
  rulings corpus), `get_ruling` (read one ruling) and `ask_user` (one clarifying question).
  At most four tool rounds, then a forced final answer as structured JSON.
- Escalation model: `[[exact MODEL_STRONG id]]` (NVIDIA Nemotron 3.5 Super VL). Used only when
  the first answer does not clear our guardrail, so most requests stay on the cheaper model.
- Retrieval: a SQLite FTS5 index over 18,006 US CBP customs rulings (open data, Apache-2.0
  dataset), built into the service. The model never answers from memory alone: without a
  retrieved ruling there is no cleared answer.
- Token Factory features used: function calling, structured output, per-call token usage (we
  compute and show cost per answer), two model tiers behind one endpoint.
- Typical request: `[[measured tokens in / out, calls per classification, cost, latency]]`.

## 4. Measurable model advantage

`[[One-sentence headline taken from eval/results.json. Template, to be used only if the numbers
support it: "On N held-out customs rulings with identical retrieval, Nemotron reaches X% 6-digit
accuracy against Y% for <closed model>, within the confidence interval, at Z times lower cost
per 1,000 classifications."]]`

Measured so far (2 December, no model involved): search alone, returning the code of the
best-matching precedent, is right at 6 digits for 54.0% of 400 held-out rulings (95% interval
49.0 to 59.0), and the correct 6-digit code is among the top five precedents in 69.25% of cases.
That is the floor the agent starts from and the ceiling it can reach by choosing among five
precedents. `[[Add the model arms here once they have run. If they have not run by the deadline,
say so plainly: "model arms pending" is better than an unmeasured claim.]]`

Method. We hold out the dataset's test and validation rulings (400 in total) and index only the
training split (18,006 rulings), with 247 near-duplicates of held-out questions removed. Every model gets the same
retrieved precedents, so the comparison isolates the model. We report 6-digit exact match with a
bootstrap 95% interval, the share of items the agent clears and its accuracy on that share, cost
per 1,000 classifications from real token usage, and latency. A retrieval-only arm with no model
shows how much the model adds on top of search.

Baseline: `[[closed model name]]`, zero-shot and with the same retrieval.

What we do not claim: a published paper (ATLAS, arXiv 2509.18400) reports a fine-tuned open model
beating closed frontier models on this task. We did not fine-tune today and do not quote its
numbers as ours.

Proof link: https://github.com/yuvraj-taparia/TariffProof/blob/main/eval/results.json
(method: `eval/README.md`, code: `core/eval.py`; the same numbers render live at
https://tariffproof.onrender.com/slides.html#5)

## 5. Responsible design

A wrong customs code costs a seller money, so the product is built to be wrong safely.

- It abstains. Below a confidence threshold, or without a valid precedent, the answer is "needs
  review" and the item is excluded from the duty estimate. A human broker decides those.
- It cannot invent evidence. A ruling is shown only if the agent actually retrieved it in that
  run, and we display the corpus text instead of the model's wording. Malformed or made-up codes
  are rejected before they reach the user.
- Product text is treated as data. Input is fenced and stripped of hidden characters, the agent
  has a fixed allowlist of three tools and a hard step limit, and prompt-injection cases are part
  of the automated test suite (119 tests).
- Privacy. The product needs product descriptions only and tells users not to enter personal
  data. Request bodies are not logged and nothing is stored. The API key lives server-side.
- Abuse and cost. Rate limits, request size limits and a hard spend cap protect the public demo.
- Honest scope. Decision support, not a binding tariff ruling and not legal advice; the
  disclaimer is in every response. Precedents are US rulings, valid at the globally harmonised
  6-digit level; national 8- and 10-digit codes can differ and old rulings can be superseded.

Details: https://github.com/yuvraj-taparia/TariffProof/blob/main/SECURITY.md

## 6. Pitch slides

https://tariffproof.onrender.com/slides.html

Public, no login, opens in an incognito window. Arrow keys or the on-screen buttons. The proof
slide reads the benchmark live from the product, and slide 3 links to the live demo.

## 7. NVIDIA Nemotron bounty

What it does. TariffProof is an agent, not a chat layer. Given a product description, Nemotron
decides what to look up, calls `search_rulings` to find precedent customs rulings, calls
`get_ruling` to read the ones that matter, and either calls `ask_user` when material or use is
missing or commits to a 6-digit code with the rulings it relied on. Every decision in that chain
is the model's.

Why it matters. Customs classification is precedent-based reasoning: the right answer depends on
finding the closest earlier ruling and noticing the detail that changes the heading (coated or
not, knitted or woven, set or single article). That is tool use and judgement, which is what
Nemotron is built for, and it is work small sellers currently pay brokers for.

How we push it.
- Multi-step tool calling with a bounded loop and a forced structured final answer.
- Two Nemotron tiers: a fast model for every request and Nemotron 3.5 Super VL as the escalation
  when the first answer does not clear the guardrail.
- The model's output is never trusted blindly: citations are checked against what the agent
  retrieved, codes are validated, and weak answers become abstentions.
- Next step already scoped: Nemotron 3.5 Super VL reading a product photo, so a seller can
  classify from a picture.

Result: `[[measured accuracy, cost and latency of the Nemotron agent from eval/results.json]]`.

---

## Business model (not a form field: use in field 2 if there is room, on slide 7 and in Q&A)

Who pays: small sellers outside the EU (UK, China, Turkey, US) shipping low-value parcels to EU
consumers, and the 3PLs and shipping platforms that file customs data for them. The EUR 3 duty
counts distinct tariff classifications, so every product in their catalogue needs a code, and a
wrong code means overpaying, held parcels or a correction. From 1 July 2028 the flat duty ends
and normal classification-based duty rates apply, so the code matters more, not less.

Proposed pricing (proposal, not yet tested with customers):

| Plan | Price | Includes | Per item |
|---|---|---|---|
| Free | EUR 0 | 25 items a month, single classify | - |
| Starter | EUR 19 / month | 1,000 items, catalogue check, CSV export | about 1.9 cents |
| Growth | EUR 79 / month | 10,000 items, API, re-check when rules change | about 0.8 cents |
| Pay as you go | EUR 0.02 per item | one-off catalogue checks, no subscription | 2 cents |
| Platforms (3PLs, marketplaces) | volume contract | API, bulk, SLA | negotiated |

Second revenue line: broker handoff. Items flagged "needs review" go to a licensed customs broker
with the evidence attached; we take a referral fee per item. Abstaining is a product feature and
a revenue source, not just a safety measure.

Why the margin holds: incumbent classification plans work out at 2.5 to 5 cents per item (Zonos
public pricing, read 2 December 2026). Our model cost per classification on open Nemotron models
via Token Factory is well under one cent: `[[replace with measured cost per 1,000 from
eval/results.json]]`. We can price below the incumbents and still keep most of each sale.

Go to market: free tier and CSV upload for direct sign-ups, then shop-system apps (Shopify first),
then the API for 3PLs and brokers, where one contract brings thousands of sellers.

One-liner: "The EU's new per-item duty made every customs code a cost decision. TariffProof gives
small sellers the right code in seconds, with the customs rulings to back it, for about two cents."
