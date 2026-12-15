"""Windows 桌面通知（用 Windows 內建的 WinRT 通知，不需要安裝套件）。

非 Windows 或失敗時安靜略過。
"""

import os
import subprocess
import sys

# 標題與內文經由環境變數傳入，不拼進指令字串，避免特殊字元被當成 PowerShell 語法
_PS = r"""
$m = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$x = $m::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$t = $x.GetElementsByTagName('text')
[void]$t.Item(0).AppendChild($x.CreateTextNode($env:QUIDNUNC_TOAST_TITLE))
[void]$t.Item(1).AppendChild($x.CreateTextNode($env:QUIDNUNC_TOAST_BODY))
$n = [Windows.UI.Notifications.ToastNotification]::new($x)
$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
$m::CreateToastNotifier($app).Show($n)
"""


def toast(title: str, body: str) -> bool:
    if sys.platform != "win32":
        return False
    env = dict(os.environ, QUIDNUNC_TOAST_TITLE=title[:120], QUIDNUNC_TOAST_BODY=body[:400])
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _PS],
                           env=env, capture_output=True, timeout=20)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def followed_message(events: list[dict]) -> tuple[str, str]:
    """把新的追蹤事件整理成通知標題與內文。"""
    kws = sorted({k for e in events for k in e["followed"].split("|") if k})
    more = "…" if len(kws) > 3 else ""
    title = f"Quidnunc：{len(events)} 則追蹤新聞（{'、'.join(kws[:3])}{more}）"
    body = "\n".join(f"• {e['title']}" for e in events[:3])
    if len(events) > 3:
        body += f"\n… 另外 {len(events) - 3} 則"
    return title, body
