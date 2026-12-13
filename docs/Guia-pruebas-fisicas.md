# Guía de pruebas físicas de INpulso Stock

Las pruebas se registran como pendientes hasta realizarlas en cada dispositivo. Usa una empresa de pruebas autorizada, conserva identificadores y saldos iniciales y registra modelo del equipo, versión del sistema, fecha y resultado.

1. Inicia Expo CLI y Expo Go con la misma cuenta cuando el dispositivo lo solicite. Conecta el teléfono y el computador a una red privada de confianza. Comprueba que el servidor y la aplicación de desarrollo estén activos.
2. En Android, inicia sesión, abre Escanear y concede el permiso. Lee un código registrado y verifica su ficha. Repite con un producto externo y uno desconocido. Deniega el permiso y comprueba el mensaje y el ingreso manual.
3. Repite los pasos en iPhone. Comprueba los márgenes frente a la isla dinámica, la barra de estado y el indicador de inicio.
4. En Android con navegación por gestos y con botones, comprueba que el menú inferior y sus botones no queden cubiertos. Repite en orientación compatible y con teclado abierto.
5. Importa un CSV y un XLSX desde el teléfono. Revisa la vista previa, una fila duplicada y los registros confirmados.
6. Simula pérdida de conexión al registrar un movimiento. Verifica el estado de la operación antes de reintentar; cierra y vuelve a abrir la aplicación, inicia sesión y usa la opción de reintento. Comprueba que exista un solo movimiento y que el saldo corresponda.
7. Repite el caso anterior con conteo físico y transferencia. Contrasta el historial y los saldos de ambas sucursales después del reintento.

Registra cada caso como aprobado, fallido o no ejecutado, incluyendo el mensaje visible y la hora. No uses inventario operativo para simular fallas.
