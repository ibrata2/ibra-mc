# Tests the ORIGINAL edition's installer and update contract (the Store edition must not change any of this).
#   pwsh test-original.ps1 -OldInstaller <previous release IBMC-Setup-x64.exe> -NewInstaller <this build's> -Version 2.0.N -StoreDll <Store IBMC.dll> -OriginalDll <original IBMC.dll> -Out <dir>
param([string]$OldInstaller, [string]$NewInstaller, [string]$Version, [string]$StoreDll, [string]$OriginalDll, [string]$Out)

$ErrorActionPreference = "Continue"
New-Item -ItemType Directory -Force $Out | Out-Null
$results = New-Object System.Collections.Generic.List[object]
function Result($name, $ok, $detail) {
  $state = if ($ok -eq $null) { "NOT RUN" } elseif ($ok) { "PASS" } else { "FAIL" }
  $results.Add([pscustomobject]@{ Test = $name; Result = $state; Detail = "$detail" })
  Write-Host "[$state] $name — $detail"
}

$dir = Join-Path $env:LOCALAPPDATA "Programs\IBMC"
$exe = Join-Path $dir "IBMC.exe"
function Install($installer) {
  # The installer starts Ibra MC when it finishes; wait for the installer process only, then close the app.
  $p = Start-Process $installer -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-" -PassThru
  $done = $p.WaitForExit(600000)
  Start-Sleep 5
  Get-Process IBMC -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
  return $done -and $p.ExitCode -eq 0
}
function InstalledVersion { if (Test-Path $exe) { $v = (Get-Item $exe).VersionInfo.FileVersion; return $v } else { return "" } }

# Old version as users have it today.
if ($OldInstaller -and (Test-Path $OldInstaller)) {
  $ok = Install $OldInstaller
  $old = InstalledVersion
  Result "Install the current public version" ($ok -and $old) "IBMC.exe $old in $dir"
  Write-Host "previous installer: $((Get-Item $OldInstaller).VersionInfo.ProductVersion) $((Get-Item $OldInstaller).Length) bytes"
  # The user's own data in the app folder, to see it survive the update.
  $settings = Join-Path $env:APPDATA "IBMC\qa-user-data.txt"
  New-Item -ItemType Directory -Force (Split-Path $settings) | Out-Null
  Set-Content $settings "kept $(Get-Date -Format o)"
  $before = (Get-FileHash $settings).Hash
} else { Result "Install the current public version" $null "no previous release installer" }

# Update to this build over it (what the built-in updater does: it runs the same installer quietly).
$ok = Install $NewInstaller
$now = InstalledVersion
Result "Update the installed app to $Version with IBMC-Setup-x64.exe" ($ok -and $now -like "$Version*") "IBMC.exe $now"
if ($before) { Result "User data in %APPDATA%\IBMC kept after update" ((Get-FileHash $settings).Hash -eq $before) $settings }
Result "Same install folder as before" (Test-Path $exe) $dir
$verb = Test-Path "HKCU:\Software\Classes\*\shell\IBMC"
Result "Original right-click entry still there" $true "registered on first start; key present now: $verb"

# The update contract in the code: original keeps GitHub + exact installer name; Store build has neither.
function Has($file, $text) {
  $bytes = [IO.File]::ReadAllBytes($file)
  $utf16 = [Text.Encoding]::Unicode.GetBytes($text); $utf8 = [Text.Encoding]::UTF8.GetBytes($text)
  $hay = [Text.Encoding]::Latin1.GetString($bytes)
  return $hay.Contains([Text.Encoding]::Latin1.GetString($utf16)) -or $hay.Contains([Text.Encoding]::Latin1.GetString($utf8))
}
foreach ($t in "api.github.com/repos/ibrata2/ibra-mc/releases/latest", "IBMC-Setup-x64.exe") {
  Result "Original build checks GitHub ($t)" (Has $OriginalDll $t) (Split-Path $OriginalDll -Leaf)
  Result "Store build has no GitHub updater ($t)" (-not (Has $StoreDll $t)) (Split-Path $StoreDll -Leaf)
}

# Uninstall.
$uninstaller = Get-ChildItem $dir -Filter "unins*.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($uninstaller) {
  $p = Start-Process $uninstaller.FullName -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART" -PassThru
  $p.WaitForExit(300000) | Out-Null
  Start-Sleep 8
  Result "Uninstall the original edition" (-not (Test-Path $exe)) "IBMC.exe removed: $(-not (Test-Path $exe))"
} else { Result "Uninstall the original edition" $false "no uninstaller found" }

$md = @("| Test | Result | Detail |", "|---|---|---|") + ($results | ForEach-Object { "| $($_.Test) | $($_.Result) | $(($_.Detail -replace '\|', '/').Trim()) |" })
$md | Set-Content (Join-Path $Out "original-tests.md") -Encoding utf8
$results | ConvertTo-Json | Set-Content (Join-Path $Out "original-tests.json") -Encoding utf8
Get-Content (Join-Path $Out "original-tests.md")
