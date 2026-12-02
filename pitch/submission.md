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
A Shopify product export can be dropped in exactly as Shopify produces it, a product photo can
replace typing, and every item flagged for review comes with an evidence pack the seller can hand
straight to their customs broker.

Our user is the owner or operations lead of a small online shop or a 3PL. What they get is a
defensible code per product in seconds, and a clear list of the few items worth a broker's time.

## 3. Models and Token Factory use

All model calls go to Nebius Token Factory through its OpenAI-compatible API, from our backend
only. The key never reaches the browser.

- Agent model: `nvidia/Nemotron-3_5-Lightning`. It runs a tool-calling loop with three tools:
  `search_rulings` (full-text search over the rulings corpus), `get_ruling` (read one ruling)
  and `ask_user` (one clarifying question). At most four tool rounds, then a forced final
  answer in JSON mode.
- Escalation model: `nvidia/Nemotron-3.5-Super-VL`. Used only when the first answer does not
  clear our guardrail, so most requests stay on the cheaper model.
- Both are reasoning models. Left at defaults they spent the whole token budget thinking and
  returned no answer; with `reasoning_effort: none` plus JSON mode they answer in under a
  second. We found that by probing the API today (`agent/probe_reasoning.py`).
- Retrieval: a SQLite FTS5 index over 18,006 US CBP customs rulings (open data, Apache-2.0
  dataset), built into the service. The model never answers from memory alone: without a
  retrieved ruling there is no cleared answer.
- Token Factory features used: function calling, structured output, per-call token usage (we
  compute and show cost per answer), two model tiers behind one endpoint.
- Measured over 400 held-out rulings: the full agent costs $1.62 per 1,000 classifications
  with a 4.0 s median (p95 10.8 s); a single retrieval-plus-model call costs $0.06 per 1,000
  with a 0.27 s median.

## 4. Measurable model advantage

On the 200 public test rulings of the ATLAS customs benchmark, Nemotron 3.5 Lightning on Token
Factory with our precedent search gets the 6-digit code right in 62.0% of cases (95% interval
55.0 to 68.5) and the full 10-digit US code in 47.5%, at a measured $0.06 per 1,000
classifications and 0.27 seconds median latency. For the same rulings the ATLAS paper reports
55.5% and 25.0% for GPT-5-Thinking, at an estimated $3.30 per 1,000.

Measured by us on all 400 held-out rulings (2 December 2026):

| Arm | 6-digit accuracy (95% interval) | 10-digit | Cost per 1,000 | Median latency |
|---|---|---|---|---|
| Search only, no model | 54.0% (49.0 to 59.0) | 40.25% | $0.00 | 0.20 s |
| Nemotron 3.5 Lightning, no search | 14.25% (11.0 to 17.75) | 2.0% | $0.01 | 0.48 s |
| Nemotron 3.5 Lightning + search, one call | 61.5% (57.0 to 66.0) | 46.5% | $0.06 | 0.27 s |
| TariffProof agent (tool loop, guardrail, escalation) | 65.25% (60.5 to 69.75) | 50.5% | $1.62 | 4.0 s |

The full agent answers 92% of items without a human and is right on 70.1% of those (95%
interval 65.5 to 74.5). It asks a clarifying question for 6% of items and escalates 15% to
Nemotron 3.5 Super VL. Zero errors over 400 runs.

What this shows. The open model alone is not good enough (14%). Search alone is decent (54%).
Together they reach 61.5% in one call, and the model adds 7.5 points on top of search for six
cents per thousand items. The agent is 11 points above search alone, which is outside the noise.
Against the one-call pipeline its extra 3.75 points are inside the noise and cost 26 times more:
we report that as it is. The agent earns its place through questions, abstention and evidence
handling; the one-call path is the right tool for bulk catalogues. The advantage comes from control and adaptability: because the model is open and
cheap, we can wrap it in our own retrieval and guardrail and still be far below the cost of a
closed reasoning model.

Baselines and their limits. Our own baselines are measured ablations: the same model without
search, and search without a model. The closed-model comparison uses the figures published by
the ATLAS authors (arXiv 2509.18400) for the same 200 test rulings; we did not run a closed model
ourselves today. At 6 digits the gap to GPT-5-Thinking (62.0% against 55.5%) is at the edge of our
confidence interval, so we call that "at least on par". At 10 digits (47.5% against 25.0%) and on
cost it is well outside the noise. The comparison is system against model: our number includes
retrieval over the benchmark's training rulings, theirs is the closed model alone. The paper's
fine-tuned open model scores 57.5% and 40.0%; we reach that range without fine-tuning.
(ATLAS figures checked against the paper's text and its Table 5 on 2 December 2026; its test
set is 200 rulings sampled from 18,731 CBP CROSS rulings, the same split we use.)

Method. We hold out the dataset's test and validation rulings (400 in total) and index only the
training split (18,006 rulings), with 247 near-duplicates of held-out questions removed. Every model gets the same
retrieved precedents, so the comparison isolates the model. We report 6-digit exact match with a
bootstrap 95% interval, the share of items the agent clears and its accuracy on that share, cost
per 1,000 classifications from real token usage, and latency. A retrieval-only arm with no model
shows how much the model adds on top of search.

Reproduce: `python -m core.eval --arm open_retrieval --n 400`, and
`python -m core.eval_split test` for the 200-ruling test split.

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
  of the automated test suite (158 tests). An input that names no product at all ("gift set")
  gets a clarifying question before any model call.
- Privacy. The product needs product descriptions only and tells users not to enter personal
  data. Request bodies are not logged and nothing is stored. The API key lives server-side.
  Product photos are shrunk in the browser, checked by content (JPEG, PNG or WebP only, so no
  SVG or HTML disguised as an image), described once by the model and never stored; the user is
  told to photograph the product only, without people or address labels.
- Abuse and cost. Rate limits, request size limits and a hard spend cap protect the public demo.
- Measured limits, stated in the product. When the agent answers on its own it is right at
  6 digits in 70% of cases (400 held-out rulings). So the product calls its output a suggested
  code and shows the evidence next to it. We do not describe it as customs clearance, and a
  seller should have a broker confirm codes that carry real money.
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
- Photo input: Nemotron 3.5 Super VL turns a product photo into a short product description,
  which then runs through the same agent and guardrails as typed text. Built and covered by
  tests against a scripted model; `[[verify once on the live API before claiming it on stage]]`.

Result, measured on 400 held-out customs rulings: the Nemotron agent gets the 6-digit code right
in 65.25% of cases (95% interval 60.5 to 69.75) and the 10-digit code in 50.5%, for $1.62 per
1,000 classifications and a 4.0 s median. Nemotron 3.5 Lightning without tools or search scores
14.25% on the same rulings: the agent workflow, not the model's memory, does the work. One thing
we learned by pushing it: both Nemotron models needed reasoning switched off and JSON mode for
the final turn, otherwise they spent the whole budget thinking and returned nothing.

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
via Token Factory is well under one cent: measured $1.62 per 1,000 for the full agent (0.16
cents each) and $0.06 per 1,000 for the one-call pipeline. We can price below the incumbents and
still keep most of each sale.

Go to market: free tier and CSV upload for direct sign-ups, then shop-system apps (Shopify first),
then the API for 3PLs and brokers, where one contract brings thousands of sellers.

One-liner: "The EU's new per-item duty made every customs code a cost decision. TariffProof gives
small sellers the right code in seconds, with the customs rulings to back it, for about two cents."
