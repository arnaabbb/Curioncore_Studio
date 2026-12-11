# Launch CurionCore Mobile PWA on local Wi-Fi so Android Chrome can connect and install it.
$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $RootDir ".venv\Scripts\python.exe"

if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtualenv Python not found at $PythonExe. Run from the main ContenCreation environment."
}

$LocalIp = (Get-NetIPAddress -AddressFamily IPv4 |
    Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" -and $_.InterfaceAlias -notlike "*Loopback*" -and $_.InterfaceAlias -notlike "*vEthernet*" } |
    Select-Object -First 1 -ExpandProperty IPAddress)

Write-Host ""
Write-Host "=== CurionCore Mobile PWA (Wi-Fi Mode) ===" -ForegroundColor Green
if ($LocalIp) {
    Write-Host "Open on your Android phone (same Wi-Fi): http://${LocalIp}:8010" -ForegroundColor Yellow
} else {
    Write-Host "Open on your Android phone using your PC's Wi-Fi IPv4 on port 8010." -ForegroundColor Yellow
}
Write-Host "Local browser preview: http://127.0.0.1:8010"
Write-Host ""

Set-Location $PSScriptRoot
& $PythonExe -m uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8010
