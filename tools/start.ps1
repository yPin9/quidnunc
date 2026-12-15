# 啟動 Overlook：開本機伺服器，準備好之後自動打開瀏覽器。關掉這個視窗（或按 Ctrl+C）就會停止。
#   powershell -ExecutionPolicy Bypass -File tools\start.ps1 [-Port 8765] [-NoBrowser] [-Lan]
#   -Lan：讓同一個區網的手機、平板也能連（需要密碼；沒設定會先要求設定）。本機仍不需登入。
param([int]$Port = 8765, [switch]$NoBrowser, [switch]$Lan)

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { $env:Path = "$HOME\.local\bin;$env:Path" }
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host '找不到 uv，請先雙擊 install.cmd 安裝。' -ForegroundColor Red
    exit 1
}

$url = "http://localhost:$Port"
$listen = '127.0.0.1'
if ($Lan) {
    & uv run --quiet python -m stockdash.auth status | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Host '區網模式需要密碼，其他裝置連線時要輸入。現在設定：' -ForegroundColor Yellow
        & uv run --quiet python -m stockdash.auth set-password
        if ($LASTEXITCODE -ne 0) { Write-Host '沒有設定密碼，取消區網模式。' -ForegroundColor Red; exit 1 }
    }
    $listen = '0.0.0.0'
}
$server = Start-Process uv -ArgumentList 'run', 'uvicorn', 'stockdash.app:app',
    '--host', $listen, '--port', $Port -NoNewWindow -PassThru
Write-Host "Overlook 啟動中：$url （關閉視窗即停止）"
if ($Lan) {
    $ips = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notmatch '^(127\.|169\.254\.)' -and $_.PrefixOrigin -ne 'WellKnown' } |
        Select-Object -ExpandProperty IPAddress
    Write-Host '手機或平板（同一個 Wi-Fi）開：' -ForegroundColor Green
    foreach ($ip in $ips) { Write-Host "  http://${ip}:$Port" -ForegroundColor Green }
    Write-Host '第一次啟動時 Windows 防火牆會詢問，請只勾「私人網路」。區網內的連線沒有加密，請勿在公共 Wi-Fi 使用。'
}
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
