# 排程呼叫：在專案資料夾執行一次新聞更新，輸出附加到 data/logs/news_update.log（超過 5 MB 時先輪替）。
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$logDir = Join-Path $root 'data\logs'
New-Item -ItemType Directory -Force $logDir | Out-Null
$log = Join-Path $logDir 'news_update.log'
if ((Test-Path $log) -and ((Get-Item $log).Length -gt 5MB)) {
    Move-Item -Force $log (Join-Path $logDir 'news_update.old.log')
}
$env:PYTHONIOENCODING = 'utf-8'
$uv = $env:STOCKDASH_UV
if (-not $uv) { $uv = (Get-Command uv -ErrorAction SilentlyContinue).Source }
if (-not $uv) {
    Add-Content -Encoding utf8 $log "$(Get-Date -Format s) 找不到 uv，略過"
    exit 1
}
# 由 python 自己以 UTF-8 寫紀錄檔（經過 PowerShell 管線會被當成 cp950 而變亂碼）
& $uv run --quiet python -W ignore -m stockdash.news.update --log $log --notify
$code = $LASTEXITCODE
Add-Content -Encoding utf8 $log "結束代碼 $code"
exit $code
