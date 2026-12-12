# INpulso — base de desarrollo MVP

## Probar la Fase 0 en el equipo configurado

Abre **Iniciar Core.cmd** y entra en http://localhost:8002. El registro, inicio de sesión y las fichas de empresas y sucursales usan el proyecto Supabase INpulso en São Paulo. El servicio escucha en el computador de desarrollo. El acceso desde otros equipos a cuentas reales requiere publicar el Core con HTTPS.

Para probar los permisos, el propietario crea una empresa y una sucursal. Otro usuario inicia sesión y comparte el identificador mostrado en **Mis empresas**. El propietario lo asocia como analista. Al volver a entrar, el analista puede consultar la sucursal. La API restringe a propietarios la creación de sucursales y la asociación de usuarios.

El lanzador del Core usa la configuración en `%LOCALAPPDATA%\INpulso` y la contraseña del rol de aplicación protegida con Windows DPAPI para el usuario actual. Para recompilar la interfaz autenticada ejecuta `.\scripts\Iniciar-Core.ps1 -Compilar` con el Core detenido. La demo de Stock y POS continúa en http://localhost:8000.

## Base multiempresa

La demo abierta en el puerto 8000 conserva sus productos y ventas en SQLite. En **Inteligencia** puedes recorrer los cinco niveles con cifras ilustrativas y ajustar el simulador de compras. El selector de tema guarda la preferencia por dispositivo.

El servicio de cuentas se ejecuta desde `backend/app/main.py`. Necesitas una base PostgreSQL, un proyecto Supabase con registro por correo y confirmación habilitados, y Python y Node instalados. Desde la raíz del proyecto, instala y arranca el servicio en PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
cd backend
$env:DATABASE_URL = 'postgresql+psycopg://usuario:password@host:5432/postgres?sslmode=require'
$env:SUPABASE_URL = 'https://proyecto.supabase.co'
$env:SUPABASE_PUBLISHABLE_KEY = 'clave-publicable-del-proyecto'
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8002
```

Configura una conexión de servidor para la API y mantén el esquema privado `inpulso_core` fuera de los esquemas expuestos por la Data API. Las credenciales de base de datos corresponden exclusivamente al backend. La API valida cada token consultando al proveedor en `/auth/v1/user`; los permisos por empresa provienen de sus membresías. Un usuario confirmado puede crear una empresa y registrar sus locales.

Para generar el cliente autenticado, desde otra consola en `frontend`:

```powershell
npm.cmd ci
$env:EXPO_PUBLIC_SUPABASE_URL = 'https://proyecto.supabase.co'
$env:EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY = 'clave-publicable-del-proyecto'
npx.cmd expo export --platform web --output-dir dist-core
```

Reinicia el servicio Core una vez creado el directorio y abre http://localhost:8002. En desarrollo con Expo usa `EXPO_PUBLIC_API_URL` para indicar la dirección alcanzable por el dispositivo, y `WEB_ORIGINS` en el backend para indicar los orígenes web autorizados separados por comas. Usa HTTPS para probar cuentas reales. El cliente solicita una nueva sesión al abrirlo de nuevo. En la demo del puerto 8000 las variables públicas de Supabase se dejan sin definir.

Consulta [el modelo, contrato de importación y diseño de inteligencia](docs/Base-y-contratos.md). El contrato de los servicios activos se genera también en `/docs` del puerto 8002.

Base local demostrativa, no producto comercial. Backend FastAPI + SQLite para probar el flujo sin credenciales; frontend Expo/React Native/TypeScript. La arquitectura objetivo mantiene PostgreSQL/Supabase Auth, almacenamiento y aislamiento multiempresa. No expongas este backend a Internet ni uses datos reales: no tiene autenticación, permisos ni aislamiento. CORS abierto solo para pruebas locales. No emite boletas ni cobra tarjetas.

## Abrir la versión de pruebas en Windows

Haz doble clic en **Iniciar INpulso.cmd** y abre http://localhost:8000 en el computador. En el teléfono abre la dirección IP del computador con el mismo puerto, usando la misma red privada. Mantén el computador encendido. La primera ejecución requiere Python, Node.js y conexión para instalar dependencias. Los datos de prueba quedan en `backend/inpulso-demo.db`.

## Probar cambios en vivo

Con el servidor anterior encendido, abre PowerShell en la carpeta del proyecto y ejecuta:

```powershell
cd frontend
npm.cmd ci
npm.cmd start
```

Presiona **w** para ver los cambios en el navegador o abre el proyecto con Expo Go compatible en Android o iOS mediante el QR. El cliente toma la dirección del servidor de desarrollo para conectarse a la API del computador en el puerto 8000. Puedes definir EXPO_PUBLIC_API_URL para usar otra dirección. Para actualizar la versión del navegador servida por FastAPI ejecuta `npm.cmd run build:web` desde frontend y recarga. Para usar la cámara desde un teléfono en la red local, utiliza Expo Go. El navegador por HTTP admite ingreso manual.

Para verificar el backend, desde la carpeta backend ejecuta `..\.venv\Scripts\python.exe -m pytest -q`. La documentación de la API está en http://localhost:8000/docs.

## Primer flujo
1. Stock: crea producto con código manual o escáner. El lookup actualmente consulta solo productos locales cargados; no consulta fuentes externas.
2. Recibir unidades; editar precio o costo; registrar merma.
3. POS: agrega productos, selecciona medio de pago y registra venta interna.
4. Pulso: visualiza ventas acumuladas, tickets, diferencia entre venta y costo e inventario valorizado.
5. Intelligence: alertas sencillas de stock y precio/costo.

Los importes deben ingresarse usando una base comparable; no se implementa cálculo tributario. La prueba de backend verifica registro, duplicados, movimientos, venta atómica, reintentos, stock insuficiente y conservación del total histórico ante cambio de precio. La interfaz conserva el identificador de reintento solo en memoria; no es apta para operación real ni offline. Si un error definitivo deja una venta pendiente, se requiere revisión manual antes de continuar; el flujo de recuperación persistente queda pendiente.

Consulta `docs/MVP.md` para el alcance y los criterios pendientes.
