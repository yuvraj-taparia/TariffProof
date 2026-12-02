# Submission texts (owner: Person 3)

Fill every `TODO`. Numbers come from `eval/results.json` only. Do not write a number we did not measure.

## Live product link
TODO: hosted URL

## What you built and the problem it solves
TODO (draft): Since 1 July 2026 the EU charges customs duty on parcels under EUR 150, counted per
tariff subheading. Small cross-border sellers now need a customs code for every item, and the
incumbent tools are priced for enterprises. TariffProof takes a product description or a whole
catalogue and returns the 6-digit HS code with the precedent customs rulings it rests on, asks when
material or use is missing, and flags anything uncertain for a human broker.
TODO: confirm the exact wording of the EU rule against the official text before submitting.

## Models and Token Factory use
TODO: exact model IDs used (agent, escalation), what each does, tool calling + structured output,
tokens per classification, where retrieval runs.

## Measurable model advantage (text + proof link)
TODO: one sentence headline from the benchmark, e.g. "same 6-digit accuracy within the confidence
interval at Nx lower cost than <closed model>, on N held-out customs rulings with identical retrieval".
Proof link: TODO link to `eval/results.json` and `core/eval.py` in the repo.

## Responsible design
TODO: condense SECURITY.md: abstains instead of guessing, cites only rulings that exist, human
review for low confidence, no personal data, not legal advice, 6-digit scope, spend and rate limits.

## Pitch slides
TODO: link

## Nemotron explanation (bounty)
TODO: what the agent does step by step (search rulings, read a ruling, ask the user, decide or
abstain), why an agent and not a single prompt, how we push it (tool loop, structured output,
escalation from the fast to the strong Nemotron model), measured results.
