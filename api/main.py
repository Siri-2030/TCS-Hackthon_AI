"""Member 3: FastAPI app. Run from the repo root:  uvicorn api.main:app --host 0.0.0.0 --port 8000"""
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, model_validator

from . import db, service
from .service import BadRequest, InvalidTransition, NotFound

Role = Literal["manager", "supervisor", "maintenance"]


class ActionRef(BaseModel):
    line_id: str
    action_id: str


class SimulateBody(BaseModel):
    line_id: str
    action_id: Optional[str] = None
    values: Optional[dict[str, float]] = None

    @model_validator(mode="after")
    def _exactly_one(self):
        if (self.action_id is None) == (self.values is None):
            raise ValueError("send action_id OR values, not both")
        return self


class StatusPatch(BaseModel):
    status: Literal["open", "acknowledged", "closed"]


@asynccontextmanager
async def lifespan(_):
    db.init()
    yield


app = FastAPI(title="Risk API", lifespan=lifespan)


@app.exception_handler(NotFound)
async def _404(_, e):
    return JSONResponse({"detail": str(e)}, status_code=404)


@app.exception_handler(BadRequest)
async def _422(_, e):
    return JSONResponse({"detail": str(e)}, status_code=422)


@app.exception_handler(InvalidTransition)
async def _409(_, e):
    return JSONResponse({"detail": str(e)}, status_code=409)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/risks")
def risks(role: Role = "manager"):
    return service.list_risks(role)


@app.get("/api/risks/{line_id}")
def risk_one(line_id: str, role: Role = "manager"):
    return service.one_risk(line_id, role)


@app.post("/api/simulate")
def simulate(body: SimulateBody):
    return service.simulate(body.line_id, body.action_id, body.values)


@app.get("/api/escalations")
def escalations_list():
    return service.list_escalations()


@app.post("/api/escalations", status_code=201)
def escalations_create(body: ActionRef, response: Response):
    row, created = service.create_escalation(body.line_id, body.action_id)
    if not created:
        response.status_code = 200  # same line+action still active: return it, no duplicate
    return row


@app.patch("/api/escalations/{esc_id}")
def escalations_patch(esc_id: int, body: StatusPatch):
    return service.patch_escalation(esc_id, body.status)


@app.get("/api/metrics")
def metrics():
    return service.metrics()


_WEB = Path(__file__).resolve().parent.parent / "web"
if _WEB.is_dir():
    app.mount("/", StaticFiles(directory=_WEB, html=True), name="web")  # keep last
