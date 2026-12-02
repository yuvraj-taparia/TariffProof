# Explainer video

`TariffProof_explainer.mp4`: 1:44, 1920×1080, 30 fps, no sound. Apple-keynote-style walkthrough of the
problem, product, agent, benchmark, responsible design and business. Every number comes from
`eval/results.json`. The product answers shown are illustrative (from `contract/fixtures/`).

## Re-render

`scenes.html` holds the 11 animated scenes; `render.py` films them with Playwright and ffmpeg.

```
python render.py scene s1 s2 s3 s4 s5 s6 s7 s8 s9 s10 s11
for i in $(seq 1 11); do echo "file 'parts/s$i.mp4'"; done > list.txt
ffmpeg -f concat -safe 0 -i list.txt -c copy -movflags +faststart TariffProof_explainer.mp4
```

Set `CHROME` to your Chrome binary if it is not at `/usr/bin/google-chrome`.

## Slides

`TariffProof_slides.pdf`: the 8-slide pitch deck as a PDF (1920×1080 pages). The live,
animated version is `web/keynote.html`, served at `/keynote.html` on the hosted app.
