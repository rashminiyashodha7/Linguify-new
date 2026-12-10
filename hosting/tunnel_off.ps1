# Switches the public link off (or on again). Linguify itself keeps running on this PC (http://127.0.0.1:8080).
#
# usage:  powershell -ExecutionPolicy Bypass -File hosting\tunnel_off.ps1        stop the tunnel and keep it off
#         powershell -ExecutionPolicy Bypass -File hosting\tunnel_off.ps1 -On    start a tunnel again (NEW link)
#
# While hosting\TUNNEL_OFF exists, the watchdog does not start a tunnel.
param([switch]$On)
$flag = Join-Path $PSScriptRoot 'TUNNEL_OFF'
if ($On) {
    Remove-Item $flag -ErrorAction SilentlyContinue
    & (Join-Path $PSScriptRoot 'quick_tunnel.ps1')
} else {
    Set-Content $flag ("switched off {0:yyyy-MM-dd HH:mm}" -f (Get-Date)) -Encoding ascii
    Get-Process cloudflared -ErrorAction SilentlyContinue | Stop-Process -Force
    Add-Content (Join-Path $PSScriptRoot 'logs\watchdog.log') ("{0:yyyy-MM-dd HH:mm:ss}  tunnel switched off by hand" -f (Get-Date))
    Write-Host 'Tunnel stopped; the public link is off. Linguify still runs locally at http://127.0.0.1:8080'
}
