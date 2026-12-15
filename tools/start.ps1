# 啟動 Quidnunc：開本機伺服器，準備好之後自動打開瀏覽器。關掉這個視窗（或按 Ctrl+C）就會停止。
#   powershell -ExecutionPolicy Bypass -File tools\start.ps1 [-Port 8765] [-NoBrowser]
param([int]$Port = 8765, [switch]$NoBrowser)

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { $env:Path = "$HOME\.local\bin;$env:Path" }
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host '找不到 uv，請先雙擊 install.cmd 安裝。' -ForegroundColor Red
    exit 1
}

$url = "http://localhost:$Port"
$server = Start-Process uv -ArgumentList 'run', 'uvicorn', 'stockdash.app:app',
    '--port', $Port -NoNewWindow -PassThru
Write-Host "Quidnunc 啟動中：$url （關閉視窗即停止）"
if (-not $NoBrowser) {
    foreach ($i in 1..60) {
        if ($server.HasExited) { break }
        try {
            Invoke-WebRequest "$url/" -UseBasicParsing -TimeoutSec 2 | Out-Null
            Start-Process $url
            break
        } catch { Start-Sleep -Milliseconds 500 }
    }
}
$server.WaitForExit()
exit $server.ExitCode
