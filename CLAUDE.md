# CLAUDE.md — IBRA MC: Microsoft Store permanent release rules

**Mandatory for every change to this repository.** Read this document before making release, packaging, updater, UI, installer, or platform changes. Preserve the existing release workflow and original update contract.

## Project facts verified 2026-12-17
- Main desktop app: WPF/.NET 10, `windows/src/Adawat.App/Adawat.App.csproj`, output `IBMC.exe`.
- Current original Windows release contract: `IBMC-Setup-x64.exe` (Inno Setup), `Ibra-MC-VERSION.zip` in `vVERSION` GitHub Releases. The in-app updater in `windows/src/Adawat.App/Updater.cs` fetches `https://api.github.com/repos/ibrata2/ibra-mc/releases/latest` and downloads **exactly** `IBMC-Setup-x64.exe`.
- `.github/workflows/windows.yml` builds Windows, Android APK, unsigned iOS IPA and publishes releases; do not make Store packaging a prerequisite for producing original or mobile artifacts.
- GPLv3 and `THIRD-PARTY-NOTICES.md` apply; preserve acknowledgements and comply with redistribution obligations.
- Existing `windows/src/Adawat.App/Snapshots.cs` can capture real app windows; use it for genuine screenshots, not simulated app UI.
- Microsoft Store package identity (Name / Publisher) **must** be read from the user's actual Partner Center account. Never invent or hard-code fake official identity.

## 1 — Preserve original release and users
Keep original app's functionality, design, versioning, installer AppId, installation and settings locations, executable names, and updater. Never rename/remove `IBMC-Setup-x64.exe` or replace its content with a Store build. Continue publishing it under the same name within the latest original GitHub Release, so old clients can update. Preserve old releases, version history, and Android/iOS build behavior. Do not silently switch an existing user to Microsoft Store installation.

## 2 — Microsoft Store build must be independently configured
Use one shared source tree and two Windows build configurations (Original vs MicrosoftStore). Select channel at **compile time** (e.g. MSBuild property + compilation constant `MICROSOFT_STORE`), never solely by user-adjustable settings.
Store variant: compile out or permanently disable ALL GitHub self-update checks, update offers, EXE download and installer execution; retain the bilingual manual Check for Updates button and current version display. Use official StoreContext update APIs when supported and verified; otherwise open Microsoft Store updates via ms-windows-store://downloadsandupdates. All Store update discovery, download and installation must be handled by Microsoft Store only, never GitHub or a personal website. Replace the GitHub automatic-check toggle with guidance to Microsoft Store automatic update settings. Keep all other network features intact. Original variant: no updater or UI regression.
Store package should be `IBMC-VERSION-MicrosoftStore.msix` (or .msixbundle), separate from the original EXE installer; Store packages must not be offered through the original updater. Keep Store artifact files and Store-only metadata in a separate logical channel or Release if required to avoid latest-release contract conflicts.

## 3 — MSIX compatibility and packaging
Build Windows x64 first (and other supported architectures only after verified testing) on Windows runner with suitable Microsoft tooling. Use current Microsoft-supported MSIX packaging approach for WPF, valid manifest, declared capabilities, true app entry point and asset scales, minimum OS requirement, correct .NET prerequisites and dependencies. Keep bundling of ffmpeg, ffprobe, whisper.cpp, yt-dlp, Real-ESRGAN and any required models consistent across Original and Store, subject to license and Microsoft policy review.
Investigate whether `RightClick.Register()`, the `Startup` setting, classic-menu registry modification, named mutex, launching subprocess tools and file access operate correctly in a packaged app. MSIX virtual registry behavior must not damage or override the Original installation; guard Store-specific shell integration when needed and disclose unavoidable differences rather than falsely claiming full parity. Do not reuse original Inno installer AppId or override its directory. Check app data persistence/migration.
Pull official package identity and Publisher from Partner Center. Store uploads may be signed/re-signed by Microsoft; do not claim sideloadable unsigned MSIX is production signed.

