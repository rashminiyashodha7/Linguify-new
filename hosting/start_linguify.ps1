# Starts the whole Linguify system: five services on Waitress (127.0.0.1 only) and the gateway, which
# serves the built web client and the API on one address. Logs go to hosting\logs.
# usage:  powershell -ExecutionPolicy Bypass -File start_linguify.ps1 [-Build] [-Port 8080] [-LocalOnly]
param([switch]$Build, [int]$Port = 8080, [switch]$LocalOnly)
$ErrorActionPreference = 'Stop'
$hosting = $PSScriptRoot
$root = Split-Path $hosting
$logs = Join-Path $hosting 'logs'
$pids = Join-Path $hosting 'pids.txt'
New-Item -ItemType Directory -Force $logs | Out-Null
$env:PYTHONUNBUFFERED = '1'  # service messages reach the logs immediately

if (Test-Path $pids) { & (Join-Path $hosting 'stop_linguify.ps1') }

$web = Join-Path $root 'linguify-frontend-web-main'
if ($Build -or -not (Test-Path (Join-Path $web 'dist\index.html'))) {
    Write-Host 'Building the web client...'
    Push-Location $web
    try { npm run build; if ($LASTEXITCODE) { throw 'web build failed' } } finally { Pop-Location }
}

$services = @(
    @{ Name = 'identity';     Dir = 'linguify-identity-svc--main';    Port = 5001 },
    @{ Name = 'orchestrator'; Dir = 'linguify-orchestrator-svc-main'; Port = 5002 },
    @{ Name = 'assessment';   Dir = 'linguify-assessment-svc-main';   Port = 5003 },
    @{ Name = 'learning';     Dir = 'linguify-learning-svc-main';     Port = 5004 },
    @{ Name = 'portal';       Dir = 'linguify-portal-svc-main';       Port = 5005 }
)
$started = @()
foreach ($s in $services) {
    $dir = Join-Path $root $s.Dir
    $py = Join-Path $dir '.venv\Scripts\python.exe'
    $p = Start-Process $py -ArgumentList @("`"$hosting\serve_service.py`"", "`"$dir`"", $s.Port) -WorkingDirectory $dir `
        -WindowStyle Hidden -PassThru -RedirectStandardOutput "$logs\$($s.Name).out.log" -RedirectStandardError "$logs\$($s.Name).log"
    $started += $p.Id
    Write-Host ("{0,-13} started (pid {1}, port {2})" -f $s.Name, $p.Id, $s.Port)
}
$bind = if ($LocalOnly) { '127.0.0.1' } else { '0.0.0.0' }
$gpy = Join-Path $root 'linguify-portal-svc-main\.venv\Scripts\python.exe'
$g = Start-Process $gpy -ArgumentList @("`"$hosting\gateway.py`"", '--host', $bind, '--port', $Port) -WorkingDirectory $hosting `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput "$logs\gateway.out.log" -RedirectStandardError "$logs\gateway.log"
$started += $g.Id
$started | Set-Content $pids

Write-Host 'Waiting for the services (Whisper takes a little longer)...'
$deadline = (Get-Date).AddSeconds(120)
do {
    Start-Sleep -Seconds 3
    try { $h = Invoke-RestMethod "http://127.0.0.1:$Port/health" -TimeoutSec 15; $ok = $true } catch { $ok = $false }
} until ($ok -or (Get-Date) -gt $deadline)
if ($ok) { Write-Host "Linguify is running: http://127.0.0.1:$Port" -ForegroundColor Green }
else { Write-Host "Some services are not up yet; check http://127.0.0.1:$Port/health and hosting\logs." -ForegroundColor Yellow }
if (-not $LocalOnly) {
    $ip = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notmatch '^(127|169\.254)\.' } | Select-Object -First 1).IPAddress
    if ($ip) { Write-Host "Other devices on this network: http://${ip}:$Port (microphone needs https or localhost; see HOSTING.md)" }
}

