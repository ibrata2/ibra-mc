# Tests the Microsoft Store package on the build machine and writes what happened (nothing is claimed that did not run).
#   pwsh test-store-package.ps1 -Layout <layout dir> -Package <unsigned .msix> -Publisher "CN=…" -Version 2.0.N -Samples <dir> -Out <dir>
# Signs a COPY with a throw-away test certificate (the Store re-signs the real upload), installs it, starts it, runs
# conversions inside the package, asks the Store for updates, upgrades from an older package, then uninstalls.
param([string]$Layout, [string]$Package, [string]$Publisher, [string]$Version, [string]$Samples, [string]$Out)

$ErrorActionPreference = "Continue"
New-Item -ItemType Directory -Force $Out | Out-Null
$results = New-Object System.Collections.Generic.List[object]
function Result($name, $ok, $detail) {
  $state = if ($ok -eq $null) { "NOT RUN" } elseif ($ok) { "PASS" } else { "FAIL" }
  $results.Add([pscustomobject]@{ Test = $name; Result = $state; Detail = "$detail" })
  Write-Host "[$state] $name — $detail"
}

$sdk = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\10.*\x64\makeappx.exe" | Sort-Object FullName | Select-Object -Last 1
$bin = $sdk.DirectoryName
$makeappx = "$bin\makeappx.exe"; $signtool = "$bin\signtool.exe"

# 1. Test certificate with the package's publisher as subject, trusted on this machine only.
$password = [guid]::NewGuid().ToString()
$cert = New-SelfSignedCertificate -Type Custom -Subject $Publisher -KeyUsage DigitalSignature -FriendlyName "Ibra MC CI test" `
  -CertStoreLocation "Cert:\CurrentUser\My" -TextExtension @("2.5.29.37={text}1.3.6.1.5.5.7.3.3", "2.5.29.19={text}")
$pfx = Join-Path $env:RUNNER_TEMP "ci-test.pfx"
Export-PfxCertificate -Cert $cert -FilePath $pfx -Password (ConvertTo-SecureString $password -AsPlainText -Force) | Out-Null
Import-PfxCertificate -FilePath $pfx -CertStoreLocation Cert:\LocalMachine\TrustedPeople -Password (ConvertTo-SecureString $password -AsPlainText -Force) | Out-Null

function Sign($file) {
  $log = & $signtool sign /fd SHA256 /f $pfx /p $password $file 2>&1
  if ($LASTEXITCODE -ne 0) { Write-Host "signtool ${file}: $($log | Out-String)" }
  return $LASTEXITCODE -eq 0
}

# 2. An older package (same app, version 2.0.0) to test upgrading and keeping the user's data.
$oldLayout = Join-Path $env:RUNNER_TEMP "old-layout"
Copy-Item $Layout $oldLayout -Recurse -Force
$manifest = Join-Path $oldLayout "AppxManifest.xml"
(Get-Content $manifest -Raw) -replace '(<Identity [^>]*?) Version="[0-9.]+"', '$1 Version="2.0.0.0"' | Set-Content $manifest -Encoding utf8
$old = Join-Path $env:RUNNER_TEMP "old.msix"
$packLog = & $makeappx pack /d $oldLayout /p $old /o 2>&1
if (!(Test-Path $old)) { Write-Host ($packLog | Select-Object -Last 15 | Out-String) }
$new = Join-Path $env:RUNNER_TEMP "new-signed.msix"
Copy-Item $Package $new -Force
$signedOld = Sign $old
$signedNew = Sign $new
$signed = $signedOld -and $signedNew
Result "Sign test copies (throw-away certificate)" $signed "old: $signedOld, new: $signedNew"

# 3. Install the older one.
$name = ([xml](Get-Content (Join-Path $Layout "AppxManifest.xml") -Raw)).Package.Identity.Name
try { Add-AppxPackage $old -ErrorAction Stop; $pkg = Get-AppxPackage -Name $name; Result "Install (older test package 2.0.0)" ($pkg -ne $null) "$($pkg.PackageFullName)" }
catch { Result "Install (older test package 2.0.0)" $false $_.Exception.Message }
$pkg = Get-AppxPackage -Name $name
$pfn = $pkg.PackageFamilyName

function InPackage($exe, $arguments, $seconds = 120) {
  # Runs a program inside the package's container (with its identity), like the app itself.
  Invoke-CommandInDesktopPackage -PackageFamilyName $pfn -AppId App -Command $exe -Args $arguments -PreventBreakaway
  Start-Sleep -Seconds $seconds
}

$work = "C:\ibramc-qa"
New-Item -ItemType Directory -Force $work | Out-Null
Copy-Item "$Samples\*" $work -Force
$pwsh = (Get-Command pwsh).Source

# 4. User data written by the packaged app (to %APPDATA%\IBMC, which Windows keeps per package).
$marker = @"
New-Item -ItemType Directory -Force "`$env:APPDATA\IBMC" | Out-Null
Set-Content "`$env:APPDATA\IBMC\qa-marker.txt" "kept"
Get-Content "`$env:APPDATA\IBMC\qa-marker.txt" | Set-Content "$work\marker-before.txt"
"@
Set-Content "$work\marker.ps1" $marker
if ($pfn) { InPackage $pwsh "-NoProfile -File $work\marker.ps1" 20 }
$redirected = Join-Path $env:LOCALAPPDATA "Packages\$pfn\LocalCache\Roaming\IBMC\qa-marker.txt"
Result "Packaged app data goes to the package's own folder" (Test-Path $redirected) $redirected

