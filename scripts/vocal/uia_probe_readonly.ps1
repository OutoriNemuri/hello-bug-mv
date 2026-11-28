Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$p = Start-Process 'C:\Program Files\OpenUTAU\OpenUtau.exe' -ArgumentList '"D:\Workspace\vocaloid-song\ustx\probe.ustx"' -PassThru
Start-Sleep -Seconds 14
$root = [System.Windows.Automation.AutomationElement]::RootElement
$cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ProcessIdProperty, $p.Id)
$win = $root.FindFirst([System.Windows.Automation.TreeScope]::Children, $cond)
if(-not $win){ "NO WINDOW for pid $($p.Id)"; exit }
"WINDOW: " + $win.Current.Name + " | class=" + $win.Current.ClassName + " | rect=" + $win.Current.BoundingRectangle
$walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
$count = 0
function Dump($el, $depth){
  if($script:count -gt 120 -or $depth -gt 3){ return }
  $c = $el.Current
  $pats = @()
  foreach($pt in @('InvokePattern','ValuePattern','SelectionItemPattern','ExpandCollapsePattern')){
    $o = $null
    if($el.TryGetCurrentPattern([System.Windows.Automation.AutomationElement]::$pt.Replace('Pattern','Pattern') , [ref]$o)){ $pats += $pt }
  }
  $line = ("  " * $depth) + "[{0}] name='{1}' id='{2}' rect={3}" -f $c.ControlType.ProgrammaticName.Replace('ControlType.',''), $c.Name, $c.AutomationId, $c.BoundingRectangle
  if($pats.Count -gt 0){ $line += " pats=" + ($pats -join ',') }
  $line
  $script:count++
  $child = $walker.GetFirstChild($el)
  while($child -ne $null -and $script:count -le 120){
    Dump $child ($depth+1)
    $child = $walker.GetNextSibling($child)
  }
}
$script:count = 0
Dump $win 0
"PID=" + $p.Id