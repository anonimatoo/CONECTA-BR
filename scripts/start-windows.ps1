$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)
docker compose up -d
if ($LASTEXITCODE -ne 0) { throw "Falha ao iniciar os serviços." }
