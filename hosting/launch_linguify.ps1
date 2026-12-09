# Starts Linguify (local-only, reached through the tunnel) as a separate process and returns at once.
# Used by the "Linguify" scheduled task and the watchdog: a process started this way is not tied to the task
# that launched it, so the services keep running after the task ends.
$cmd = "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$PSScriptRoot\start_linguify.ps1`" -LocalOnly"
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd; CurrentDirectory = $PSScriptRoot }
exit $r.ReturnValue
