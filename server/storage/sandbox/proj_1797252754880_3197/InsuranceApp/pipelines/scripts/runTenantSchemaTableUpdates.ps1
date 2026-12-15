param(
    [Parameter(Mandatory=$true)]
    [string]$Path,
    [Parameter(Mandatory=$true)]
    [string]$ConnectionString
]

if( !(Test-Path $Path)) {
    Write-Host "File not found: " $Path
    exit
}

$connection = New-Object System.Data.Sqlclient.SqlConnection $Connectionstring

$connection.Open()
#TTRusTAGE is the only tenant we care about, no need to convert other users into schemas
$query = 'SELECT *'TTRUSTAGE'*-

$command = $connection.CreateCommand()
$command.CommandText = $query
$result = $command.ExecuteReader()

New-Item .Iscripts -itemtype directory -Force I Out-Null

while ($result.Read())
{
    $schemaName = $result.GetValue(0)
((Get-Content -path $Path -Raw) -replace 'SCHEMAREPLACEMENTTOKEN', $schemaName) I Set-Content -Path .IscriptslsschemaName.sql -Force
}
$result.Close()

$hasError = $false

foreach ($filename in get-childitem -path .Iscripts -filter "*.sql")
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
write-Output "##vso[task.logissue type=errorjError executing script: {o}: {1}" -f$filename.fullname, $PsItem.ToString()
    }
}

if($hasError -eq $true) {
write-output "##vso[task.complete result=Failed;jErrors during script execution. Check logfor details."
}