Param(
  [string]$RepoRoot = (Resolve-Path "$PSScriptRoot\.." | Select-Object -ExpandProperty Path),
  [string]$PgRoot = "C:\\Program Files\\PostgreSQL\\17",
  [string]$AdminUser = "postgres"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

Write-Host "Repo: $RepoRoot" -ForegroundColor Cyan

# Load .env if present (so POSTGRES_* values are available)
$envFile = Join-Path $RepoRoot '.env'
if (Test-Path $envFile) {
  Get-Content $envFile | ForEach-Object {
    $line = $_.Trim()
    if (!$line -or $line.StartsWith('#')) { return }
    $kv = $line.Split('=',2)
    if ($kv.Length -eq 2) {
      [Environment]::SetEnvironmentVariable($kv[0], $kv[1], 'Process')
    }
  }
}

$pgHost = if ($env:POSTGRES_HOST) { $env:POSTGRES_HOST } else { 'localhost' }
$pgPort = if ($env:POSTGRES_PORT) { $env:POSTGRES_PORT } else { '5432' }
$pgDb   = if ($env:POSTGRES_DB)   { $env:POSTGRES_DB }   else { 'ragdb' }
$targetOwner = if ($env:POSTGRES_USER) { $env:POSTGRES_USER } else { 'rag' }

$psqlCmd = Get-Command psql -ErrorAction SilentlyContinue
if ($psqlCmd) {
  $psql = $psqlCmd.Source
} else {
  $psql = Join-Path $PgRoot 'bin\psql.exe'
}

if (!(Test-Path $psql)) {
  throw "psql not found. Tried: $psql\nEither add Postgres bin to PATH or pass -PgRoot."
}

Write-Host "Using psql: $psql" -ForegroundColor Cyan
Write-Host "DB: $pgHost:$pgPort/$pgDb" -ForegroundColor Cyan
Write-Host "Target owner: $targetOwner" -ForegroundColor Cyan
Write-Host "Admin user: $AdminUser" -ForegroundColor Cyan

$sec = Read-Host "Enter password for '$AdminUser'" -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
try {
  $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
} finally {
  [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
}

$env:PGPASSWORD = $plain
try {
  $sql = @"
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_tables WHERE schemaname='public' AND tablename='documents') THEN
    EXECUTE format('ALTER TABLE public.documents OWNER TO %I', '$targetOwner');
  END IF;
  IF EXISTS (SELECT 1 FROM pg_tables WHERE schemaname='public' AND tablename='chunks') THEN
    EXECUTE format('ALTER TABLE public.chunks OWNER TO %I', '$targetOwner');
  END IF;
END $$;
"@

  & $psql -h $pgHost -p $pgPort -U $AdminUser -d $pgDb -v ON_ERROR_STOP=1 -c $sql
  Write-Host "OK: ownership adjusted (if tables existed)." -ForegroundColor Green
  Write-Host "Next: run .\\backend\\.venv\\Scripts\\python.exe .\\backend\\db\\init_db.py" -ForegroundColor Yellow
} finally {
  Remove-Item Env:\PGPASSWORD -ErrorAction SilentlyContinue
}
