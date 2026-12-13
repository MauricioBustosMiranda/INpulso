# Fase 1 — estado de implementación y validación

Registro de trabajo sobre la rama feature/stock-foundation. La fase permanece abierta.

| Módulo | Funcionalidad | Estado anterior | Cambios realizados | Prueba ejecutada | Resultado obtenido | Validación manual pendiente |
|---|---|---|---|---|---|---|
| Productos | Alta, edición y códigos | Alta y edición básicas | Historial inicial y cambios registrados con usuario | Pytest en SQLite | Aprobada para los casos automatizados | Revisar edición de producto |
| Catálogo | Maestro y categorías | Tablas iniciales | Consulta del maestro por código y creación de categorías y subcategorías por empresa | Pruebas parciales de búsqueda | Búsqueda privada e aislamiento aprobados | Administración y carga del maestro; categorías en la interfaz |
| Escáner | Cámara y Go-UPC | Cámara implementada | Búsqueda empresa, maestro y Go-UPC | Parser y consulta pública en la sesión anterior | Extracción aprobada para un código | Cámara en Android e iOS y muestra de productos chilenos |
| Inventario | Movimientos, conteos, mínimos | Movimiento sin identificador | Identificador para reintentos, conteo y mínimo | Pytest SQLite y concurrencia en PostgreSQL aislado | Reintento y dos salidas simultáneas aprobados | Interfaz física; persistencia de reintentos del cliente y conteos |
| Inventario | Transferencias | Operación inicial | Se mantiene transacción con dos movimientos | Pytest en SQLite | Aprobado para traslado y saldos | Concurrencia, reintentos e interfaz en dispositivos |
| Compras | Proveedores y recepción | Compra de una línea en interfaz | Interfaz de múltiples líneas, edición de proveedor e historial de costo | Pytest SQLite | Recepción repetida sin duplicación aprobada | Compra con varios productos y edición de proveedor en interfaz |
| Importaciones | CSV y Excel | Importación CSV directa | Vista previa de filas y archivo Excel | Pytest para CSV y Excel | Aprobada lectura, duplicados y ceros iniciales | Selección y confirmación de archivos en navegador y teléfonos |
| Seguridad | Empresas y roles | Pruebas básicas | Restricciones de sucursal explícitas | Pytest con dos usuarios | Restricciones probadas en productos y movimientos | Matriz completa de endpoints y roles |
| Infraestructura | Migraciones | Instalación desde cero fallaba | Migraciones iniciales fijadas y revisiones nuevas | PostgreSQL local aislado | Migración desde cero y prueba concurrente aprobadas | Restauración y actualización desde otras versiones |
| Diseño | Áreas seguras | Barras sin considerar recortes | SafeAreaProvider e insets superior e inferior | TypeScript | Compilación aprobada | Android con gestos e iPhone con isla dinámica |

Por compatibilidad, un usuario sin restricciones de sucursal explícitas conserva acceso a todas las sucursales de su empresa. El propietario puede establecer sucursales permitidas para cada usuario asociado.

La vista previa acepta hasta 1.000 filas y exige los encabezados codigo,nombre,costo,precio. La categoría es opcional. En Excel, el código debe almacenarse como texto. La confirmación importa las filas válidas de forma transaccional y rechaza códigos que ya existan al confirmar.

La fase permanece abierta. Persisten pruebas de interfaz, validación integral de permisos y pruebas físicas.

## Cierre técnico en curso

La revisión 0007 agrega el registro transaccional de solicitudes y fecha de actualización del maestro. La autorización de administración global se configura en el servidor mediante INPULSO_ADMIN_IDS con UUID de usuarios separados por coma. Si la variable está vacía, nadie puede modificar el catálogo global. Los datos de producto de cada empresa permanecen independientes.

El propietario existente fue configurado como administrador de INpulso en la instalación local. En Configuración puede registrar y editar productos maestros. El identificador se conserva en la configuración local del servidor y puede cambiarse para otras instalaciones.

