# PowerShell script to cleanly release application ports (8000 for FastAPI, 5173 for Vite)
# Ensures clean restart on the same ports without port-in-use collisions.

param(
    [string[]]$Ports = @("8000", "5173"),
    [int]$TimeoutMs = 5000,
    [string[]]$ExcludePids = @()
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

$excludedSet = [System.Collections.Generic.HashSet[int]]::new()
[void]$excludedSet.Add([int]$PID)
[void]$excludedSet.Add(0)
[void]$excludedSet.Add(4)
foreach ($ep in $ExcludePids) {
    if ($null -eq $ep) { continue }
    $epStr = [string]$ep
    if ($epStr -match ',') {
        foreach ($part in ($epStr -split ',')) {
            if ($part.Trim() -match '^\d+$') {
                $val = [int]$part.Trim()
                if ($val -gt 0) { [void]$excludedSet.Add($val) }
            }
        }
    } elseif ($epStr.Trim() -match '^\d+$') {
        $val = [int]$epStr.Trim()
        if ($val -gt 0) { [void]$excludedSet.Add($val) }
    }
}

function ConvertTo-IntPid {
    param($Value)
    if ($null -eq $Value) { return 0 }
    try {
        return [int]$Value
    } catch {
        return 0
    }
}

function Get-ListeningPidsForPort {
    param([int]$Port)

    $pidSet = [System.Collections.Generic.HashSet[int]]::new()

    # 1. Query Get-NetTCPConnection strictly on Listen/Bound states.
    # NOTE: OwningProcess is [uint32], so convert explicitly to [int] (never test `$_ -is [int]` directly!).
    try {
        $conns = Get-NetTCPConnection -LocalPort $Port -State Listen,Bound -ErrorAction SilentlyContinue
        if ($conns) {
            foreach ($conn in $conns) {
                $ownerPid = ConvertTo-IntPid $conn.OwningProcess
                if ($ownerPid -gt 0 -and -not $excludedSet.Contains($ownerPid)) {
                    [void]$pidSet.Add($ownerPid)
                }
            }
        }
    } catch {}

    # 2. Always union with netstat -ano strictly matching local LISTENING sockets (IPv4 & IPv6).
    try {
        $pattern = "^\s*TCP\s+\S+:$Port\s+\S+\s+LISTENING\s+(\d+)\s*$"
        $lines = netstat -ano 2>$null
        foreach ($line in $lines) {
            if ($line -match $pattern) {
                $ownerPid = ConvertTo-IntPid $Matches[1]
                if ($ownerPid -gt 0 -and -not $excludedSet.Contains($ownerPid)) {
                    [void]$pidSet.Add($ownerPid)
                }
            }
        }
    } catch {}

    return @($pidSet)
}

function Get-SupervisorParentPids {
    param([int[]]$ChildPids)

    $supervisorPids = [System.Collections.Generic.HashSet[int]]::new()
    if (-not $ChildPids -or $ChildPids.Count -eq 0) { return @() }

    try {
        foreach ($cpid in $ChildPids) {
            $curPid = $cpid
            for ($depth = 0; $depth -lt 4; $depth++) {
                $procInfo = Get-CimInstance Win32_Process -Filter "ProcessId = $curPid" -ErrorAction SilentlyContinue
                if (-not $procInfo -or -not $procInfo.ParentProcessId) { break }
                $ppid = ConvertTo-IntPid $procInfo.ParentProcessId
                if ($ppid -le 0 -or $ppid -eq $curPid) { break }
                if (-not $excludedSet.Contains($ppid)) {
                    $parentInfo = Get-CimInstance Win32_Process -Filter "ProcessId = $ppid" -ErrorAction SilentlyContinue
                    if ($parentInfo) {
                        $pName = [string]$parentInfo.Name
                        $pCmd = [string]$parentInfo.CommandLine
                        $isViteSup = ($pName -match '^node(\.exe)?$') -and ($pCmd -match 'run_vite_dev\.mjs')
                        $isFastApiSup = ($pName -match '^python') -and ($pCmd -match 'run_fastapi_server\.py')
                        if ($isViteSup -or $isFastApiSup) {
                            [void]$supervisorPids.Add($ppid)
                            break
                        }
                    }
                }
                $curPid = $ppid
            }
        }
    } catch {}

    return @($supervisorPids)
}

function Stop-PidTree {
    param([int]$TargetPid, [string]$Label)

    $proc = Get-Process -Id $TargetPid -ErrorAction SilentlyContinue
    $procName = if ($proc) { $proc.ProcessName } else { "PID $TargetPid" }
    Write-Host "[free_ports] Releasing $Label held by $procName ($TargetPid)..."

    & taskkill.exe /F /T /PID $TargetPid 2>$null | Out-Null
    if (Get-Process -Id $TargetPid -ErrorAction SilentlyContinue) {
        Stop-Process -Id $TargetPid -Force -ErrorAction SilentlyContinue
    }
}

$anyFailed = $false

foreach ($port in $targetPorts) {
    $foundPids = @(Get-ListeningPidsForPort -Port $port)

    if ($foundPids.Count -eq 0) {
        Write-Host "[free_ports] Port $port is already free."
        continue
    }

    # Stop any stale Vite supervisor parent first so it cannot immediately respawn a child while clearing the port
    $supervisorPids = @(Get-SupervisorParentPids -ChildPids $foundPids)
    foreach ($spid in $supervisorPids) {
        Stop-PidTree -TargetPid $spid -Label "port $port supervisor"
    }

    foreach ($p in $foundPids) {
        Stop-PidTree -TargetPid $p -Label "port $port"
    }

    # Wait for OS socket release so subsequent strictPort bind succeeds immediately
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $remaining = @()
    while ($sw.ElapsedMilliseconds -lt $TimeoutMs) {
        $remaining = @(Get-ListeningPidsForPort -Port $port)
        if ($remaining.Count -eq 0) { break }
        Start-Sleep -Milliseconds 100
    }

    if ($remaining.Count -gt 0) {
        Write-Host "[free_ports] ERROR: Port $port is still occupied after ${TimeoutMs}ms by PID(s): $($remaining -join ', ')" -ForegroundColor Red
        $anyFailed = $true
    } else {
        Write-Host "[free_ports] Port $port cleanly released in $($sw.ElapsedMilliseconds)ms."
    }
}

if ($anyFailed) {
    exit 1
}
Write-Host "[free_ports] Port release check complete."
exit 0
