<#
.SYNOPSIS
    Builds, installs, and launches the Rehydrate Android app specifically on Google Pixel 10 Pro XL.
.DESCRIPTION
    Targets ONLY the Google Pixel 10 Pro XL (`mustang` / `Pixel_10_Pro_XL` / `SECONDARY_DEVICE_*`),
    explicitly refusing to fall back to Pixel 8 Pro (`husky`). Supports wireless ADB over Wi-Fi,
    automatic reconnection using `.env` / `scripts/.devices_cache.json`, Gradle debug/release builds,
    runtime permission grants, `adb reverse` setup, and launching on either the Phone screen (Display 0)
    or an attached 1080p external Desktop Mode display (`-Display desktop` or `-Display auto`).
.PARAMETER Address
    Optional explicit wireless ADB IP:Port for Pixel 10 Pro XL (e.g. "192.168.86.99:39039").
.PARAMETER Display
    Target display for app launch: "auto" (prefers active 1080p external desktop display if attached,
    otherwise phone display 0), "desktop" (external display), or "phone" (display 0). Default: "auto".
.PARAMETER SkipBuild
    Skip running Gradle if the APK already exists on disk.
.PARAMETER Release
    Build and install the release APK instead of debug.
.PARAMETER NoLaunch
    Install and configure permissions without launching the Activity.
.PARAMETER Logs
    Stream filtered Rehydrate logcat output after launching.
.PARAMETER PairAddress
    Optional IP:PairingPort for first-time Wireless Debugging pairing.
.PARAMETER PairCode
    Optional 6-digit Wi-Fi pairing code (used with -PairAddress).
.EXAMPLE
    .\phone\deploy10.ps1
.EXAMPLE
    .\phone\deploy10.ps1 -Display desktop -SkipBuild
.EXAMPLE
    .\phone\deploy10.ps1 -Address 192.168.86.99:39039 -Display phone -Logs
#>

[CmdletBinding()]
param(
    [string]$Address = "",

    [ValidateSet("auto", "desktop", "phone")]
    [string]$Display = "auto",

    [switch]$SkipBuild,
    [switch]$Release,
    [switch]$NoLaunch,
    [switch]$Logs,

    [string]$PairAddress = "",
    [string]$PairCode = ""
)

$ErrorActionPreference = "Stop"

$phoneDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $phoneDir
$envFile = Join-Path $projectRoot ".env"
$cacheFile = Join-Path $projectRoot "scripts\.devices_cache.json"
$gradlewPath = Join-Path $projectRoot "gradlew.bat"
$packageName = "com.rehydrate.app"
$mainActivity = "$packageName/.ui.MainActivity"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  REHYDRATE DEPLOYER -> PIXEL 10 PRO XL (mustang)" -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Cyan

if (-not (Get-Command adb -ErrorAction SilentlyContinue)) {
    Write-Host "[ERROR] 'adb' was not found on PATH. Install Android Platform-Tools and retry." -ForegroundColor Red
    exit 1
}

