# Launch the Medium Phone Android emulator used for Keel mobile development.
# If that emulator is already running, this exits without starting a second one.
$ErrorActionPreference = "Stop"

$Avd = "Medium_Phone_API_37.0"
$BootTimeoutSeconds = 180

function Fail([string]$Message) {
    Write-Host "error: $Message" -ForegroundColor Red
    exit 1
}

if (-not $env:ANDROID_HOME) {
    $sdk = Join-Path $env:LOCALAPPDATA "Android\Sdk"
    if (-not (Test-Path -LiteralPath $sdk)) {
        Fail "Android SDK was not found. Set ANDROID_HOME."
    }
    $env:ANDROID_HOME = $sdk
}

$Emulator = Join-Path $env:ANDROID_HOME "emulator\emulator.exe"
$Adb = Join-Path $env:ANDROID_HOME "platform-tools\adb.exe"
if (-not (Test-Path -LiteralPath $Emulator)) {
    Fail "emulator was not found at $Emulator"
}
if (-not (Test-Path -LiteralPath $Adb)) {
    Fail "adb was not found at $Adb"
}

function Get-EmulatorSerials {
    $lines = & $Adb devices
    $found = @()
    foreach ($line in @($lines)) {
        if ($line -match '^(emulator-\d+)\s+(\S+)') {
            $found += [pscustomobject]@{ Serial = $Matches[1]; State = $Matches[2] }
        }
    }
    return $found
}

function Test-BootCompleted([string]$Serial) {
    $raw = & $Adb -s $Serial shell getprop sys.boot_completed 2>&1 | Out-String
    return $raw.Trim() -eq "1"
}

function Wait-ForBoot([string]$Serial) {
    $deadline = (Get-Date).AddSeconds($BootTimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-BootCompleted $Serial) {
            return
        }
        Start-Sleep -Seconds 2
    }
    Fail "emulator $Serial did not finish booting within $BootTimeoutSeconds seconds. The window may still be starting."
}

& $Adb start-server | Out-Null
$running = @(Get-EmulatorSerials | Where-Object { $_.State -eq "device" -or $_.State -eq "offline" })
if ($running.Count -eq 0) {
    Write-Host "Starting $Avd..."
    Start-Process -FilePath $Emulator -WorkingDirectory (Split-Path -Parent $Emulator) -ArgumentList @(
        "-avd", $Avd,
        "-netdelay", "none",
        "-netspeed", "full"
    )
    $deadline = (Get-Date).AddSeconds($BootTimeoutSeconds)
    while ((Get-Date) -lt $deadline -and $running.Count -eq 0) {
        Start-Sleep -Seconds 2
        $running = @(Get-EmulatorSerials)
    }
    if ($running.Count -eq 0) {
        Fail "emulator process started but adb never saw it."
    }
} else {
    Write-Host "Emulator already running."
}

$serial = $running[0].Serial
Wait-ForBoot $serial
Write-Host "Emulator is ready: $serial"
Write-Host "From the emulator, this PC is http://10.0.2.2:8000"
