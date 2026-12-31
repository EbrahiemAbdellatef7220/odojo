# Odojo launcher. Uses the bundled uv when present, otherwise installs uv on first run.
$ErrorActionPreference = "Stop"
Write-Host "Odojo is starting..."

function Find-Uv {
    $bundled = Join-Path $PSScriptRoot "bin\uv.exe"
    if (Test-Path $bundled) { return $bundled }
    $cmd = Get-Command uv -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    foreach ($p in @("$env:USERPROFILE\.local\bin\uv.exe", "$env:LOCALAPPDATA\Microsoft\WinGet\Links\uv.exe")) {
        if (Test-Path $p) { return $p }
    }
    return $null
}

$uv = Find-Uv
if (-not $uv) {
    Write-Host "First run: installing uv (it manages Python for Odojo)..."
    Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression
    $uv = Find-Uv
}
if (-not $uv) {
    Write-Host "uv could not be installed. Install it from https://docs.astral.sh/uv/ and start Odojo again."
    exit 1
}

& $uv run --no-project --python 3.12 "$PSScriptRoot\devkit\app.py" @args
exit $LASTEXITCODE
