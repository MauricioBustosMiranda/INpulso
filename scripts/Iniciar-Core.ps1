param([switch]$Compilar, [string]$Direccion = '127.0.0.1')
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$configPath = Join-Path $env:LOCALAPPDATA 'INpulso/core.json'
$settings = Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json
$python = Join-Path $root '.venv/Scripts/python.exe'

if ($Compilar -or !(Test-Path (Join-Path $root 'frontend/dist-core/index.html'))) {
    Push-Location (Join-Path $root 'frontend')
    try {
        $env:EXPO_PUBLIC_SUPABASE_URL = $settings.url
        $env:EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY = $settings.publicKey
        $env:EXPO_PUBLIC_API_URL = ''
        $env:EXPO_NO_DOTENV = '1'
        & npx.cmd expo export --platform web --output-dir dist-core
        if ($LASTEXITCODE -ne 0) { throw 'Error al compilar Expo' }
    } finally { Pop-Location }
}

$keyPath = Join-Path (Split-Path $configPath) 'core-api.dpapi'
$secret = ConvertTo-SecureString (Get-Content -Raw -LiteralPath $keyPath).Trim()
$credential = New-Object PSCredential('inpulso_api', $secret)
$password = [Uri]::EscapeDataString($credential.GetNetworkCredential().Password)
$env:DATABASE_URL = "postgresql+psycopg://inpulso_api.$($settings.ref):$password@$($settings.pooler):5432/postgres?sslmode=require&connect_timeout=10"
$env:SUPABASE_URL = $settings.url
$env:SUPABASE_PUBLISHABLE_KEY = $settings.publicKey
if ($settings.adminId) { $env:INPULSO_ADMIN_IDS = $settings.adminId }
Push-Location (Join-Path $root 'backend')
try {
    & $python -m uvicorn app.main:app --port 8002 --host $Direccion
    exit $LASTEXITCODE
} finally { Pop-Location }