# 5. Upgrade to this build.
try { Add-AppxPackage $new -ErrorAction Stop; $pkg = Get-AppxPackage -Name $name; Result "Upgrade 2.0.0 → $Version" ($pkg.Version -eq "$Version.0") "installed $($pkg.Version)" }
catch { Result "Upgrade 2.0.0 → $Version" $false $_.Exception.Message }
$pkg = Get-AppxPackage -Name $name
if (!$pkg) { try { Add-AppxPackage $new -ErrorAction Stop; $pkg = Get-AppxPackage -Name $name; Result "Install this build directly" ($pkg -ne $null) "$($pkg.Version)" } catch { Result "Install this build directly" $false $_.Exception.Message } }
$pfn = $pkg.PackageFamilyName
$installed = $pkg.InstallLocation
Result "User data kept after upgrade" (Test-Path $redirected) $redirected

# 6. Start it the way Windows does (Start menu) and see it running from the package.
Start-Process "shell:AppsFolder\$pfn!App"
Start-Sleep 15
$running = Get-Process IBMC -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "*WindowsApps*" }
Result "Starts from the Start menu entry" ($running -ne $null) ($running | ForEach-Object Path | Select-Object -First 1)
try {
  Add-Type -AssemblyName System.Windows.Forms, System.Drawing
  $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
  $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  [System.Drawing.Graphics]::FromImage($bmp).CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
  $bmp.Save((Join-Path $Out "packaged-app-running.png"))
} catch {}
$running | Stop-Process -Force -ErrorAction SilentlyContinue

# 7. Microsoft Store update check from inside the package (sideloaded, so the Store has no listing for it yet).
InPackage "$installed\IBMC.exe" "--qa-store-update $work\store-update.txt" 40
$probe = Get-Content "$work\store-update.txt" -Raw -ErrorAction SilentlyContinue
Result "Update check uses Microsoft Store (StoreContext), not GitHub" ($probe -match '^store-(ok|error)') ($probe -replace "`r?`n", " ; ")

