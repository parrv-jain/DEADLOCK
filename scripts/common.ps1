$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"
$VenvPython = Join-Path $Backend ".venv\Scripts\python.exe"

function Assert-ExitCode([string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed (exit code $LASTEXITCODE)." }
}

function Read-EnvValue([string]$Name) {
    $line = Get-Content (Join-Path $Backend ".env") | Where-Object { $_ -match "^$Name=" } | Select-Object -First 1
    if ($line) { return $line.Substring($Name.Length + 1).Trim() }
    return ""
}

# Starts the portable PostgreSQL if PG_HOME is set. Does nothing if it already runs.
function Start-Database([string]$PgHome) {
    if (-not $PgHome) { return }
    $bin = Join-Path $PgHome "pgsql\bin"
    $data = Join-Path $PgHome "data"
    & "$bin\pg_isready.exe" -h localhost -q
    if ($LASTEXITCODE -eq 0) { return }
    # Terse, because PostgreSQL otherwise logs the whole row when a rule of a table refuses it.
    # Start-Process keeps the server from holding on to this console's output.
    $arguments = "start -w -D `"$data`" -l `"$PgHome\postgres.log`" -o `"-c listen_addresses=localhost -c log_error_verbosity=terse`""
    $process = Start-Process "$bin\pg_ctl.exe" -ArgumentList $arguments -WindowStyle Hidden -PassThru
    $process.WaitForExit()
    & "$bin\pg_isready.exe" -h localhost -q
    if ($LASTEXITCODE -ne 0) { throw "PostgreSQL did not start. See $PgHome\postgres.log" }
}
