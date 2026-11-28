$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -AssemblyName WindowsBase
$root = [System.Windows.Automation.AutomationElement]::RootElement
$walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
$c = $walker.GetFirstChild($root)
while ($c -ne $null) {
  $n = ""; try { $n = $c.Current.Name } catch {}
  $cls = ""; try { $cls = $c.Current.ClassName } catch {}
  $r = ""; try { $b = $c.Current.BoundingRectangle; $r = ("{0:N0},{1:N0},{2:N0}x{3:N0}" -f $b.X,$b.Y,$b.Width,$b.Height) } catch {}
  $p = ""; try { $p = $c.Current.ProcessId } catch {}
  Write-Output ("PID=$p CLASS='$cls' NAME='$n' RECT=$r")
  $c = $walker.GetNextSibling($c)
}
