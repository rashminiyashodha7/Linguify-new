# Stops everything start_linguify.ps1 started.
$pids = Join-Path $PSScriptRoot 'pids.txt'
if (-not (Test-Path $pids)) { Write-Host 'Linguify is not running (no pids.txt).'; return }
foreach ($id in Get-Content $pids) {
    $p = Get-Process -Id $id -ErrorAction SilentlyContinue
    if ($p) { Stop-Process -Id $id -Force; Write-Host "stopped pid $id" }
}
Remove-Item $pids
