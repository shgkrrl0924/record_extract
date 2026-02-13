param(
    [switch]$Smoke
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$env:VECTOR_DB_BACKEND = "fallback"
$python = ".venv\Scripts\python.exe"

if (!(Test-Path $python)) {
    throw "Python venv not found at $python"
}

Write-Host "[1/2] Running regression tests..."
& $python -m pytest tests/test_vector_db_runtime.py tests/test_api_reindex_integration.py tests/test_api_meetings_regression.py -q

if (-not $Smoke) {
    Write-Host "Done. (tests only)"
    exit 0
}

Write-Host "[2/2] Running runtime smoke..."
$proc = Start-Process -FilePath "cmd.exe" -ArgumentList "/c run_web_backend.bat" -PassThru -WindowStyle Hidden
try {
    $ok = $false
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Seconds 1
        try {
            Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -Method GET -TimeoutSec 3 | Out-Null
            $ok = $true
            break
        } catch {}
    }
    if (-not $ok) { throw "backend did not become healthy in time" }

    $health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -Method GET -TimeoutSec 5
    $reindex = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/admin/reindex" -Method POST -TimeoutSec 30
    $search = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/search?q=%EA%B8%88%EC%9C%B5%20API" -Method GET -TimeoutSec 30

    Write-Host ("health_status=" + $health.status + ",vector_db=" + $health.vector_db)
    Write-Host ("reindex_status=" + $reindex.status + ",indexed_meetings=" + $reindex.indexed_meetings)
    Write-Host ("search_count=" + $search.Count)
}
finally {
    if ($proc -and -not $proc.HasExited) {
        Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
    }
    Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "*01_meetingrecord*" } | Stop-Process -Force -ErrorAction SilentlyContinue
}

Write-Host "Done. (tests + smoke)"
