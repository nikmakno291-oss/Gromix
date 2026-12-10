$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$DictionaryDir = Join-Path $Root "knowledge\dictionaries"
$Files = @("russian_words.txt", "english_words.txt")

Write-Host "Gromix dictionaries" -ForegroundColor Cyan
Write-Host "Folder: $DictionaryDir"
Write-Host ""

foreach ($Name in $Files) {
    $Path = Join-Path $DictionaryDir $Name
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Dictionary file not found: $Path"
    }
    $Words = ([System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8) -split '\s+' | Where-Object { $_ })
    if ($Words.Count -lt 100) {
        throw "Dictionary seems incomplete: $Name ($($Words.Count) words)"
    }
    Write-Host ("OK: {0} — {1} words" -f $Name, $Words.Count) -ForegroundColor Green
}

Write-Host ""
Write-Host "Both dictionaries are already in the local knowledge folder." -ForegroundColor Green
Write-Host "No server upload is needed. Gromix reads files from knowledge recursively."
