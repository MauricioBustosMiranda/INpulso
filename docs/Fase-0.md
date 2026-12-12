# Fase 0 — Control de desarrollo

Verificación del 12 de diciembre de 2026. **8 de 8 tareas de la base de desarrollo.**

| Tarea | Evidencia |
|---|---|
| Crear repositorio INpulso | Repositorio privado MauricioBustosMiranda/INpulso, rama main |
| Configurar FastAPI | Core en localhost:8002, salud en /api/v1/health y documentación en /docs |
| Configurar Expo y TypeScript | Expo Router, comprobación de tipos, interfaz web del Core compilada y servida por FastAPI |
| Configurar PostgreSQL y Supabase | Proyecto INpulso, región sa-east-1, migración 0001_core aplicada y rol de aplicación con permisos sobre las cuatro tablas funcionales |
| Implementar autenticación | Supabase Auth por correo, confirmación mediante enlace, inicio de sesión por contraseña y validación de sesión en el backend |
| Implementar empresas y sucursales | Alta de dos empresas y una sucursal con cuentas distintas en el servicio conectado |
| Implementar roles y permisos | Propietario registra sucursales y asocia usuarios. Analista consulta y recibe 403 al crear sucursales o añadir miembros |
| Probar aislamiento multiempresa | Antes de la asociación, la segunda cuenta solo lista su empresa y recibe 404 al leer o escribir sucursales ajenas |

La prueba de integración `backend/verify_hosted_core.py` crea datos temporales usando el servicio Auth, confirma un enlace generado por la API administrativa y usa tokens obtenidos mediante el inicio de sesión normal. Las comprobaciones de autorización pasan por la API del Core con su rol de base de datos de aplicación. Las credenciales administrativas se usan para preparar y retirar el escenario. La entrega de mensajes en un buzón real requiere una prueba independiente.
