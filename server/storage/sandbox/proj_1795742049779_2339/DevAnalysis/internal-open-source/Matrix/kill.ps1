$nodeProcesses = Get-Process node -ErrorAction SilentlyContinue

if ($nodeProcesses) {
    $nodeProcesses | Select-Object Id, ProcessName, StartTime
    $nodeProcesses | Stop-Process -Force
}
else {
    Write-Host "No running Node.js processes found."
}