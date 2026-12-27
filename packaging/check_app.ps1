# Check an executable of the desktop app: its files, then its window. Only CI runs it.
param([Parameter(Mandatory)][string]$Executable)
$ErrorActionPreference = 'Stop'
$log = Join-Path $env:LOCALAPPDATA 'jobScreener\app.log'

function Show-Log {
    if (Test-Path $log) { Get-Content $log -Tail 120 } else { 'the app wrote no log' }
}

$test = Start-Process $Executable -ArgumentList '--self-test' -Wait -PassThru
if ($test.ExitCode -ne 0) {
    Show-Log
    throw "the self test ended with the code $($test.ExitCode)"
}

$app = Start-Process $Executable -PassThru
$opened = $false
foreach ($second in 1..60) {
    Start-Sleep -Seconds 1
    if ($app.HasExited) { break }
    if (Get-Process | Where-Object { $_.MainWindowTitle -eq 'jobScreener' }) {
        $opened = $true
        break
    }
}
Get-Process jobScreener -ErrorAction SilentlyContinue | Stop-Process -Force
Show-Log
if (-not $opened) { throw 'the window did not open' }
'the window opened'
