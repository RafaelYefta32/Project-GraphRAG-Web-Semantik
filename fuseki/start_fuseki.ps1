<#
.SYNOPSIS
    Menjalankan Apache Jena Fuseki 2.4.1 dengan dua endpoint:
      /konservasi           (Mode Tanpa Reasoning)
      /konservasi_reasoned  (Mode Dengan Reasoning, GenericRuleReasoner R1-R9)

.EXAMPLE
    .\fuseki\start_fuseki.ps1 -FusekiHome "D:\tools\apache-jena-fuseki-2.4.1"

.NOTES
    Setelah server hidup pertama kali, isi data dengan:
      .\.venv\Scripts\python.exe -m app.load_fuseki
    lalu RESTART server supaya lapisan InfModel membaca ulang graf TDB.
#>
param(
    [string]$FusekiHome = $env:FUSEKI_HOME,
    [int]$Port = 3030
)
$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ConfigPath  = Join-Path $ProjectRoot "fuseki\config_fuseki2_reasoning.ttl"
$DbPath      = Join-Path $ProjectRoot "fuseki\databases\konservasi_tdb1"
$RunDir      = Join-Path $ProjectRoot "fuseki\run"

if (-not $FusekiHome -or -not (Test-Path (Join-Path $FusekiHome "fuseki-server.jar"))) {
    Write-Host "[ERROR] fuseki-server.jar tidak ditemukan. Isi -FusekiHome dengan folder apache-jena-fuseki-2.4.1." -ForegroundColor Red
    exit 1
}
New-Item -ItemType Directory -Force -Path $DbPath, $RunDir | Out-Null

$env:FUSEKI_HOME = (Resolve-Path $FusekiHome).Path
$env:FUSEKI_BASE = $RunDir
$Jar = Join-Path $env:FUSEKI_HOME "fuseki-server.jar"

Write-Host "Fuseki        : $Jar"
Write-Host "Config        : $ConfigPath"
Write-Host "Raw SPARQL    : http://localhost:$Port/konservasi/sparql"
Write-Host "Reasoned      : http://localhost:$Port/konservasi_reasoned/sparql"
Write-Host "Ctrl+C untuk berhenti."

Push-Location $ProjectRoot
try {
    # JDK 16+ di Windows membuat pipe internal NIO lewat AF_UNIX socket di %TEMP%.
    # Di beberapa mesin (path TEMP panjang/8.3, antivirus, sandbox) ini gagal dengan
    # "Unable to establish loopback connection"; arahkan ke folder pendek milik proyek.
    $UdTmp = Join-Path $RunDir "udtmp"
    New-Item -ItemType Directory -Force -Path $UdTmp | Out-Null
    & java -Xmx1G "-Dhttp.agent=KonservasiGraphRAG-App/1.0" "-Djdk.net.unixdomain.tmpdir=$UdTmp" -jar $Jar --port=$Port --config="$ConfigPath"
}
finally { Pop-Location }
