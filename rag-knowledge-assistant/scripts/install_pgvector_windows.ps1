Param(
  [string]$PgRoot = "C:\Program Files\PostgreSQL\17",
  [string]$PgVectorTag = "v0.8.1"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Assert-Admin {
  $currentIdentity = [Security.Principal.WindowsIdentity]::GetCurrent()
  $principal = New-Object Security.Principal.WindowsPrincipal($currentIdentity)
  if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Run this script from an elevated PowerShell (Run as Administrator)."
  }
}

Assert-Admin

if (!(Test-Path $PgRoot)) {
  throw "PostgreSQL root not found: $PgRoot"
}

$shareExt = Join-Path $PgRoot 'share\extension'
$libDir = Join-Path $PgRoot 'lib'
Write-Host "Using PGROOT=$PgRoot" -ForegroundColor Cyan

# Quick exit if already installed
$vectorControl = Join-Path $shareExt 'vector.control'
if (Test-Path $vectorControl) {
  Write-Host "pgvector already appears installed: $vectorControl" -ForegroundColor Green
  Write-Host "Next: run in your DB: CREATE EXTENSION vector;" -ForegroundColor Yellow
  exit 0
}

if (-not (Get-Command nmake.exe -ErrorAction SilentlyContinue)) {
  throw (
    "nmake.exe not found. Install Visual Studio Build Tools with C++ support, then open " +
    "'x64 Native Tools Command Prompt for VS' or ensure nmake is on PATH.\n" +
    "Docs: https://github.com/pgvector/pgvector#windows"
  )
}

$temp = Join-Path $env:TEMP ("pgvector_" + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $temp | Out-Null
Write-Host "Working dir: $temp" -ForegroundColor Cyan

$srcDir = Join-Path $temp 'pgvector'

if (Get-Command git.exe -ErrorAction SilentlyContinue) {
  Write-Host "Cloning pgvector $PgVectorTag via git..." -ForegroundColor Cyan
  git clone --branch $PgVectorTag https://github.com/pgvector/pgvector.git $srcDir
} else {
  Write-Host "git not found. Downloading zip for $PgVectorTag..." -ForegroundColor Cyan
  $zipUrl = "https://github.com/pgvector/pgvector/archive/refs/tags/$PgVectorTag.zip"
  $zipPath = Join-Path $temp 'pgvector.zip'
  Invoke-WebRequest -Uri $zipUrl -OutFile $zipPath
  Expand-Archive -Path $zipPath -DestinationPath $temp
  $unzipped = Get-ChildItem $temp -Directory | Where-Object { $_.Name -like 'pgvector-*' } | Select-Object -First 1
  if (-not $unzipped) { throw "Failed to locate extracted pgvector folder" }
  Move-Item $unzipped.FullName $srcDir
}

if (!(Test-Path (Join-Path $srcDir 'Makefile.win'))) {
  throw "Makefile.win not found in $srcDir (download/clone failed)"
}

Write-Host "Building pgvector..." -ForegroundColor Cyan
Push-Location $srcDir
try {
  $env:PGROOT = $PgRoot
  nmake /F Makefile.win clean | Out-Host
  nmake /F Makefile.win | Out-Host
  Write-Host "Installing pgvector into Postgres..." -ForegroundColor Cyan
  nmake /F Makefile.win install | Out-Host
} finally {
  Pop-Location
}

if (Test-Path $vectorControl) {
  Write-Host "Installed pgvector successfully: $vectorControl" -ForegroundColor Green
  Write-Host "Now run in your target DB: CREATE EXTENSION vector;" -ForegroundColor Yellow
} else {
  throw "Install finished but vector.control still not found at: $vectorControl"
}
