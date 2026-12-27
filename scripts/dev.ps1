# Starts the database, backend (8000) and frontend (3000). Ctrl+C stops both apps.
. "$PSScriptRoot\common.ps1"

Start-Database (Read-EnvValue "PG_HOME")
Push-Location $Backend
try { & $VenvPython -m alembic upgrade head; Assert-ExitCode "Database migration" } finally { Pop-Location }

$api = Start-Process $VenvPython -ArgumentList "-m uvicorn app.main:app --reload --port 8000" `
    -WorkingDirectory $Backend -NoNewWindow -PassThru
Push-Location $Frontend
try { npm run dev } finally {
    Pop-Location
    taskkill /PID $api.Id /T /F | Out-Null
}