function Read-DotEnvValue([string]$key) {
    if (-not (Test-Path $envFile)) { return "" }
    try {
        foreach ($line in (Get-Content $envFile -ErrorAction SilentlyContinue)) {
            $t = $line.Trim()
            if ([string]::IsNullOrWhiteSpace($t) -or $t.StartsWith("#")) { continue }
            $idx = $t.IndexOf("=")
            if ($idx -le 0) { continue }
            $k = $t.Substring(0, $idx).Trim()
            if ($k -eq $key) {
                return $t.Substring($idx + 1).Trim().Trim("'`"")
            }
        }
    } catch {}
    return ""
}

function Read-Pixel10CachedAddress {
    if (-not (Test-Path $cacheFile)) { return "" }
    try {
        $parsed = Get-Content $cacheFile -Raw | ConvertFrom-Json
        if ($parsed -and $parsed.pixel_10_address) {
            return [string]$parsed.pixel_10_address
        }
    } catch {}
    return ""
}

function Save-Pixel10CachedAddress([string]$addr) {
    if ([string]::IsNullOrWhiteSpace($addr) -or -not ($addr -match '^\d+\.\d+\.\d+\.\d+:\d+$')) {
        return
    }
    try {
        $obj = if (Test-Path $cacheFile) { Get-Content $cacheFile -Raw | ConvertFrom-Json } else { [PSCustomObject]@{} }
        if ($null -eq $obj) { $obj = [PSCustomObject]@{} }
        if ($obj.PSObject.Properties["pixel_10_address"]) {
            $obj.pixel_10_address = $addr
        } else {
            $obj | Add-Member -NotePropertyName "pixel_10_address" -NotePropertyValue $addr -Force
        }
        $utf8NoBom = New-Object System.Text.UTF8Encoding $false
        [System.IO.File]::WriteAllText($cacheFile, (($obj | ConvertTo-Json -Depth 4) + "`n"), $utf8NoBom)
    } catch {}
}

function Get-ConnectedPixel10Devices {
    $rawLines = (& adb devices -l 2>$null) -split "`r?`n"
    $foundDevices = @()
    foreach ($line in $rawLines) {
        $t = $line.Trim()
        if ([string]::IsNullOrWhiteSpace($t) -or $t.StartsWith("List of") -or $t.StartsWith("*")) { continue }
        $parts = $t -split '\s+'
        if ($parts.Length -lt 2 -or $parts[1] -ne "device") { continue }

        $serial = $parts[0]
        $model = ""
        $product = ""
        $dev = ""
        foreach ($p in $parts) {
            if ($p.StartsWith("model:")) { $model = $p.Substring(6) }
            elseif ($p.StartsWith("product:")) { $product = $p.Substring(8) }
            elseif ($p.StartsWith("device:")) { $dev = $p.Substring(7) }
        }
        $blob = "$serial $model $product $dev $t".ToLowerInvariant()

        # Strictly exclude Pixel 8 / husky / shiba so we NEVER deploy to the wrong phone
        if ($blob -match "pixel_8|pixel 8|husky|shiba|39101") {
            continue
        }

        if ($blob -match "pixel_10|pixel 10|mustang|frankel|63100|100\.64\.234\.121") {
            $isTailscaleIp = ($serial -match '^100\.\d+\.\d+\.\d+:\d+$')
            $isIpPort = ($serial -match '^\d+\.\d+\.\d+\.\d+:\d+$')
            $isMdns = ($serial -match '_adb-tls-connect\._tcp')
            $priority = if ($isTailscaleIp) { 0 } elseif ($isIpPort) { 1 } elseif (-not $isMdns) { 2 } else { 3 }
            $foundDevices += [PSCustomObject]@{
                Serial   = $serial
                Model    = if ($model) { $model } else { "Pixel_10_Pro_XL" }
                Product  = $product
                Priority = $priority
                IsIpPort = $isIpPort
                Raw      = $t
            }
        }
    }
    return @($foundDevices | Sort-Object Priority, Serial)
}

function Get-ExternalDesktopDisplayId([string]$serial) {
    try {
        $dump = (& adb -s $serial shell dumpsys display 2>$null) -join "`n"
        # Prefer active EXTERNAL viewport with >= 1280 width (e.g. 1920x1080 Desktop Mode monitor)
        $vpMatches = [regex]::Matches($dump, 'DisplayViewport\{type=EXTERNAL,\s*valid=true,\s*isActive=true,\s*displayId=(\d+)[^}]*deviceWidth=(\d+),\s*deviceHeight=(\d+)')
        foreach ($m in $vpMatches) {
            $dId = [int]$m.Groups[1].Value
            $w = [int]$m.Groups[2].Value
            $h = [int]$m.Groups[3].Value
            if ($dId -gt 0 -and $w -ge 1280) {
                return [PSCustomObject]@{ DisplayId = $dId; Width = $w; Height = $h }
            }
        }
        $infoMatches = [regex]::Matches($dump, 'DisplayInfo\{[^}]*displayId\s+(\d+)[^}]*real\s+(\d+)\s*x\s*(\d+)[^}]*state\s+ON[^}]*type\s+EXTERNAL')
        foreach ($m in $infoMatches) {
            $dId = [int]$m.Groups[1].Value
            $w = [int]$m.Groups[2].Value
            $h = [int]$m.Groups[3].Value
            if ($dId -gt 0 -and $w -ge 1280) {
                return [PSCustomObject]@{ DisplayId = $dId; Width = $w; Height = $h }
            }
        }
    } catch {}
    return $null
}

# Optional first-time Wi-Fi pairing
if (-not [string]::IsNullOrWhiteSpace($PairAddress) -and -not [string]::IsNullOrWhiteSpace($PairCode)) {
    Write-Host "`n[Pair] Pairing Pixel 10 Pro XL at $PairAddress..." -ForegroundColor Yellow
    & adb pair $PairAddress $PairCode
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] Wireless ADB pairing failed." -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

# Step 1: Locate or connect to Pixel 10 Pro XL ONLY
Write-Host "`n[1/5] Locating Pixel 10 Pro XL via ADB..." -ForegroundColor Yellow

if (-not [string]::IsNullOrWhiteSpace($Address)) {
    Write-Host "  Connecting to explicit address $Address..." -ForegroundColor Cyan
    $null = & adb connect $Address 2>&1
    Start-Sleep -Milliseconds 600
}

$p10Devices = @(Get-ConnectedPixel10Devices)

if ($p10Devices.Count -eq 0) {
    $envSerial = Read-DotEnvValue "SECONDARY_DEVICE_SERIAL"
    $envHost = Read-DotEnvValue "SECONDARY_DEVICE_HOST"
    $envPort = Read-DotEnvValue "SECONDARY_DEVICE_PORT"
    $envAddr = if ($envSerial) { $envSerial } elseif ($envHost -and $envPort) { "${envHost}:${envPort}" } else { "" }
    $cachedAddr = Read-Pixel10CachedAddress

    $candidates = @($envAddr, $cachedAddr) | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } | Select-Object -Unique
    foreach ($cand in $candidates) {
        Write-Host "  Attempting wireless ADB connect to Pixel 10 Pro XL ($cand)..." -ForegroundColor Cyan
        $null = & adb connect $cand 2>&1
        Start-Sleep -Milliseconds 700
        $p10Devices = @(Get-ConnectedPixel10Devices)
        if ($p10Devices.Count -gt 0) { break }
    }
}

