param([int]$X, [int]$Y, [int]$Count = 1)
Add-Type -Namespace W -Name N -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, System.UIntPtr e);
'@
[W.N]::SetCursorPos($X, $Y) | Out-Null
Start-Sleep -Milliseconds 120
for ($i = 0; $i -lt $Count; $i++) {
  [W.N]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero)
  Start-Sleep -Milliseconds 40
  [W.N]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero)
  Start-Sleep -Milliseconds 160
}
Write-Output ("clicked " + $X + "," + $Y + " x" + $Count)
