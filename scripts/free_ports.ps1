# PowerShell script to cleanly release application ports (8000 for FastAPI, 5173 for Vite)
# Ensures clean restart on the same ports without port-in-use collisions.

param(
    [string[]]$Ports = @("8000", "5173"),
    [int]$TimeoutMs = 2000
)

$targetPorts = @()
foreach ($p in $Ports) {
    if ($p -match ',') {
        $targetPorts += ($p -split ',') | ForEach-Object { if ($_.Trim() -match '^\d+$') { [int]$_.Trim() } }
    } elseif ($p.Trim() -match '^\d+$') {
        $targetPorts += [int]$p.Trim()
    }
}
$targetPorts = @($targetPorts | Select-Object -Unique)

function Get-ListeningPidsForPort {
    param([int]$Port)

    $pids = @()

    # 1. Prefer Get-NetTCPConnection strictly on Listen/Bound states to avoid killing outbound clients
    try {
        $conns = Get-NetTCPConnection -LocalPort $Port -State Listen,Bound -ErrorAction SilentlyContinue
        if ($conns) {
            $pids += @($conns | Select-Object -ExpandProperty OwningProcess -Unique)
        }
    } catch {}

    # 2. Fallback to netstat strictly matching local listening sockets on the target port
    if ($pids.Count -eq 0) {
        try {
            $pattern = "^\s*TCP\s+\S+:$Port\s+\S+\s+LISTENING\s+(\d+)\s*$"
            $lines = netstat -ano 2>$null
            foreach ($line in $lines) {
                if ($line -match $pattern) {
                    $ownerPid = [int]$Matches[1]
                    if ($ownerPid -gt 0) {
                        $pids += $ownerPid
                    }
                }
            }
        } catch {}
    }

    return @($pids | Select-Object -Unique | Where-Object { $_ -ne $PID -and $_ -ne 0 -and $_ -ne 4 })
}

foreach ($port in $targetPorts) {
    $foundPids = @(Get-ListeningPidsForPort -Port $port | Where-Object { $_ -is [int] -and $_ -gt 0 })

    if ($foundPids.Count -eq 0) {
        Write-Host "[free_ports] Port $port is already free."
        continue
    }

    foreach ($p in $foundPids) {
        $proc = Get-Process -Id $p -ErrorAction SilentlyContinue
        $procName = if ($proc) { $proc.ProcessName } else { "PID $p" }
        Write-Host "[free_ports] Releasing port $port held by $procName ($p)..."

        # Kill full process tree
        & taskkill.exe /F /T /PID $p 2>$null | Out-Null
        if (Get-Process -Id $p -ErrorAction SilentlyContinue) {
            Stop-Process -Id $p -Force -ErrorAction SilentlyContinue
        }
    }

    # Wait briefly for OS socket release so subsequent bind succeeds immediately
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    while ($sw.ElapsedMilliseconds -lt $TimeoutMs) {
        $remaining = @(Get-ListeningPidsForPort -Port $port)
        if ($remaining.Count -eq 0) { break }
        Start-Sleep -Milliseconds 100
    }
}
Write-Host "[free_ports] Port release check complete."
