# Deuda técnica para Fase 8 — Auditoría integral

El propietario autorizó continuar el desarrollo en un entorno controlado sin declarar aprobada la seguridad definitiva. La auditoría integral es obligatoria antes de publicar el MVP para clientes.

| Fase | Módulo | Funcionalidad | Endpoint o componente | Pendiente y riesgo | Severidad | Evidencia disponible | Validación requerida | Estado |
|---|---|---|---|---|---|---|---|---|
| 0–1 | Core y Stock | Autorización | 31 rutas privadas inventariadas | La cobertura exhaustiva por regla, rol, empresa, sucursal e identificador no está demostrada; riesgo de acceso indebido. | Alta | 170 casos parametrizados, ver Fase-1-validacion.md. | Matriz completa, casos no aplicables y pruebas por regla con revisión independiente. | Pendiente |
| 2 | POS | Autorización | Rutas `/api/v1/pos` | Las pruebas son esenciales y no constituyen una auditoría integral; riesgo de permisos incorrectos. | Alta | Pruebas de caja, aislamiento y roles en `backend/test_pos.py`. | Auditoría por ruta, rol, empresa, sucursal e identificador. | Pendiente |
| 2 | POS | Plataforma móvil | `PosCash` | La nueva pantalla no se ha validado en dispositivos físicos; riesgo de controles inaccesibles. | Media | Compilación TypeScript. | Probar Android e iOS, áreas seguras, teclado y tamaños táctiles. | Pendiente |
| 2 | POS | Venta transaccional y demás sprints | Módulo POS | El carrito inicial no registra ventas; pagos, promociones, devoluciones y comprobantes aún no están implementados. | Alta | Carrito y cajas probados en navegador con PostgreSQL aislado. | Implementar y verificar transacciones, idempotencia, seguridad y flujo completo. | Pendiente |
