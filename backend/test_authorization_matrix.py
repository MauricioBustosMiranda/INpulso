"""Inventario explícito de rutas privadas y evidencia de reglas de acceso."""
import inspect
import pytest
import test_core
from app.main import app

# Regla, evidencia de rol/contexto. La autenticación se cubre para todas las rutas
# por test_all_private_openapi_routes_require_authentication.
MATRIX = {
    ("GET", "/api/v1/me"): ("sesión", "test_isolation_and_roles"),
    ("GET", "/api/v1/empresas"): ("membresía", "test_core_roles_cannot_self_escalate"),
    ("POST", "/api/v1/empresas"): ("sesión", "test_isolation_and_roles"),
    ("GET", "/api/v1/sucursales"): ("membresía y sucursal", "test_restricted_branches"),
    ("POST", "/api/v1/sucursales"): ("propietario", "test_core_roles_cannot_self_escalate"),
    ("POST", "/api/v1/empresas/{empresa_id}/accesos-sucursal"): ("propietario", "test_core_roles_cannot_self_escalate"),
    ("POST", "/api/v1/empresas/{empresa_id}/usuarios"): ("propietario", "test_core_roles_cannot_self_escalate"),
    ("GET", "/api/v1/catalogo/administracion"): ("administrador global", "test_master_access_is_explicit"),
    ("POST", "/api/v1/catalogo/administracion"): ("administrador global", "test_master_access_is_explicit"),
    ("PATCH", "/api/v1/catalogo/administracion/{product_id}"): ("administrador global", "test_master_access_is_explicit"),
    ("GET", "/api/v1/categorias"): ("membresía", "test_foreign_company_and_identifier_manipulation"),
    ("POST", "/api/v1/categorias"): ("propietario o encargado", "test_stock_role_permissions"),
    ("GET", "/api/v1/catalogo/buscar"): ("membresía y costo", "test_barcode_lookup_respects_company_and_handles_missing"),
    ("GET", "/api/v1/productos"): ("membresía, sucursal y costo", "test_stock_role_permissions"),
    ("POST", "/api/v1/productos"): ("propietario o encargado", "test_stock_role_permissions"),
    ("POST", "/api/v1/importaciones/productos"): ("propietario o encargado", "test_stock_role_permissions"),
    ("POST", "/api/v1/importaciones/productos/vista-previa"): ("propietario o encargado", "test_stock_role_permissions"),
    ("PATCH", "/api/v1/productos/{producto_id}"): ("propietario o encargado", "test_stock_role_permissions"),
    ("GET", "/api/v1/productos/{producto_id}"): ("membresía y costo", "test_foreign_company_and_identifier_manipulation"),
    ("GET", "/api/v1/productos/{producto_id}/historial"): ("membresía y costo", "test_stock_role_permissions"),
    ("POST", "/api/v1/inventario/movimientos"): ("escritura y sucursal", "test_restricted_branch_writes_and_purchases"),
    ("GET", "/api/v1/inventario/movimientos"): ("membresía y sucursal", "test_restricted_branches"),
    ("POST", "/api/v1/inventario/minimo"): ("escritura y sucursal", "test_restricted_branch_writes_and_purchases"),
    ("POST", "/api/v1/inventario/conteos"): ("escritura y sucursal", "test_restricted_branch_writes_and_purchases"),
    ("GET", "/api/v1/proveedores"): ("membresía", "test_foreign_company_and_identifier_manipulation"),
    ("POST", "/api/v1/proveedores"): ("propietario o encargado", "test_stock_role_permissions"),
    ("PATCH", "/api/v1/proveedores/{proveedor_id}"): ("propietario o encargado", "test_stock_role_permissions"),
    ("GET", "/api/v1/compras"): ("membresía y sucursal", "test_restricted_branch_writes_and_purchases"),
    ("POST", "/api/v1/compras"): ("escritura y sucursal", "test_restricted_branch_writes_and_purchases"),
    ("POST", "/api/v1/compras/{compra_id}/recibir"): ("escritura y sucursal", "test_restricted_branch_writes_and_purchases"),
    ("POST", "/api/v1/inventario/transferencias"): ("escritura y ambas sucursales", "test_restricted_branch_writes_and_purchases"),
}


def test_all_private_routes_have_authorization_evidence():
    paths = app.openapi()["paths"]
    actual = {(method.upper(), path) for path, methods in paths.items()
              if path.startswith("/api/v1/") and not path.startswith("/api/v1/pos/") and path != "/api/v1/health" for method in methods}
    assert actual == set(MATRIX), f"Rutas sin matriz: {actual-set(MATRIX)}; rutas obsoletas: {set(MATRIX)-actual}"
    for route, (rule, evidence) in MATRIX.items():
        assert rule and inspect.isfunction(getattr(test_core, evidence, None)), (route, evidence)
