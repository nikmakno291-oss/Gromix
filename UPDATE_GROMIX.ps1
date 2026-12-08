$ErrorActionPreference = "Stop"
$Repo = "nikmakno291-oss/Gromix"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Temp = Join-Path $env:TEMP ("GromixUpdate-" + [guid]::NewGuid().ToString("N"))
$Zip = Join-Path $Temp "source.zip"
$Extract = Join-Path $Temp "source"
$BackupRoot = Join-Path $Root "backups"
$Stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$Backup = Join-Path $BackupRoot ("Gromix-" + $Stamp + ".zip")
try {
  New-Item -ItemType Directory -Force -Path $Temp,$BackupRoot | Out-Null
  Write-Host "Checking GitHub for the latest Gromix version..."
  $Api = Invoke-RestMethod -Uri "https://api.github.com/repos/$Repo/commits/main" -Headers @{"User-Agent"="Gromix-Updater"}
  $Latest = $Api.sha
  $VersionFile = Join-Path $Root "data\installed_commit.txt"
  $Current = if (Test-Path $VersionFile) { (Get-Content $VersionFile -Raw).Trim() } else { "unknown" }
  if ($Current -eq $Latest) { Write-Host "Gromix is already up to date."; exit 0 }
  Write-Host "Latest commit: $Latest"
  $Url = "https://codeload.github.com/$Repo/zip/refs/heads/main"
  Invoke-WebRequest -Uri $Url -OutFile $Zip -UseBasicParsing
  Expand-Archive -Path $Zip -DestinationPath $Extract -Force
  $Source = Get-ChildItem -Path $Extract -Directory | Select-Object -First 1
  if (-not $Source -or -not (Test-Path (Join-Path $Source.FullName "gromix\server.py"))) { throw "Downloaded archive does not contain a valid Gromix project." }
  Write-Host "Creating backup: $Backup"
  $BackupItems = Get-ChildItem -Path $Root -Force | Where-Object { $_.Name -notin @("backups",".venv","venv","data","models","runtime") }
  if ($BackupItems.Count -gt 0) { Compress-Archive -Path $BackupItems.FullName -DestinationPath $Backup -Force }
  Write-Host "Installing application files. Your data, models and local runtime folders will be preserved."
  Get-ChildItem -Path $Source.FullName -Force | Where-Object { $_.Name -notin @("data",".git",".venv","venv","backups","models","runtime") } | ForEach-Object {
    Copy-Item -Path $_.FullName -Destination $Root -Recurse -Force
  }
  $DataDir = Join-Path $Root "data"
  New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
  Set-Content -Path $VersionFile -Value $Latest -Encoding ASCII
  Write-Host "Gromix successfully updated."
  Write-Host "Backup: $Backup"
  Write-Host "Start the app using START_GROMIX.bat."
}
catch {
  Write-Host "Update failed: $($_.Exception.Message)" -ForegroundColor Red
  Write-Host "Your data folder was not replaced. If installation was interrupted, restore application files from the backup folder."
  exit 1
}
finally {
  if (Test-Path $Temp) { Remove-Item $Temp -Recurse -Force -ErrorAction SilentlyContinue }
}
