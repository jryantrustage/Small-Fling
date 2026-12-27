param(
    [Parameter(Mandatory = $true)]
    [string]$sourceDir,
    [Parameter(Mandatory = $true)]
    [string]StempDir

)

Write-Host "Build.SourcesDirectory=$sourceDir"
Write-Host "Agent.TempDirectory=$tempDir"

Write-Host "Listing source directory..."
Get-ChildItem -Force $sourceDir

# Write-Host "checking npmrc..."
# Get-Item "$sourceDir/.npmrc"

Write-Host "Copying file..."
Copy-Item -Path "$sourceDir/.npmrc" -Destination "$tempDir/authenticated.npmrc" -Force -Verbose

# Write-Host "Verifying copy..."
# Get-Item "StempDir/authenticated.npmrc"