El cliente guarda solicitudes de movimientos, conteos y transferencias por usuario y empresa mediante almacenamiento local antes de enviarlas. El servidor exige identificador y conserva la respuesta; repetir una solicitud con otro contenido se rechaza. Los clientes anteriores deben actualizarse para incluirlo. La recepción de una compra es idempotente por su estado.

En PostgreSQL aislado se aplicaron las migraciones hasta la versión 0006, se creó un registro anterior y se actualizó a la 0007. Se comprobaron operaciones simultáneas, se ejecutó pg_dump y pg_restore y se compararon recuentos de tablas y la ficha anterior. No se usó la base del usuario para la prueba de restauración.

Go-UPC establece restricciones de reutilización y almacenamiento de datos y derechos separados sobre imágenes de terceros. Su página se consulta bajo instrucción del usuario, pero una respuesta no debe considerarse automáticamente autorizada para redistribución o almacenamiento compartido. La configuración del catálogo maestro debe utilizar fuentes con autorización adecuada.

Validación anterior: 17 pruebas de la suite general aprobadas y una omitida por requerir PostgreSQL. Esa prueba omitida se ejecutó separadamente en PostgreSQL aislado y aprobó salidas, conteos y transferencias concurrentes. La validación posterior de interfaz y su evidencia se detallan a continuación.

La matriz automatizada cubre autenticación en los endpoints existentes y comprobaciones de los cuatro roles para los flujos principales. Falta ampliar las combinaciones de empresa, sucursal y rol a todos los endpoints. La entrada LAN de desarrollo transporta tráfico HTTP y requiere una red privada de confianza; no es una configuración de publicación.

## Validación final de Core y Stock

Los datos de interfaz se crearon exclusivamente en PostgreSQL local aislado. En las pruebas de navegador se simuló el proveedor de identidad; las operaciones comerciales, respuestas y persistencia procedieron de FastAPI y PostgreSQL reales.

| Endpoint o funcionalidad | Rol evaluado | Empresa y sucursal evaluadas | Resultado esperado | Resultado obtenido | Estado | Evidencia |
|---|---|---|---|---|---|---|
| Todos los endpoints privados del OpenAPI | Sin sesión | UUID arbitrarios | 401 | 401 en todas las rutas inventariadas | Aprobado | backend/test_core.py, test_all_private_openapi_routes_require_authentication |
| Sesión | Token inválido o expirado simulado | Sin empresa | 401 | 401 | Aprobado con proveedor simulado | backend/test_core.py, test_isolation_and_roles |
| Productos, categorías, proveedores, compras, importaciones e inventario | Propietario, encargado, analista y vendedor | Empresa asociada, dos sucursales | Escrituras por propietario y encargado; costos ocultos para vendedor | Coincide para la matriz parametrizada | Aprobado para casos cubiertos | backend/test_core.py, test_stock_role_permissions |
| Catálogo global | Administrador y propietario común | Catálogo global y nueva empresa | Solo administrador configura maestro | Coincide | Aprobado | backend/test_core.py, test_master_access_is_explicit |
| Core: empresas, sucursales y usuarios | Propietario, encargado, analista y vendedor | Empresa asociada y usuario adicional | Solo propietario crea sucursales o asigna usuarios; ningún rol adquiere permiso global | Coincide | Aprobado | backend/test_core.py, test_core_roles_cannot_self_escalate |
| Productos, catálogo, categorías, inventario, proveedores, compras e importaciones | Propietario de otra empresa | Empresa A consultada desde B | 404 y sin cambios | 404 para los casos enumerados | Aprobado para casos cubiertos | backend/test_core.py, test_foreign_company_and_identifier_manipulation |
| Movimientos, conteos, mínimo, transferencias y compras | Encargado restringido | Sucursal permitida y no permitida | Rechazar operaciones en sucursal no permitida | 404; compra ajena a sucursal omitida de listado | Aprobado | backend/test_core.py, test_restricted_branch_writes_and_purchases |
| Productos, categorías, historial, inventario, proveedores, compras, transferencia y persistencia | Propietario | Empresa y dos sucursales aisladas | Persistir cambios y reflejar saldos | Coincide; arroz 8 unidades y costo 120 tras compra | Aprobado en navegador y PostgreSQL aislado | frontend/tests/stock-ui.cjs |
| CSV y Excel, duplicados y confirmación | Propietario | Empresa y sucursal aisladas | Rechazar duplicado e importar fila válida | Coincide y productos persistidos | Aprobado en navegador y PostgreSQL aislado | frontend/tests/stock-import-ui.cjs |
| Respuesta perdida y cierre de aplicación | Propietario | Empresa y sucursal aisladas | Reintentar solicitud guardada sin repetir movimiento | Un solo incremento tras recargar e iniciar sesión | Aprobado en navegador y PostgreSQL aislado | frontend/tests/stock-retry-ui.cjs |
| Carga y error | Propietario | Empresa aislada | Mostrar procesamiento y error de código duplicado | Coincide | Aprobado en navegador | frontend/tests/stock-states-ui.cjs |
| Estado vacío | Propietario | Empresa y sucursal aisladas recién creadas | Indicar ausencia de productos | Coincide | Aprobado en navegador | frontend/tests/stock-states-ui.cjs |
| Navegación responsiva | Propietario | Empresa y sucursal aisladas | Acceso a productos sin desbordamiento horizontal | 1440×900, 1280×720, 768×1024, 390×844 y 360×800 aprobados | Aprobado en navegador | frontend/tests/stock-ui.cjs |
| Cámara y áreas seguras físicas | Pendiente | Android e iOS | Escanear y respetar recortes del sistema | No ejecutado | Pendiente | docs/Guia-pruebas-fisicas.md |

