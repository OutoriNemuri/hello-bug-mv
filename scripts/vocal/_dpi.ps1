
Add-Type -Namespace W -Name N -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern int GetSystemMetrics(int i);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern int GetDpiForSystem();
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
public struct POINT { public int X; public int Y; }
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
'@
$before = [W.N]::GetSystemMetrics(0), [W.N]::GetSystemMetrics(1)
$p = New-Object W.N+POINT
[W.N]::GetCursorPos([ref]$p) | Out-Null
$cur1 = "$($p.X),$($p.Y)"
[W.N]::SetProcessDPIAware() | Out-Null
$dpi = [W.N]::GetDpiForSystem()
$after = [W.N]::GetSystemMetrics(0), [W.N]::GetSystemMetrics(1)
[W.N]::GetCursorPos([ref]$p) | Out-Null
$cur2 = "$($p.X),$($p.Y)"
[W.N]::SetCursorPos(150,345) | Out-Null
Start-Sleep -Milliseconds 100
[W.N]::GetCursorPos([ref]$p) | Out-Null
Write-Output "unawareMetrics=$($before -join 'x') dpi=$dpi awareMetrics=$($after -join 'x') cursorBefore=$cur1 cursorAfterAware=$cur2 cursorSet=$($p.X),$($p.Y)"
