param([string]$Script)

if (-not (Test-Path -LiteralPath $Script -PathType Leaf)) {
    [Console]::Error.WriteLine('WARNING: reviewer watchdog unavailable: script missing.')
    Write-Output '{}'
    exit 0
}

foreach ($candidate in @('python3', 'python', 'py')) {
    if (-not (Get-Command $candidate -CommandType Application -ErrorAction SilentlyContinue)) {
        continue
    }
    $prefix = if ($candidate -eq 'py') { @('-3') } else { @() }
    & $candidate @prefix -c 'import sqlite3, sys; sys.exit(sys.version_info < (3, 6))' 2>$null
    if ($LASTEXITCODE -eq 0) {
        & $candidate @prefix $Script
        exit $LASTEXITCODE
    }
}

[Console]::Error.WriteLine('WARNING: reviewer watchdog unavailable: Python 3 with sqlite3 not found.')
Write-Output '{}'
exit 0
