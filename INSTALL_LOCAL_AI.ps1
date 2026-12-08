$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Runtime = Join-Path $Root "runtime"
$Temp = Join-Path $env:TEMP ("GromixRuntime-" + [guid]::NewGuid().ToString("N"))
$RuntimeZip = Join-Path $Temp "runtime.zip"
$RuntimeUrl = "https://github.com/ggml-org/llama.cpp/releases/download/b12977/llama-b12977-bin-win-cpu-x64.zip"

try {
    New-Item -ItemType Directory -Force -Path $Temp,$Runtime | Out-Null

    if (-not (Get-ChildItem -Path $Runtime -Filter "llama-server.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1)) {
        Write-Host "Installing the local GGUF inference runtime (no AI model will be downloaded)..."
        Invoke-WebRequest -Uri $RuntimeUrl -OutFile $RuntimeZip -UseBasicParsing
        $Extract = Join-Path $Temp "runtime"
        Expand-Archive -Path $RuntimeZip -DestinationPath $Extract -Force
        $Source = Get-ChildItem -Path $Extract -Directory | Select-Object -First 1
        if (-not $Source) { throw "The runtime archive is empty." }
        Copy-Item -Path (Join-Path $Source.FullName "*") -Destination $Runtime -Recurse -Force
        if (-not (Get-ChildItem -Path $Runtime -Filter "llama-server.exe" -Recurse | Select-Object -First 1)) {
            throw "llama-server.exe was not found in the downloaded runtime."
        }
    } else {
        Write-Host "Local GGUF inference runtime is already installed."
    }

    Write-Host ""
    Write-Host "Gromix runtime is ready."
    Write-Host "IMPORTANT: No third-party AI model or model weights were downloaded."
    Write-Host "Place your own compatible Gromix model at: models\gromix-own-model.gguf"
    Write-Host "Then open Gromix > AI settings and check the model file path."
    Write-Host "Start Gromix using GROMIX_APP.pyw."
}
catch {
    Write-Host "Installation failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
finally {
    if (Test-Path $Temp) { Remove-Item $Temp -Recurse -Force -ErrorAction SilentlyContinue }
}
