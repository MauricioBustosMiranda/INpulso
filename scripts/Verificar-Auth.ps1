$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$settings = Get-Content -Raw (Join-Path $env:LOCALAPPDATA 'INpulso/core.json') | ConvertFrom-Json
Write-Host 'Verificación de inicio de sesión con Supabase.'
Write-Host 'La contraseña se ingresa directamente en esta ventana.'
$email = Read-Host 'Correo de tu cuenta INpulso'
$password = Read-Host 'Contraseña' -AsSecureString
$credential = New-Object PSCredential($email, $password)
$env:SUPABASE_URL = $settings.url
$env:SUPABASE_PUBLISHABLE_KEY = $settings.publicKey
$env:INPULSO_TEST_PROJECT_CONFIRMED = $settings.url
$env:INPULSO_TEST_EMAIL = $email
$env:INPULSO_TEST_PASSWORD = $credential.GetNetworkCredential().Password
$env:INPULSO_TEST_RESULT_PATH = Join-Path $env:LOCALAPPDATA 'INpulso/auth-test-result.json'
try {
    Push-Location (Join-Path $root 'backend')
    & (Join-Path $root '.venv/Scripts/python.exe') verify_supabase_identity.py
    if ($LASTEXITCODE -ne 0) { throw 'La verificación no se completó' }
} finally {
    Pop-Location
    Remove-Item Env:INPULSO_TEST_PASSWORD -ErrorAction SilentlyContinue
    Remove-Item Env:INPULSO_TEST_EMAIL -ErrorAction SilentlyContinue
}
Read-Host 'Presiona Enter para cerrar'
