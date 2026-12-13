param([Parameter(Mandatory)][ValidateSet('backend','expo')][string]$Servicio,
      [Parameter(Mandatory)][string]$Direccion,
      [Parameter(Mandatory)][int]$Prefijo)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$cfg=Get-Content -Raw -LiteralPath (Join-Path $env:LOCALAPPDATA 'INpulso/core.json') | ConvertFrom-Json
if ($Servicio -eq 'backend') {
    $secret=ConvertTo-SecureString (Get-Content -Raw -LiteralPath (Join-Path $env:LOCALAPPDATA 'INpulso/core-api.dpapi')).Trim()
    $cred=New-Object PSCredential('inpulso_api',$secret)
    $password=[Uri]::EscapeDataString($cred.GetNetworkCredential().Password)
    $env:DATABASE_URL="postgresql+psycopg://inpulso_api.$($cfg.ref):$password@$($cfg.pooler):5432/postgres?sslmode=require&connect_timeout=10"
    $env:SUPABASE_URL=$cfg.url
    $env:SUPABASE_PUBLISHABLE_KEY=$cfg.publicKey
    $env:INPULSO_DEV_NETWORK="$Direccion/$Prefijo"
    if ($cfg.adminId) { $env:INPULSO_ADMIN_IDS=$cfg.adminId }
    Set-Location (Join-Path $root 'backend')
    & (Join-Path $root '.venv/Scripts/python.exe') -m uvicorn app.main:app --host 0.0.0.0 --port 8002
} else {
    $env:EXPO_PUBLIC_SUPABASE_URL=$cfg.url
    $env:EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY=$cfg.publicKey
    $env:EXPO_PUBLIC_API_URL="http://${Direccion}:8002"
    $env:REACT_NATIVE_PACKAGER_HOSTNAME=$Direccion
    $env:EXPO_NO_DOTENV='1'
    Set-Location (Join-Path $root 'frontend')
    & node (Join-Path $root 'frontend/node_modules/expo/bin/cli') start --lan --go --port 8081
}
