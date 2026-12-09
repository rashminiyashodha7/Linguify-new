# Stops everything start_linguify.ps1 started.
# Only Linguify's own Python processes are stopped: after a restart of the PC, Windows reuses process numbers, so a
# number in pids.txt may now belong to another program. A process is stopped only if it is python and its command
# line runs this folder's serve_service.py or gateway.py.
$pids = Join-Path $PSScriptRoot 'pids.txt'
if (-not (Test-Path $pids)) { Write-Host 'Linguify is not running (no pids.txt).'; return }
$hosting = $PSScriptRoot
foreach ($id in Get-Content $pids) {
    if (-not ($id -match '^\d+$')) { continue }
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId = $id" -ErrorAction SilentlyContinue
    if (-not $proc) { continue }
    $cmd = [string]$proc.CommandLine
    $ours = $proc.Name -match '^python' -and ($cmd -like "*$hosting\serve_service.py*" -or $cmd -like "*$hosting\gateway.py*")
    if (-not $ours) { Write-Host "pid $id is now another program ($($proc.Name)); left alone"; continue }
    try { Stop-Process -Id $id -Force -ErrorAction Stop; Write-Host "stopped pid $id" }
    catch { Write-Host "could not stop pid ${id}: $($_.Exception.Message)" }
}
# anything Linguify still has listening (for example started by hand) is stopped too, by the same check
Get-CimInstance Win32_Process -Filter "Name LIKE 'python%'" -ErrorAction SilentlyContinue | Where-Object {
    $_.CommandLine -like "*$hosting\serve_service.py*" -or $_.CommandLine -like "*$hosting\gateway.py*"
} | ForEach-Object {
    try { Stop-Process -Id $_.ProcessId -Force -ErrorAction Stop; Write-Host "stopped pid $($_.ProcessId)" } catch { }
}
Remove-Item $pids -ErrorAction SilentlyContinue
