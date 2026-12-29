# Runs every check. Use before each commit.
# -Only backend / -Only frontend runs one half, so both can run at once in two terminals.
param([ValidateSet("all", "backend", "frontend")][string]$Only = "all")
. "$PSScriptRoot\common.ps1"

if ($Only -ne "frontend") {
    Start-Database (Read-EnvValue "PG_HOME")
    Push-Location $Backend
    try {
        & $VenvPython -m ruff check .; Assert-ExitCode "Ruff lint"
        & $VenvPython -m ruff format --check .; Assert-ExitCode "Ruff format"
        & $VenvPython -m pytest -q; Assert-ExitCode "Backend tests"
        & $VenvPython -m app.rules; Assert-ExitCode "Rule files"
    } finally { Pop-Location }
}
if ($Only -ne "backend") {
    Push-Location $Frontend
    try {
        npm run lint; Assert-ExitCode "ESLint"
        npm test; Assert-ExitCode "Frontend tests"
        npm run build; Assert-ExitCode "Frontend build and type check"
    } finally { Pop-Location }
}
Write-Host "Checks passed: $Only"
