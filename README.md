# Nomos Voice Agent — Close-the-Loop Backend

Post-call backend for the Nomos German voice agent. It receives the ElevenLabs
post-call webhook and turns a phone call into a **resolved case**:

```
ElevenLabs call ends
        │  POST /finalize  (conversation_id, transcript, analysis)
        ▼
  extract facts ──► German back-office note ──► trigger engine ──► live dashboard
  (never fabricate)                              (write MaLo /
                                                  email agent /
                                                  flag human)
```

The whole thing is the real task: not "nice call" but "solves the problem".

## Why it won't fabricate
Every fact is **grounded against the transcript** before it's kept:
- **MaLo (11 digits):** parsed from the transcript directly — including German
  spoken-digit readbacks (`"acht acht sieben …"`). If the agent and clerk
  corrected the number mid-call, the **last agreed value wins** (CASE-C). If the
  analysis MaLo isn't in the transcript, it's dropped.
- **stuck_reason / next_step:** require keyword support from what the *clerk*
  actually said, otherwise → `null`.
- **ticket_number:** must literally appear in the transcript.
- Missing info → `null` + `needs_human=true`. Never invented.

`grounding_notes` records every decision so the demo can *show* the guardrail.

## Run
```bash
cd nomos-agent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1) offline pipeline check (no server)
python test_pipeline.py

# 2) live dashboard + webhook
uvicorn app.main:app --reload --port 8000
# open http://localhost:8000  → pick a case → "Start a call" (real voice, live)
```

**Live call (real voice + live transcription + live extraction):** see
[`LIVE_SETUP.md`](LIVE_SETUP.md). The dashboard uses the `@elevenlabs/client`
SDK to run a real conversation; the transcript and facts fill in live, and the
email animates on hangup. A "Demo ohne Mikrofon" fallback replays a fixture.

## Endpoints
| Method | Path | Purpose |
|---|---|---|
| POST | `/finalize` | ElevenLabs post-call webhook (real entry point) |
| POST | `/api/simulate/{case}` | Run a fixture through the pipeline (demo button) |
| GET | `/api/conversations` | All processed records (newest first) |
| GET | `/api/conversations/{id}` | One record |
| GET | `/api/fixtures` | Available synthetic cases |
| GET | `/events` | SSE stream feeding the live dashboard |
| GET | `/` | Live dashboard |

Point the ElevenLabs agent's **post-call webhook** at `POST /finalize`. The
endpoint accepts both the real ElevenLabs envelope (`data` +
`data_collection_results.<field>.value`) and the simplified fixture shape, and
verifies the `ElevenLabs-Signature` HMAC if `ELEVENLABS_WEBHOOK_SECRET` is set.

## Agent configuration (ElevenLabs)
Paste-ready System prompt, First message and the 4 data-collection field prompts
live in [`elevenlabs/`](elevenlabs/). The field names there (`malo_id`,
`stuck_reason`, `next_step`, `ticket_number`) are the contract this backend reads.

## Demo cases (`fixtures.json`, all synthetic)
- **CASE-A** — Marktlokation nimmt nicht teil → Baustromzähler ausgebaut → email agent fires.
- **CASE-B** — APERAK erhalten, dann Stille → steckt in manueller Klärung; Vorgangsnummer captured.
- **CASE-C** — falsche MaLo → **curveball**: agent corrects 10→11 digits on readback, last value wins.
- **CASE-GAP** — clerk gives no diagnosis → `needs_human=true`, nothing fabricated.

## Optional knobs (`.env`)
- `NOMOS_LLM_PROVIDER=anthropic` + `ANTHROPIC_API_KEY` → LLM refinement pass for
  free-text nuance (still null-safe; never overrides the verified MaLo).
- `NOMOS_WRITE_MALO_URL`, `NOMOS_EMAIL_AGENT_URL` → make the trigger engine fire
  real webhooks instead of mock/log mode.
