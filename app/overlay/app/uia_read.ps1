# Oliver Overlay v1.6 Windows UI Automation reader.
# Reads the active window text directly from the accessibility tree.
# Fast, no screen picture. Prints text only. Patterns-only handling
# happens in Oliver; exact words are discarded there by default.
# Password fields are skipped. Exit 5 = BLOCKED, UIA unavailable,
# Oliver then falls back to screen OCR and says so plainly.
$ErrorActionPreference = "Stop"
try {
    Add-Type -AssemblyName UIAutomationClient
    Add-Type -AssemblyName UIAutomationTypes
} catch {
    Write-Error "BLOCKED: Windows UI Automation unavailable: $_"
    exit 5
}
try {
    if (-not ("OliverWin32" -as [type])) {
        Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class OliverWin32 {
    [DllImport("user32.dll")]
    public static extern IntPtr GetForegroundWindow();
}
"@
    }
    $hwnd = [OliverWin32]::GetForegroundWindow()
    if ($hwnd -eq [IntPtr]::Zero) {
        Write-Error "BLOCKED: Windows UI Automation found no active window."
        exit 5
    }
    $root = [System.Windows.Automation.AutomationElement]::FromHandle($hwnd)
    if ($null -eq $root) {
        Write-Error "BLOCKED: Windows UI Automation could not read the active window."
        exit 5
    }
    $lines = New-Object System.Collections.Generic.List[string]
    $seen = New-Object System.Collections.Generic.HashSet[string]
    function Add-Line($s) {
        if ($null -eq $s) { return }
        $t = ([string]$s).Trim()
        if ($t.Length -ge 2 -and $seen.Add($t)) { $lines.Add($t) }
    }
    Add-Line $root.Current.Name
    $all = $root.FindAll(
        [System.Windows.Automation.TreeScope]::Descendants,
        [System.Windows.Automation.Condition]::TrueCondition)
    $count = 0
    foreach ($el in $all) {
        $count++
        if ($count -gt 3000) { break }
        try {
            if ($el.Current.IsPassword) { continue }
            if ($el.Current.IsOffscreen) { continue }
            Add-Line $el.Current.Name
            $vp = $null
            if ($el.TryGetCurrentPattern(
                    [System.Windows.Automation.ValuePattern]::Pattern,
                    [ref]$vp)) {
                Add-Line $vp.Current.Value
            }
            $tp = $null
            if ($el.TryGetCurrentPattern(
                    [System.Windows.Automation.TextPattern]::Pattern,
                    [ref]$tp)) {
                Add-Line $tp.DocumentRange.GetText(20000)
            }
        } catch {
            continue
        }
        if (($lines -join "`n").Length -gt 200000) { break }
    }
    Write-Output ($lines -join "`n")
} catch {
    Write-Error "BLOCKED: Windows UI Automation failed: $_"
    exit 5
}
