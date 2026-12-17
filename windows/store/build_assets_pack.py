"""Builds the Microsoft Store kit: MicrosoftStore/ with listing texts, real screenshots, icons, promotional art,
privacy pages, licenses, test results and guides, zipped as Ibra-MC-VERSION-MicrosoftStore-Assets.zip.

    python build_assets_pack.py <in-dir from the store job> <out-dir> <version>

Screenshots are the app's own windows rendered by the Store build (IBMC.exe --snapshot-window), placed unscaled-in-shape
on a plain 1920x1080 background; promotional images add short captions and are kept in a separate folder.
"""
import glob
import json
import os
import re
import shutil
import sys
import zipfile

from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
SRC = os.path.join(ROOT, "MicrosoftStore")
PRIVACY_URL = "https://ibraprogram.netlify.app/privacy/ibra-mc/"
TERMS_URL = "https://ibraprogram.netlify.app/privacy/ibra-mc/terms.html"

source, out, version = sys.argv[1], sys.argv[2], sys.argv[3]
kit = os.path.join(out, "MicrosoftStore")
shutil.rmtree(kit, ignore_errors=True)
os.makedirs(kit)


def d(*parts):
    path = os.path.join(kit, *parts)
    os.makedirs(path, exist_ok=True)
    return path


def text(path, content):
    with open(path, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(content)


def fill(s, extra=None):
    values = {"VERSION": version, "PRIVACY_URL": PRIVACY_URL, "TERMS_URL": TERMS_URL}
    values.update(extra or {})
    for k, v in values.items():
        s = s.replace("{" + k + "}", v)
    return s


# Package: the MSIX when it was built with the Partner Center identity.
msix = [p for p in glob.glob(os.path.join(source, "**", "*.msix"), recursive=True)]
official = [p for p in msix if "CITEST" not in os.path.basename(p)]
package_dir = d("Package")
manifest = glob.glob(os.path.join(source, "**", "AppxManifest.xml"), recursive=True)
identity = "not set yet — fill windows/store/identity.json from Partner Center > Product identity"
size_text = "about 400 MB"
if manifest:
    m = open(manifest[0], encoding="utf-8").read()
    name = re.search(r'<Identity Name="([^"]+)" Publisher="([^"]+)"', m)
    if name and official:
        identity = f"Name={name.group(1)}  Publisher={name.group(2)}"
if msix:
    size_text = f"about {round(os.path.getsize(msix[0]) / 1048576 * 2.2 / 10) * 10} MB installed ({round(os.path.getsize(msix[0]) / 1048576)} MB download)"
if official:
    shutil.copy(official[0], package_dir)
    text(os.path.join(package_dir, "README.txt"), f"Upload {os.path.basename(official[0])} on the Packages page of your Partner Center submission.\n")
else:
    text(os.path.join(package_dir, "README.txt"),
         "The Store package (Ibra-MC-VERSION-MicrosoftStore.msix) is built when windows/store/identity.json holds the four values from\n"
         "Partner Center > Product identity (Name, Publisher, PublisherDisplayName, Store ID). Until then the build makes a TEST package\n"
         "with a test identity, used only for the automatic install tests; it is not included here because the Store would reject it.\n")

# Listing texts, Arabic and English, one file per Partner Center field.
for lang in ("Arabic", "English"):
    target = d("Listing", lang)
    for f in sorted(os.listdir(os.path.join(SRC, "Listing", lang))):
        text(os.path.join(target, f), fill(open(os.path.join(SRC, "Listing", lang, f), encoding="utf-8").read()))

# Top-level guides.
for f in ("StoreInformation.txt", "SystemRequirements.txt", "AgeRatingInformation.txt", "ReviewerNotes.txt", "UpdateSystem.txt", "PublishingGuide.txt"):
    text(os.path.join(kit, f), fill(open(os.path.join(SRC, f), encoding="utf-8").read(), {"IDENTITY": identity, "PACKAGE_SIZE": size_text}))

# Privacy policy and terms: Markdown, plain text and HTML, Arabic and English.
privacy = d("Privacy")


def md_to_html(md, rtl):
    body = []
    for block in md.strip().split("\n\n"):
        lines = block.split("\n")
        if block.startswith("# "):
            body.append(f"<h1>{block[2:]}</h1>")
        elif block.startswith("## "):
            body.append(f"<h2>{lines[0][3:]}</h2>" + "".join(f"<p>{l}</p>" for l in lines[1:]))
        elif all(l.startswith("- ") or l.startswith("These ") for l in lines):
            body.append("<ul>" + "".join(f"<li>{l[2:]}</li>" for l in lines if l.startswith("- ")) + "</ul>"
                        + "".join(f"<p>{l}</p>" for l in lines if not l.startswith("- ")))
        elif re.match(r"^\d+\. ", block):
            body.append("<ol>" + "".join(f"<li>{re.sub(r'^\d+\. ', '', l)}</li>" for l in lines) + "</ol>")
        else:
            body.append("".join(f"<p>{l}</p>" for l in lines))
    html = "\n".join(body)
    html = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html)
    html = re.sub(r"(https://[^\s<),]+?)(?=[.]?(?:[\s<),]|$))", r'<a href="\1">\1</a>', html)
    title = md.strip().split("\n")[0][2:]
    return (f'<!doctype html><html lang="{"ar" if rtl else "en"}" dir="{"rtl" if rtl else "ltr"}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>'
            '<style>body{font:16px/1.65 system-ui,"Segoe UI",Tahoma,sans-serif;max-width:760px;margin:0 auto;padding:32px 18px;color:#1b1214;background:#fff}'
            'h1{font-size:28px;color:#c8102e}h2{font-size:19px;margin-top:28px}a{color:#c8102e}li{margin:6px 0}</style></head><body>'
            f"{html}</body></html>")


