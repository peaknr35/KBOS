# Opens a KBOS dashboard screen as a clean side window (Chrome/Edge app mode) on the right half of the screen.
# Usage: open.ps1 [route] [-Port 8787]    route: brain, board, today, memory, ... (no leading slash), or "" for home.
# Never starts or restarts KBOS: a restart during startup throws away the database safety copy.
param([string]$Route = "brain", [int]$Port = 8787)

$base = "http://localhost:$Port"
try { Invoke-WebRequest "$base/healthz" -UseBasicParsing -TimeoutSec 5 | Out-Null }
catch { Write-Output "KBOS isn't answering on $base. Start it once with START.bat and leave it running (don't restart it while it starts)."; exit 1 }

$browser = @(
  "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
  "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
  "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe",
  "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
  "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
$url = "$base/$($Route.TrimStart('/'))"
if (-not $browser) { Start-Process $url; Write-Output "Opened $url in your default browser (no Chrome or Edge found)."; exit 0 }

Add-Type -AssemblyName System.Windows.Forms
$area = [System.Windows.Forms.Screen]::PrimaryScreen.WorkingArea
$w = [int]($area.Width / 2)
$profile = Join-Path $env:LOCALAPPDATA "kbos-brain-window"   # its own profile: the API token is pasted once, your Chrome is untouched
Start-Process $browser -ArgumentList "--app=$url", "--user-data-dir=`"$profile`"", "--no-first-run",
  "--window-position=$($area.X + $area.Width - $w),$($area.Y)", "--window-size=$w,$($area.Height)"
Write-Output "Opened $url beside Claude."
