param([Parameter(Mandatory=$true)][string]$DiretorioDeBackup)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)
& (Join-Path $PSScriptRoot "backup.ps1") -Destino $DiretorioDeBackup
docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw "Configuração inválida." }
docker compose build app
if ($LASTEXITCODE -ne 0) { throw "Build falhou. Nenhum container foi trocado." }
docker compose run --no-deps --rm app python migrate_db.py
if ($LASTEXITCODE -ne 0) { throw "Migração falhou. Consulte o backup antes de continuar." }
docker compose up --no-build -d
if ($LASTEXITCODE -ne 0) { throw "Falha ao aplicar a atualização." }