## 4 — Build and release automation
Update `.github/workflows/windows.yml` carefully to build **both** Windows channels each release, while preserving `IBMC-Setup-x64.exe`, `Ibra-MC-VERSION.zip`, `IBMC-Android.apk`, `IBMC-iOS-unsigned.ipa` and old updater channel. Ensure Store artifacts do not race with the original release or become `latest` without an original installer. Bump versions monotonically and use valid four-component MSIX version. Store CI should fail clearly (or mark packaging pending without breaking original builds) when official identity is unavailable. Never publish a placeholder MSIX as final.

## 5 — Store listing and content (Arabic and English)
Create `MicrosoftStore/Listing/Arabic` and `MicrosoftStore/Listing/English`, with separate UTF-8 text files for official application name, alternative name, short and full description, features, discoverability keywords, category, supported Windows versions and CPU architectures, release notes, support, publisher, intellectual property, licenses, permissions, privacy disclosure, certification notes and real tester instructions. Base all claims on actual application behavior; no invented capabilities or privacy claims. Site: https://ibraprogram.netlify.app/ . Publisher name must follow verified Partner Center data.

## 6 — Genuine screenshots and visual assets
Run the built application and capture 6–10 real, clean PNG screenshots using `--snapshot-window` where suitable, or actual Windows capture; include Arabic/English, home, settings, main features and demonstrated results where verifiable. Target 1920×1080 (or current Microsoft Partner Center accepted sizes) without cropping/distortion, personal data, terminals or fake results. Marketing overlays should be separate from untouched original screenshots, and use current Microsoft Store policies.
Use the **existing** `windows/assets/Adawat.ico`, `windows/assets/AppIcon-256.png`, and `icon.png` for visual identity; never redesign the logo. Export PNG icons at 1024, 512, 300, 256, 150, 128, 64, 48, 32, 16, plus multi-size ICO, correctly scaled MSIX assets and only those extra promo formats that are actually applicable.

## 7 — Privacy, licenses and certification
Audit personal data, file access, model downloads, telemetry, app network requests, external programs, data retention and third-party licenses before asserting privacy promises. Draft factual Arabic + English privacy and terms pages in HTML, MD, TXT and publish valid URLs on https://ibraprogram.netlify.app/ before submitting to Store. Include GPLv3 and third-party notice files and preserve licensing obligations. Check the current Store policy and privacy requirements before each submission, especially download features, external executable tools, registry edits, model downloads, restricted capabilities and unsupported shell integration. Never erase an essential feature without user approval.

## 8 — Deliverables structure
```
MicrosoftStore/
  Package/
  Listing/Arabic/
  Listing/English/
  Screenshots/Original/
  Screenshots/Arabic/
  Screenshots/English/
  Icons/
  Promotional/
  Privacy/
  Licenses/
  Certification/
  StoreInformation.txt
  ReviewerNotes.txt
  PublishingGuide.txt
```
Prepare `IBMC-VERSION-MicrosoftStore-Assets.zip` with real files; list each Partner Center submission field in an exact, step-by-step `PublishingGuide.txt`. Keep text copy-paste-ready, UTF-8. No misleading dummy packages, fabricated screenshots, fake claims or non-existent policy URLs.

## 9 — Required verification every release
Build Original, Store, Android and iOS where configured. Test Original install/uninstall and real old-to-new update; verify latest GitHub release still exposes exact original installer filename, and Store build *cannot* invoke GitHub updater; verify the manual button opens the official Store update flow and automatic updates remain controlled by Store. Test genuine Store MSIX install, launch, uninstall, upgrade, permissions, app data, bundled tools, video/PDF/image conversion, screenshots and shell registration. Run Windows App Certification Kit when available. Check archive, icon dimensions, listing texts, licensing and Microsoft Store compliance. Do not claim tests passed unless actually executed.

## 10 — Report faithfully
Provide exact version and links to real GitHub Release files for Original EXE, Store MSIX and Store Assets ZIP; list tests passed/failed/not run, screenshots count, publisher identity, privacy URLs and outstanding Partner Center details. **Never report complete** until the final binaries exist, uploads succeed and tests are run.

## 11 — Execute now, then apply automatically forever
Do this on the current release, not only future releases. On each later code change: build both Windows variants, preserve mobile workflows, update release notes, screenshots/marketing on UI change, icons on approved logo changes, privacy policy on data behavior change, ZIP contents and releases. If official Publisher/Package Identity is missing, complete all independent work and report the exact blocker; never invent values.
