param([int]$MaxDepth = 8, [string]$Filter = "")
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -AssemblyName WindowsBase

$proc = Get-Process OpenUtau -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $proc) { Write-Output "NO_OPENUTAU_WINDOW"; exit 1 }
$hwnd = [IntPtr]$proc.MainWindowHandle
Write-Output ("HWND=" + $hwnd.ToInt64() + " PID=" + $proc.Id + " TITLE=" + $proc.MainWindowTitle)

$root = [System.Windows.Automation.AutomationElement]::FromHandle($hwnd)
if (-not $root) { Write-Output "UIA_ROOT_NULL"; exit 1 }

$walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker

function Show-Node($el, $depth) {
  if ($depth -gt $MaxDepth) { return }
  $name = ""
  try { $name = $el.Current.Name } catch {}
  $ct = ""
  try { $ct = $el.Current.ControlType.ProgrammaticName } catch {}
  $aid = ""
  try { $aid = $el.Current.AutomationId } catch {}
  $en = ""
  try { $en = $el.Current.IsEnabled } catch {}
  $r = ""
  try { $b = $el.Current.BoundingRectangle; $r = ("{0:N0},{1:N0},{2:N0}x{3:N0}" -f $b.X, $b.Y, $b.Width, $b.Height) } catch {}
  $line = ("{0}{1} | name='{2}' | id='{3}' | en={4} | {5}" -f ("  " * $depth), $ct, $name, $aid, $en, $r)
  if ($Filter -eq "" -or $line -match $Filter) { Write-Output $line }
  $child = $walker.GetFirstChild($el)
  while ($child -ne $null) {
    Show-Node $child ($depth + 1)
    $child = $walker.GetNextSibling($child)
  }
}
Show-Node $root 0
