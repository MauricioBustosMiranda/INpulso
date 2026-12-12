# Base multiempresa y contratos de INpulso

## Esquema relacional inicial

Usuario (UUID de Supabase, correo verificado por el proveedor, nombre) → membresía (usuario, empresa, rol) ← empresa (UUID, razón social, nombre comercial, RUT, giro, contacto). Empresa → sucursal (UUID, código único por empresa, descripción, dirección, comuna, región, coordenadas, formato, superficie, cajas y horario). Una persona puede pertenecer a varias empresas con roles distintos. La creación de empresa y su primera membresía propietaria forman una sola transacción. Los perfiles comerciales residen en la base privada del backend.

## API compartida

API activa de la base bajo /api/v1. GET /health es público. GET /me devuelve el perfil autenticado. GET y POST /empresas consultan membresías y crean una empresa. GET y POST /sucursales seleccionan empresa mediante empresa_id en la consulta. La ficha de sucursal se crea con rol propietario. El dashboard del primer sprint usa datos explícitamente ilustrativos.

Contratos previstos para los siguientes sprints, con empresa y sucursal autorizadas y período de fechas en America/Santiago:

| Método | Rutas previstas |
|---|---|
| GET | /productos, /productos/{id}, /productos/rentabilidad |
| POST | /importaciones, /importaciones/{id}/validar, /importaciones/{id}/confirmar |
| GET | /importaciones/{id}, /dashboard/resumen, /ventas/evolucion, /ventas/ranking |
| GET | /inventario/resumen, /inventario/reposicion, /proyecciones, /recomendaciones, /suscripciones/actual |
| PATCH | /recomendaciones/{id} |

## Contrato de importación propuesto

CSV UTF-8 o XLSX. El usuario elige empresa, sucursal, tipo y mapeo. Productos requieren SKU, nombre, costo y precio en CLP. Inventario requiere SKU, fecha, motivo y cantidad entera con signo. Ventas requieren identificador externo de ticket y línea, fecha, SKU, unidades, precio y costo históricos. La vista previa informa número de fila, campo y motivo de cada error. Validación y confirmación son etapas independientes. Cada confirmación es transaccional e idempotente por empresa, sucursal y lote. Las claves externas evitan reimportar las mismas líneas entre lotes.

## Criterios de inteligencia para próximos sprints

| Pregunta | Indicador y gráfico |
|---|---|
| ¿Qué ocurrió? | Ventas, tickets, margen y evolución diaria con días sin venta visibles |
| ¿Por qué ocurrió? | Descomponer variación entre tickets y ticket promedio y mostrar contribución por producto; presentar hipótesis verificables |
| ¿Qué ocurrirá probablemente? | Demanda por promedio móvil, horizonte, días observados y error en períodos reservados |
| ¿Qué debería hacer? | Acciones priorizadas con regla, evidencia, cantidad y costo |
| ¿Cómo mejorar frente a negocios similares? | Comenzar con el histórico y sucursales propias. La comparación externa requiere autorización y cohortes suficientes en una fase posterior |

Serrucho por SKU y sucursal. Demanda diaria d = unidades / días observados, incluyendo días con cero ventas. Seguridad = d × días de seguridad. Punto de pedido = d × plazo + seguridad. Objetivo = d × (plazo + intervalo de revisión) + seguridad. Posición = disponible + en tránsito − comprometido. Sugerencia = máximo entre cero y el objetivo menos la posición, redondeado hacia arriba en unidades. Mostrar stock observado y proyección diferenciados, umbral y fechas estimadas de recepción. Con 180 unidades en 30 días, plazo 3, revisión 7, seguridad 2 y posición 20, sugerir 52 unidades. A $1.500 cada una, la inversión estimada es $78.000.

| Regla configurable | Condición | Acción |
|---|---|---|
| R001 | Cobertura inferior al plazo | Reponer urgentemente |
| R002 | Cobertura superior a 60 días | Reducir próximas compras |
| R003 | Stock positivo y 30 días observados sin ventas | Revisar rotación |
| R004 | Margen bajo objetivo de categoría | Revisar precio o costo |
| R005 | Caída superior a 15% frente a período equivalente | Investigar disminución |
| R006 | Clase A y stock cero | Priorizar reposición crítica |
| R007 | Alza de costo sobre umbral configurado | Revisar precio de venta |
| R008 | Demanda del horizonte superior al disponible | Planificar reposición |
| R009 | Margen negativo | Revisar costos y precios |
| R010 | Ticket medio inferior al período comparable | Evaluar oportunidades comerciales |

El escáner buscará primero el SKU privado, luego el catálogo maestro autorizado y finalmente una fuente externa habilitada. El comercio confirma los campos generales y registra costo, precio y unidades privados. Cada recepción genera un movimiento. La demo existente admite cámara y alta manual.
