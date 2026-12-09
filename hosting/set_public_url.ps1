# Sets the public web address Linguify uses in shareable links (profile links, credentials, CV links).
# LinkedIn (Licenses & certifications > Credential URL) accepts only public https addresses on a real domain,
# not 127.0.0.1, localhost or 192.168.x.x. Give the address people use from the internet, for example the
# domain you host Linguify on or an https tunnel to this PC, then restart Linguify.
#   .\set_public_url.ps1 https://linguify.example.lk
param([Parameter(Mandatory = $true)][string]$Url)
$ErrorActionPreference = 'Stop'
$Url = $Url.Trim().TrimEnd('/')
if ($Url -notmatch '^https?://[^/\s]+') { throw "Give a full address such as https://linguify.example.lk" }
if ($Url -notmatch '^https://') { Write-Warning 'LinkedIn and most sites expect https. Use an https address for shared links.' }
$root = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $root 'linguify-portal-svc-main\.env'
$lines = [System.IO.File]::ReadAllLines($envFile)
$found = $false
$out = foreach ($l in $lines) {
    if ($l -match '^PUBLIC_WEB_URL=') { $found = $true; "PUBLIC_WEB_URL=$Url" } else { $l }
}
if (-not $found) { $out = @($out) + "PUBLIC_WEB_URL=$Url" }
[System.IO.File]::WriteAllLines($envFile, [string[]]$out, (New-Object System.Text.UTF8Encoding $false))
Write-Host "PUBLIC_WEB_URL set to $Url in the portal .env. Restart Linguify (start_linguify.ps1) to use it."
