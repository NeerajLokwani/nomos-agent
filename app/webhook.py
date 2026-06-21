"""ElevenLabs post-call webhook helpers: payload normalization + signature check.

ElevenLabs sends a richer envelope than the simplified shape in the brief:

    {
      "type": "post_call_transcription",
      "event_timestamp": 1718...,
      "data": {
        "conversation_id": "conv_...",
        "agent_id": "agent_...",
        "transcript": [{"role": "agent"|"user", "message": "...", ...}],
        "analysis": {
          "transcript_summary": "...",
          "data_collection_results": {
            "malo_id":     {"value": "50312478901", "rationale": "..."},
            "stuck_reason":{"value": "..."},
            ...
          }
        },
        "metadata": {...}
      }
    }

`normalize_payload` flattens both that real shape AND the simplified shape used by
our fixtures into the flat structure our `WebhookPayload` model expects, so the
same /finalize endpoint works for live calls and for demo simulation.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import time
from typing import Any

# Fields we care about; anything else in data_collection_results is passed through.
_KNOWN_FIELDS = ("malo_id", "stuck_reason", "next_step", "ticket_number")


def _flatten_data_collection(analysis: dict[str, Any]) -> dict[str, Any]:
    """Turn analysis.data_collection_results.<field>.value into flat field->value."""
    dcr = analysis.get("data_collection_results")
    if not isinstance(dcr, dict):
        return analysis  # already simplified / nothing to flatten

    flat: dict[str, Any] = {}
    for key, obj in dcr.items():
        if isinstance(obj, dict):
            flat[key] = obj.get("value")
        else:
            flat[key] = obj
    # Keep the human-readable summary around as a fallback signal.
    if analysis.get("transcript_summary") and "transcript_summary" not in flat:
        flat["transcript_summary"] = analysis["transcript_summary"]
    return flat


def normalize_payload(body: dict[str, Any]) -> dict[str, Any]:
    """Accept either the real ElevenLabs envelope or the simplified shape and
    return the flat structure WebhookPayload expects."""
    if not isinstance(body, dict):
        return body

    # 1) unwrap the ElevenLabs envelope ({type, event_timestamp, data: {...}})
    data = body
    if isinstance(body.get("data"), dict) and "conversation_id" in body["data"]:
        data = dict(body["data"])

    # 2) flatten data_collection_results inside analysis, if present
    analysis = data.get("analysis")
    if isinstance(analysis, dict):
        data = {**data, "analysis": _flatten_data_collection(analysis)}

    return data


# --------------------------------------------------------------------------- #
# Optional HMAC signature verification
# --------------------------------------------------------------------------- #
def verify_signature(raw_body: bytes, signature_header: str | None,
                     tolerance_secs: int = 1800) -> tuple[bool, str]:
    """Verify the ElevenLabs-Signature header (format: "t=<ts>,v0=<hexdigest>").

    Returns (ok, reason). If ELEVENLABS_WEBHOOK_SECRET is unset we skip
    verification (demo mode) and return (True, "skipped").
    """
    secret = os.getenv("ELEVENLABS_WEBHOOK_SECRET")
    if not secret:
        return True, "skipped (kein ELEVENLABS_WEBHOOK_SECRET gesetzt)"
    if not signature_header:
        return False, "fehlender Signatur-Header"

    parts = dict(
        p.split("=", 1) for p in signature_header.split(",") if "=" in p
    )
    ts, sig = parts.get("t"), parts.get("v0")
    if not ts or not sig:
        return False, "ungueltiges Signatur-Format"

    # replay-protection window
    try:
        if abs(time.time() - int(ts)) > tolerance_secs:
            return False, "Zeitstempel ausserhalb der Toleranz"
    except ValueError:
        return False, "ungueltiger Zeitstempel"

    signed = f"{ts}.{raw_body.decode('utf-8')}".encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    if hmac.compare_digest(expected, sig):
        return True, "ok"
    return False, "Signatur stimmt nicht"
