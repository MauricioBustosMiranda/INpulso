# Especificación de producto INpulso

## Objetivo
Digitalizar pequeños comercios y transformar datos propios o importados en decisiones comerciales. Chile, CLP, español, web y Android/iOS. Fases incluidas: 0, 1, 2, 3, 4 y 7. Fases 5 y 6 postergadas. MVP objetivo distinto de la demo entregada.

| Fase | Objetivo | Criterio de aceptación | Estado base |
|---|---|---|---|
| 0 Core | Supabase Auth, empresas, sucursales, roles, PostgreSQL | Aislamiento probado entre dos empresas y permisos por sucursal | Pendiente; SQLite local |
| 1 Stock | Catálogo global autorizado, lookup por GTIN, ficha editable, movimientos, proveedores, CSV/Excel | Producto encontrado o alta manual; cambios auditados; stock conciliado | CRUD, cámara propuesta, recepción/merma backend |
| 2 POS | Carrito, descuentos, pagos registrados, cajas, devoluciones y anulaciones | Venta consistente, stock actualizado, reintento idempotente persistente, arqueo | Venta interna básica y reintento backend |
| 3 Analytics | Ventas, tickets, margen, evolución, ABC, cobertura | KPI conciliados con ventas y devoluciones; filtros por fecha/sucursal | Resumen acumulado básico |
| 4 Intelligence | Alertas, reposición, simulación de promociones, presupuesto, seguimiento impacto | Reglas explicables con datos, umbrales configurables y medición posterior | Tres alertas simples |
| 7 Benchmark & Geo | Contexto territorial, grupos comparables, diagnóstico y potencial | Fuentes autorizadas; cohortes suficientes; privacidad y validación | Pantalla reservada, sin modelos |

## Exclusiones
Fase 5: emisión y seguimiento tributario integrado, CAF, firma, DTE, conciliación fiscal. Fase 6: procesamiento electrónico de pagos desde dispositivo, importación automática de facturas proveedor, offline, integraciones avanzadas ERP. Mantener importación manual CSV/Excel en el alcance para comercios digitalizados. Registrar medio de pago no significa cobrar. El POS interno no sustituye la emisión tributaria obligatoria: en pilotos reales mantener el mecanismo legal externo habilitado y conciliado, sin duplicar documentos. No ofrecer como POS productivo hasta tener seguridad, continuidad, devoluciones y flujo tributario externo verificado.

## Arquitectura objetivo
Expo Router + TypeScript, FastAPI, PostgreSQL/Supabase, Supabase Auth, SQLAlchemy/Alembic, almacenamiento privado y tareas programadas. Monolito modular. Identificadores UUID; importes exactos; fechas UTC y zona comercial America/Santiago. Autorización backend por pertenencia; RLS como defensa adicional con roles no privilegiados. No usar claves administrativas en cliente.

## Uso en web, Android e iOS

Cada módulo del MVP debe poder utilizarse desde el navegador y desde las aplicaciones para Android e iOS según los permisos del usuario. Los tres clientes compartirán la base de React Native con Expo y TypeScript. FastAPI aplicará las mismas reglas de venta e inventario y calculará los indicadores para las tres plataformas.

En web, el punto de venta debe permitir buscar, agregar productos y confirmar una venta usando teclado y ratón. La interfaz debe adaptarse también a un navegador móvil. En Android e iOS, el flujo debe poder completarse con controles táctiles y permitir escanear productos con la cámara. En las tres plataformas, el usuario podrá buscar por nombre o ingresar el código manualmente cuando la cámara esté ausente o su permiso esté denegado.

Para aceptar el primer hito se probará el ciclo de alta de producto, recepción, venta y consulta de indicadores en un navegador de escritorio, un teléfono Android y un iPhone. Como prueba cruzada, se registrará una venta de dos unidades en Android y se consultará la misma sucursal desde web e iOS. Al actualizar, ambos deben mostrar dos unidades menos de inventario, un ticket adicional y el mismo importe de venta.

## Entidades objetivo
Empresas, usuarios, membresías, sucursales, catálogo maestro y fuentes/licencias, productos empresa, códigos alternativos, historial precios/costos, proveedores, compras y detalle, movimientos inventario y saldos, ventas y detalle, pagos registrados, cajas y turnos, importaciones, recomendaciones y eventos, proyecciones, cohortes agregadas, variables territoriales y auditoría. Reservar referencias tributarias externas y adaptadores para futura emisión/cobro. No almacenar datos de tarjetas.

## Secuencia recomendada
1. Migrar demo a Postgres con autenticación y aislamiento antes de incorporar terceros.
2. Completar Stock: validar GTIN, evaluar cobertura con muestra chilena, APIs licenciadas, corrección local, ajustes con motivo, costos históricos y recepción.
3. Completar POS: descuentos, transacciones, devoluciones, arqueo, idempotencia persistente, conciliación externa y registro histórico de impuestos cuando corresponda.
4. Analytics: filtros, devoluciones, margen con base tributaria consistente, ABC, cobertura, calidad de datos, importación CSV/Excel validada e idempotente.
5. Intelligence: reposición por plazo y demanda, promociones con ganancia incremental, optimización presupuesto, impacto potencial vs observado, historial de acciones.
6. Fase 7: geocodificación y fuentes licenciadas de población/competencia; comparaciones internas por sucursal; benchmarking externo solo con autorización, tamaños mínimos y supresión de grupos pequeños. Modelos de potencial solo tras validación fuera de muestra. No publicar precios/costos individuales de competidores ni recomendaciones coordinadas de precios.
7. Piloto: 3–5 comercios, conciliación física y financiera, medición de tiempo de alta, errores y valor comercial. Fases 5/6 en versiones posteriores.

## Pruebas imprescindibles
Acceso cruzado denegado; importación duplicada; venta concurrente; error de red; devolución parcial; modificación de precio sin reescribir ventas; movimiento trazable; diferencias de caja; redondeos; zona horaria; copias y restauración; accesibilidad web/móvil; escaneo de productos locales y correcciones; cohortes pequeñas ocultas.
