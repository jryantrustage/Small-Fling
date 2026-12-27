param (
    [Parameter(Mandatory=$true)]
    [string]$Instrumentationkey,
    [Parameter(Mandatory=$true)]
    [string]$ConnectionString
)

Write-Host "##vso[task.setvariable variable=AppInsightsInstrumentationKeyAks;]$Instrumentationkey"
Write-Host "##vso[task.setvariable variable=AppInsightsConnectionstringAks;]$Connectionstring"