for doc in ("privacy-en", "privacy-ar", "terms-en", "terms-ar"):
    md = open(os.path.join(SRC, "Privacy", doc + ".md"), encoding="utf-8").read()
    text(os.path.join(privacy, doc + ".md"), md)
    plain = re.sub(r"\*\*(.+?)\*\*", r"\1", md).replace("## ", "").replace("# ", "")
    text(os.path.join(privacy, doc + ".txt"), plain)
    text(os.path.join(privacy, doc + ".html"), md_to_html(md, doc.endswith("-ar")))

# Licenses.
lic = d("Licenses")
for f in ("LICENSE", "THIRD-PARTY-NOTICES.md"):
    shutil.copy(os.path.join(ROOT, f), lic)
text(os.path.join(lic, "BundledTools.txt"),
     "Tools inside the package (run as separate programs):\n"
     "- FFmpeg / FFprobe — GPL v3 build from https://github.com/BtbN/FFmpeg-Builds (gpl variant)\n"
     "- whisper.cpp (whisper-cli) — MIT — https://github.com/ggml-org/whisper.cpp\n"
     "- yt-dlp — Unlicense — https://github.com/yt-dlp/yt-dlp\n"
     "- Real-ESRGAN ncnn Vulkan — BSD 3-Clause — https://github.com/xinntao/Real-ESRGAN\n"
     "Libraries: .NET (MIT), ONNX Runtime (MIT), H.NotifyIcon (MIT), DocumentFormat.OpenXml (MIT), MeltySynth (MIT).\n"
     "Downloaded on first use (data): Whisper models (MIT), UVR MDX-Net Voc_FT (MIT), IS-Net (Apache 2.0 via rembg), HT-Demucs (MIT),\n"
     "Basic Pitch (Apache 2.0, bundled model), GeneralUser GS sound font (GeneralUser GS license).\n"
     "Ibra MC itself: GPL v3, based on Adawat by Motalim.\n")

# Icons: PNG sizes from the app's own icon, the app's ICO, and the MSIX tile images the package uses.
icon = Image.open(os.path.join(ROOT, "Resources", "AppIcon-1024.png")).convert("RGBA")
png = d("Icons", "PNG")
for s in (1024, 512, 300, 256, 150, 128, 64, 48, 32, 16):
    icon.resize((s, s), Image.LANCZOS).save(os.path.join(png, f"Ibra-MC-{s}.png"))
