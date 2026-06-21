"""Nomos Voice Agent -- Close-the-Loop backend.

Endpoints
  POST /finalize                ElevenLabs post-call webhook (the real entry point)
  GET  /api/conversations       list processed conversations (newest first)
  GET  /api/conversations/{id}  single conversation record
  GET  /api/fixtures            available synthetic demo cases
  POST /api/simulate/{case}     run a fixture through the pipeline (demo button)
  GET  /events                  Server-Sent Events stream for the live dashboard
  GET  /                        the live demo dashboard
  GET  /health                  liveness
"""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from pydantic import BaseModel

from .pipeline import process_call
from .schema import ElevenLabsAnalysis, TranscriptTurn, WebhookPayload
from .store import store
from .webhook import normalize_payload, verify_signature

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
FIXTURES_PATH = BASE_DIR / "fixtures.json"
CASE_BRIEFS_PATH = BASE_DIR / "elevenlabs" / "case-briefs.json"
STATIC_DIR = Path(__file__).resolve().parent / "static"
DASHBOARD_PATH = STATIC_DIR / "dashboard.html"

ELEVENLABS_AGENT_ID = os.getenv(
    "ELEVENLABS_AGENT_ID", "agent_7601kvk3wsbjes3b5572rh23pgt4"
)

app = FastAPI(title="Nomos Close-the-Loop", version="1.0.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _load_fixtures() -> dict:
    with FIXTURES_PATH.open(encoding="utf-8") as fh:
        return json.load(fh)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "conversations": len(store.list())}


@app.post("/finalize")
@app.post("/webhook/call-complete")  # alias matching the skeleton naming
async def finalize(request: Request) -> JSONResponse:
    """Receive the ElevenLabs post-call webhook and run the pipeline.

    Accepts both the real ElevenLabs envelope (data + data_collection_results)
    and the simplified shape. Verifies the HMAC signature if a webhook secret
    is configured (otherwise runs in open demo mode).
    """
    raw = await request.body()

    ok, reason = verify_signature(raw, request.headers.get("ElevenLabs-Signature"))
    if not ok:
        raise HTTPException(status_code=401, detail=f"Signature check failed: {reason}")

    try:
        body = json.loads(raw)
    except Exception:  # noqa: BLE001
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    try:
        payload = WebhookPayload.model_validate(normalize_payload(body))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"Bad payload: {exc}")

    record = process_call(payload)
    store.upsert(record)
    return JSONResponse(record.model_dump(mode="json"))


@app.get("/api/conversations")
def list_conversations() -> list[dict]:
    return [r.model_dump(mode="json") for r in store.list()]


@app.get("/api/conversations/{conversation_id}")
def get_conversation(conversation_id: str) -> dict:
    record = store.get(conversation_id)
    if not record:
        raise HTTPException(status_code=404, detail="Unknown conversation")
    return record.model_dump(mode="json")


@app.get("/api/case-briefs")
def case_briefs() -> dict:
    """Synthetic per-call case data (agent input) + the agent id, for the
    dashboard's case picker to inject as ElevenLabs dynamic variables."""
    with CASE_BRIEFS_PATH.open(encoding="utf-8") as fh:
        briefs = json.load(fh)
    cases = {k: v for k, v in briefs.items() if not k.startswith("_")}
    return {"agent_id": ELEVENLABS_AGENT_ID, "cases": cases}


class LiveTranscript(BaseModel):
    transcript: list[TranscriptTurn] = []
    analysis: Optional[ElevenLabsAnalysis] = None
    case: Optional[str] = None


@app.post("/api/extract-live")
def extract_live(body: LiveTranscript) -> dict:
    """Run the close-the-loop pipeline on a PARTIAL, growing transcript during a
    live call. The dashboard calls this after each new message so facts (esp. the
    MaLo, rebuilt digit-by-digit from the readback), the reason, next step, note,
    email and actions fill in live. Not stored — purely for the live view.

    When `case` is given, we feed that fixture's expected analysis as *candidates*
    that still get grounded against the live transcript — so stuck_reason/next_step
    only fill once the clerk actually says the supporting content (never fabricated)."""
    analysis = body.analysis
    if analysis is None and body.case:
        fixtures = _load_fixtures()
        if body.case in fixtures:
            analysis = ElevenLabsAnalysis.model_validate(
                fixtures[body.case]["payload"].get("analysis", {})
            )
    payload = WebhookPayload(
        conversation_id="live",
        transcript=body.transcript,
        analysis=analysis or ElevenLabsAnalysis(),
        metadata={"case": body.case} if body.case else {},
    )
    return process_call(payload).model_dump(mode="json")


class SendEmail(BaseModel):
    subject: str = ""
    body: str = ""
    to: Optional[str] = None
    conversation_id: Optional[str] = None


