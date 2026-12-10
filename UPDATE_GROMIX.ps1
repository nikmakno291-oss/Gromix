$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Repo = "nikmakno291-oss/Gromix"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Temp = Join-Path $env:TEMP ("GromixUpdate-" + [guid]::NewGuid().ToString("N"))
$Zip = Join-Path $Temp "source.zip"
$Extract = Join-Path $Temp "source"
$BackupRoot = Join-Path $Root "backups"
$Stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$Backup = Join-Path $BackupRoot ("Gromix-" + $Stamp + ".zip")

function Format-Size([long]$Bytes) {
    if ($Bytes -ge 1GB) { return ("{0:N2} GB" -f ($Bytes / 1GB)) }
    if ($Bytes -ge 1MB) { return ("{0:N1} MB" -f ($Bytes / 1MB)) }
    return ("{0:N0} KB" -f ($Bytes / 1KB))
}

function Download-WithProgress([string]$Url, [string]$Destination) {
    Write-Host ""
    Write-Host "Downloading Gromix update..."
    $request = [System.Net.HttpWebRequest]::Create($Url)
    $request.UserAgent = "Gromix-Updater"
    $request.AllowAutoRedirect = $true
    $response = $null
    $inputStream = $null
    $outputStream = $null
    try {
        $response = $request.GetResponse()
        $total = [long]$response.ContentLength
        $inputStream = $response.GetResponseStream()
        $outputStream = [System.IO.File]::Create($Destination)
        $buffer = New-Object byte[] 65536
        [long]$received = 0
        $lastPercent = -1
        $width = 30
        while (($read = $inputStream.Read($buffer, 0, $buffer.Length)) -gt 0) {
            $outputStream.Write($buffer, 0, $read)
            $received += $read
            if ($total -gt 0) {
                $percent = [int][Math]::Floor(($received * 100.0) / $total)
                if ($percent -gt 100) { $percent = 100 }
                if ($percent -ne $lastPercent) {
                    $filled = [int][Math]::Floor($width * $percent / 100)
                    $bar = ("#" * $filled) + ("-" * ($width - $filled))
                    Write-Host (([string][char]13) + ("[{0}] {1,3}%  {2} / {3}" -f $bar, $percent, (Format-Size $received), (Format-Size $total))) -NoNewline
                    $lastPercent = $percent
                }
            } else {
                Write-Host (([string][char]13) + ("Downloaded: {0}" -f (Format-Size $received))) -NoNewline
            }
        }
        $outputStream.Flush()
        if ($total -gt 0 -and $received -ne $total) {
            throw "Download interrupted: received $received of $total bytes."
        }
        $bar = "#" * $width
        Write-Host (([string][char]13) + ("[{0}] 100%  {1} - download complete." -f $bar, (Format-Size $received)))
    }
    finally {
        if ($outputStream) { $outputStream.Dispose() }
        if ($inputStream) { $inputStream.Dispose() }
        if ($response) { $response.Dispose() }
    }
}

try {
    New-Item -ItemType Directory -Force -Path $Temp, $BackupRoot | Out-Null
    Write-Host "Checking GitHub and repairing the local Gromix installation..."
    $Api = Invoke-RestMethod -Uri "https://api.github.com/repos/$Repo/commits/main" -Headers @{"User-Agent"="Gromix-Updater"}
    $Latest = $Api.sha
    $VersionFile = Join-Path $Root "data\installed_commit.txt"
    $Current = if (Test-Path $VersionFile) { (Get-Content $VersionFile -Raw).Trim() } else { "unknown" }

    if ($Current -eq $Latest) {
        Write-Host "Version marker matches GitHub. Reinstalling application files anyway to repair any incomplete or stale local files."
    } else {
        Write-Host "New version found: $($Latest.Substring(0,7))"
    }
    $Url = "https://codeload.github.com/$Repo/zip/refs/heads/main"
    Download-WithProgress -Url $Url -Destination $Zip

    Write-Host ""
    Write-Host "Extracting update..."
    Expand-Archive -Path $Zip -DestinationPath $Extract -Force
    $Source = Get-ChildItem -Path $Extract -Directory | Select-Object -First 1
    if (-not $Source -or -not (Test-Path (Join-Path $Source.FullName "gromix\server.py"))) {
        throw "The downloaded archive does not contain a valid Gromix project."
    }

    Write-Host "Creating backup..."
    $BackupItems = @(Get-ChildItem -Path $Root -Force | Where-Object {
        $_.Name -notin @("backups", ".venv", "venv", "data", "models", "runtime", "knowledge")
    })
    if ($BackupItems.Count -gt 0) {
        Compress-Archive -Path $BackupItems.FullName -DestinationPath $Backup -Force
        Write-Host "Backup created: $Backup"
    }

    Write-Host "Installing application files..."
    Write-Host "The data, models and runtime folders will be preserved."
    Get-ChildItem -Path $Source.FullName -Force | Where-Object {
        $_.Name -notin @("data", ".git", ".venv", "venv", "backups", "models", "runtime", "knowledge")
    } | ForEach-Object {
        Copy-Item -Path $_.FullName -Destination $Root -Recurse -Force
    }

    $LegacyLauncher = Join-Path $Root "GROMIX_APP.pyw"
    if (Test-Path $LegacyLauncher) {
        Remove-Item -LiteralPath $LegacyLauncher -Force
        Write-Host "Removed the old graphical launcher."
    }

    $DataDir = Join-Path $Root "data"
    New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
    Set-Content -Path $VersionFile -Value $Latest -Encoding ASCII

    Write-Host ""
    Write-Host "Gromix successfully updated to $($Latest.Substring(0,7))!" -ForegroundColor Green
    Write-Host "Start the console with START_GROMIX.bat."
}
catch {
    Write-Host ""
    Write-Host "UPDATE ERROR: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "The local data, models and runtime folders were not deleted."
    exit 1
}
finally {
    if (Test-Path $Temp) {
        Remove-Item $Temp -Recurse -Force -ErrorAction SilentlyContinue
    }
}