shutil.copy(os.path.join(ROOT, "windows", "assets", "Adawat.ico"), os.path.join(d("Icons", "ICO"), "Ibra-MC.ico"))
assets = glob.glob(os.path.join(source, "**", "layout", "Assets"), recursive=True)
if assets:
    shutil.copytree(assets[0], d("Icons", "MSIX-Assets"), dirs_exist_ok=True)

# Screenshots: the raw renders, and 1920x1080 versions on a plain background (no text, nothing changed in the window).
shots = glob.glob(os.path.join(source, "**", "store-shots", "*.png"), recursive=True)
original = d("Screenshots", "Original")
order = ["home", "filemenu", "instruments", "transcribe", "stories", "watermark", "settings"]
shots.sort(key=lambda p: (order.index(os.path.basename(p).rsplit("-", 1)[0]) if os.path.basename(p).rsplit("-", 1)[0] in order else 99, p))


def staged(window):
    canvas = Image.new("RGB", (1920, 1080))
    top, bottom = (252, 244, 245), (244, 224, 228)
    for y in range(1080):
        t = y / 1079
        canvas.paste(tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)), (0, y, 1920, y + 1))
    scale = min(1680 / window.width, 960 / window.height, 1.0)
    w, h = int(window.width * scale), int(window.height * scale)
    window = window.resize((w, h), Image.LANCZOS)
    x, y = (1920 - w) // 2, (1080 - h) // 2
    shadow = Image.new("L", (w + 80, h + 80), 0)
    shadow.paste(70, (40, 52, w + 40, h + 52))
    canvas.paste((120, 30, 45), (x - 40, y - 40), shadow.filter(ImageFilter.GaussianBlur(22)))
    canvas.paste(window, (x, y), window if window.mode == "RGBA" else None)
    return canvas


counts = {"Arabic": 0, "English": 0}
for i, p in enumerate(shots, 1):
    base = os.path.basename(p)
    shutil.copy(p, os.path.join(original, base))
    lang = "Arabic" if base.endswith("-ar.png") else "English"
    counts[lang] += 1
    staged(Image.open(p).convert("RGBA")).save(os.path.join(d("Screenshots", lang), f"{counts[lang]:02d}-{base}"))

# Test results.
cert = d("Certification")
updates = d("UpdateTests")
for p in glob.glob(os.path.join(source, "**", "store-results", "*"), recursive=True):
    name = os.path.basename(p)
    shutil.copy(p, updates if name.startswith("original-tests") else cert)


def rows(path):
    try:
        data = json.load(open(path, encoding="utf-8-sig"))
        return data if isinstance(data, list) else [data]
    except Exception:
        return []


store_rows = rows(os.path.join(cert, "store-tests.json"))
original_rows = rows(os.path.join(updates, "original-tests.json"))
open(os.path.join(out, "summary.json"), "w").write(json.dumps({"official": bool(official), "screens": counts, "store": store_rows, "original": original_rows}))

report = [f"IBRA MC {version} — MICROSOFT STORE KIT REPORT", "",
          f"Store package: {'built with the Partner Center identity — Package/' + os.path.basename(official[0]) if official else 'PENDING — Partner Center identity not set; only a test package was built and tested'}",
          f"Identity: {identity}",
          f"Screenshots: {counts['Arabic']} Arabic + {counts['English']} English (1920x1080) + {len(shots)} original renders",
          f"Privacy policy URL: {PRIVACY_URL}", "",
          "Microsoft Store package tests (on the build machine):"]
report += [f"  [{r['Result']}] {r['Test']} — {r['Detail']}" for r in store_rows] or ["  (no results — see the build log)"]
report += ["", "Original edition tests (installer and GitHub update contract):"]
report += [f"  [{r['Result']}] {r['Test']} — {r['Detail']}" for r in original_rows] or ["  (no results — see the build log)"]
report += ["", "Not testable before the app is live in Microsoft Store: a real Store update download/install through StoreContext,",
           "and the Store's own certification. Both happen after you submit in Partner Center."]
text(os.path.join(kit, "FinalReport.txt"), "\n".join(report) + "\n")

# Promotional art is added by promo.py when Chromium is available (Arabic text needs proper shaping).
d("Promotional")
print(json.dumps({"official": bool(official), "screens": counts, "shots": len(shots)}))
