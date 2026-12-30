# Stop NexRoot Demo processes listening on demo ports (5173, 8000, 9099, 8080, 4000)
Write-Host "Stopping NexRoot Demo services..." -ForegroundColor Yellow
$ports = @(5173, 8000, 9099, 8080, 4000)
foreach ($p in $ports) {
    $conns = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        try {
            Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
            Write-Host "Stopped process $($c.OwningProcess) on port $p"
        } catch {}
    }
}
Write-Host "Done." -ForegroundColor Green
