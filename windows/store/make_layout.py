"""Turns the published Store build into an MSIX layout folder: writes AppxManifest.xml and the tile/logo images.

    python make_layout.py <layout-dir> <version 2.0.N> <identity.json> [--test]

identity.json holds the four values from Partner Center → Product identity (name, publisher, publisherDisplayName,
storeId). They are never invented here: when they are empty the script refuses, unless --test is given, which uses an
obviously fake identity for CI install tests only (that package is never published).
The images are made from the app's existing icon (Resources/AppIcon-1024.png); the logo is not redrawn.
"""
import json
import os
import sys
from xml.sax.saxutils import escape, quoteattr

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
ICON = os.path.join(ROOT, "Resources", "AppIcon-1024.png")

TEST_IDENTITY = {"name": "IbraMC.CITest", "publisher": "CN=IbraMC CI Test", "publisherDisplayName": "IBRA PROGRAM (CI test)", "storeId": ""}

# The kinds of files Ibra MC works on (Adawat.Core/FileKind.cs); the right-click "Ibra MC" entry shows for these.
FILE_TYPES = sorted(set("""
jpg jpeg jfif png heic heif webp avif tif tiff gif bmp ico svg dng cr2 cr3 nef arw raf orf rw2 psd tga jxl
mp4 m4v mov mkv webm avi wmv flv mpg mpeg ts mts m2ts 3gp ogv
mp3 m4a aac wav flac aif aiff ogg oga opus wma alac caf amr
pdf txt rtf doc docx odt html htm md markdown epub xlsx xls csv tsv ods pptx ppt odp srt vtt
zip tar gz tgz bz2 xz rar 7z tbz txz iso cab gs js py json
""".split()))


def load_identity(path, test):
    identity = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            identity = json.load(f)
    ready = all((identity.get(k) or "").strip() for k in ("name", "publisher", "publisherDisplayName"))
    if ready:
        return {k: (identity.get(k) or "").strip() for k in ("name", "publisher", "publisherDisplayName", "storeId")}, True
    if not test:
        sys.exit("Partner Center identity missing in " + path + " (name, publisher, publisherDisplayName).")
    return dict(TEST_IDENTITY), False


def manifest(identity, version):
    types = "\n".join(f"              <uap:FileType>.{t}</uap:FileType>" for t in FILE_TYPES)
    return f"""<?xml version="1.0" encoding="utf-8"?>
<Package
  xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
  xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
  xmlns:uap2="http://schemas.microsoft.com/appx/manifest/uap/windows10/2"
  xmlns:uap3="http://schemas.microsoft.com/appx/manifest/uap/windows10/3"
  xmlns:uap5="http://schemas.microsoft.com/appx/manifest/uap/windows10/5"
  xmlns:desktop="http://schemas.microsoft.com/appx/manifest/desktop/windows10"
  xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
  IgnorableNamespaces="uap uap2 uap3 uap5 desktop rescap">
  <Identity Name={quoteattr(identity["name"])} Publisher={quoteattr(identity["publisher"])} Version="{version}.0" ProcessorArchitecture="x64" />
  <Properties>
    <DisplayName>Ibra MC</DisplayName>
    <PublisherDisplayName>{escape(identity["publisherDisplayName"])}</PublisherDisplayName>
    <Logo>Assets\\StoreLogo.png</Logo>
    <Description>Ibra MC — Ibrahim Multimedia Converter</Description>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.17763.0" MaxVersionTested="10.0.26100.0" />
  </Dependencies>
  <Resources>
    <Resource Language="en-us" />
    <Resource Language="ar" />
  </Resources>
  <Applications>
    <Application Id="App" Executable="IBMC.exe" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="Ibra MC" Description="Ibra MC — Ibrahim Multimedia Converter"
        BackgroundColor="transparent" Square150x150Logo="Assets\\Square150x150Logo.png" Square44x44Logo="Assets\\Square44x44Logo.png">
        <uap:DefaultTile Wide310x150Logo="Assets\\Wide310x150Logo.png" ShortName="Ibra MC">
          <uap:ShowNameOnTiles>
            <uap:ShowOn Tile="square150x150Logo" />
            <uap:ShowOn Tile="wide310x150Logo" />
          </uap:ShowNameOnTiles>
        </uap:DefaultTile>
      </uap:VisualElements>
      <Extensions>
        <uap5:Extension Category="windows.startupTask" Executable="IBMC.exe" EntryPoint="Windows.FullTrustApplication">
          <uap5:StartupTask TaskId="IbraMCStartup" Enabled="false" DisplayName="Ibra MC" />
        </uap5:Extension>
        <uap3:Extension Category="windows.fileTypeAssociation">
          <uap3:FileTypeAssociation Name="ibramc">
            <uap:DisplayName>Ibra MC</uap:DisplayName>
            <uap:Logo>Assets\\StoreLogo.png</uap:Logo>
            <uap:SupportedFileTypes>
{types}
            </uap:SupportedFileTypes>
            <uap2:SupportedVerbs>
              <uap3:Verb Id="ibramc" Parameters="--open &quot;%1&quot;" MultiSelectModel="Document">Ibra MC</uap3:Verb>
            </uap2:SupportedVerbs>
          </uap3:FileTypeAssociation>
        </uap3:Extension>
      </Extensions>
    </Application>
  </Applications>
  <Capabilities>
    <Capability Name="internetClient" />
    <rescap:Capability Name="runFullTrust" />
  </Capabilities>
</Package>
"""


def fit(src, w, h, scale=1.0):
    """The icon centred on a transparent w×h canvas, as large as fits (times scale)."""
    side = int(min(w, h) * scale)
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    canvas.alpha_composite(src.resize((side, side), Image.LANCZOS), ((w - side) // 2, (h - side) // 2))
    return canvas


def assets(folder):
    src = Image.open(ICON).convert("RGBA")
    os.makedirs(folder, exist_ok=True)
    scales = (100, 125, 150, 200, 400)
    for base, (w, h), pad in (("Square150x150Logo", (150, 150), 0.92), ("Wide310x150Logo", (310, 150), 0.92),
                              ("StoreLogo", (50, 50), 1.0), ("Square44x44Logo", (44, 44), 1.0)):
        for s in scales:
            fit(src, round(w * s / 100), round(h * s / 100), pad).save(os.path.join(folder, f"{base}.scale-{s}.png"))
    for size in (16, 24, 32, 48, 256):
        image = fit(src, size, size)
        image.save(os.path.join(folder, f"Square44x44Logo.targetsize-{size}.png"))
        image.save(os.path.join(folder, f"Square44x44Logo.targetsize-{size}_altform-unplated.png"))
        image.save(os.path.join(folder, f"Square44x44Logo.targetsize-{size}_altform-lightunplated.png"))


def main():
    layout, version, identity_path = sys.argv[1], sys.argv[2], sys.argv[3]
    identity, official = load_identity(identity_path, "--test" in sys.argv)
    with open(os.path.join(layout, "AppxManifest.xml"), "w", encoding="utf-8") as f:
        f.write(manifest(identity, version))
    assets(os.path.join(layout, "Assets"))
    print(json.dumps({"official": official, **identity}))


if __name__ == "__main__":
    main()
