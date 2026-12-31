# Prepares a new, empty cloud database: tables, and the role of the server with few rights.
# Guide: docs/FREE_DEPLOYMENT.md. It can be repeated: the role then gets a new password.
#
#   powershell -ExecutionPolicy Bypass -File scripts\cloud-database.ps1
#
# It asks for the owner's address without showing it, and puts the address for the server on the
# clipboard. Nothing secret is printed or written to a file. The local database is not touched.
. "$PSScriptRoot\common.ps1"

function ConvertTo-Plain([Security.SecureString]$Secret) {
    return (New-Object Net.NetworkCredential("", $Secret)).Password
}

$Role = "deadlock_app"
$names = "DATABASE_URL", "APP_PASSWORD", "PGHOST", "PGPORT", "PGUSER", "PGPASSWORD", "PGDATABASE",
    "PGSSLMODE", "PGCHANNELBINDING"
$before = @{}
foreach ($name in $names) { $before[$name] = [Environment]::GetEnvironmentVariable($name) }

try {
    $address = $env:OWNER_DATABASE_URL
    if (-not $address) {
        $address = ConvertTo-Plain (Read-Host "Paste the owner's direct address from Neon" -AsSecureString)
    }
    $address = $address.Trim().Trim("'", '"')
    if ($address -notmatch "^postgres(ql)?://[^:/@]+:[^@]+@[^/]+/[^?]+") {
        throw "This is not an address like postgresql://owner:password@host/database?sslmode=require"
    }
    $uri = [Uri]$address
    if ($uri.Host -like "*-pooler.*") {
        throw "This is the pooled address. In Neon's Connect window, switch 'Connection pooling' off."
    }
    $isLocal = $uri.Host -in "localhost", "127.0.0.1"
    if (-not $isLocal -and $uri.Query -notmatch "sslmode=(require|verify-full)") {
        throw "The address does not ask for encryption. It must contain sslmode=require."
    }
    $owner, $ownerPassword = $uri.UserInfo.Split(":", 2) | ForEach-Object { [Uri]::UnescapeDataString($_) }
    if ($owner -eq $Role) { throw "This is the server's role. Paste the address of the owner." }
    $database = [Uri]::UnescapeDataString($uri.AbsolutePath.Trim("/"))
    Write-Host "Database '$database' at $($uri.Host), as '$owner'"

    $random = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($random)
    $password = -join ($random | ForEach-Object { $_.ToString("x2") })

    $psql = Join-Path (Read-EnvValue "PG_HOME") "pgsql\bin\psql.exe"
    if (-not (Test-Path $psql)) { $psql = (Get-Command psql -ErrorAction Stop).Source }

    $env:PGHOST = $uri.Host
    $env:PGPORT = if ($uri.Port -gt 0) { $uri.Port } else { 5432 }
    $env:PGUSER = $owner
    $env:PGPASSWORD = $ownerPassword
    $env:PGDATABASE = $database
    $env:PGSSLMODE = if ($isLocal) { "prefer" } else { "require" }
    $env:PGCHANNELBINDING = if ($uri.Query -match "channel_binding=require") { "require" } else { "prefer" }
    $env:APP_PASSWORD = $password
    $env:DATABASE_URL = $address
    $server = "postgresql://${Role}:${password}@$($uri.Authority)$($uri.PathAndQuery)"

    Push-Location $Backend
    try {
        Write-Host "1. Tables"
        & $VenvPython -m alembic upgrade head; Assert-ExitCode "Creating the tables"
        Write-Host "2. Role of the server"
        & $psql --no-psqlrc --quiet -f ops/app_role.sql; Assert-ExitCode "Creating the role"
        Write-Host "3. Trying that role"
        $env:DATABASE_URL = $server
        & $VenvPython -m app.cleanup_sessions --dry-run; Assert-ExitCode "Using the database as the server"
    } finally { Pop-Location }

    Set-Clipboard -Value $server
    Write-Host ""
    Write-Host "Done. The address for the server is on the clipboard." -ForegroundColor Green
    Write-Host "Paste it into DATABASE_URL at Render now, then copy something else."
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $before[$name]) }
}
