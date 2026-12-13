# Requisitos de infraestructura para publicación

El servicio de desarrollo se ejecuta localmente. La interfaz web de pruebas usa localhost y la aplicación Expo de pruebas puede conectarse en la red privada. La sesión de desarrollo en red local usa HTTP y no se debe exponer directamente a internet.

Para una publicación se requiere un servicio HTTPS para la API, una URL de aplicación autorizada en Supabase y CORS restringido a los orígenes reales de la interfaz. Las URL locales utilizadas durante desarrollo deben revisarse al configurar el entorno publicado.

Las contraseñas de PostgreSQL, tokens administrativos y claves de servicios externos deben estar exclusivamente en un almacén de secretos del servidor. El cliente puede contener la clave publicable de Supabase, pero nunca credenciales administrativas. El rol de aplicación de PostgreSQL debe tener únicamente los permisos necesarios y el esquema privado no debe exponerse a la Data API.

Los UUID autorizados para el catálogo global se configuran en el servidor mediante INPULSO_ADMIN_IDS. Deben existir procesos de alta y revocación, respaldos y restauración verificados, registros operacionales y pruebas de permisos antes de habilitar usuarios externos.

Go-UPC dispone de restricciones sobre recolección automatizada, redistribución, almacenamiento y derechos de imágenes de terceros. El resultado de una consulta no autoriza por sí mismo su publicación ni reutilización en el catálogo global. Los datos compartidos requieren una fuente y una autorización adecuadas.