La suite general obtuvo 30 pruebas aprobadas y una omitida por requerir PostgreSQL aislado. La prueba de PostgreSQL se ejecutó por separado y fue aprobada en la revisión anterior. La matriz se amplió con los cuatro roles frente a una empresa ajena, manipulación de identificadores y tres roles restringidos frente a una sucursal no autorizada. Las combinaciones adicionales por cada identificador y por cada rol no se han enumerado exhaustivamente.

Las pruebas en navegador requieren Microsoft Edge, playwright-core, backend/qa_ui_server.py y un PostgreSQL desechable local con las migraciones aplicadas. El servidor de interfaz exige INPULSO_UI_TEST=1, usuario fase1_qa y puerto 55473. Se ejecutan, en orden, stock-ui.cjs, stock-import-ui.cjs, stock-retry-ui.cjs y stock-states-ui.cjs desde frontend. Antes de la importación, ejecutar frontend/tests/create-xlsx.py con el Python del entorno virtual para generar el archivo Excel temporal. Las pruebas escriben datos en esa base desechable y se ejecutan una vez por base recién creada.

## Regresión de cierre del 13 de diciembre de 2026

El propietario confirmó como aprobadas las pruebas físicas de cámara y escaneo en Android e iOS, importación en teléfonos, áreas seguras y recuperación de solicitudes después de cerrar la aplicación. Se registran como confirmación manual del propietario.

La suite general obtuvo 32 pruebas aprobadas y una omitida por requerir PostgreSQL aislado. La prueba omitida se ejecutó separadamente contra un PostgreSQL desechable y pasó. Se repitieron las cuatro pruebas de navegador contra FastAPI y PostgreSQL aislados; las operaciones comerciales, importaciones y recuperación pasaron. En esas pruebas se simuló exclusivamente la autenticación. TypeScript compiló.

La matriz para rutas privadas se amplió a ausencia de sesión y tokens inválidos y vencidos simulados, cuatro roles en Core y Stock, acceso entre dos empresas, alteración de identificadores y restricciones de sucursal para encargado, analista y vendedor. La prueba de administración confirma que crear una empresa no otorga administración global. Cada endpoint privado inventariado exige sesión.

