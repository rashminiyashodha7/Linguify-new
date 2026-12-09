# Publishes Linguify on your own domain through a Cloudflare Tunnel, and keeps it running.
#
# Before running it:
#   1. A Cloudflare account with your domain added (bought through Cloudflare Registrar, or moved there).
#   2. Sign cloudflared in to that account once:  & 'C:\Program Files (x86)\cloudflared\cloudflared.exe' tunnel login
#      (a browser opens: choose the domain and click Authorize).
#
# usage:  powershell -ExecutionPolicy Bypass -File hosting\setup_tunnel.ps1 -Hostname linguify-example.com
#
# What it does (no administrator rights needed; running it again is safe):
#   - creates the tunnel "linguify" and points the domain at it (HTTPS is handled by Cloudflare);
#   - writes %USERPROFILE%\.cloudflared\config.yml: only the website (127.0.0.1:8080) is published;
#     databases and the services' own ports are never reachable from the internet;
#   - sets PUBLIC_WEB_URL so links in e-mails and shared profiles use the domain;
#   - scheduled tasks for this Windows user: "Linguify" and "Linguify Tunnel" start at sign-in,
#     "Linguify Watchdog" checks every 5 minutes and restarts what has stopped;
#   - stops this PC from sleeping while plugged in;
#   - restarts Linguify (local-only, so it is reached through the tunnel) and starts the tunnel.
param([Parameter(Mandatory = $true)][string]$Hostname, [string]$Tunnel = 'linguify')
$ErrorActionPreference = 'Stop'
$hosting = $PSScriptRoot
$cf = 'C:\Program Files (x86)\cloudflared\cloudflared.exe'
$cfDir = Join-Path $env:USERPROFILE '.cloudflared'
$Hostname = ($Hostname -replace '^https?://', '').TrimEnd('/').ToLower()
if ($Hostname -notmatch '^[a-z0-9-]+(\.[a-z0-9-]+)+$') { throw "Not a host name: $Hostname" }
if (-not (Test-Path $cf)) { throw "cloudflared not found at $cf" }
if (-not (Test-Path (Join-Path $cfDir 'cert.pem'))) {
    throw "cloudflared is not signed in yet. Run:  & '$cf' tunnel login   then run this script again."
}

# 1. tunnel
$list = & $cf tunnel list --output json | ConvertFrom-Json
$t = $list | Where-Object { $_.name -eq $Tunnel } | Select-Object -First 1
if (-not $t) {
    & $cf tunnel create $Tunnel
    if ($LASTEXITCODE) { throw 'tunnel create failed' }
    $t = (& $cf tunnel list --output json | ConvertFrom-Json) | Where-Object { $_.name -eq $Tunnel } | Select-Object -First 1
}
$id = $t.id
$cred = Join-Path $cfDir "$id.json"
if (-not (Test-Path $cred)) { throw "The tunnel exists but its credentials file is missing ($cred). Delete the tunnel in Cloudflare and run again." }
Write-Host "tunnel $Tunnel ($id)"

# 2. DNS: the domain points at the tunnel
& $cf tunnel route dns --overwrite-dns $Tunnel $Hostname
if ($LASTEXITCODE) { throw "DNS route for $Hostname failed" }

# 3. config: only the website is published
$config = Join-Path $cfDir 'config.yml'
@"
tunnel: $id
credentials-file: $cred
protocol: auto
ingress:
  - hostname: $Hostname
    service: http://127.0.0.1:8080
    originRequest:
      connectTimeout: 30s
  - service: http_status:404
"@ | Set-Content $config -Encoding ascii
& $cf tunnel --config $config ingress validate
if ($LASTEXITCODE) { throw 'tunnel config is not valid' }

# 4. public address used in e-mails and shared links
& (Join-Path $hosting 'set_public_url.ps1') "https://$Hostname"

# 5. start at sign-in, restart on failure, watchdog
$user = "$env:USERDOMAIN\$env:USERNAME"
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$atLogon = New-ScheduledTaskTrigger -AtLogOn -User $user
# every task runs through run_hidden.vbs, so no window opens or flashes
function New-HiddenAction([string]$argsLine) {
    New-ScheduledTaskAction -Execute 'wscript.exe' -WorkingDirectory $hosting -Argument "`"$hosting\run_hidden.vbs`" $argsLine"
}
# launch_linguify.ps1 starts Linguify as its own process, so the services outlive the task itself
Register-ScheduledTask -TaskName 'Linguify' -Force -Settings $settings -Principal $principal -Trigger $atLogon `
    -Action (New-HiddenAction "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$hosting\launch_linguify.ps1`"") | Out-Null
Register-ScheduledTask -TaskName 'Linguify Tunnel' -Force -Settings $settings -Principal $principal -Trigger $atLogon `
    -Action (New-HiddenAction "`"$cf`" tunnel --no-autoupdate --config `"$config`" --logfile `"$hosting\logs\tunnel.log`" run $Tunnel") | Out-Null
$every5 = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(3) -RepetitionInterval (New-TimeSpan -Minutes 5)
Register-ScheduledTask -TaskName 'Linguify Watchdog' -Force -Principal $principal -Trigger $every5 `
    -Settings (New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
        -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -MultipleInstances IgnoreNew) `
    -Action (New-HiddenAction "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$hosting\watchdog.ps1`"") | Out-Null
Write-Host 'scheduled tasks: Linguify, Linguify Tunnel, Linguify Watchdog'

# 6. no sleep while plugged in
powercfg /change standby-timeout-ac 0
powercfg /change hibernate-timeout-ac 0

# 7. (re)start: Linguify picks up PUBLIC_WEB_URL; the tunnel connects
Start-ScheduledTask -TaskName 'Linguify'
Get-Process cloudflared -ErrorAction SilentlyContinue | Stop-Process -Force
Start-ScheduledTask -TaskName 'Linguify Tunnel'
Write-Host 'Waiting for Linguify and the tunnel...'
$deadline = (Get-Date).AddMinutes(4)
do {
    Start-Sleep -Seconds 10
    try { $code = (Invoke-WebRequest "https://$Hostname/health" -UseBasicParsing -TimeoutSec 20).StatusCode } catch { $code = 0 }
} until ($code -eq 200 -or (Get-Date) -gt $deadline)
if ($code -eq 200) { Write-Host "Linguify is public: https://$Hostname" -ForegroundColor Green }
else { Write-Host "Not reachable yet. New domains can take a few minutes; check https://$Hostname/health and hosting\logs\tunnel.log" -ForegroundColor Yellow }
