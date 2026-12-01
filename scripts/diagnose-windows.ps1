$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)
docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw "Configuração Compose inválida." }
docker compose ps -a
if ($LASTEXITCODE -ne 0) { throw "Falha ao consultar serviços." }
docker system df
if ($LASTEXITCODE -ne 0) { throw "Falha ao consultar o armazenamento." }