Se consultó el servicio Auth real de Supabase con tokens malformados y con firma alterada. Supabase rechazó las solicitudes con 403, que el backend traduce a 401. Una muestra con fecha vencida también fue rechazada, pero tenía firma inválida, por lo que no demuestra de forma independiente la validación de caducidad.

El propietario autorizó recuperar su contraseña y probar su cuenta existente en el proyecto INpulso. La validación real aprobó token válido, rechazo de token inválido y de firma manipulada. Con la identidad validada se comprobó en SQLite aislado que una empresa sin membresía devuelve 404. La prueba real no creó ni eliminó usuarios.

No se ejecutaron pruebas de token realmente expirado con firma válida ni token de otro proyecto con identidad autenticada. No se dispone de un proyecto Supabase independiente ni de credenciales de firma de pruebas. La muestra con fecha vencida y firma inválida no aísla la comprobación de caducidad.

El verificador backend/verify_supabase_identity.py usa una identidad ya existente. Recibe URL, clave publicable y credenciales mediante variables de entorno locales, sin imprimirlas. Para comprobar caducidad con firma válida necesita un secreto JWT legado de pruebas compatible con HS256; para otro emisor necesita un token real de un segundo proyecto. La prueba de pertenencia a una empresa ajena usa una base SQLite en memoria. scripts/Verificar-Auth.ps1 solicita la contraseña directamente en una ventana local para comprobar el inicio de sesión de la cuenta existente.

Por solicitud del propietario se habilitó la pantalla web de recuperación de contraseña y Supabase envió un correo a la cuenta propietaria. La pantalla se verificó con un proveedor de identidad simulado y el propietario confirmó haber actualizado la contraseña.

La fase permanece pendiente de esa validación real de autenticación. Los requisitos de HTTPS y las restricciones conocidas de Go-UPC se mantienen documentados en Infraestructura-produccion.md.

La etiqueta v0.1.0 identifica el commit c694d6b, correspondiente a la base Core anterior al trabajo de Stock. La rama feature/stock-foundation se publicó para revisión mediante un pull request borrador. La etiqueta v0.2.0 queda pendiente de la aprobación de Fase 1 y la integración autorizada a main.

## Matriz de rutas privadas

