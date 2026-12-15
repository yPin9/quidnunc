# 用 Windows 工作排程器每 30 分鐘自動更新新聞（只在你登入時執行，不需要密碼或系統管理員權限）。
#   powershell -ExecutionPolicy Bypass -File tools\schedule_news.ps1 install    建立排程並立刻跑一次
#   powershell -ExecutionPolicy Bypass -File tools\schedule_news.ps1 status     看排程狀態與最近紀錄
#   powershell -ExecutionPolicy Bypass -File tools\schedule_news.ps1 uninstall  移除排程
param([Parameter(Mandatory)][ValidateSet('install', 'uninstall', 'status')][string]$Action,
      [int]$Minutes = 30,
      [switch]$NoStart)  # install 時不立刻跑一次（剛手動更新過時用）

$name = 'stockdash-news-update'
$root = Split-Path -Parent $PSScriptRoot
$runner = Join-Path $PSScriptRoot 'run_news_update.ps1'
$log = Join-Path $root 'data\logs\news_update.log'

switch ($Action) {
    'install' {
        $uv = (Get-Command uv -ErrorAction Stop).Source
        # 把 uv 的完整路徑寫進排程的環境：排程執行時的 PATH 可能沒有 uv
        $arg = "-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden " +
               "-Command `"`$env:STOCKDASH_UV='$uv'; & '$runner'`""
        $act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $arg -WorkingDirectory $root
        $trg = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) `
            -RepetitionInterval (New-TimeSpan -Minutes $Minutes)
        $set = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew `
            -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -AllowStartIfOnBatteries `
            -DontStopIfGoingOnBatteries
        $pri = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive
        Register-ScheduledTask -TaskName $name -Action $act -Trigger $trg -Settings $set `
            -Principal $pri -Description "每 $Minutes 分鐘更新 Overlook 新聞（$root）" -Force | Out-Null
        if ($NoStart) {
            Write-Output "已建立排程 $name：每 $Minutes 分鐘執行一次。紀錄：$log"
        } else {
            Start-ScheduledTask -TaskName $name
            Write-Output "已建立排程 $name：每 $Minutes 分鐘執行一次，並已立刻執行一次。紀錄：$log"
        }
    }
    'uninstall' {
        if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
            Unregister-ScheduledTask -TaskName $name -Confirm:$false
            Write-Output "已移除排程 $name"
        } else { Write-Output "沒有排程 $name" }
    }
    'status' {
        $t = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
        if (-not $t) { Write-Output "沒有排程 $name"; break }
        $i = $t | Get-ScheduledTaskInfo
        Write-Output "狀態 $($t.State)；上次執行 $($i.LastRunTime)（結果 $($i.LastTaskResult)）；下次 $($i.NextRunTime)"
        if (Test-Path $log) { Get-Content $log -Tail 8 -Encoding utf8 }
    }
}
