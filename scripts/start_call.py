#!/usr/bin/env python3
"""Start a Nomos call with synthetic case data as ElevenLabs dynamic variables.

Two modes:

  # 1) Browser demo: print the <elevenlabs-convai> snippet for a case
  python scripts/start_call.py snippet CASE-A

  # 2) Real outbound phone call via ElevenLabs + Twilio (needs telephony live)
  python scripts/start_call.py call CASE-A +49XXXXXXXXX

Env for the phone path (.env):
  ELEVENLABS_API_KEY        (required)
  ELEVENLABS_AGENT_ID       (default: agent_7601kvk3wsbjes3b5572rh23pgt4)
  ELEVENLABS_PHONE_NUMBER_ID(required for outbound)
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRIEFS = json.loads((ROOT / "elevenlabs" / "case-briefs.json").read_text(encoding="utf-8"))
AGENT_ID = os.getenv("ELEVENLABS_AGENT_ID", "agent_7601kvk3wsbjes3b5572rh23pgt4")


def _case(case_key: str) -> dict:
    if case_key not in BRIEFS or case_key.startswith("_"):
        valid = [k for k in BRIEFS if not k.startswith("_")]
        sys.exit(f"Unbekannter Fall '{case_key}'. Verfügbar: {', '.join(valid)}")
    return BRIEFS[case_key]["dynamic_variables"]


def do_snippet(case_key: str) -> None:
    dv = _case(case_key)
    print(
        f'<elevenlabs-convai agent-id="{AGENT_ID}"\n'
        f"  dynamic-variables='{json.dumps(dv, ensure_ascii=False)}'></elevenlabs-convai>\n"
        '<script src="https://unpkg.com/@elevenlabs/convai-widget-embed" '
        'async type="text/javascript"></script>'
    )


def do_call(case_key: str, to_number: str) -> None:
    import httpx  # local import so snippet mode needs no deps

    api_key = os.getenv("ELEVENLABS_API_KEY")
    phone_id = os.getenv("ELEVENLABS_PHONE_NUMBER_ID")
    if not api_key:
        sys.exit("ELEVENLABS_API_KEY fehlt (in .env setzen).")
    if not phone_id:
        sys.exit("ELEVENLABS_PHONE_NUMBER_ID fehlt — erst Telefonie in ElevenLabs einrichten.")

    body = {
        "agent_id": AGENT_ID,
        "agent_phone_number_id": phone_id,
        "to_number": to_number,
        "conversation_initiation_client_data": {
            "dynamic_variables": _case(case_key),
        },
    }
    r = httpx.post(
        "https://api.elevenlabs.io/v1/convai/twilio/outbound-call",
        headers={"xi-api-key": api_key, "Content-Type": "application/json"},
        json=body, timeout=30.0,
    )
    print(f"HTTP {r.status_code}")
    print(r.text)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    mode = sys.argv[1]
    if mode == "snippet":
        do_snippet(sys.argv[2])
    elif mode == "call":
        if len(sys.argv) < 4:
            sys.exit("Nutzung: python scripts/start_call.py call <CASE> <+49...>")
        do_call(sys.argv[2], sys.argv[3])
    else:
        sys.exit(f"Unbekannter Modus '{mode}'. Erlaubt: snippet | call")
