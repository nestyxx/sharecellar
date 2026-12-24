"""Alert channels in the web UI: read, save, and send a test message."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from .. import notify
from ..alerts import deliver, forget_errors, send_errors
from ..service import Service
from ..util import local_now


class TestBody(BaseModel):
    channel: str = Field(pattern="^(email|ntfy)$")


def register(app: FastAPI, svc: Service, session: Callable[..., dict[str, Any]]) -> None:
    cfg = svc.cfg

    def current() -> notify.Settings:
        try:
            return notify.load(cfg.data_dir)
        except notify.NotifyError as exc:
            raise HTTPException(500, str(exc)) from exc

    def snapshot(settings: notify.Settings) -> dict[str, Any]:
        return {**notify.public(settings), "errors": send_errors(svc.db)}

    @app.get("/api/notifications")
    def get_notifications(_: dict = Depends(session)) -> dict[str, Any]:
        return snapshot(current())

    @app.put("/api/notifications")
    def put_notifications(body: dict[str, Any], user: dict = Depends(session)) -> dict[str, Any]:
        old = current()
        try:
            new = notify.merge(old, body)
        except notify.NotifyError as exc:
            raise HTTPException(422, str(exc)) from exc
        notify.save(cfg.data_dir, new)
        forget_errors(svc.db, [c for c in notify.CHANNELS if getattr(new, c) != getattr(old, c)])
        if new.daily_report and (not old.daily_report or new.report_time != old.report_time):
            svc.alerts.skip_today_if_past(new, local_now())
        svc.audit.event("config_changed", "alertes", actor=user["u"], mode=cfg.effective_mode)
        return snapshot(new)

    @app.post("/api/notifications/test")
    def test(body: TestBody, _: dict = Depends(session)) -> dict[str, bool]:
        settings = current()
        if not getattr(settings, body.channel).enabled:
            raise HTTPException(409, "activez ce canal avant de le tester")
        report = svc.alerts.report(settings, next_run=svc.next_run())
        msg = notify.Message(
            f"{report.subject} (test)",
            "Message de test : les alertes arrivent bien. Voici l'état actuel.\n\n" + report.body,
        )
        failed = deliver(svc.db, settings, msg, [body.channel])
        if failed:
            raise HTTPException(502, failed[body.channel])
        return {"ok": True}
