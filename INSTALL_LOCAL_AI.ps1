$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Runtime = Join-Path $Root "runtime"
$Models = Join-Path $Root "models"
$Temp = Join-Path $env:TEMP ("GromixLocalAI-" + [guid]::NewGuid().ToString("N"))
$RuntimeZip = Join-Path $Temp "llama-cpu.zip"
$ModelFile = Join-Path $Models "gromix-model.gguf"
$RuntimeUrl = "https://github.com/ggml-org/llama.cpp/releases/download/b12977/llama-b12977-bin-win-cpu-x64.zip"
$ModelUrl = "https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf"

try {
    New-Item -ItemType Directory -Force -Path $Temp,$Runtime,$Models | Out-Null

    if (-not (Get-ChildItem -Path $Runtime -Filter "llama-server.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1)) {
        Write-Host "Downloading local CPU runtime from the official llama.cpp project..."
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
        Write-Host "Local runtime already installed."
    }

    if (-not (Test-Path $ModelFile) -or (Get-Item $ModelFile).Length -lt 100MB) {
        Write-Host "Downloading the compact local model (about 500 MB)..."
        Invoke-WebRequest -Uri $ModelUrl -OutFile $ModelFile -UseBasicParsing
        if ((Get-Item $ModelFile).Length -lt 100MB) { throw "The model download is incomplete. Delete models\gromix-model.gguf and run this installer again." }
    } else {
        Write-Host "Local model already downloaded."
    }

    Write-Host ""
    Write-Host "Gromix local AI is installed."
    Write-Host "Model: models\gromix-model.gguf"
    Write-Host "No remote AI API is configured or required."
    Write-Host "Start Gromix using GROMIX_APP.pyw."
}
catch {
    Write-Host "Installation failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
finally {
    if (Test-Path $Temp) { Remove-Item $Temp -Recurse -Force -ErrorAction SilentlyContinue }
}
