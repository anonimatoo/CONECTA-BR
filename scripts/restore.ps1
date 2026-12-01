param(
    [Parameter(Mandatory=$true)][string]$Origem,
    [Parameter(Mandatory=$true)][ValidatePattern("^conecta-restore-[a-z0-9-]+$")][string]$Projeto
)
$ErrorActionPreference = "Stop"
$Origem = (Resolve-Path $Origem).Path
$dump = Join-Path $Origem "postgres.dump"
$matrix = Join-Path $Origem "matrix"
if (-not (Test-Path $dump -PathType Leaf) -or -not (Test-Path $matrix -PathType Container)) { throw "Backup incompleto." }
Set-Location (Split-Path $PSScriptRoot)
function Compose {
    docker compose -p $Projeto @args
    if ($LASTEXITCODE -ne 0) { throw "Comando Docker Compose falhou." }
}
$volumes = docker volume ls --filter "label=com.docker.compose.project=$Projeto" --format "{{.Name}}"
if ($LASTEXITCODE -ne 0 -or $volumes) { throw "Use um projeto de restauração novo." }
Compose up --wait -d database
Compose cp $dump database:/tmp/conecta.dump
Compose exec -T database pg_restore -U conecta -d conecta --exit-on-error /tmp/conecta.dump
Compose exec -T database rm -f /tmp/conecta.dump
Compose create matrix
Compose cp "$matrix/." matrix:/data/
Compose run --rm --no-deps --entrypoint /bin/sh matrix -ec 'chown -R "$UID:$GID" /data'
Write-Output "Dados restaurados no projeto $Projeto. Confira as chaves originais antes de iniciar a aplicação em outra porta."
