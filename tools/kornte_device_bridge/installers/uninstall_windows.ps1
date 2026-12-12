# Kornte Device Bridge — Windows Uninstaller
$TaskName = "KornteDeviceBridge"
if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
    Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "Removed scheduled task $TaskName." -ForegroundColor Green
}
$InstallDir = Join-Path $env:LOCALAPPDATA "Kornte\DeviceBridge"
if (Test-Path $InstallDir) {
    Remove-Item -Recurse -Force $InstallDir
    Write-Host "Removed $InstallDir." -ForegroundColor Green
}
