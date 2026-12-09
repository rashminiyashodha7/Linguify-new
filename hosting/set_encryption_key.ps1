# Creates the key that encrypts private messages and CVs at rest (portal service), once.
# It never replaces an existing key: a lost or replaced key makes the encrypted text unreadable.
# Keep a copy of the key line somewhere safe (for example a password manager), away from database backups.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $root 'linguify-portal-svc-main\.env'
$python = Join-Path $root 'linguify-portal-svc-main\.venv\Scripts\python.exe'
if (Select-String -Path $envFile -Pattern '^DATA_ENCRYPTION_KEY=.+' -Quiet) {
    Write-Host 'DATA_ENCRYPTION_KEY is already set in the portal .env (left unchanged).'
    exit 0
}
$key = & $python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
Add-Content -Path $envFile -Value "`n# Encrypts private messages and CVs at rest. Back it up; never change or delete it.`nDATA_ENCRYPTION_KEY=$key"
Write-Host 'DATA_ENCRYPTION_KEY added to the portal .env. Back up that line, then restart Linguify.'
