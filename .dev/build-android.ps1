# Build a signed Keel Android release APK.
# The version name and version code come from the git tag via scripts/version_tag.py.
# Signing values are read from the environment, or from %LOCALAPPDATA%\Keel\android-signing.env,
# and are never printed. -NoBump is accepted so older commands still run; the tag decides the version.
param(
    [switch]$NoBump,
    [string]$Destination
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$Mobile = Join-Path $Root "mobile"
$AppJson = Join-Path $Mobile "app.json"
$Windows = $env:OS -eq "Windows_NT"
$SigningNames = @(
    "KEEL_ANDROID_KEYSTORE_PATH",
    "KEEL_ANDROID_KEYSTORE_PASSWORD",
    "KEEL_ANDROID_KEY_ALIAS",
    "KEEL_ANDROID_KEY_PASSWORD"
)

function Fail([string]$Message) {
    Write-Host "error: $Message" -ForegroundColor Red
    exit 1
}

function Test-SigningEnv {
    foreach ($name in $SigningNames) {
        if (-not [Environment]::GetEnvironmentVariable($name)) {
            return $false
        }
    }
    return $true
}

if (-not (Test-Path -LiteralPath $AppJson)) {
    Fail "mobile/app.json was not found. Run this from the Keel repository."
}

if (-not (Test-SigningEnv)) {
    if (-not $env:LOCALAPPDATA) {
        Fail "set KEEL_ANDROID_KEYSTORE_PATH, KEEL_ANDROID_KEYSTORE_PASSWORD, KEEL_ANDROID_KEY_ALIAS, and KEEL_ANDROID_KEY_PASSWORD"
    }
    $SigningEnv = Join-Path (Join-Path $env:LOCALAPPDATA "Keel") "android-signing.env"
    if (-not (Test-Path -LiteralPath $SigningEnv)) {
        Fail "signing file not found at $SigningEnv"
    }
    Get-Content -LiteralPath $SigningEnv | ForEach-Object {
        if ($_ -match '^\s*([^#=]+)=(.*)$') {
            Set-Item -Path "env:$($matches[1].Trim())" -Value $matches[2].Trim().Trim('"')
        }
    }
}
foreach ($name in $SigningNames) {
    if (-not [Environment]::GetEnvironmentVariable($name)) {
        Fail "$name is missing from the signing environment"
    }
}
if (-not (Test-Path -LiteralPath $env:KEEL_ANDROID_KEYSTORE_PATH)) {
    Fail "keystore file is missing"
}

if (-not $env:JAVA_HOME) {
    $jdk = "C:\Program Files\Microsoft\jdk-17.0.20.101-hotspot"
    if ($Windows -and (Test-Path -LiteralPath $jdk)) {
        $env:JAVA_HOME = $jdk
    } else {
        Fail "JDK 17 was not found. Set JAVA_HOME."
    }
}
if (-not $env:ANDROID_HOME) {
    if ($Windows) {
        $sdk = Join-Path $env:LOCALAPPDATA "Android\Sdk"
        if (Test-Path -LiteralPath $sdk) {
            $env:ANDROID_HOME = $sdk
        }
    }
    if (-not $env:ANDROID_HOME) {
        Fail "Android SDK was not found. Set ANDROID_HOME."
    }
}

$versionScript = Join-Path $Root "scripts/version_tag.py"
$versionLines = @(& python $versionScript android | Where-Object { $_ -and $_.ToString().Trim() })
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($versionLines.Count -lt 2) {
    Fail "version script did not return a name and a version code"
}
$versionName = $versionLines[0].ToString().Trim()
$versionCode = [int]$versionLines[1].ToString().Trim()
Write-Host "Android version: $versionName ($versionCode)"

if (-not $Destination) {
    if ($env:LOCALAPPDATA) {
        $Destination = Join-Path $env:LOCALAPPDATA "Keel\keel-shell.apk"
    } else {
        $home = if ($env:HOME) { $env:HOME } else { $env:USERPROFILE }
        $Destination = Join-Path $home ".local/share/Keel/keel-shell.apk"
    }
}

$originalApp = [System.IO.File]::ReadAllText($AppJson)
$appText = $originalApp
if ($appText -notmatch '"version"\s*:\s*"[^"]+"') {
    Fail "version was not found in mobile/app.json"
}
if ($appText -notmatch '"versionCode"\s*:\s*\d+') {
    Fail "versionCode was not found in mobile/app.json"
}
$appText = [regex]::Replace($appText, '("version"\s*:\s*")[^"]+"', "`${1}$versionName`"", 1)
$appText = [regex]::Replace($appText, '("versionCode"\s*:\s*)\d+', "`${1}$versionCode", 1)
$utf8 = New-Object System.Text.UTF8Encoding $false

Push-Location $Mobile
try {
    [System.IO.File]::WriteAllText($AppJson, $appText, $utf8)
    # A bare `npx expo` with no local install downloads the newest Expo, which is not this app's SDK.
    if (-not (Test-Path -LiteralPath "node_modules/expo/package.json")) {
        Write-Host "Installing mobile dependencies..."
        npm ci
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    & node "./node_modules/expo/bin/cli" prebuild --platform android --clean --no-install
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    $gradle = if ($Windows) { ".\android\gradlew.bat" } else { "./android/gradlew" }
    if (-not $Windows) {
        & chmod +x $gradle
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    & $gradle -p android assembleRelease --no-daemon
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Pop-Location
    [System.IO.File]::WriteAllText($AppJson, $originalApp, $utf8)
}

$built = Join-Path $Mobile "android/app/build/outputs/apk/release/app-release.apk"
if (-not (Test-Path -LiteralPath $built)) {
    Fail "Gradle did not produce $built"
}
$signerName = if ($Windows) { "apksigner.bat" } else { "apksigner" }
$apksigner = Get-ChildItem -Path (Join-Path $env:ANDROID_HOME "build-tools") -Recurse -Filter $signerName |
    Sort-Object FullName -Descending |
    Select-Object -First 1
if ($null -eq $apksigner) {
    Fail "apksigner was not found under ANDROID_HOME"
}
$cert = & $apksigner.FullName verify --print-certs $built 2>&1 | Out-String
if ($cert -notmatch 'CN=Keel') {
    Fail "APK is not signed with the Keel certificate"
}

New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Destination) | Out-Null
Copy-Item -LiteralPath $built -Destination $Destination -Force
$item = Get-Item -LiteralPath $Destination
$link = "file:///" + ($item.FullName -replace '\\', '/')

Write-Host ""
Write-Host "Signed with the Keel certificate."
Write-Host "APK:  $($item.FullName)"
Write-Host "Size: $([math]::Round($item.Length / 1MB, 1)) MB"
Write-Host "Link: $link"
