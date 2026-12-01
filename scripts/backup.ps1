param([Parameter(Mandatory=$true)][string]$Destino)
$ErrorActionPreference = "Stop"
$Destino = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destino)
Set-Location (Split-Path $PSScriptRoot)
if (Test-Path $Destino) { throw "Use um novo diretório de backup." }
New-Item -ItemType Directory -Path $Destino | Out-Null
function Compose {
    docker compose @args
    if ($LASTEXITCODE -ne 0) { throw "Comando Docker Compose falhou." }
}
$tmp = "/tmp/conecta-" + [guid]::NewGuid().ToString("N") + ".dump"
$matrixRunning = [string](Compose ps --status running -q matrix)
try {
    if ($matrixRunning) { Compose stop matrix }
    Compose exec -T database pg_dump -U conecta -Fc conecta -f $tmp
    try { Compose cp "database:${tmp}" (Join-Path $Destino "postgres.dump") }
    finally { Compose exec -T database rm -f $tmp }
    Compose cp matrix:/data (Join-Path $Destino "matrix")
} finally {
    if ($matrixRunning) { Compose start matrix }
}
Write-Output "Backup criado. Preserve as chaves originais (.env e infra/local) separadamente em local restrito."
