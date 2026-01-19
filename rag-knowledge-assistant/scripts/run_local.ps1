Param(
  [string]$RepoRoot = (Resolve-Path "$PSScriptRoot\.." | Select-Object -ExpandProperty Path)
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

Write-Host "Repo: $RepoRoot"

$envFile = Join-Path $RepoRoot '.env'
if (!(Test-Path $envFile)) {
  $localExample = Join-Path $RepoRoot '.env.local.example'
  if (Test-Path $localExample) {
    Copy-Item $localExample $envFile
    Write-Host "Created .env from .env.local.example. Edit it if needed." -ForegroundColor Yellow
  } else {
    throw "Missing .env.local.example"
  }
}

# Load .env into process env
Get-Content $envFile | ForEach-Object {
  $line = $_.Trim()
  if (!$line -or $line.StartsWith('#')) { return }
  $kv = $line.Split('=',2)
  if ($kv.Length -eq 2) {
    [Environment]::SetEnvironmentVariable($kv[0], $kv[1], 'Process')
  }
}

Write-Host "LLM_PROVIDER=$($env:LLM_PROVIDER)" -ForegroundColor Cyan
if ($env:LLM_PROVIDER -and $env:LLM_PROVIDER.ToLower().Contains('openai')) {
  Write-Host "OPENAI_BASE_URL=$($env:OPENAI_BASE_URL)" -ForegroundColor Cyan
  Write-Host "OPENAI_MODEL=$($env:OPENAI_MODEL)" -ForegroundColor Cyan
}

$backendDir = Join-Path $RepoRoot 'backend'
$uiDir = Join-Path $RepoRoot 'ui'

function Get-Python {
  # Prefer a real installed interpreter via py launcher.
  $py = Get-Command py -ErrorAction SilentlyContinue
  if ($py) {
    return @{ exe = $py.Source; args = @('-3.11') }
  }

  $python = Get-Command python -ErrorAction SilentlyContinue
  if ($python -and $python.Source -notlike '*WindowsApps*') {
    return @{ exe = $python.Source; args = @() }
  }

  throw (
    "Python not found on PATH (or points to Microsoft Store alias). " +
    "Install Python from python.org and ensure it's on PATH, or ensure 'py' launcher is installed."
  )
}

$pyCmd = Get-Python

function Ensure-Venv($dir) {
  $venv = Join-Path $dir '.venv'
  if (!(Test-Path $venv)) {
    Write-Host "Creating venv in $dir" -ForegroundColor Cyan
    & $pyCmd.exe @($pyCmd.args + @('-m','venv', $venv))
  }
  return $venv
}

$backendVenv = Ensure-Venv $backendDir
$uiVenv = Ensure-Venv $uiDir

Write-Host "Installing backend deps..." -ForegroundColor Cyan
& (Join-Path $backendVenv 'Scripts\python.exe') -m pip install -U pip
& (Join-Path $backendVenv 'Scripts\python.exe') -m pip install -r (Join-Path $backendDir 'requirements.txt')

Write-Host "Installing UI deps..." -ForegroundColor Cyan
& (Join-Path $uiVenv 'Scripts\python.exe') -m pip install -U pip
& (Join-Path $uiVenv 'Scripts\python.exe') -m pip install -r (Join-Path $uiDir 'requirements.txt')

# Preflight: pgvector installed in Postgres
$pgRoot = "C:\\Program Files\\PostgreSQL\\17"
$vectorControl = Join-Path $pgRoot 'share\extension\vector.control'
if (!(Test-Path $vectorControl)) {
  Write-Host "pgvector is NOT installed for PostgreSQL 17 yet." -ForegroundColor Red
  Write-Host "Missing: $vectorControl" -ForegroundColor Red
  Write-Host "Fix: run (as Admin): powershell -ExecutionPolicy Bypass -File .\scripts\install_pgvector_windows.ps1" -ForegroundColor Yellow
  throw "pgvector missing"
}

# Preflight: Ollama reachable
try {
  $ollamaBase = $env:OLLAMA_BASE_URL
  if (!$ollamaBase) { $ollamaBase = 'http://localhost:11434' }
  Invoke-RestMethod -Uri ($ollamaBase.TrimEnd('/') + '/api/tags') -Method Get -TimeoutSec 3 | Out-Null
} catch {
  Write-Host "Ollama is not reachable at OLLAMA_BASE_URL=$($env:OLLAMA_BASE_URL)." -ForegroundColor Yellow
  Write-Host "Start Ollama Desktop, then pull a model (example): ollama pull llama3.1:8b" -ForegroundColor Yellow
}

Write-Host "Applying DB schema (requires Postgres + pgvector installed)..." -ForegroundColor Cyan
& (Join-Path $backendVenv 'Scripts\python.exe') (Join-Path $backendDir 'db\init_db.py')
if ($LASTEXITCODE -ne 0) {
  throw "Schema apply failed (exit code $LASTEXITCODE). See error output above."
}

Write-Host "Starting backend and UI..." -ForegroundColor Green
$backendPort = $env:BACKEND_PORT
if (!$backendPort) { $backendPort = '8000' }
$uiPort = $env:STREAMLIT_SERVER_PORT
if (!$uiPort) { $uiPort = '8501' }

$bindHost = '127.0.0.1'

Start-Process -WorkingDirectory $backendDir -FilePath (Join-Path $backendVenv 'Scripts\python.exe') -ArgumentList @('-m','uvicorn','main:app','--host', $bindHost,'--port', $backendPort) | Out-Null
Start-Process -WorkingDirectory $uiDir -FilePath (Join-Path $uiVenv 'Scripts\python.exe') -ArgumentList @('-m','streamlit','run','app.py','--server.address', $bindHost,'--server.port', $uiPort) | Out-Null

Write-Host "Backend: http://$bindHost`:$backendPort/docs" -ForegroundColor Green
Write-Host "UI:      http://$bindHost`:$uiPort" -ForegroundColor Green
Write-Host "Ollama should be running at: $env:OLLAMA_BASE_URL" -ForegroundColor Yellow