# 8. Conversions inside the package with the bundled tools.
$conv = @"
`$cli = "$installed\ibmc-cli.exe"
`$log = "$work\conversions.txt"
foreach (`$f in "clip.mp4", "song.mp3", "photo.jpg", "doc.pdf") {
  `$id = ((& `$cli list "$work\`$f") | Where-Object { `$_ -match '^Convert: ' } | Select-Object -First 1) -replace '^Convert: ', '' -split ' ' | Select-Object -First 1
  `$copy = "$work\conv-`$f"; Copy-Item "$work\`$f" `$copy -Force
  `$outFiles = & `$cli run `$id `$copy 2>&1
  `$ok = (`$LASTEXITCODE -eq 0) -and (`$outFiles | Where-Object { `$_ -and (Test-Path `$_) -and (Get-Item `$_).Length -gt 0 })
  Add-Content `$log "`$f|`$id|`$ok|`$(`$outFiles -join ' ')"
}
"@
Set-Content "$work\conv.ps1" $conv
Remove-Item "$work\conversions.txt" -ErrorAction SilentlyContinue
InPackage $pwsh "-NoProfile -File $work\conv.ps1" 180
foreach ($line in (Get-Content "$work\conversions.txt" -ErrorAction SilentlyContinue)) {
  $p = $line -split '\|'
  Result "Convert $($p[0]) inside the package ($($p[1]))" ($p[2] -eq "True") $p[3]
}
if (!(Test-Path "$work\conversions.txt")) { Result "Conversions inside the package" $false "no result file (the in-package run did not finish)" }

# 9. Right-click entry: Windows registers the package's file-type verb for the user.
$progids = Get-Item "HKCU:\Software\Classes\.mp4\OpenWithProgids" -ErrorAction SilentlyContinue
$appx = $progids.Property | Where-Object { $_ -like "AppX*" }
$verb = $appx | Where-Object { Test-Path "HKCU:\Software\Classes\$_\Shell\ibramc" }
Result "Right-click 'Ibra MC' verb registered for .mp4" ($verb -ne $null) (($verb | Select-Object -First 1) ?? "no AppX verb found")

# 10. The original edition's registry entries are left alone by the package.
$originalVerb = Test-Path "HKCU:\Software\Classes\*\shell\IBMC"
Result "Store package did not write the original edition's right-click keys" (-not $originalVerb) "HKCU\Software\Classes\*\shell\IBMC present: $originalVerb"

# 11. Uninstall.
try {
  if (!$pkg) { throw "the package is not installed" }
  Remove-AppxPackage $pkg.PackageFullName -ErrorAction Stop
  Start-Sleep 5
  $gone = (Get-AppxPackage -Name $name) -eq $null
  Result "Uninstall" $gone "package removed: $gone; data folder removed: $(!(Test-Path (Join-Path $env:LOCALAPPDATA "Packages\$pfn")))"
} catch { Result "Uninstall" $false $_.Exception.Message }

# 12. Windows App Certification Kit, when the runner has it.
$appcert = "${env:ProgramFiles(x86)}\Windows Kits\10\App Certification Kit\appcert.exe"
if (Test-Path $appcert) {
  $report = Join-Path $Out "WACK-report.xml"
  & $appcert reset | Out-Null
  $p = Start-Process $appcert -ArgumentList "test", "-appxpackagepath", "`"$new`"", "-reportoutputpath", "`"$report`"" -PassThru -NoNewWindow
  if (!$p.WaitForExit(1800000)) { $p.Kill(); Result "Windows App Certification Kit" $false "timed out after 30 minutes" }
  elseif (Test-Path $report) {
    $overall = ([xml](Get-Content $report -Raw)).REPORT.OVERALL_RESULT
    Result "Windows App Certification Kit" ($overall -eq "PASS") "overall: $overall (report: WACK-report.xml)"
  } else { Result "Windows App Certification Kit" $false "no report written (exit $($p.ExitCode))" }
} else { Result "Windows App Certification Kit" $null "appcert.exe is not installed on the build machine" }

$md = @("| Test | Result | Detail |", "|---|---|---|") + ($results | ForEach-Object { "| $($_.Test) | $($_.Result) | $(($_.Detail -replace '\|', '/').Trim()) |" })
$md | Set-Content (Join-Path $Out "store-tests.md") -Encoding utf8
$results | ConvertTo-Json | Set-Content (Join-Path $Out "store-tests.json") -Encoding utf8
Get-Content (Join-Path $Out "store-tests.md")
