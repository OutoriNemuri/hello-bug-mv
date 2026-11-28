param([string]$MenuName = "文件")
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -AssemblyName WindowsBase

$proc = Get-Process OpenUtau | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]$proc.MainWindowHandle)

$menu = $null
$cond = New-Object System.Windows.Automation.AndCondition(
  (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::MenuItem)),
  (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::NameProperty, $MenuName))
)
$all = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)
Write-Output ("menu matches: " + $all.Count)
if ($all.Count -eq 0) { exit 1 }
$menu = $all.Item(0)

$ep = $null
if ($menu.TryGetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern, [ref]$ep)) {
  $script:ep = $ep
  $script:ep.Expand()
  Write-Output "ExpandCollapsePattern.Expand OK"
} else {
  $ip = $null
  if ($menu.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$ip)) { $ip.Invoke(); Write-Output "InvokePattern.Invoke OK" }
  else { Write-Output "NO EXPAND/INVOKE PATTERN" }
}
Start-Sleep -Milliseconds 700
Write-Output ("state after expand: " + $menu.Current.ExpandCollapseState)

$walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
function Show-Node($el, $depth) {
  if ($depth -gt 4) { return }
  $name = ""; try { $name = $el.Current.Name } catch {}
  $ct = ""; try { $ct = $el.Current.ControlType.ProgrammaticName } catch {}
  $en = ""; try { $en = $el.Current.IsEnabled } catch {}
  $r = ""; try { $b = $el.Current.BoundingRectangle; $r = ("{0:N0},{1:N0},{2:N0}x{3:N0}" -f $b.X, $b.Y, $b.Width, $b.Height) } catch {}
  Write-Output ("{0}{1} | '{2}' | en={3} | {4}" -f ("  " * $depth), $ct, $name, $en, $r)
  $c = $walker.GetFirstChild($el)
  while ($c -ne $null) { Show-Node $c ($depth + 1); $c = $walker.GetNextSibling($c) }
}
Show-Node $menu 0
