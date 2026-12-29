# One-time setup. Safe to run again: existing files and data are kept.
param([string]$PgHome = "C:\dev\tools\pg17")
. "$PSScriptRoot\common.ps1"

if (-not (Test-Path $VenvPython)) {
    py -3.12 -m venv (Join-Path $Backend ".venv")
    Assert-ExitCode "Creating the virtual environment (is Python 3.12 installed?)"
}
Push-Location $Backend
try {
    & $VenvPython -m pip install -q --disable-pip-version-check -r requirements.lock
    Assert-ExitCode "Installing Python packages"
    & $VenvPython -m pip install -q --disable-pip-version-check --no-deps -e .
    Assert-ExitCode "Installing the backend"
} finally { Pop-Location }

if (-not (Test-Path (Join-Path $Frontend "node_modules"))) {
    Push-Location $Frontend
    try { npm ci; Assert-ExitCode "Installing npm packages" } finally { Pop-Location }
}

$envFile = Join-Path $Backend ".env"
if (-not (Test-Path $envFile)) {
    $bin = Join-Path $PgHome "pgsql\bin"
    $data = Join-Path $PgHome "data"
    if (-not (Test-Path "$bin\initdb.exe")) {
        throw "PostgreSQL not found in $PgHome. Follow the README, or create backend\.env from .env.example."
    }
    if (Test-Path $data) {
        throw "$data already exists but backend\.env does not. Restore .env with that database's password."
    }
    $password = [guid]::NewGuid().ToString("N")
    $passwordFile = [IO.Path]::GetTempFileName()
    try {
        Set-Content $passwordFile $password -Encoding ascii
        & "$bin\initdb.exe" -D $data -U postgres -A scram-sha-256 "--pwfile=$passwordFile" -E UTF8 --locale=C
        Assert-ExitCode "Creating the database cluster"
    } finally { Remove-Item $passwordFile }
    Set-Content $envFile -Encoding ascii -Value @(
        "DATABASE_URL=postgresql+psycopg://postgres:$password@localhost:5432/deadlock",
        "PG_HOME=$PgHome",
        "GEMINI_API_KEY=",
        "GEMINI_MODEL=gemini-3.5-flash-lite"
    )
    Start-Database $PgHome
    $env:PGPASSWORD = $password
    try {
        & "$bin\createdb.exe" -h localhost -U postgres deadlock
        Assert-ExitCode "Creating the deadlock database"
    } finally { Remove-Item Env:PGPASSWORD }
}
Write-Host "Setup complete. Start the app with scripts\dev.ps1"
