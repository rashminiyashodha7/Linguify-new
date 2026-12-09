# Points every Linguify e-mail at the platform's own sending mailbox (not a person's mailbox).
# Writes the same settings into the identity and portal .env files, then sends a test message.
#
# usage:  powershell -ExecutionPolicy Bypass -File hosting\set_system_mail.ps1
#         (asks for the mailbox address, the app password and, optionally, a support address for replies)
#
# Before running it (Gmail): create a separate Google account for the platform, e.g. linguify.noreply@gmail.com,
# turn on 2-Step Verification, then create an App password (Google Account > Security > App passwords).
# Do not use the administrator's sign-in mailbox: whoever holds the app password can read that mailbox, and the
# administrator's password-reset codes arrive there.
param([string]$Address, [string]$ReplyTo = '', [string]$Name = 'Linguify', [string]$TestTo = '')
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot

if (-not $Address) { $Address = Read-Host 'System mailbox address (e.g. linguify.noreply@gmail.com)' }
if ($Address -notmatch '^[^@\s]+@[^@\s]+\.[^@\s]+$') { throw "Not an e-mail address: $Address" }
$secure = Read-Host 'App password of that mailbox (16 letters; not shown)' -AsSecureString
$plain = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
$plain = $plain -replace '\s', ''
if ($plain.Length -lt 8) { throw 'The app password looks too short.' }
if (-not $PSBoundParameters.ContainsKey('ReplyTo')) { $ReplyTo = Read-Host 'Support address for replies (Enter for none)' }

function Set-EnvValues([string]$file, [hashtable]$values) {
    $lines = if (Test-Path $file) { @(Get-Content $file -Encoding UTF8) } else { @() }
    foreach ($k in $values.Keys) {
        $line = "$k=$($values[$k])"
        $i = [Array]::FindIndex([string[]]$lines, [Predicate[string]]{ param($l) $l -match "^\s*$k=" })
        if ($i -ge 0) { $lines[$i] = $line } else { $lines += $line }
    }
    [IO.File]::WriteAllLines($file, [string[]]$lines, (New-Object Text.UTF8Encoding $false))
    Write-Host "updated $file"
}

Set-EnvValues (Join-Path $root 'linguify-identity-svc--main\.env') @{
    MAIL_USERNAME = $Address; MAIL_PASSWORD = $plain; MAIL_FROM_ADDRESS = $Address; MAIL_FROM_NAME = $Name; MAIL_REPLY_TO = $ReplyTo }
Set-EnvValues (Join-Path $root 'linguify-portal-svc-main\.env') @{
    SMTP_SERVER = 'smtp.gmail.com'; SMTP_PORT = '587'; SMTP_USERNAME = $Address; SMTP_PASSWORD = $plain
    SENDER_EMAIL = $Address; SENDER_PASSWORD = $plain; MAIL_FROM_NAME = $Name; MAIL_REPLY_TO = $ReplyTo }
$plain = $null

if (-not $TestTo) { $TestTo = Read-Host 'Send a test message to (Enter to skip)' }
if ($TestTo) {
    & (Join-Path $root 'linguify-identity-svc--main\.venv\Scripts\python.exe') (Join-Path $root 'tools\admin\mail_test.py') $TestTo
}
Write-Host ''
Write-Host 'Done. Restart Linguify (Stop Linguify, then Start Linguify) so the services use the new mailbox.'
