# Live-Call Setup — echtes Gespräch + Live-Transkription + Live-Extraktion

Ziel: Du drückst **„Start a call"**, sprichst mit dem Nomos-Agent, und siehst
**in Echtzeit** wie das Transkript entsteht und wie sich Facts / Note / E-Mail
füllen — kein Pre-Skript. Beim Auflegen baut sich die E-Mail und wird „versendet".

## Wie es technisch läuft
```
Browser ──(@elevenlabs/client SDK, Mikrofon)──► ElevenLabs Agent  (echtes Voice-Gespräch)
   │  onMessage (jede Aussage, live)
   ├──► Live-Transkription (Tab „Live-Transkription")
   └──► POST /api/extract-live  (wachsendes Transkript, alle ~0,5s)
              │
              ▼
        Facts (MaLo live aus Ziffern-Readback) · Note · Actions  → Übersicht füllt sich live
   │
   └─ auflegen ──► finale Extraktion → E-Mail tippt sich → „versendet" → 100 %
```

Das SDK wird per ESM direkt im Browser geladen
(`import('https://esm.sh/@elevenlabs/client')`) — **kein Build-Schritt nötig**.

---

## Schritt für Schritt

### 1. Agent erreichbar machen (eine der zwei Optionen)
**Option A – Public (einfachster Weg):**
ElevenLabs Dashboard → dein Agent → **Security/Widget** → „**Public**" aktivieren.
Dann verbindet der Browser direkt mit der Agent-ID, ohne Key.

**Option B – Privat über Signed URL:**
`ELEVENLABS_API_KEY` in `nomos-agent/.env` setzen. Das Backend mintet beim
Anruf automatisch eine Signed URL (`GET /api/signed-url`). Nichts weiter zu tun.

### 2. Dynamic-Variable-Defaults setzen (einmalig)
ElevenLabs → Agent → **Dynamic variables**: für `lieferstelle`, `malo`,
`anmeldungsdatum`, `lieferbeginn`, `fall_hinweis` je einen Default eintragen
(sonst bricht der Agent ab, falls mal kein Wert kommt). Die Werte pro Anruf
kommen automatisch aus dem gewählten Fall (`case-briefs.json`).

### 3. Server starten
```bash
cd nomos-agent && source .venv/bin/activate
uvicorn app.main:app --port 8000
```

### 4. Anruf starten
1. **http://localhost:8000** öffnen (localhost = secure context, Mikrofon erlaubt).
2. Oben einen **Fall** wählen (CASE-A/B/C).
3. **„📞 Start a call"** klicken → Browser fragt nach **Mikrofon** → erlauben.
4. Reden. Im Tab **„Live-Transkription"** läuft alles in Echtzeit mit, in
   **„Übersicht"** füllen sich Facts/Actions/Note live.
5. **„⏹ Auflegen"** → E-Mail baut sich, wird „versendet", Pipeline auf 100 %.

### 5. (Empfohlen für die Demo) Gründe LIVE füllen — LLM-Pass an
Ohne LLM füllt sich **live** deterministisch nur, was im Transkript steht:
**MaLo** (aus dem Ziffern-Readback) und **Vorgangsnummer**. `stuck_reason` und
`next_step` sind freier Text — die kommen live nur mit LLM-Pass (sonst erst am
Ende aus der ElevenLabs-Analyse). Für die volle Live-Show:

```bash
# nomos-agent/.env
NOMOS_LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
NOMOS_LLM_MODEL=claude-haiku-4-5-20251001
```
Dann zieht `/api/extract-live` `stuck_reason`/`next_step` live aus dem laufenden
Gespräch — natürlich weiterhin **never fabricate** (kein Beleg → bleibt leer).

---

## Fallback für die Präsentation: Demo ohne Mikrofon
Unter dem Call-Button gibt es **„▶ Demo ohne Mikrofon (simuliert)"**. Das spielt
denselben Live-Ablauf aus einem Fixture ab — als Sicherheitsnetz, falls auf der
Bühne Mikrofon/Netz/Agent zicken. Gleiche Optik, 0→100, nur ohne echtes Voice.

## Troubleshooting
| Symptom | Ursache / Fix |
|---|---|
| „Konnte Anruf nicht starten" | Agent nicht public **oder** `ELEVENLABS_API_KEY` fehlt für Signed URL. |
| „Mikrofon-Zugriff nötig" | Im Browser erlauben; nur über `http://localhost` oder HTTPS möglich. |
| SDK lädt nicht | Internetzugang zu `esm.sh` nötig (lädt `@elevenlabs/client`). |
| Reasons bleiben live leer | Normal ohne LLM-Pass — Schritt 5 aktivieren. |
| Agent redet, aber kein Text | SDK-`onMessage`-Format prüfen (Konsole); wir mappen `source` ai/user. |

## Endpoints (neu)
- `POST /api/extract-live` — Facts/Note/E-Mail/Actions aus Teil-Transkript (no store).
- `GET /api/signed-url` — Signed URL (mit Key) oder `{mode:"public"}` für die SDK-Verbindung.
