# Install bugzip on Windows: a Start-menu shortcut "Bugzip" with the hotkey Ctrl+Alt+B
# that runs bugzip.py (from this folder) with pythonw.exe, so no console window opens.
#
#   powershell -ExecutionPolicy Bypass -File install.ps1              install (or update)
#   powershell -ExecutionPolicy Bypass -File install.ps1 -Hotkey "Ctrl+Alt+Z"
#   powershell -ExecutionPolicy Bypass -File install.ps1 -Uninstall
#
# Keep this file ASCII: Windows PowerShell 5.1 misreads UTF-8 without BOM.
param(
    [string]$Hotkey = "Ctrl+Alt+B",
    [switch]$Uninstall
)
$ErrorActionPreference = "Stop"
$Repo = $PSScriptRoot
$Script = Join-Path $Repo "bugzip.py"
$Lnk = Join-Path ([Environment]::GetFolderPath("Programs")) "Bugzip.lnk"

if ($Uninstall) {
    Remove-Item $Lnk -ErrorAction SilentlyContinue
    Write-Host "Removed $Lnk"
    exit 0
}

# Find a real pythonw.exe: ask the Python itself (the Microsoft Store "python" alias is a stub).
$pyw = $null
$probe = "import sys, os; print(os.path.join(os.path.dirname(sys.executable), 'pythonw.exe'))"
foreach ($cmd in @("py -3", "python", "python3")) {
    $parts = $cmd -split " "
    $exe = $parts[0]
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
    $pyArgs = @($parts | Select-Object -Skip 1) + @("-c", $probe)
    try { $p = (& $exe @pyArgs 2>$null | Select-Object -First 1) } catch { $p = $null }
    if ($p -and (Test-Path $p)) { $pyw = $p.Trim(); break }
}
if (-not $pyw) {
    Write-Host "Python 3 not found. Install it, then run this script again:" -ForegroundColor Red
    Write-Host "    winget install Python.Python.3.12"
    exit 1
}
Write-Host "OK  Python: $pyw"

$ws = New-Object -ComObject WScript.Shell
$s = $ws.CreateShortcut($Lnk)
$s.TargetPath = $pyw
$s.Arguments = '"' + $Script + '"'
$s.WorkingDirectory = $Repo
$s.Hotkey = $Hotkey
$s.Description = "Compress the 4D bug export in the clipboard"
$s.IconLocation = "$env:SystemRoot\System32\shell32.dll,134"
$s.Save()
Write-Host "OK  Start-menu shortcut: $Lnk"
Write-Host ""
Write-Host "Use: copy a bug export, press $Hotkey (or Start > Bugzip), paste."
Write-Host "Button: Start > right-click Bugzip > Pin to taskbar."
Write-Host "If the hotkey does nothing, sign out and back in once (Windows loads hotkeys at login)."