if ($p10Devices.Count -eq 0) {
    Write-Host "`n[ERROR] Pixel 10 Pro XL was not found via ADB." -ForegroundColor Red
    Write-Host "  (Pixel 8 Pro devices are intentionally ignored by deploy10.ps1.)" -ForegroundColor DarkYellow
    Write-Host "  Enable Wireless debugging on Pixel 10 Pro XL and pass its IP:Port:" -ForegroundColor Yellow
    Write-Host "    .\phone\deploy10.ps1 -Address <PIXEL10_IP:PORT>" -ForegroundColor Cyan
    exit 1
}

$target = $p10Devices[0]
if (-not [string]::IsNullOrWhiteSpace($Address)) {
    $exact = $p10Devices | Where-Object { $_.Serial -eq $Address } | Select-Object -First 1
    if ($exact) { $target = $exact }
}

$serial = $target.Serial
$propModel = ((& adb -s $serial shell getprop ro.product.model 2>$null) | Out-String).Trim()
$propAndroid = ((& adb -s $serial shell getprop ro.build.version.release 2>$null) | Out-String).Trim()
if ([string]::IsNullOrWhiteSpace($propModel)) { $propModel = $target.Model }

# Final safety assertion: never deploy to a Pixel 8
if ($propModel -match "Pixel 8|husky|shiba") {
    Write-Host "[ERROR] Safety guard tripped: serial '$serial' reported model '$propModel' (not Pixel 10 Pro XL)." -ForegroundColor Red
    exit 1
}

Write-Host "  Target Locked : $propModel (Android $propAndroid)" -ForegroundColor Green
Write-Host "  ADB Serial    : $serial" -ForegroundColor Cyan
if ($target.IsIpPort) {
    Save-Pixel10CachedAddress $serial
}

# Step 2: Build APK
$variant = if ($Release) { "release" } else { "debug" }
$gradleTask = if ($Release) { ":app:assembleRelease" } else { ":app:assembleDebug" }
$apkName = if ($Release) { "app-release.apk" } else { "app-debug.apk" }
$apkPath = Join-Path $projectRoot "app\build\outputs\apk\$variant\$apkName"

if ($SkipBuild -and (Test-Path $apkPath)) {
    Write-Host "`n[2/5] Skipping Gradle build (-SkipBuild); using existing APK:" -ForegroundColor Yellow
    Write-Host "  $apkPath" -ForegroundColor DarkCyan
} else {
    Write-Host "`n[2/5] Building Rehydrate ($variant) APK with Gradle ($gradleTask)..." -ForegroundColor Yellow
    if (-not (Test-Path $gradlewPath)) {
        Write-Host "[ERROR] gradlew.bat not found at $gradlewPath" -ForegroundColor Red
        exit 1
    }
    Push-Location $projectRoot
    try {
        & $gradlewPath $gradleTask
        if ($LASTEXITCODE -ne 0) {
            Write-Host "[ERROR] Gradle build failed with exit code $LASTEXITCODE." -ForegroundColor Red
            exit $LASTEXITCODE
        }
    } finally {
        Pop-Location
    }
}

