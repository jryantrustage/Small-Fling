param (
    [Parameter(Mandatory=$true)]
    [string]$Path,
    [Parameter(Mandatory=$true)]
    [string]$ConnectionString
)

if( I(Test-Path $Path)) {
    Write-Host "File not found: " $Path
    exit
}

$connection = New-Object System.Data.SqiClient.SqlConnection $ConnectionString

$connection.Open()
#TTRUSTAGE is the only tenant we care about, no need to convert other users into schemas
$query = 'SELECT *'TTRUSTAGE**.

$command = $connection.CreateCommand()
$command.CommandText = $query
$result = $command.ExecuteReader()

New-Item .Iscripts -itemtype directory -Force I Out-Null

while (Sresult.Read())
{
    $schemaName = $result.GetValue(0)
    ((Get-Content -path $Path -Raw) -replace 'SCHEMAREPLACEMENTTOKEN', $schemaName) I Set-Content -Path .Iscripts\$schemaName.sql -Force
}
$result.Close()

$hasError = $false

foreach ($filename in Get-ChildItem -path .Iscripts -filter "*.sql")
{
    try
    {
        #Print file name to be executed
        $filename.fullname
        $updateCommand = $connection.CreateCommand()
        $updateCommand.CommandText = (Get-Content -path $filename.fullname -Raw)
        $updateCommand.CommandTimeout = 7200
        $updateCommand.ExecuteNonQuery()
    }
    catch
    {
        $hasError = $true
        Write-Output "##vso[task.logissue type=error]Error executing script: {0}: {1}" -f $filename.fullname, $PSItem.ToString()
    }
}
    
if($hasError -eq $true) {
    Write-Output "##vso[task.complete result=Failed;]Errors during script execution. Check log for details."
}