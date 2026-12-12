# Kornte Device Bridge v2.0.0 — Windows Installer & Service Registration
param(
    [string]$ServerUrl = "",
    [string]$PairingCode = "",
    [string]$BridgeName = "$env:COMPUTERNAME Bridge",
    [int]$Port = 8765
)

$ErrorActionPreference = "Stop"
$InstallDir = Join-Path $env:LOCALAPPDATA "Kornte\DeviceBridge"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..\..")
$BridgeScript = Join-Path $RepoRoot "tools\kornte_device_bridge\bridge.py"

Write-Host "=== Kornte Device Bridge v2.0.0 Windows Installer ===" -ForegroundColor Cyan

$PythonExe = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $PythonExe) {
    throw "Python 3.9+ was not found on PATH. Install Python 3.9+ and re-run this installer."
}

New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
$RunnerBat = Join-Path $InstallDir "start_bridge.bat"
$OriginArg = if ($ServerUrl) { "--allow-origin $($ServerUrl.TrimEnd('/'))" } else { "" }
@"
@echo off
"$PythonExe" "$BridgeScript" run --host 127.0.0.1 --port $Port $OriginArg
"@ | Set-Content -Path $RunnerBat -Encoding ASCII

if ($ServerUrl -and $PairingCode) {
    Write-Host "Pairing bridge with $ServerUrl ..." -ForegroundColor Yellow
    & $PythonExe $BridgeScript pair --server $ServerUrl --code $PairingCode --name $BridgeName
    if ($LASTEXITCODE -ne 0) {
        throw "Pairing failed. Verify ServerUrl and PairingCode and retry."
    }
}

$TaskName = "KornteDeviceBridge"
$Action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$RunnerBat`""
$Trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Description "Kornte Biometrics Local Device Bridge Service" -Force | Out-Null
Start-ScheduledTask -TaskName $TaskName

Start-Sleep -Seconds 2
try {
    $resp = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 5
    Write-Host "Bridge is RUNNING (UID: $($resp.bridge_uid), Version: $($resp.version), Paired: $($resp.paired))" -ForegroundColor Green
} catch {
    Write-Warning "Scheduled task registered, but /health check did not respond yet. Check Task Scheduler '$TaskName'."
}
