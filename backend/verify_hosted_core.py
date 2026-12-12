"""Integration check against an explicitly configured INpulso development project."""
import os
import secrets
from uuid import UUID, uuid4

import httpx
from sqlalchemy import create_engine, delete
from app.core.model_v1 import Branch, Company, Membership, Profile


def verify():
    url = os.environ["SUPABASE_URL"] + "/auth/v1"
    admin = os.environ["INPULSO_TEST_SERVICE_KEY"]
    public = {"apikey": os.environ["SUPABASE_PUBLISHABLE_KEY"]}
    trusted = {"apikey": admin, "Authorization": "Bearer " + admin}
    users, companies, tokens = [], [], []
    engine = create_engine(os.environ["DATABASE_URL"])
    with httpx.Client(timeout=25) as auth, httpx.Client(base_url="http://127.0.0.1:8002/api/v1", timeout=25) as api:
        try:
            assert api.get("/health").raise_for_status().json()["mode"] == "core"
            assert api.get("/me").status_code == 401
            for name in ("Norte", "Sur"):
                email = f"inpulso-qa-{uuid4().hex}@example.com"
                password = secrets.token_urlsafe(32)
                credentials = {"email": email, "password": password}
                link = auth.post(url + "/admin/generate_link", headers=trusted,
                                 json={"type": "signup", **credentials}).raise_for_status().json()
                users.append(UUID(link["id"]))
                auth.post(url + "/verify", headers=public, json={
                    "type": "signup", "token_hash": link["hashed_token"]
                }).raise_for_status()
                login = auth.post(url + "/token?grant_type=password", headers=public,
                                  json=credentials).raise_for_status().json()
                token = {"Authorization": "Bearer " + login["access_token"]}
                tokens.append(token)
                assert api.get("/me", headers=token).raise_for_status().json()["email"] == email
                company = api.post("/empresas", headers=token, json={"nombre": "QA " + name}).raise_for_status().json()
                companies.append(UUID(company["id"]))
            owner, guest = tokens
            path = f"/sucursales?empresa_id={companies[0]}"
            branch = {"codigo":"QA1", "nombre":"Local QA", "comuna":"Talca"}
            assert api.post(path, headers=owner, json=branch).status_code == 201
            assert api.get(path, headers=guest).status_code == 404
            assert api.post(path, headers=guest, json=branch).status_code == 404
            assert [c["id"] for c in api.get("/empresas", headers=guest).json()] == [str(companies[1])]
            members = f"/empresas/{companies[0]}/usuarios"
            role = {"usuario_id": str(users[1]), "rol": "analista"}
            assert api.post(members, headers=owner, json=role).status_code == 201
            assert api.get(path, headers=guest).raise_for_status().json()[0]["codigo"] == "QA1"
            assert api.post(path, headers=guest, json=branch).status_code == 403
            assert api.post(members, headers=guest, json=role).status_code == 403
        finally:
            with engine.begin() as tx:
                for table in (Branch, Membership):
                    tx.execute(delete(table).where(table.empresa_id.in_(companies)))
                tx.execute(delete(Company).where(Company.id.in_(companies)))
                tx.execute(delete(Profile).where(Profile.id.in_(users)))
            for uid in users:
                auth.delete(url + "/admin/users/" + str(uid), headers=trusted).raise_for_status()
            engine.dispose()
    print("Confirmacion de registro, login, empresas, sucursales, roles y aislamiento verificados.")


if __name__ == "__main__":
    verify()
