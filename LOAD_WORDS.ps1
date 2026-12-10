$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$DictionaryDir = Join-Path $Root "gromix\dictionaries"
$BaseUrl = "http://127.0.0.1:8766"

try {
    $health = Invoke-RestMethod -Uri "$BaseUrl/api/health" -TimeoutSec 3
    if (-not $health.ok) { throw "Gromix server is not ready." }
}
catch {
    Write-Host "Gromix server is not running." -ForegroundColor Red
    Write-Host "First start GROMIX_APP.pyw, wait until the server is ready, then run LOAD_WORDS.bat."
    exit 1
}

$Files = @("russian_words.txt", "english_words.txt")
foreach ($Name in $Files) {
    $Path = Join-Path $DictionaryDir $Name
    if (-not (Test-Path $Path)) { throw "Dictionary file not found: $Path" }
    $Stored = Join-Path (Join-Path (Join-Path $Root "knowledge") "user_uploads") $Name
    if (Test-Path $Stored) {
        Write-Host ("Already in knowledge base: {0} (skipped)" -f $Name) -ForegroundColor Yellow
        continue
    }
    $Content = [System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8)
    if ([string]::IsNullOrWhiteSpace($Content)) { throw "Dictionary is empty: $Name" }

    $Payload = @{ filename = $Name; content = $Content } | ConvertTo-Json -Compress
    $Bytes = [System.Text.Encoding]::UTF8.GetBytes($Payload)
    $Result = Invoke-RestMethod -Uri "$BaseUrl/api/knowledge/upload" -Method Post -ContentType "application/json; charset=utf-8" -Body $Bytes -TimeoutSec 30
    Write-Host ("Loaded {0}: {1}" -f $Name, $Result.filename) -ForegroundColor Green
}
Write-Host ""
Write-Host "Both dictionaries are now stored in the local Gromix knowledge base." -ForegroundColor Green
