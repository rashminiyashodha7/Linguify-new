# Publishes Linguify with a free Cloudflare Quick Tunnel (no account, no domain): a random
# https://<words>.trycloudflare.com link that works on any device, microphone included.
#
# usage:  powershell -ExecutionPolicy Bypass -File hosting\quick_tunnel.ps1 [-Install] [-NoRestart]
#   -Install    also creates the scheduled tasks "Linguify" (start at sign-in) and "Linguify Watchdog" (every 5 minutes:
#               restarts Linguify if it is down and starts a new tunnel if the tunnel stopped), and stops the PC
#               from sleeping while plugged in
#   -NoRestart  do not restart Linguify afterwards (shared links then keep the old address until the next restart)
#
# The link stays the same as long as cloudflared keeps running. A new tunnel (after a PC restart, or if it stops)
# gets a NEW link: it is written to hosting\logs\public_link.txt and logs\watchdog.log, and must be shared again.
# For a permanent link, buy a domain and use setup_tunnel.ps1 instead.
param([switch]$Install, [switch]$NoRestart)
$ErrorActionPreference = 'Stop'
$hosting = $PSScriptRoot
$cf = 'C:\Program Files (x86)\cloudflared\cloudflared.exe'
$log = Join-Path $hosting 'logs\tunnel.log'
$linkFile = Join-Path $hosting 'logs\public_link.txt'

# only one tunnel at a time
Get-Process cloudflared -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 1
Remove-Item $log -ErrorAction SilentlyContinue

# started through WMI as its own process, so it keeps running after this script (or a scheduled task) ends.
# http2 (TCP) instead of the default QUIC (UDP): QUIC connections dropped on unstable Wi-Fi and did not recover.
# --retries 100 (default 5): after sleep or a Wi-Fi drop cloudflared keeps reconnecting with the same tunnel, so the
# link survives; with 5 it gave up within a minute and exited, and the link was lost. The watchdog still replaces a
# tunnel whose link stays unreachable.
$cmd = "`"$cf`" tunnel --no-autoupdate --protocol http2 --retries 100 --url http://127.0.0.1:8080 --logfile `"$log`""
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd; CurrentDirectory = $hosting }
if ($r.ReturnValue) { throw "could not start cloudflared ($($r.ReturnValue))" }

$url = $null
$deadline = (Get-Date).AddSeconds(90)
do {
    Start-Sleep -Seconds 2
    if (Test-Path $log) {
        $m = Select-String -Path $log -Pattern 'https://[a-z0-9-]+\.trycloudflare\.com' | Select-Object -First 1
        if ($m) { $url = $m.Matches[0].Value }
    }
} until ($url -or (Get-Date) -gt $deadline)
if (-not $url) { throw "No link from Cloudflare yet; see $log (internet connection?)" }
Set-Content $linkFile $url -Encoding ascii
Add-Content (Join-Path $hosting 'logs\watchdog.log') ("{0:yyyy-MM-dd HH:mm:ss}  public link: {1}" -f (Get-Date), $url)
Write-Host "Tunnel link: $url"

# links in e-mails and shared profiles use the public address
& (Join-Path $hosting 'set_public_url.ps1') $url | Out-Null

if ($Install) {
    $user = "$env:USERDOMAIN\$env:USERNAME"
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
    # run_hidden.vbs: no window opens or flashes
    function New-HiddenAction([string]$argsLine) {
        New-ScheduledTaskAction -Execute 'wscript.exe' -WorkingDirectory $hosting -Argument "`"$hosting\run_hidden.vbs`" $argsLine"
    }
    Register-ScheduledTask -TaskName 'Linguify' -Force -Principal $principal -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $user) `
        -Settings (New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew) `
        -Action (New-HiddenAction "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$hosting\launch_linguify.ps1`"") | Out-Null
    Register-ScheduledTask -TaskName 'Linguify Watchdog' -Force -Principal $principal `
        -Trigger (New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) -RepetitionInterval (New-TimeSpan -Minutes 5)) `
        -Settings (New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
            -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -MultipleInstances IgnoreNew) `
        -Action (New-HiddenAction "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$hosting\watchdog.ps1`"") | Out-Null
    powercfg /change standby-timeout-ac 0
    powercfg /change hibernate-timeout-ac 0
    Write-Host 'scheduled tasks: Linguify (at sign-in), Linguify Watchdog (every 5 minutes); no sleep while plugged in'
}

if (-not $NoRestart) {
    Write-Host 'Restarting Linguify with the public address...'
    & (Join-Path $hosting 'launch_linguify.ps1')
    Start-Sleep -Seconds 20
}
$deadline = (Get-Date).AddMinutes(4)
do {
    Start-Sleep -Seconds 5
    try { $code = (Invoke-WebRequest "$url/health" -UseBasicParsing -TimeoutSec 20).StatusCode } catch { $code = 0 }
} until ($code -eq 200 -or (Get-Date) -gt $deadline)
if ($code -eq 200) { Write-Host "Linguify is public: $url" -ForegroundColor Green }
else { Write-Host "Not reachable yet; check $url/health in a minute, and hosting\logs\tunnel.log" -ForegroundColor Yellow }
