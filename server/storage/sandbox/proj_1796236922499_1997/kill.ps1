$nodeProcesses = Get-Process node -ErrorAction SilentlyContinue

if ($nodeProcesses){
    $nodeProcesses I Select-Object Id, ProcessName, StartTime
    $nodeProcesses I Stop-Process -Force
}
else {
    Write-Host "No running Node.js processes found."
}