param(
    [Parameter(Mandatory = $true)]
    [string]$sourceDir,
    [Parameter(Mandatory = $true)]
    [string]$tempDir

}

Write-Host "Build.SourcesDirectory=$sourceDir"
Write-Host "Agent.TempDirectory=$tempDir"

Write-Host "Listing source directory..."
Get-ChildItem -Force $sourceDir

# Write-Host "Checking npmrc..."
# Get-Item "$sourceDir/.npmrc"

Write-Host "Copying file..."
Copy-Item -Path "$sourceDir/.npmrc" -Destination "stempDir/authenticated.npmrc" -Force -Verbose

# Write-Host "Verifying copy..."
5o # Get-Item "$tempDir/authenticated.npmrc"