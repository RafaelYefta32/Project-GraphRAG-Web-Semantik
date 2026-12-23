<#
.SYNOPSIS
    Satu perintah untuk demo dari laptop: Fuseki + aplikasi + pemanasan + buka browser.

.EXAMPLE
    .\start_demo.ps1
    .\start_demo.ps1 -FusekiHome "D:\tools\apache-jena-fuseki-2.4.1"

.NOTES
    Fuseki dan aplikasi masing-masing jalan di jendela PowerShell sendiri.
    Hentikan keduanya dengan .\stop_demo.ps1 (atau Ctrl+C di tiap jendela).
#>
param(
    [string]$FusekiHome = (Join-Path $PSScriptRoot "..\tools\apache-jena-fuseki-2.4.1"),
    [int]$FusekiPort = 3030,
    [int]$AppPort = 8000
)
$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$Py = Join-Path $Root ".venv\Scripts\python.exe"
$Fuseki = "http://localhost:$FusekiPort"
$App = "http://localhost:$AppPort"

function Write-Step([string]$msg) { Write-Host "`n== $msg" -ForegroundColor Cyan }
function Write-Ok([string]$msg) { Write-Host "   OK  $msg" -ForegroundColor Green }
function Write-Bad([string]$msg) { Write-Host "   !!  $msg" -ForegroundColor Yellow }

function Test-Url([string]$url) {
    try { Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 3 | Out-Null; return $true } catch { return $false }
}

function Wait-Url([string]$url, [int]$seconds, [string]$what) {
    $deadline = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-Url $url) { return $true }
        Start-Sleep -Milliseconds 800
    }
    throw "$what belum merespons setelah $seconds detik ($url). Lihat jendela $what untuk errornya."
}

function Get-TripleCount([string]$dataset) {
    $q = [uri]::EscapeDataString("SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }")
    $r = Invoke-RestMethod -Uri "$Fuseki/$dataset/sparql?query=$q" -Headers @{ Accept = "application/sparql-results+json" } -TimeoutSec 120
    return [int]$r.results.bindings[0].n.value
}

function Start-Fuseki {
    $script = Join-Path $Root "fuseki\start_fuseki.ps1"
    Start-Process powershell -WorkingDirectory $Root -ArgumentList @(
        "-NoExit", "-ExecutionPolicy", "Bypass", "-Command",
        "`$Host.UI.RawUI.WindowTitle = 'Fuseki :$FusekiPort'; & '$script' -FusekiHome '$FusekiHome' -Port $FusekiPort"
    ) | Out-Null
    Wait-Url "$Fuseki/`$/ping" 90 "Fuseki" | Out-Null
}

function Stop-Port([int]$port) {
    Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique |
        ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }
}

# --------------------------------------------------------------- 0. prasyarat
Write-Step "Cek prasyarat"
if (-not (Test-Path $Py)) { throw "Virtualenv belum ada. Jalankan: python -m venv .venv; .venv\Scripts\pip install -r requirements.txt" }
if (-not (Get-Command java -ErrorAction SilentlyContinue)) { throw "Java tidak ditemukan di PATH (teruji dengan JDK 17)." }
if (-not (Test-Path (Join-Path $FusekiHome "fuseki-server.jar"))) { throw "fuseki-server.jar tidak ada di $FusekiHome. Isi -FusekiHome." }
$FusekiHome = (Resolve-Path $FusekiHome).Path
Write-Ok "venv, Java, Fuseki ($FusekiHome)"

# --------------------------------------------------------------- 1. Fuseki
Write-Step "Fuseki"
if (Test-Url "$Fuseki/`$/ping") { Write-Ok "sudah jalan di $Fuseki" }
else { Start-Fuseki; Write-Ok "jalan di $Fuseki" }

$raw = Get-TripleCount "konservasi"
if ($raw -eq 0) {
    Write-Bad "dataset kosong, memuat T-Box + A-Box"
    & $Py -m app.load_fuseki
    Write-Bad "restart Fuseki agar InfModel membaca ulang TDB"
    Stop-Port $FusekiPort
    Start-Sleep -Seconds 2
    Start-Fuseki
    $raw = Get-TripleCount "konservasi"
}
$reasoned = Get-TripleCount "konservasi_reasoned"
if ($raw -eq 3774 -and $reasoned -eq 5864) { Write-Ok "triple raw $raw, reasoned $reasoned (sesuai laporan Tahap 4)" }
else { Write-Bad "triple raw $raw, reasoned $reasoned (laporan: 3774 / 5864)" }

# --------------------------------------------------------------- 2. aplikasi
Write-Step "Aplikasi"
if (Test-Url "$App/api/health") { Write-Bad "port $AppPort sudah dipakai; memakai server yang sudah jalan" }
else {
    Start-Process powershell -WorkingDirectory $Root -ArgumentList @(
        "-NoExit", "-ExecutionPolicy", "Bypass", "-Command",
        "`$Host.UI.RawUI.WindowTitle = 'GraphRAG app :$AppPort'; `$env:KG_BACKEND = 'fuseki'; & '$Py' -m uvicorn app.main:app --port $AppPort"
    ) | Out-Null
    Write-Host "   ..  memuat SBERT (sekitar 20-40 detik)"
    Wait-Url "$App/api/health" 180 "aplikasi" | Out-Null
}
$h = Invoke-RestMethod "$App/api/health" -TimeoutSec 60
Write-Ok "backend: $($h.kg.backend), entitas: $($h.entities), LLM: $($h.llm)"

# --------------------------------------------------------------- 3. pemanasan
Write-Step "Pemanasan (cache KPI, InfModel, LLM)"
foreach ($r in @($true, $false)) {
    Invoke-RestMethod "$App/api/dashboard?reasoning=$($r.ToString().ToLower())" -TimeoutSec 120 | Out-Null
    Invoke-RestMethod "$App/api/rules/compare" -TimeoutSec 120 | Out-Null
}
$body = @{ question = "Apa ancaman badak bercula satu?"; reasoning = $true } | ConvertTo-Json
$ask = Invoke-RestMethod "$App/api/ask" -Method Post -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($body)) -TimeoutSec 90
if (-not $ask.llm -or -not $ask.llm.used) { Write-Ok "tanya-jawab OK, jawaban template ($($ask.latency_ms) ms)" }
elseif ($ask.llm.error) { Write-Bad "LLM gagal: $($ask.llm.error). Demo tetap jalan dengan jawaban template." }
elseif ($ask.llm.grounded) { Write-Ok "tanya-jawab OK, LLM lolos grounding ($($ask.latency_ms) ms)" }
else { Write-Ok "tanya-jawab OK, LLM ditolak grounding, memakai template ($($ask.latency_ms) ms)" }

try {
    Invoke-RestMethod "$App/api/entity/Bos_javanicus/enrich" -TimeoutSec 30 | Out-Null
    Write-Ok "Linked Open Data (Wikidata/DBpedia) terjangkau"
} catch { Write-Bad "Linked Open Data tidak terjangkau: cek internet sebelum skenario Banteng" }

# --------------------------------------------------------------- 4. buka
Write-Step "Siap demo: $App"
Start-Process $App
