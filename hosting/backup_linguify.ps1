# Backs up all Linguify data: the MySQL database (accounts, classes, recruiter data, activity logs), the MongoDB
# database (assessment sessions) and the services' .env files (they hold the encryption key: without it the
# encrypted fields in a backup cannot be read). Safe to run while Linguify is running.
#
# usage:  powershell -ExecutionPolicy Bypass -File hosting\backup_linguify.ps1 [-Dest C:\Linguify\backups]
# Backups contain personal data and secrets: keep them on this PC or an encrypted drive, never in git or a
# shared folder. The newest 14 backups are kept.
param([string]$Dest = 'C:\Linguify\backups')
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$stamp = Get-Date -Format 'yyyy-MM-dd_HHmm'
$out = Join-Path $Dest $stamp
New-Item -ItemType Directory -Force $out | Out-Null

# MySQL: connection details from the identity .env (DATABASE_URL=mysql+pymysql://user:password@host/db)
$line = Get-Content (Join-Path $root 'linguify-identity-svc--main\.env') | Where-Object { $_ -match '^DATABASE_URL=' } | Select-Object -First 1
if ($line -notmatch '^DATABASE_URL=mysql\+pymysql://([^:]+):([^@]*)@([^/:]+)(?::(\d+))?/([^?\s]+)') { throw 'DATABASE_URL not found' }
$user, $pass, $dbhost, $port, $db = $Matches[1], [Uri]::UnescapeDataString($Matches[2]), $Matches[3], $Matches[4], $Matches[5]
if (-not $port) { $port = '3306' }
$dump = 'C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe'
$env:MYSQL_PWD = $pass  # not on the command line, so it does not show in the process list
try {
    & $dump --user=$user --host=$dbhost --port=$port --single-transaction --routines --no-tablespaces `
        --default-character-set=utf8mb4 --result-file="$out\mysql_$db.sql" $db
    if ($LASTEXITCODE) { throw "mysqldump failed ($LASTEXITCODE)" }
} finally { Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue }
Write-Host ("mysql {0}: {1:N1} MB" -f $db, ((Get-Item "$out\mysql_$db.sql").Length / 1MB))

# MongoDB
$opy = Join-Path $root 'linguify-orchestrator-svc-main\.venv\Scripts\python.exe'
& $opy (Join-Path $PSScriptRoot 'backup_mongo.py') (Join-Path $out 'mongo')
if ($LASTEXITCODE) { throw 'MongoDB export failed' }

# settings (encryption key, mail and database passwords)
$envDir = New-Item -ItemType Directory -Force (Join-Path $out 'env')
Get-ChildItem $root -Directory -Filter 'linguify-*' | ForEach-Object {
    $f = Join-Path $_.FullName '.env'
    if (Test-Path $f) { Copy-Item $f (Join-Path $envDir "$($_.Name).env") }
}

# keep the newest 14
Get-ChildItem $Dest -Directory | Sort-Object Name -Descending | Select-Object -Skip 14 | Remove-Item -Recurse -Force
Write-Host "Backup saved in $out" -ForegroundColor Green
