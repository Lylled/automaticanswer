"""FastAPI-sovellus: viestien vastaanotto, tarkistusjono ja hyväksyntä.

Käynnistys:  uvicorn avustaja.main:app --reload
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .config import Settings, settings as default_settings
from .db import Database
from .llm import CATEGORY_LABELS
from .pipeline import Pipeline
from .sender import OutboxFileSender, Sender

log = logging.getLogger("avustaja")
STATIC = Path(__file__).parent / "static"
REVIEWABLE = ("pending_review", "needs_human")


class IncomingMessage(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    guest_name: str = Field(default="", max_length=200)
    guest_contact: str = Field(default="", max_length=200)


class ApproveRequest(BaseModel):
    reviewer: str = Field(min_length=1, max_length=100)
    final_reply: str = Field(min_length=1, max_length=5000)


class RejectRequest(BaseModel):
    reviewer: str = Field(min_length=1, max_length=100)
    reason: str = Field(default="", max_length=1000)


def build_default_pipeline(s: Settings) -> Pipeline:
    from .kb import load_knowledge_base
    from .llm import AssistantLLM
    from .retrieval import Embedder, VectorRetriever

    retriever = VectorRetriever(load_knowledge_base(s.kb_dir), Embedder(s.embed_model), cache_dir=s.data_dir)
    return Pipeline(s, AssistantLLM(s), retriever)


def create_app(s: Settings = default_settings, pipeline: Pipeline | None = None,
               db: Database | None = None, sender: Sender | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Ladataan upotusmalli ja indeksi käynnistyksessä, ei ensimmäisen viestin aikana.
        if app.state.pipeline is None:
            app.state.pipeline = build_default_pipeline(s)
            app.state.pipeline.retriever.search("lämmittely", 1)
        yield

    app = FastAPI(title="Vieraiden viestiavustaja", lifespan=lifespan)
    app.state.pipeline = pipeline
    db = db or Database(s.db_path)
    sender = sender or OutboxFileSender(s.data_dir / "outbox.jsonl")

    def get_pipeline() -> Pipeline:
        if app.state.pipeline is None:  # malli ladataan ensimmäisellä käytöllä
            app.state.pipeline = build_default_pipeline(s)
        return app.state.pipeline

    def process(message_id: int, text: str, guest_name: str) -> None:
        try:
            r = get_pipeline().process(text, guest_name)
            db.save_processing_result(
                message_id, status=r.status, urgent=r.urgent,
                classification=r.classification.model_dump() if r.classification else None,
                sources=[{"id": h.chunk.id, "heading": h.chunk.heading, "text": h.chunk.text,
                          "score": round(h.score, 4)} for h in r.hits],
                draft=r.draft.model_dump() if r.draft else None,
                reasons=r.escalation_reasons)
        except Exception as e:  # viesti ei saa koskaan jäädä jumiin "processing"-tilaan
            log.exception("Käsittely epäonnistui, viesti %s", message_id)
            db.save_processing_result(message_id, status="needs_human", urgent=False, classification=None,
                                      sources=[], draft=None, reasons=[f"Sisäinen virhe: {type(e).__name__}"])

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/categories")
    def categories():
        return CATEGORY_LABELS

    @app.post("/api/messages", status_code=202)
    def receive(msg: IncomingMessage, bg: BackgroundTasks):
        message_id = db.create_message(msg.text, msg.guest_name, msg.guest_contact)
        bg.add_task(process, message_id, msg.text, msg.guest_name)
        return db.get(message_id)

    @app.get("/api/messages")
    def list_messages(status: str | None = None):
        return db.list(status)

    @app.get("/api/messages/{message_id}")
    def get_message(message_id: int):
        m = db.get(message_id)
        if not m:
            raise HTTPException(404, "Viestiä ei löydy")
        return m | {"history": db.history(message_id)}

    @app.post("/api/messages/{message_id}/approve")
    def approve(message_id: int, req: ApproveRequest):
        m = db.get(message_id)
        if not m:
            raise HTTPException(404, "Viestiä ei löydy")
        edited = m["draft"] is None or req.final_reply.strip() != (m["draft"] or "").strip()
        if not db.mark_reviewed(message_id, from_statuses=REVIEWABLE, status="sent", reviewer=req.reviewer,
                                final_reply=req.final_reply, detail="muokattu" if edited else "hyväksytty sellaisenaan"):
            raise HTTPException(409, f"Viesti on tilassa '{m['status']}', eikä sitä voi hyväksyä")
        try:
            sender.send(message_id=message_id, to=m["guest_contact"] or m["guest_name"], text=req.final_reply)
        except Exception as e:
            db.mark_reviewed(message_id, from_statuses=("sent",), status=m["status"], reviewer="system",
                             final_reply=None, detail=f"lähetys epäonnistui: {e}")
            raise HTTPException(502, "Lähetys epäonnistui, viesti palautettiin jonoon") from e
        return db.get(message_id)

    @app.post("/api/messages/{message_id}/reject")
    def reject(message_id: int, req: RejectRequest):
        if not db.mark_reviewed(message_id, from_statuses=REVIEWABLE, status="rejected", reviewer=req.reviewer,
                                final_reply=None, detail=req.reason):
            raise HTTPException(409, "Viestiä ei voi hylätä tässä tilassa")
        return db.get(message_id)

    @app.get("/api/stats")
    def stats():
        rows = db.conn.execute("SELECT status, COUNT(*) n FROM messages GROUP BY status").fetchall()
        edits = db.conn.execute(
            "SELECT detail, COUNT(*) n FROM audit_log WHERE action='sent' GROUP BY detail").fetchall()
        # "Hyväksytty sellaisenaan" -osuus on hyvä tuotantomittari luonnosten laadulle.
        return {"by_status": {r["status"]: r["n"] for r in rows},
                "sent_by_review_type": {r["detail"]: r["n"] for r in edits}}

    return app


app = create_app()
