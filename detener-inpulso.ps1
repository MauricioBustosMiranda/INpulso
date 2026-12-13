$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$frontend=Join-Path $root 'frontend'
$state=Join-Path $env:LOCALAPPDATA 'INpulso'
# Only processes explicitly associated with this checkout are eligible.
$expo=@()
Push-Location $frontend
try {
    $sessions=& npx.cmd expo command:ps start --json | ConvertFrom-Json
    $expo=@($sessions | Where-Object { $_.alive -and $_.cwd -eq $frontend } | ForEach-Object { [int]$_.pid })
} finally { Pop-Location }
$processes=Get-CimInstance Win32_Process
$ids=@($processes | Where-Object {
    ($_.CommandLine -like "*$root*" -and ($_.CommandLine -match 'uvicorn\s+app\.main:app' -or $_.CommandLine -match 'Servicio-Desarrollo\.ps1'))
} | ForEach-Object { [int]$_.ProcessId }) + $expo
foreach ($id in ($ids | Sort-Object -Unique)) {
    if ($id -ne $PID) { Stop-Process -Id $id -ErrorAction SilentlyContinue }
}
Write-Output 'Procesos de desarrollo de INpulso detenidos.'
