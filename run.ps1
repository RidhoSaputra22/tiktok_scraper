$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
  Write-Error "Python 3 tidak ditemukan. Install Python 3.10+ dulu."
}

if (-not (Test-Path ".venv")) {
  python -m venv .venv
}
. .\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip | Out-Null
python -m pip install -r requirements.txt
if (-not (Test-Path ".venv\.playwright-installed")) {
  python -m playwright install chromium
  New-Item -ItemType Directory -Path ".venv\.playwright-installed" | Out-Null
}

if ($args.Count -eq 0) {
  Write-Host "Usage:"
  Write-Host "  .\run.ps1 scrape --url 'https://www.tiktok.com/@user/video/123' --max-comments 100"
  Write-Host "  .\run.ps1 batch --input examples/urls.txt --output-dir output/videos"
  Write-Host "  .\run.ps1 web --host 127.0.0.1 --port 5000"
  Write-Host "  .\run.ps1 restart-server --host 127.0.0.1 --port 5001"
  exit 0
}

if ($args[0] -eq "restart-server") {
  $ServerHost = "127.0.0.1"
  $ServerPort = 5001
  $WebArgs = @()
  $RestartArgs = @($args | Select-Object -Skip 1)

  for ($i = 0; $i -lt $RestartArgs.Count; $i++) {
    $Arg = [string]$RestartArgs[$i]
    if ($Arg -eq "--host" -and $i + 1 -lt $RestartArgs.Count) {
      $i++
      $ServerHost = [string]$RestartArgs[$i]
    } elseif ($Arg.StartsWith("--host=")) {
      $ServerHost = $Arg.Substring(7)
    } elseif ($Arg -eq "--port" -and $i + 1 -lt $RestartArgs.Count) {
      $i++
      $ServerPort = [int]$RestartArgs[$i]
    } elseif ($Arg.StartsWith("--port=")) {
      $ServerPort = [int]$Arg.Substring(7)
    } else {
      $WebArgs += $Arg
    }
  }

  Write-Host "Restart server Flask di http://${ServerHost}:${ServerPort}"
  $ProcessIds = @()
  if (Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue) {
    $ProcessIds = Get-NetTCPConnection -LocalPort $ServerPort -State Listen -ErrorAction SilentlyContinue |
      Select-Object -ExpandProperty OwningProcess -Unique
  } else {
    $ProcessIds = netstat -ano |
      Select-String -Pattern "[:.]$ServerPort\s+.*LISTENING\s+\d+$" |
      ForEach-Object { ($_ -split "\s+")[-1] } |
      Sort-Object -Unique
  }

  foreach ($ProcessId in $ProcessIds) {
    if ($ProcessId) {
      Write-Host "Menghentikan proses di port ${ServerPort}: ${ProcessId}"
      Stop-Process -Id ([int]$ProcessId) -Force -ErrorAction SilentlyContinue
    }
  }

  python -m tiktok_comment_scraper web --host $ServerHost --port $ServerPort @WebArgs
  exit $LASTEXITCODE
}

python -m tiktok_comment_scraper @args
