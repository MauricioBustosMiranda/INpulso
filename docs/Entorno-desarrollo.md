# Entorno unificado de desarrollo

Desde la raíz del repositorio, iniciar con `powershell -NoProfile -ExecutionPolicy Bypass -File .\iniciar-inpulso.ps1`. Recompila la web, detiene solo procesos de este proyecto, levanta el backend y un Metro, detecta la IP privada y genera `Expo-Go-QR.png` en `%LOCALAPPDATA%\INpulso`. Para reiniciar sin recompilar: `-SinCompilar`.

La web está en `http://localhost:8002`; el teléfono debe conectarse a la misma red Wi-Fi y usar el QR generado, no `localhost`. Detener con `powershell -NoProfile -ExecutionPolicy Bypass -File .\detener-inpulso.ps1`. El backend restringe las solicitudes al loopback y a la subred local detectada. El firewall de Windows y la confianza en la red siguen siendo necesarios para Metro; el script no cambia reglas del firewall ni del router. No usar esta configuración para producción.

La conexión usa la configuración local protegida de INpulso y no guarda contraseñas en el repositorio. La migración 0008 se aplicó a la base de desarrollo después de crear y verificar un respaldo completo en `%LOCALAPPDATA%\INpulso\backups`; los recuentos existentes de usuarios, empresas, sucursales, productos e inventario se conservaron.
