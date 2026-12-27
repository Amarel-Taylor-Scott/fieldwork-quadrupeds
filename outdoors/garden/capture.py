"""Optional CPU capture. Keep time fixed to the output frame number."""
import base64
import json
from pathlib import Path
import resource
from shutil import which
import subprocess
import time

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
CHROME = which("google-chrome") or which("chromium")
START = time.monotonic()

def check_ui(page):
    page.locator("#baseline").click()
    assert page.locator("#count").inner_text() == "50"
    page.locator("#best").click()
    assert page.locator("#count").inner_text() == "60"
    page.locator('[name=width]').fill('14')
    assert page.locator("#issue").is_visible() and page.locator("#download").is_disabled()
    page.locator("#reset").click()
    page.locator("#style").select_option("print")
    page.locator("#show").uncheck()
    page.locator("#animate").click()
    page.wait_for_function("Number(document.querySelector('#growth').value) > 0")
    page.locator("#animate").click()
    page.locator('[name=access]').select_option("front")
    assert int(page.locator("#count").inner_text())<60
    page.locator("#reset").click()
    with page.expect_download() as capture:
        page.locator("#download").click()
    assert len(capture.value.path().read_text().splitlines())==61
    for width in (390,1280):
        page.set_viewport_size({"width":width,"height":900})
        assert page.evaluate("document.body.scrollWidth<=innerWidth")

def record(page):
    movie = page.evaluate("""() => {
        const m=settings.movie
        const stage=document.createElement('canvas')
        stage.width=m.width
        stage.height=m.height
        const context=stage.getContext('2d')
        window.renderAt=t=>{
            illustration.film(context,t,result)
            return stage.toDataURL('image/jpeg',.98).split(',')[1]
        }
        return m
    }""")
    def frame(t):
        return base64.b64decode(page.evaluate("t=>window.renderAt(t)",t))
    seconds, fps = movie['seconds'], movie['fps']
    count=round(seconds*fps)
    (ROOT / "poster.jpg").write_bytes(frame(movie["poster"]))
    cmd = ["ffmpeg","-v","error","-y","-threads",str(movie["threads"]),"-f","image2pipe",
           "-vcodec","mjpeg","-framerate",str(fps),"-i","pipe:0","-an","-c:v","libx264",
           "-threads",str(movie["threads"]),"-crf",str(movie["crf"]),"-pix_fmt","yuv420p",
           "-movflags","+faststart",str(ROOT / "plan.mp4")]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as encoder:
        for index in range(count):
            encoder.stdin.write(frame(index/fps))
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError("Video encoder failed")
    print(json.dumps({"frames":count,"elapsed_seconds":round(time.monotonic()-START,2),
                      "python_peak_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      "encoder_peak_kib":resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}))

if __name__ == "__main__":
    with sync_playwright() as api:
        browser=api.chromium.launch(executable_path=CHROME,headless=True,args=["--disable-gpu"])
        page=browser.new_page()
        page.on("pageerror",lambda error:print("Browser error",error))
        page.goto((ROOT/"index.html").as_uri())
        check_ui(page)
        record(page)
        browser.close()
