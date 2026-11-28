param([switch]$NoActivate)
Add-Type -Namespace Win -Name Native -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool SetForegroundWindow(System.IntPtr hWnd);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool ShowWindow(System.IntPtr hWnd, int nCmdShow);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern System.IntPtr GetForegroundWindow();
'@
$proc = Get-Process OpenUtau -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $proc) { Write-Output "NO_WINDOW"; exit 1 }
$h = [IntPtr]$proc.MainWindowHandle
[Win.Native]::ShowWindow($h, 9) | Out-Null
$ok = [Win.Native]::SetForegroundWindow($h)
Start-Sleep -Milliseconds 400
$fg = [Win.Native]::GetForegroundWindow()
Write-Output ("SetForegroundWindow=" + $ok + " foreground=" + $fg.ToInt64() + " target=" + $h.ToInt64() + " match=" + ($fg -eq $h))
