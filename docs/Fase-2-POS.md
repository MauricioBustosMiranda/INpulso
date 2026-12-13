# Fase 2 — INpulso POS

Entorno de desarrollo privado sobre `feature/pos-foundation`. La Fase 8 conserva la auditoría integral de seguridad; este módulo no constituye certificación ni autorización para uso productivo.

## Funcionalidad

- Cajas por sucursal, apertura, ingresos y retiros, historial de turnos, cierre y arqueo. Un vendedor solo opera su turno y requiere caja asignada. Movimientos de caja, ventas, devoluciones y anulaciones guardan identificadores de solicitud para reintentos; caja, turno, productos y venta se bloquean al realizar operaciones concurrentes.
- Catálogo comercial de la empresa, búsqueda por nombre/código, cámara, carrito persistente durante navegación, cantidades, descuentos por producto y generales, 2x1, 3x2 y precio promocional. Las promociones configuradas tienen producto, estado y vigencia; solo propietario y encargado las administran o aplican. El vendedor tiene límite de descuento cero mientras no exista configuración de límites.
- Precios de Stock se consultan nuevamente en el servidor al calcular y confirmar. Se aplica como máximo una promoción o un descuento individual por línea; después se permite un descuento general. No se aceptan totales negativos. El descuento general se distribuye entre las líneas y los remanentes de redondeo se asignan sin exceder cada línea.
- Los importes CLP de precio, pago y descuentos monetarios se registran en pesos enteros; cálculos financieros en Python usan `Decimal`, redondeo al peso más cercano con mitad hacia arriba y PostgreSQL `numeric`. Por confirmación del propietario, el desglose referencial supone precios y costos con IVA incluido de 19 % para todos los productos. Neto = total / 1,19, redondeado al peso; impuesto = total − neto. El costo neto histórico es costo incluido / 1,19 y el margen bruto compara importes netos. Esto no determina el tratamiento tributario de artículos exentos, tasas especiales u otras empresas y no constituye un documento fiscal.
- Efectivo, débito, crédito, transferencia, otros y pagos mixtos se registran internamente sin procesar pagos electrónicos. El servidor valida suma, efectivo recibido y vuelto. La operación de venta conserva nombre, código, precios, costos, promoción, descuento e importes históricos; descuenta stock y crea movimientos dentro de una transacción.
- Historial paginado por sucursal, filtros y comprobante interno sin validez tributaria; los vendedores solo pueden consultar sus propias ventas y no reciben costos ni márgenes. Referencia tributaria externa opcional, sin emitir DTE.
- Devoluciones parciales, totales y anulaciones por propietario/encargado. Se guarda motivo, medio, usuario, cantidades, importe y condición apta; solo los productos aptos vuelven al inventario. La anulación de una venta parcialmente devuelta se rechaza; se deben devolver las unidades restantes. Los reintegros acumulados se redondean por línea sin superar el importe histórico.
- Arqueo esperado = fondo inicial + efectivo aplicado en ventas + ingresos − retiros − devoluciones en efectivo. La parte de tarjeta o transferencia no incrementa el efectivo.

## Infraestructura y alcance

La migración `0009_pos_ventas` se aplicó a la base de desarrollo después de verificar destino, generar un respaldo completo y comparar recuentos antes y después; no se reinicializó la base. La aplicación unificada continúa en `http://localhost:8002` y Expo Go. El comprobante es interno, y no se integran SII ni procesadores de pago.

Pendientes: configuración tributaria por producto o empresa para exentos/tasas distintas, límites configurables de descuentos y retiros del vendedor, edición completa de cajas, revisión física en Android/iOS de venta, escáner, pago y devolución, y auditoría integral de seguridad. La pérdida de respuesta en ventas y caja se prueba con identidad simulada y base PostgreSQL aislada; la validación de dispositivos reales debe hacerse aparte. No se recomienda utilizar este entorno para operaciones comerciales reales.
