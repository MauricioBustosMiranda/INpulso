# Fase 2 — INpulso POS

Inicio autorizado por el propietario en un entorno controlado. Se parte de `feature/stock-foundation`; las validaciones exhaustivas de Stock pasan a la Fase 8 y no se consideran una certificación de seguridad.

## Avance inicial

- Migración `0008_pos_cajas`: cajas por empresa y sucursal, turnos y movimientos de caja. Se probó exclusivamente en PostgreSQL desechable; no se aplicó a la base del usuario.
- Creación de cajas por propietario o encargado, asignación opcional a un usuario de la empresa, apertura por propietario, encargado o vendedor asignado, y un único turno abierto por caja.
- Ingresos y retiros por propietario o encargado; resumen y cierre con efectivo contado, esperado y diferencia. Un vendedor puede operar su propio turno. El importe se almacena en pesos enteros CLP; no se usa punto flotante.
- La apertura bloquea la caja y cuenta con un índice único parcial. Los movimientos y el cierre bloquean el turno. Las pruebas de PostgreSQL comprueban aperturas simultáneas.
- Pantalla `Caja POS` conectada a los datos reales y a la autenticación existente. El menú aparece para la empresa y sucursal seleccionadas.

El cierre incluye confirmación y cancelación, y el historial lista turnos de la sucursal con restricciones por rol. La pantalla Vender consulta el catálogo real, filtra y busca por código, ofrece escáner de cámara y permite agregar, modificar y quitar productos de un carrito que se conserva al cambiar de pantalla. El carrito se limpia al cambiar de empresa o sucursal.

Esta entrega no registra ventas ni pagos: el efectivo esperado comprende únicamente el fondo inicial y los ingresos y retiros registrados. El carrito no modifica existencias ni confirma una venta. No utilizar la pantalla como arqueo comercial completo.

## Siguiente trabajo

Quedan pendientes edición y administración completa de cajas, validación física del escáner POS, promociones y descuentos, pagos, venta transaccional, comprobantes, historial de ventas, devoluciones y anulaciones, integración total de la interfaz y validación física. También faltan idempotencia de los movimientos de caja y protección adicional frente a reintentos de cierre. No se debe utilizar este avance como sistema comercial de producción.