| Endpoint | Regla | Casos evaluados | Resultado | Evidencia | Estado | No aplicable |
|---|---|---|---|---|---|---|
| GET /api/v1/catalogo/administracion | administrador global | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_master_access_is_explicit | Parcial: reglas por confirmar en cada ruta | Empresa y sucursal |
| GET /api/v1/catalogo/buscar | membresía y costo | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_barcode_lookup_respects_company_and_handles_missing | Parcial: reglas por confirmar en cada ruta | Sucursal |
| GET /api/v1/categorias | membresía | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_foreign_company_and_identifier_manipulation | Parcial: reglas por confirmar en cada ruta | Sucursal |
| GET /api/v1/compras | membresía y sucursal | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_restricted_branch_writes_and_purchases | Parcial: reglas por confirmar en cada ruta | Ninguno declarado |
| GET /api/v1/empresas | membresía | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_core_roles_cannot_self_escalate | Parcial: reglas por confirmar en cada ruta | Sucursal |
| GET /api/v1/inventario/movimientos | membresía y sucursal | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_restricted_branches | Parcial: reglas por confirmar en cada ruta | Ninguno declarado |
| GET /api/v1/me | sesión | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_isolation_and_roles | Parcial: reglas por confirmar en cada ruta | Sucursal |
| GET /api/v1/productos | membresía, sucursal y costo | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_stock_role_permissions | Parcial: reglas por confirmar en cada ruta | Ninguno declarado |
| GET /api/v1/productos/{producto_id} | membresía y costo | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_foreign_company_and_identifier_manipulation | Parcial: reglas por confirmar en cada ruta | Sucursal |
| GET /api/v1/productos/{producto_id}/historial | membresía y costo | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_stock_role_permissions | Parcial: reglas por confirmar en cada ruta | Sucursal |
| GET /api/v1/proveedores | membresía | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_foreign_company_and_identifier_manipulation | Parcial: reglas por confirmar en cada ruta | Sucursal |
| GET /api/v1/sucursales | membresía y sucursal | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_restricted_branches | Parcial: reglas por confirmar en cada ruta | Ninguno declarado |
| PATCH /api/v1/catalogo/administracion/{product_id} | administrador global | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_master_access_is_explicit | Parcial: reglas por confirmar en cada ruta | Empresa y sucursal |
| PATCH /api/v1/productos/{producto_id} | propietario o encargado | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_stock_role_permissions | Parcial: reglas por confirmar en cada ruta | Sucursal |
| PATCH /api/v1/proveedores/{proveedor_id} | propietario o encargado | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_stock_role_permissions | Parcial: reglas por confirmar en cada ruta | Sucursal |
| POST /api/v1/catalogo/administracion | administrador global | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_master_access_is_explicit | Parcial: reglas por confirmar en cada ruta | Empresa y sucursal |
| POST /api/v1/categorias | propietario o encargado | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_stock_role_permissions | Parcial: reglas por confirmar en cada ruta | Sucursal |
| POST /api/v1/compras | escritura y sucursal | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_restricted_branch_writes_and_purchases | Parcial: reglas por confirmar en cada ruta | Ninguno declarado |
| POST /api/v1/compras/{compra_id}/recibir | escritura y sucursal | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_restricted_branch_writes_and_purchases | Parcial: reglas por confirmar en cada ruta | Ninguno declarado |
| POST /api/v1/empresas | sesión | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_isolation_and_roles | Parcial: reglas por confirmar en cada ruta | Sucursal |
| POST /api/v1/empresas/{empresa_id}/accesos-sucursal | propietario | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_core_roles_cannot_self_escalate | Parcial: reglas por confirmar en cada ruta | Sucursal |
| POST /api/v1/empresas/{empresa_id}/usuarios | propietario | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_core_roles_cannot_self_escalate | Parcial: reglas por confirmar en cada ruta | Sucursal |
| POST /api/v1/importaciones/productos | propietario o encargado | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_stock_role_permissions | Parcial: reglas por confirmar en cada ruta | Sucursal |
| POST /api/v1/importaciones/productos/vista-previa | propietario o encargado | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_stock_role_permissions | Parcial: reglas por confirmar en cada ruta | Sucursal |
| POST /api/v1/inventario/conteos | escritura y sucursal | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_restricted_branch_writes_and_purchases | Parcial: reglas por confirmar en cada ruta | Ninguno declarado |
| POST /api/v1/inventario/minimo | escritura y sucursal | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_restricted_branch_writes_and_purchases | Parcial: reglas por confirmar en cada ruta | Ninguno declarado |
| POST /api/v1/inventario/movimientos | escritura y sucursal | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_restricted_branch_writes_and_purchases | Parcial: reglas por confirmar en cada ruta | Ninguno declarado |
| POST /api/v1/inventario/transferencias | escritura y ambas sucursales | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_restricted_branch_writes_and_purchases | Parcial: reglas por confirmar en cada ruta | Ninguno declarado |
| POST /api/v1/productos | propietario o encargado | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_stock_role_permissions | Parcial: reglas por confirmar en cada ruta | Sucursal |
| POST /api/v1/proveedores | propietario o encargado | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_stock_role_permissions | Parcial: reglas por confirmar en cada ruta | Sucursal |
| POST /api/v1/sucursales | propietario | Sin sesi?n y token inv?lido simulado; v?ase prueba asociada | Prueba asociada aprobada | backend/test_core.py: test_core_roles_cannot_self_escalate | Parcial: reglas por confirmar en cada ruta | Sucursal |

La prueba test_all_private_routes_have_authorization_evidence contrasta este inventario con OpenAPI y falla si se agrega una ruta privada sin matriz. La autenticaci?n real se reporta aparte.

## Validaci?n de seguridad adicional (13 de diciembre de 2026)

