# Demo script (owner: Person 3)

5 minutes in total, pitch and live demo together. Everything runs from one public link on the
stage computer, no login:

- Slides: https://tariffproof.onrender.com/slides.html (arrow keys or the buttons)
- Product: https://tariffproof.onrender.com/

**Warm-up, 3 to 5 minutes before going on stage (do this from any phone or laptop):**

1. Open the product link. The free instance sleeps after about 15 idle minutes; waking it takes
   50 seconds or more and it rebuilds its index after that. The badge must say `LIVE`.
2. Click all three examples once, then "Check a catalogue" > "Use sample catalogue" once.
   A first live answer takes 5 to 12 seconds and the catalogue about 30 seconds. Repeats are
   served from memory in a fraction of a second, so on stage everything is instant.
3. The warm-up is lost if the instance sleeps or is redeployed. Do not deploy after warming up.

Live answers come from the model and can differ between runs: say what is on the screen, do
not promise a specific code. The measured accuracy is on the Proof slide.

## Timing

| Time | Slide | What to say |
|---|---|---|
| 0:00 | 1 Title | One sentence: customs codes with proof, for the sellers incumbents price out. |
| 0:20 | 2 Problem | The EU duty on small parcels, why every item now needs a code, what it costs today. |
| 1:00 | 3 Product | Three promises: classify, prove, refuse to guess. Then click "Open live demo". |
| 1:15 | Live demo | See the click path below. 90 seconds, no more. |
| 2:45 | 4 How it works | The Nemotron agent on Nebius Token Factory and its three tools. |
| 3:15 | 5 Proof | Read the table. State only what it shows. |
| 3:50 | 6 Responsible design | Abstains, grounded citations, human in the loop. |
| 4:20 | 7 Business | Who pays, price against incumbents (about 2 cents an item against their 2.5 to 5), broker referral fee, next steps. |
| 4:50 | 8 Close | The link. Thank you. |

## Click path for the live demo (90 seconds)

1. **Confident answer.** Click the example "Kids rain jacket, woven polyester, PU coated".
   Point at: the code, "Suggested code, backed by precedent", the precedent rulings underneath.
   Line: "It does not just name a code. It shows the customs rulings it rests on."
2. **It asks instead of guessing.** Click the example "Gift set".
   Point at: "Needs your answer", the clarifying question.
   Line: "A broker would ask what is in the box. So does the agent."
3. **A whole catalogue.** Tab "Check a catalogue", click "Use sample catalogue".
   Point at: items checked, items needing human review, the parcel duty estimate.
   Line: "Twenty products in one go. The ones it is not sure about go to a human."
4. Back to the slides.

## If something breaks

- Page does not load: it is waking up. Keep talking on slide 3 and retry after 30 seconds.
- Live mode misbehaves: every failure shows as "Needs review", never an error page. Say so:
  that is the designed behaviour.
- Worst case: the benchmark tab and the slides still work without the model.

## Do not say

- Any accuracy, cost or speed number that is not on the Proof slide.
- "EU-hosted" or "zero data retention", unless the team has confirmed both for our Nebius setup.
- That mock answers are real classifications.
