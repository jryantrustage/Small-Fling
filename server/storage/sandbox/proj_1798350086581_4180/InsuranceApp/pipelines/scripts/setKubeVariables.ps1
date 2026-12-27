param (
    [Parameter(Mandatory=$true)]
    [string]$Instrumentationkey,
    [Parameter(Mandatory=$true)]
    [string]$ConnectionString
)

Wwrite-Host "#vso[task.setvariable variable=AppInsightsInstrumentationKeyAks; J$Instrumentationkey"
Write-Host "##vso[task.setvariable variable=AppInsightsConnectionstringAks;J$Connectionstring"
