param([switch]$Build, [switch]$ExternalDatabase)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {throw 'Create .venv and install requirements first. See README.md'}
if (-not $ExternalDatabase) {
  & $python infra/db.py
  if ($LASTEXITCODE) {throw 'PostgreSQL startup failed'}
}
& $python apps/api/manage.py migrate
if ($LASTEXITCODE) {throw 'Migration failed'}
if (-not $ExternalDatabase) {
  & $python apps/api/manage.py seed_demo
  if ($LASTEXITCODE) {throw 'Demo setup failed'}
}
if ($Build -or -not (Test-Path -LiteralPath 'apps/web/.output/public/index.html')) {
  Push-Location apps/web
  try {
    npm.cmd run build
    if ($LASTEXITCODE) {throw 'Nuxt build failed'}
  } finally {Pop-Location}
}
Write-Host 'Open http://127.0.0.1:8000/'
& $python apps/api/manage.py runserver 127.0.0.1:8000 --noreload
