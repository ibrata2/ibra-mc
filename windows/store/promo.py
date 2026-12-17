"""Promotional images for the Store listing, built from the real screenshots (no invented UI): a short caption next to
the app's own window, in Arabic and English.  python promo.py <kit dir>   (needs playwright + chromium + Noto fonts)"""
import base64
import glob
import os
import sys

from playwright.sync_api import sync_playwright

kit = sys.argv[1]
original = os.path.join(kit, "Screenshots", "Original")
out = os.path.join(kit, "Promotional")
os.makedirs(out, exist_ok=True)
icon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Resources", "AppIcon-1024.png")


def uri(path):
    return "data:image/png;base64," + base64.b64encode(open(path, "rb").read()).decode()


CAPTIONS = {
    "home": ("كل أدوات الفيديو والصوت والصور وPDF", "Every video, audio, image and PDF tool"),
    "filemenu": ("التحويلات المناسبة لكل ملف", "The right conversions for each file"),
    "instruments": ("بدّل الآلات الموسيقية في الأغنية", "Change the instruments in a song"),
    "transcribe": ("حوّل الكلام إلى نص وترجمة", "Turn speech into text and subtitles"),
    "stories": ("قطّع الفيديو بعدد الثواني الذي تريده", "Cut a video into parts of any length"),
    "watermark": ("علامتك المائية على صورك وفيديوهاتك", "Your watermark on photos and videos"),
    "settings": ("عربي وإنكليزي وعدة أنماط", "Arabic and English, several looks"),
}

CSS = """*{margin:0;box-sizing:border-box}body{width:%dpx;height:%dpx;overflow:hidden;font-family:'Noto Kufi Arabic','Noto Sans',sans-serif;
background:radial-gradient(1200px 900px at 20%% 10%%,#fff 0%%,#fff1f3 45%%,#f6d6dc 100%%);display:flex;align-items:center;gap:56px;padding:0 90px;color:#16090b}
.t{flex:0 0 %dpx;display:flex;flex-direction:column;gap:26px}.t img{width:120px}.t h1{font-size:%dpx;line-height:1.3;font-weight:800}
.t p{font:600 30px 'Noto Sans',sans-serif;color:#c8102e;direction:ltr}.w{flex:1;display:flex;justify-content:center}
.w img{max-width:100%%;max-height:%dpx;border-radius:16px;box-shadow:0 40px 90px rgba(120,10,25,.25),0 0 0 1px rgba(120,10,25,.1)}"""

shots = sorted(glob.glob(os.path.join(original, "*.png")))
with sync_playwright() as p:
    browser = p.chromium.launch()
    for lang, rtl in (("ar", True), ("en", False)):
        picks = [s for s in shots if s.endswith(f"-{lang}.png")]
        for size_name, (w, h, text_w, title, img_h) in {"1920x1080": (1920, 1080, 620, 64, 900), "1080x1080": (1080, 1080, 0, 52, 600)}.items():
            for shot in picks[:4] if size_name == "1920x1080" else picks[:1]:
                key = os.path.basename(shot).rsplit("-", 1)[0]
                caption = CAPTIONS.get(key, ("Ibra MC", "Ibra MC"))[0 if rtl else 1]
                if size_name == "1080x1080":
                    css = CSS % (w, h, w - 180, title, img_h) + "body{flex-direction:column;justify-content:center;gap:40px;padding:60px}.t{flex:none;align-items:center;text-align:center}"
                else:
                    css = CSS % (w, h, text_w, title, img_h)
                html = (f'<html dir="{"rtl" if rtl else "ltr"}"><head><meta charset="utf-8"><style>{css}</style></head><body>'
                        f'<div class="t"><img src="{uri(icon)}"><h1>{caption}</h1><p>Ibra MC</p></div>'
                        f'<div class="w"><img src="{uri(shot)}"></div></body></html>')
                page = browser.new_page(viewport={"width": w, "height": h})
                page.set_content(html)
                page.wait_for_timeout(500)
                page.screenshot(path=os.path.join(out, f"Ibra-MC-{size_name}-{lang}-{key}.png"))
                page.close()
    # Poster art 720x1080 (Store "Poster art", optional): icon, name and one window.
    for lang, rtl in (("ar", True), ("en", False)):
        pick = next((s for s in shots if s.endswith(f"home-{lang}.png")), shots[0] if shots else None)
        if not pick:
            continue
        caption = CAPTIONS["home"][0 if rtl else 1]
        css = CSS % (720, 1080, 560, 44, 520) + "body{flex-direction:column;justify-content:center;gap:36px;padding:60px 50px}.t{flex:none;align-items:center;text-align:center}"
        page = browser.new_page(viewport={"width": 720, "height": 1080})
        page.set_content(f'<html dir="{"rtl" if rtl else "ltr"}"><head><meta charset="utf-8"><style>{css}</style></head><body>'
                         f'<div class="t"><img src="{uri(icon)}"><h1>{caption}</h1><p>Ibra MC</p></div><div class="w"><img src="{uri(pick)}"></div></body></html>')
        page.wait_for_timeout(500)
        page.screenshot(path=os.path.join(out, f"Ibra-MC-720x1080-poster-{lang}.png"))
        page.close()
    browser.close()
print(len(os.listdir(out)), "promotional images")
