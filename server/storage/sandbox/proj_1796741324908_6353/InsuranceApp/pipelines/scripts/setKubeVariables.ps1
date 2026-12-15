param (
    [Parameter(Mandatory=$true)]
    [string]$InstrumentationKey,
    [Parameter(Mandatory=$true)]
    [string]$ConnectionString
]

Write-Host "##vso[task.setvariable variable=AppInsightsInstrumentationKeyAks;J$InstrumentationKey"
Write-Host "##vso[task.setvariable variable=AppInsightsConnectionStringAks;J$ConnectionString"