- El inicio de sesi?n real del propietario en Supabase hab?a sido validado sin guardar el token en la evidencia.
- Dos instancias aisladas de Supabase Auth, con bases y secretos diferentes, emitieron tokens mediante inicio de sesi?n real. La primera acept? un token sin modificar y lo rechaz? despu?s de su vencimiento natural; el backend tambi?n lo rechaz?. Se prob? por separado una firma manipulada.
- La segunda instancia acept? su propio token; el backend lo rechaz? con el proveedor local y con la configuraci?n real de INpulso. Esta ?ltima petici?n ?nicamente consult? Supabase Auth, sin modificar la base principal. No se us? renovaci?n autom?tica.
- La prueba local utiliz? el c?digo oficial de Supabase Auth compilado para Windows, con el ajuste temporal de la opci?n de socket SO_REUSEPORT; no se instal? Docker ni se modific? el proyecto principal. `backend/run_local_auth_qa.py` requiere los binarios y c?digo fuente externos indicados en su encabezado.
- Regresi?n: 33 pruebas generales aprobadas, dos omitidas por requerir entornos de integraci?n; estas dos se ejecutaron por separado y aprobaron: PostgreSQL aislado y dos emisores Auth. Cuatro recorridos de navegador y TypeScript aprobados. Las pruebas f?sicas previas fueron confirmadas por el propietario.
- La matriz inventar?a 31 rutas y verifica autenticaci?n para cada una. Los enlaces a pruebas de reglas identifican pruebas relacionadas, pero a?n no demuestran exhaustivamente todas las combinaciones de permisos y cada ruta individual. El control de OpenAPI detecta rutas nuevas sin una entrada; no prueba por s? solo que la prueba asociada ejercite esa ruta. Por ello, la matriz de autorizaci?n contin?a pendiente de validaci?n completa y no se declara cerrada la fase.

## Cobertura adicional de autorizaci?n (13 de diciembre de 2026)

Se ejecutaron 170 casos parametrizados espec?ficos de autorizaci?n: 124 por ruta y rol, 25 de empresa ajena, 3 de administrador global, 10 de identificadores ajenos o inexistentes y 8 de sucursal restringida. Los rechazos de los casos nuevos comparan el contenido de todas las tablas SQLite antes y despu?s. En PostgreSQL aislado se comprob? adicionalmente que un movimiento rechazado no alter? el saldo, movimientos, solicitudes ni compras.

Las pruebas generales terminaron con 203 aprobadas, 2 omitidas por requerir sus entornos externos y ninguna fallida en la ejecuci?n final. Una de las integraciones omitidas, PostgreSQL, se ejecut? por separado y aprob?; la integraci?n de autenticaci?n real se conserva aprobada de la ejecuci?n anterior. Los cuatro recorridos de navegador y TypeScript aprobaron nuevamente. Las pruebas f?sicas previamente confirmadas se conservan.

La tabla siguiente registra las comprobaciones efectivamente ejecutadas, no una garant?a de cobertura exhaustiva. La regla de autenticaci?n se prueba por ruta con `test_all_private_openapi_routes_require_authentication`. La prueba de roles invoca directamente cada m?todo y ruta; el estado parcial indica que todav?a se deben completar y contabilizar todas las combinaciones aplicables, especialmente identificadores en cuerpos, operaciones rechazadas en PostgreSQL para m?s rutas y restricciones de sucursal por ruta y rol. La comparaci?n autom?tica del inventario con OpenAPI contin?a activa.

