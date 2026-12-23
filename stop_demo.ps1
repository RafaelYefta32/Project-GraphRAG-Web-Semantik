<#
.SYNOPSIS
    Menghentikan Fuseki dan aplikasi yang dijalankan start_demo.ps1.
#>
param([int]$FusekiPort = 3030, [int]$AppPort = 8000)

foreach ($port in @($AppPort, $FusekiPort)) {
    $pids = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique
    if (-not $pids) { Write-Host "port $port : tidak ada yang jalan"; continue }
    foreach ($p in $pids) {
        $name = (Get-Process -Id $p -ErrorAction SilentlyContinue).ProcessName
        Stop-Process -Id $p -Force -ErrorAction SilentlyContinue
        Write-Host "port $port : $name (PID $p) dihentikan"
    }
}
