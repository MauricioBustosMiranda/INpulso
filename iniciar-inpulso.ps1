param([switch]$SinCompilar)
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$frontend=Join-Path $root 'frontend'
$state=Join-Path $env:LOCALAPPDATA 'INpulso'
$config=Get-Content -Raw -LiteralPath (Join-Path $state 'core.json') | ConvertFrom-Json
$network=Get-NetIPAddress -AddressFamily IPv4 | Where-Object {
    $_.AddressState -eq 'Preferred' -and $_.IPAddress -match '^(192\.168\.|10\.|172\.(1[6-9]|2[0-9]|3[01])\.)' -and
    (Get-NetAdapter -InterfaceIndex $_.InterfaceIndex -ErrorAction SilentlyContinue).Status -eq 'Up'
} | Sort-Object @{Expression={if ($_.InterfaceAlias -match 'Wi-Fi|WiFi') {0} else {1}}} | Select-Object -First 1
if (-not $network) { throw 'No se encontró una dirección IPv4 privada activa.' }
$address=$network.IPAddress
if (-not $SinCompilar) {
    Push-Location $frontend
    try {
        $env:EXPO_PUBLIC_SUPABASE_URL=$config.url
        $env:EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY=$config.publicKey
        $env:EXPO_PUBLIC_API_URL=''
        $env:EXPO_NO_DOTENV='1'
        & npx.cmd expo export --platform web --output-dir dist-core
        if ($LASTEXITCODE -ne 0) { throw 'Falló la compilación web.' }
    } finally { Pop-Location }
}
& (Join-Path $root 'detener-inpulso.ps1')
foreach ($port in @(8002,8081)) {
    $occupied=Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($occupied) { throw "El puerto $port está ocupado por otro proceso. No se modificó." }
}
$service=Join-Path $root 'scripts/Servicio-Desarrollo.ps1'
foreach ($kind in @('backend','expo')) {
    $args=@('-NoProfile','-ExecutionPolicy','Bypass','-File',('"'+$service+'"'),'-Servicio',$kind,'-Direccion',$address,'-Prefijo',"$($network.PrefixLength)")
    Start-Process -FilePath 'powershell.exe' -ArgumentList $args -WindowStyle Hidden `
      -RedirectStandardOutput (Join-Path $state "$kind-dev.log") -RedirectStandardError (Join-Path $state "$kind-dev-error.log") | Out-Null
}
Push-Location $frontend
try {
    $runtime=$null
    for ($attempt=0; $attempt -lt 30 -and -not $runtime; $attempt++) {
        Start-Sleep -Seconds 1
        $sessions=& npx.cmd expo command:ps start --json | ConvertFrom-Json
        $runtime=($sessions | Where-Object { $_.alive -and $_.cwd -eq $frontend -and $_.metadata.port -eq 8081 } | Select-Object -First 1).metadata.runtimeUrl
    }
    if ($runtime) {
        $qr=Join-Path $state 'Expo-Go-QR.png'
        & node (Join-Path $root 'scripts/generar-qr-expo.cjs') $runtime $qr
        Write-Output "Código QR: $qr"
    } else { Write-Warning 'Expo aún no informó la URL; revisa expo-dev.log.' }
} finally { Pop-Location }
Write-Output "Web: http://localhost:8002"
Write-Output "Expo Go: $runtime"
Write-Output "Backend móvil: http://${address}:8002"
Write-Output 'Las conexiones entrantes dependen del firewall de Windows. No se modificó el router.'