@app.post("/api/send-email")
def send_email(body: SendEmail) -> dict:
    """Send the generated email. Priority:
      1) SMTP (NOMOS_SMTP_HOST set) — real send via Gmail SMTP.
      2) Webhook (NOMOS_EMAIL_SEND_URL set) — POST to Felix's Gmail node.
      3) mock — demo mode, nothing actually sent."""
    to = body.to or os.getenv("NOMOS_EMAIL_TO") or os.getenv("NOMOS_SMTP_USER")
    subject = body.subject or "Nomos – Klärung Netzanmeldung"

    # 1) SMTP
    if os.getenv("NOMOS_SMTP_HOST"):
        import smtplib
        import ssl
        from email.message import EmailMessage
        msg = EmailMessage()
        msg["From"] = os.getenv("NOMOS_EMAIL_FROM") or os.getenv("NOMOS_SMTP_USER")
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body.body or "")
        try:
            ctx = ssl.create_default_context()
            with smtplib.SMTP(os.getenv("NOMOS_SMTP_HOST"),
                              int(os.getenv("NOMOS_SMTP_PORT", "587"))) as s:
                s.starttls(context=ctx)
                s.login(os.getenv("NOMOS_SMTP_USER"), os.getenv("NOMOS_SMTP_PASS"))
                s.send_message(msg)
            return {"sent": True, "mode": "smtp", "to": to, "detail": f"an {to} gesendet"}
        except Exception as exc:  # noqa: BLE001
            return {"sent": False, "mode": "smtp", "detail": f"SMTP-Fehler: {exc}"}

    # 2) Webhook (Gmail node)
    url = os.getenv("NOMOS_EMAIL_SEND_URL")
    if url:
        import httpx
        try:
            r = httpx.post(url, json={"subject": subject, "body": body.body, "to": to,
                                      "conversation_id": body.conversation_id}, timeout=15.0)
            return {"sent": 200 <= r.status_code < 300, "mode": "webhook",
                    "status_code": r.status_code, "detail": r.text[:300]}
        except Exception as exc:  # noqa: BLE001
            return {"sent": False, "mode": "webhook", "detail": f"Fehler: {exc}"}

    # 3) mock
    return {"sent": False, "mode": "mock", "detail": "kein SMTP/Webhook konfiguriert"}


@app.get("/api/signed-url")
def signed_url() -> dict:
    """Hand the browser SDK a way to start a real conversation.

    If ELEVENLABS_API_KEY is set, mint a signed URL (works for private agents).
    Otherwise tell the frontend to connect with the public agent id directly
    (works if the agent is set to public in the ElevenLabs dashboard)."""
    key = os.getenv("ELEVENLABS_API_KEY")
    if not key:
        return {"mode": "public", "agent_id": ELEVENLABS_AGENT_ID}
    import httpx
    try:
        r = httpx.get(
            "https://api.elevenlabs.io/v1/convai/conversation/get-signed-url",
            params={"agent_id": ELEVENLABS_AGENT_ID},
            headers={"xi-api-key": key}, timeout=15.0,
        )
        if r.status_code == 200:
            return {"mode": "signed", "signed_url": r.json().get("signed_url"),
                    "agent_id": ELEVENLABS_AGENT_ID}
        return {"mode": "public", "agent_id": ELEVENLABS_AGENT_ID,
                "error": f"signed-url {r.status_code}: {r.text}"}
    except Exception as exc:  # noqa: BLE001
        return {"mode": "public", "agent_id": ELEVENLABS_AGENT_ID, "error": str(exc)}


@app.get("/api/case-result/{case}")
def case_result(case: str) -> dict:
    """Compute the full processed record for a fixture WITHOUT storing or
    broadcasting it. The dashboard uses this to drive the animated playback
    (type transcript, fill facts, animate the email pipeline) on its own clock."""
    fixtures = _load_fixtures()
    if case not in fixtures or case.startswith("_"):
        raise HTTPException(status_code=404, detail=f"Unknown case: {case}")
    payload = WebhookPayload.model_validate(fixtures[case]["payload"])
    return process_call(payload).model_dump(mode="json")


@app.get("/api/fixtures")
def list_fixtures() -> list[dict]:
    fixtures = _load_fixtures()
    return [
        {"case": key, "label": val.get("label", key)}
        for key, val in fixtures.items()
        if not key.startswith("_")
    ]


@app.post("/api/simulate/{case}")
def simulate(case: str) -> dict:
    fixtures = _load_fixtures()
    if case not in fixtures or case.startswith("_"):
        raise HTTPException(status_code=404, detail=f"Unknown case: {case}")
    payload = WebhookPayload.model_validate(fixtures[case]["payload"])
    record = process_call(payload)
    store.upsert(record)
    return record.model_dump(mode="json")


@app.get("/events")
async def events(request: Request) -> StreamingResponse:
    """SSE stream: pushes each processed conversation to the dashboard."""
    queue = store.subscribe()

    async def gen():
        # replay current state so a freshly-opened dashboard isn't empty
        for record in reversed(store.list()):
            yield f"data: {json.dumps(record.model_dump(mode='json'))}\n\n"
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(payload)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            store.unsubscribe(queue)

    return StreamingResponse(gen(), media_type="text/event-stream")


@app.get("/", response_class=HTMLResponse)
def dashboard() -> HTMLResponse:
    if DASHBOARD_PATH.exists():
        return HTMLResponse(DASHBOARD_PATH.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>Nomos backend laeuft</h1><p>Dashboard fehlt.</p>")
