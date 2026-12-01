$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)
docker compose stop
if ($LASTEXITCODE -ne 0) { throw "Falha ao parar os serviços." }
