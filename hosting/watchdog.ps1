# Keeps Linguify up during the pilot. Run every few minutes by the "Linguify Watchdog" scheduled task
# (created by setup_tunnel.ps1). If the health check fails twice, 45 seconds apart, Linguify is restarted;
# if the tunnel is not running, its task is started again. Everything it does is written to logs\watchdog.log.
$ErrorActionPreference = 'Continue'
$hosting = $PSScriptRoot
$log = Join-Path $hosting 'logs\watchdog.log'
function Write-Log($m) { Add-Content $log ("{0:yyyy-MM-dd HH:mm:ss}  {1}" -f (Get-Date), $m) }
function Test-Up { try { Invoke-RestMethod 'http://127.0.0.1:8080/health' -TimeoutSec 20 | Out-Null; $true } catch { $false } }

# a start (by hand or by this script) is still in progress: leave it alone
$starting = Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" |
    Where-Object { $_.CommandLine -match 'start_linguify\.ps1' -and $_.ProcessId -ne $PID }
if (-not $starting) {
    if (-not (Test-Up)) {
        Start-Sleep -Seconds 45
        if (-not (Test-Up)) {
            Write-Log 'health check failed twice: restarting Linguify'
            & (Join-Path $hosting 'launch_linguify.ps1')  # its own process, so the services outlive this task
            $deadline = (Get-Date).AddMinutes(3)
            do { Start-Sleep -Seconds 10 } until ((Test-Up) -or (Get-Date) -gt $deadline)
            Write-Log ("after restart: " + $(if (Test-Up) { 'up' } else { 'still down, see logs' }))
        }
    }
}
function Start-QuickTunnel($why) {
    Write-Log "$why`: starting a new quick tunnel (the link changes; share the new one)"
    # its output goes to a file of its own: quick_tunnel.ps1 writes to watchdog.log itself
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $hosting 'quick_tunnel.ps1') *> (Join-Path $hosting 'logs\quick_tunnel.out')
}
function Test-Public($url) { try { Invoke-WebRequest "$url/health" -UseBasicParsing -TimeoutSec 25 | Out-Null; $true } catch { $false } }
function Test-Internet { try { Invoke-WebRequest 'https://www.cloudflare.com/cdn-cgi/trace' -UseBasicParsing -TimeoutSec 15 | Out-Null; $true } catch { $false } }

$namedTunnel = Get-ScheduledTask -TaskName 'Linguify Tunnel' -ErrorAction SilentlyContinue
# hosting\TUNNEL_OFF (created by tunnel_off.ps1) means the public link was switched off on purpose: leave it off
if (Test-Path (Join-Path $hosting 'TUNNEL_OFF')) {
    # nothing to do for the tunnel
} elseif (-not (Get-Process cloudflared -ErrorAction SilentlyContinue)) {
    if ($namedTunnel) {
        Write-Log 'tunnel not running: starting it'  # own domain (setup_tunnel.ps1): same link as before
        Start-ScheduledTask -TaskName 'Linguify Tunnel'
    } else {
        Start-QuickTunnel 'quick tunnel not running'
    }
} elseif (-not $namedTunnel -and (Test-Up)) {
    # cloudflared can keep running while Cloudflare no longer reaches it (error 530 after a Wi-Fi drop).
    # Only when the internet itself works, and the public link fails twice 60 seconds apart, is the tunnel replaced.
    $linkFile = Join-Path $hosting 'logs\public_link.txt'
    $url = if (Test-Path $linkFile) { (Get-Content $linkFile -TotalCount 1).Trim() } else { '' }
    if ($url -and -not (Test-Public $url) -and (Test-Internet)) {
        Start-Sleep -Seconds 60
        if (-not (Test-Public $url) -and (Test-Internet)) { Start-QuickTunnel "public link $url not reachable" }
    }
}
# keep the log short
if ((Test-Path $log) -and (Get-Item $log).Length -gt 1MB) { Get-Content $log -Tail 2000 | Set-Content $log }
