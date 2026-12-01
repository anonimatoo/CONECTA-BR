$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw "Instale e inicie o Docker Desktop com WSL 2."
}
if (-not (Test-Path ".env")) {
    if (-not (Get-Command py -ErrorAction SilentlyContinue)) { throw "Instale Python 3.12 ou mais recente." }
    py -3 scripts/setup.py
    if ($LASTEXITCODE -ne 0) { throw "Falha ao gerar a configuração." }
}
docker compose up --wait -d database
if ($LASTEXITCODE -ne 0) { throw "Falha ao iniciar o PostgreSQL." }
docker compose build app
if ($LASTEXITCODE -ne 0) { throw "Falha no build. Consulte o procedimento em duas etapas no README." }
docker compose run --no-deps --rm app python migrate_db.py
if ($LASTEXITCODE -ne 0) { throw "Falha ao aplicar as migrações." }
docker compose up --no-build -d
if ($LASTEXITCODE -ne 0) { throw "Falha ao iniciar o Conecta BR." }
Write-Output "Conecta BR iniciado. A porta está configurada em APP_PORT no arquivo .env."
