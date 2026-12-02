import sys, subprocess, os, pathlib
HERE = pathlib.Path(__file__).resolve().parent
from playwright.sync_api import sync_playwright

HTML = (HERE / "scenes.html").as_uri()
FPS = 30

def stills(pairs):
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        for sid, t in pairs:
            pg.goto(f"{HTML}?{sid}"); pg.evaluate("document.fonts.ready")
            pg.evaluate(f"seek({t})")
            pg.screenshot(path=str(HERE / f"still_{sid}_{t}.jpg"), type="jpeg", quality=85)
        b.close()

def scene(sid):
    out = str(HERE / "parts" / f"{sid}.mp4"); tmp = out + ".part.mp4"
    os.makedirs(HERE / "parts", exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        pg.goto(f"{HTML}?{sid}"); pg.evaluate("document.fonts.ready")
        dur = pg.evaluate("dur")
        n = round(dur * FPS)
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS),
                               "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
                               "-pix_fmt", "yuv420p", "-r", str(FPS), tmp], stdin=subprocess.PIPE)
        for i in range(n):
            pg.evaluate(f"seek({i / FPS})")
            ff.stdin.write(pg.screenshot(type="jpeg", quality=92))
        ff.stdin.close(); rc = ff.wait(); b.close()
    if rc == 0:
        os.replace(tmp, out); print("done", sid, n)
    else:
        print("FAILED", sid)

if __name__ == "__main__":
    if sys.argv[1] == "stills":
        stills([tuple([a.split(":")[0], float(a.split(":")[1])]) for a in sys.argv[2:]])
    else:
        for s in sys.argv[2:]:
            scene(s)