if (-not (Test-Path $apkPath)) {
    Write-Host "[ERROR] Expected APK not found after build: $apkPath" -ForegroundColor Red
    exit 1
}

$apkSizeMb = [math]::Round((Get-Item $apkPath).Length / 1MB, 2)
Write-Host "  APK Ready     : $apkPath ($apkSizeMb MB)" -ForegroundColor Green

# Step 3: Install APK onto Pixel 10 Pro XL
Write-Host "`n[3/5] Installing APK onto $propModel ($serial)..." -ForegroundColor Yellow
& adb -s $serial install -r -t $apkPath
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] adb install failed on $serial (exit $LASTEXITCODE)." -ForegroundColor Red
    exit $LASTEXITCODE
}
Write-Host "  Install OK." -ForegroundColor Green

# Step 4: Configure Permissions, Doze Whitelist, Tailscale Monitor Service & ADB Reverse Tunnel
Write-Host "`n[4/5] Configuring permissions, Tailscale background monitor & ADB reverse tunnel..." -ForegroundColor Yellow
$null = & adb -s $serial shell appops set $packageName SYSTEM_ALERT_WINDOW allow 2>&1
$null = & adb -s $serial shell pm grant $packageName android.permission.POST_NOTIFICATIONS 2>&1
$null = & adb -s $serial shell dumpsys deviceidle whitelist "+$packageName" 2>&1
$null = & adb -s $serial shell dumpsys deviceidle whitelist "+com.tailscale.ipn" 2>&1
$null = & adb -s $serial shell am start-foreground-service -n "$packageName/.monitor.TailscaleNotificationService" 2>&1
$revOut = & adb -s $serial reverse tcp:8000 tcp:8000 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "  adb reverse tcp:8000 -> tcp:8000 active." -ForegroundColor Cyan
} else {
    Write-Host "  adb reverse skipped ($revOut); app will connect over LAN Wi-Fi." -ForegroundColor DarkYellow
}

# Step 5: Launch on Phone or 1080p External Desktop Display
if (-not $NoLaunch) {
    $extDisp = Get-ExternalDesktopDisplayId $serial
    $launchDisplayId = 0
    $launchModeLabel = "Phone Display (Display 0)"

    if ($Display -eq "desktop") {
        if ($null -ne $extDisp) {
            $launchDisplayId = $extDisp.DisplayId
            $launchModeLabel = "Desktop Mode Display $($extDisp.DisplayId) ($($extDisp.Width)x$($extDisp.Height))"
        } else {
            Write-Host "  [WARN] No active external 1080p display detected; launching on Phone Display 0." -ForegroundColor DarkYellow
        }
    } elseif ($Display -eq "auto" -and $null -ne $extDisp) {
        $launchDisplayId = $extDisp.DisplayId
        $launchModeLabel = "Auto-Detected Desktop Mode Display $($extDisp.DisplayId) ($($extDisp.Width)x$($extDisp.Height))"
    }

    Write-Host "`n[5/5] Launching Rehydrate on $launchModeLabel..." -ForegroundColor Yellow
    if ($launchDisplayId -gt 0) {
        # Launch fresh (-S) and maximized (--windowingMode 1) on the external 1080p Desktop Mode display
        & adb -s $serial shell am start -S --display $launchDisplayId --windowingMode 1 -W -n $mainActivity
        if ($LASTEXITCODE -ne 0) {
            & adb -s $serial shell am start -S --display $launchDisplayId -W -n $mainActivity
        }
    } else {
        & adb -s $serial shell am start -S --display 0 -W -n $mainActivity
    }
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[WARN] Targeted launch returned exit $LASTEXITCODE; retrying default launch..." -ForegroundColor DarkYellow
        & adb -s $serial shell am start -n $mainActivity
    }
} else {
    Write-Host "`n[5/5] Launch skipped (-NoLaunch)." -ForegroundColor DarkCyan
}

Write-Host "`n[SUCCESS] Rehydrate deployed to $propModel ($serial)!" -ForegroundColor Green

if ($Logs) {
    Write-Host "`nStreaming logcat for $propModel (Ctrl+C to stop)..." -ForegroundColor Cyan
    & adb -s $serial logcat -v time -s "Rehydrate:*" "FloatingOverlayService:*" "KioskManager:*" "AndroidRuntime:E"
}