| M?todo | Endpoint | Regla de autorizaci?n | Caso evaluado | Resultado esperado | Resultado obtenido | Identificador de prueba | Estado |
|---|---|---|---|---|---|---|---|
| GET | `/api/v1/catalogo/administracion` | administrador global | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| GET | `/api/v1/catalogo/buscar` | membresía y costo | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| GET | `/api/v1/catalogo/buscar` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| GET | `/api/v1/categorias` | membresía | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| GET | `/api/v1/categorias` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| GET | `/api/v1/compras` | membresía y sucursal | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| GET | `/api/v1/compras` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| GET | `/api/v1/empresas` | membresía | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| GET | `/api/v1/inventario/movimientos` | membresía y sucursal | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| GET | `/api/v1/inventario/movimientos` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| GET | `/api/v1/me` | sesión | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| GET | `/api/v1/productos` | membresía, sucursal y costo | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| GET | `/api/v1/productos` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| GET | `/api/v1/productos/{producto_id}` | membresía y costo | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| GET | `/api/v1/productos/{producto_id}` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| GET | `/api/v1/productos/{producto_id}/historial` | membresía y costo | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| GET | `/api/v1/productos/{producto_id}/historial` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| GET | `/api/v1/proveedores` | membresía | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| GET | `/api/v1/proveedores` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| GET | `/api/v1/sucursales` | membresía y sucursal | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| GET | `/api/v1/sucursales` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| PATCH | `/api/v1/catalogo/administracion/{product_id}` | administrador global | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| PATCH | `/api/v1/productos/{producto_id}` | propietario o encargado | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| PATCH | `/api/v1/productos/{producto_id}` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| PATCH | `/api/v1/proveedores/{proveedor_id}` | propietario o encargado | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| PATCH | `/api/v1/proveedores/{proveedor_id}` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| POST | `/api/v1/catalogo/administracion` | administrador global | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| POST | `/api/v1/categorias` | propietario o encargado | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| POST | `/api/v1/categorias` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| POST | `/api/v1/compras` | escritura y sucursal | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| POST | `/api/v1/compras` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| POST | `/api/v1/compras/{compra_id}/recibir` | escritura y sucursal | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| POST | `/api/v1/compras/{compra_id}/recibir` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| POST | `/api/v1/empresas` | sesión | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| POST | `/api/v1/empresas/{empresa_id}/accesos-sucursal` | propietario | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| POST | `/api/v1/empresas/{empresa_id}/accesos-sucursal` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| POST | `/api/v1/empresas/{empresa_id}/usuarios` | propietario | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| POST | `/api/v1/empresas/{empresa_id}/usuarios` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| POST | `/api/v1/importaciones/productos` | propietario o encargado | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| POST | `/api/v1/importaciones/productos` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| POST | `/api/v1/importaciones/productos/vista-previa` | propietario o encargado | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| POST | `/api/v1/importaciones/productos/vista-previa` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| POST | `/api/v1/inventario/conteos` | escritura y sucursal | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| POST | `/api/v1/inventario/conteos` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| POST | `/api/v1/inventario/minimo` | escritura y sucursal | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| POST | `/api/v1/inventario/minimo` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| POST | `/api/v1/inventario/movimientos` | escritura y sucursal | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| POST | `/api/v1/inventario/movimientos` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| POST | `/api/v1/inventario/transferencias` | escritura y ambas sucursales | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| POST | `/api/v1/inventario/transferencias` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| POST | `/api/v1/productos` | propietario o encargado | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| POST | `/api/v1/productos` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| POST | `/api/v1/proveedores` | propietario o encargado | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| POST | `/api/v1/proveedores` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |
| POST | `/api/v1/sucursales` | propietario | Cuatro roles y ausencia/token inv?lido | Acceso seg?n rol; 401 sin sesi?n | Cumplido en SQLite | `test_route_roles`; `test_all_private_openapi_routes_require_authentication` | Parcial |
| POST | `/api/v1/sucursales` | Empresa propia | Identificador de empresa ajena | 404 sin cambios | 404 sin cambios en SQLite | `test_foreign_company_each_route` | Aprobado para este caso |

**Conteo conservador:** 31 endpoints inventariados; 0 declarados completos y 31 parciales, hasta que se auditen todas las reglas y sus casos no aplicables. Se ejecutaron 170 casos parametrizados nuevos, todos aprobados; no se ha establecido todav?a un denominador fiable para el total de reglas aplicables o pendientes. Esta cifra no significa que todas las rutas tengan defectos: significa que a?n no se dispone de la evidencia exhaustiva requerida para declararlas completas.
