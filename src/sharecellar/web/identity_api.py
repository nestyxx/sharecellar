"""The assistant that connects ShareCellar to Microsoft 365 (first set-up, certificate renewal, test).

What it may change is deliberately small. A connection written in ``config.yaml`` can only be read
and tested. Otherwise tenant and application are chosen **once**: afterwards only the certificate can
be replaced, and only by one Microsoft accepts for that same application. Every change asks for the
password again. No route returns or accepts a private key, and the Microsoft addresses
(``authority_host``, ``graph_base_url``) are never editable here.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Any

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import identity
from ..authcheck import auth_check, hint, role_checks, token_claims
from ..config import AppConfig, AuthConfig, ConfigError, load_raw
from ..service import Service
from .security import verify_password

log = logging.getLogger("sharecellar.web")


class PasswordBody(BaseModel):
    password: str = Field(max_length=256)


class ConnectBody(PasswordBody):
    tenant_id: str = Field(max_length=60)
    client_id: str = Field(max_length=60)


def register(app: FastAPI, svc: Service, session: Callable[..., dict[str, Any]]) -> None:
    cfg = svc.cfg
    lock = threading.Lock()  # one change at a time

    def from_file() -> bool:
        """config.yaml decides the connection (or there is no config.yaml to complete)."""
        if svc.config_path is None:
            return True
        raw = load_raw(svc.config_path)
        return any(raw.get(k) for k in identity.KEYS)

    def need_web_managed() -> None:
        if from_file():
            raise HTTPException(
                409, "la connexion est réglée dans config.yaml : c'est là qu'elle se change"
            )

    def need_password(user: dict[str, Any], password: str) -> None:
        row = svc.db.one("SELECT pw_hash FROM users WHERE username=?", (user["u"],))
        if not row or not verify_password(password, row["pw_hash"]):
            raise HTTPException(403, "mot de passe incorrect")

    def waiting() -> str:
        cert_id = identity.pending_id(cfg.data_dir)
        if not cert_id:
            raise HTTPException(409, "générez d'abord un certificat")
        return cert_id

    def prove(tenant_id: str, client_id: str, cert_id: str) -> list[dict[str, str]]:
        """Ask Microsoft for a token with exactly what is about to be put in use."""
        candidate: AppConfig = cfg.model_copy(
            update={
                "tenant_id": tenant_id,
                "client_id": client_id,
                "auth": AuthConfig.model_validate(identity.auth_for(cfg.data_dir, cert_id)),
            }
        )
        try:
            claims = token_claims(svc.token_factory(candidate))
        except Exception as exc:  # noqa: BLE001
            advice = hint(exc)
            raise HTTPException(
                400,
                "Microsoft a refusé la connexion, rien n'est changé. "
                + (f"{advice[0].upper()}{advice[1:]} " if advice else "")
                + f"(détail : {str(exc)[:300]})",
            ) from exc
        return [{"level": level, "text": text} for level, text in role_checks(claims)]

    def adopt(tenant_id: str, client_id: str, cert_id: str, who: str) -> None:
        try:
            svc.adopt_identity(tenant_id, client_id, cert_id, who)
        except ConfigError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/identity")
    def status(_: dict = Depends(session)) -> dict[str, Any]:
        managed = not from_file()
        current = pending = None
        if cfg.configured and cfg.auth and cfg.auth.type == "certificate":
            current = identity.certificate_info(cfg.auth.cert_path or "")
        if managed and (cert_id := identity.pending_id(cfg.data_dir)):
            pending = identity.certificate_info(identity.cert_files(cfg.data_dir, cert_id)[0])
        return {
            "configured": cfg.configured,
            "source": "web" if managed and cfg.configured else None if managed else "config",
            "auth_type": cfg.auth.type if cfg.auth else None,
            "tenant_id": cfg.tenant_id,
            "client_id": cfg.client_id,
            "certificate": current,
            "pending": pending,
        }

    @app.post("/api/identity/certificate")
    def new_certificate(body: PasswordBody, user: dict = Depends(session)) -> dict[str, Any]:
        need_web_managed()
        need_password(user, body.password)
        with lock:
            cert_id = identity.generate_certificate(cfg.data_dir)
        # Also in the container log: something to compare with Entra that did not cross the network.
        log.warning("Nouveau certificat généré, empreinte à retrouver dans Entra : %s", cert_id)
        svc.audit.event("identity_certificate", f"empreinte {cert_id}", actor=user["u"])
        return identity.certificate_info(identity.cert_files(cfg.data_dir, cert_id)[0]) or {}

    @app.delete("/api/identity/certificate")
    def drop_certificate(user: dict = Depends(session)) -> dict[str, bool]:
        """Give up a renewal: only the certificate still waiting is deleted."""
        need_web_managed()
        with lock:
            identity.discard_pending(cfg.data_dir)
        return {"ok": True}

    @app.get("/api/identity/certificate.cer")
    def public_certificate(_: dict = Depends(session)) -> Response:
        """The public half only, to upload in Entra."""
        need_web_managed()
        cert_id = identity.pending_id(cfg.data_dir)
        if not cert_id:
            found = identity.active(cfg.data_dir)
            cert_id = found["cert"] if found else None
        if not cert_id:
            raise HTTPException(404, "aucun certificat : générez-en un")
        return Response(
            identity.cert_files(cfg.data_dir, cert_id)[0].read_bytes(),
            media_type="application/x-x509-ca-cert",
            headers={"Content-Disposition": 'attachment; filename="sharecellar.cer"'},
        )

    @app.post("/api/identity/connect")
    def connect(body: ConnectBody, user: dict = Depends(session)) -> dict[str, Any]:
        need_web_managed()
        need_password(user, body.password)
        with lock:
            if cfg.configured:
                raise HTTPException(
                    409,
                    "ShareCellar est déjà connecté : le tenant et l'application ne se changent pas "
                    "depuis l'interface (« sharecellar identity reset » sur le NAS)",
                )
            try:
                tenant = identity.check_guid(body.tenant_id, "ID de l'annuaire (locataire)")
                client = identity.check_guid(body.client_id, "ID d'application (client)")
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            cert_id = waiting()
            checks = prove(tenant, client, cert_id)
            adopt(tenant, client, cert_id, user["u"])
        return {"ok": True, "checks": checks}

    @app.post("/api/identity/renew")
    def renew(body: PasswordBody, user: dict = Depends(session)) -> dict[str, Any]:
        need_web_managed()
        need_password(user, body.password)
        with lock:
            if not cfg.tenant_id or not cfg.client_id:
                raise HTTPException(409, "ShareCellar n'est pas encore connecté")
            cert_id = waiting()
            checks = prove(cfg.tenant_id, cfg.client_id, cert_id)
            adopt(cfg.tenant_id, cfg.client_id, cert_id, user["u"])
        return {"ok": True, "checks": checks}

    @app.post("/api/identity/test")
    def test(_: dict = Depends(session)) -> dict[str, Any]:
        if not cfg.configured:
            raise HTTPException(409, "ShareCellar n'est pas encore connecté")
        lines, code = auth_check(cfg, lambda: svc.token_factory(cfg), lambda: svc.graph)
        return {"ok": code == 0, "checks": [{"level": lv, "text": text} for lv, text in lines]}
