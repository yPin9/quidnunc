# 一鍵安裝 Quidnunc（Windows）：裝 uv（如果沒有）→ 安裝套件與 Python → 抓第一次新聞 → 建立每 30 分鐘自動更新的排程。
# 不需要系統管理員權限。可重複執行；已安裝的部分會直接略過或更新。
#   powershell -ExecutionPolicy Bypass -File tools\install.ps1             全部安裝
#   powershell -ExecutionPolicy Bypass -File tools\install.ps1 -NoSchedule 不建立自動更新排程
param([switch]$NoSchedule)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONIOENCODING = 'utf-8'

function Write-Step($n, $text) { Write-Host "`n[$n/4] $text" -ForegroundColor Cyan }

Write-Step 1 '檢查 uv'
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host '找不到 uv，從 astral.sh 下載官方安裝程式…'
    Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression
    # 安裝程式會改使用者 PATH，但這個視窗還沒生效，手動補上
    $env:Path = "$HOME\.local\bin;$env:Path"
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        throw 'uv 安裝後仍找不到，請關閉視窗重新執行一次。'
    }
}
Write-Host (uv --version)

Write-Step 2 '安裝 Python 與套件（第一次約 1 分鐘）'
uv sync
if ($LASTEXITCODE) { throw 'uv sync 失敗' }

Write-Step 3 '抓第一次新聞（約 1–2 分鐘）'
uv run python -W ignore -m stockdash.news.update
if ($LASTEXITCODE) { Write-Warning '部分來源失敗，不影響使用；之後的自動更新會再補。' }

Write-Step 4 '自動更新排程'
if ($NoSchedule) {
    Write-Host '略過（-NoSchedule）。想更新時按網頁右上的「⟳ 更新」。'
} else {
    & (Join-Path $PSScriptRoot 'schedule_news.ps1') install -NoStart
}

Write-Host "`n安裝完成。雙擊 start.cmd 開啟 Quidnunc（http://localhost:8765）。" -ForegroundColor Green
