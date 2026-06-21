# ElevenLabs Agent-Konfiguration (Nomos)

Paste-fertige Bausteine für den ElevenLabs Conversational-AI-Agenten
(`agent_7601kvk3wsbjes3b5572rh23pgt4`). Jede Datei gehört an genau eine Stelle
im ElevenLabs Dashboard:

| Datei | ElevenLabs-Stelle |
|---|---|
| `system-prompt.md` | Agent → Agent → **System prompt** |
| `first-message.txt` | Agent → Agent → **First message** |
| `data-collection.md` | Agent → Analysis → **Data collection** (4 Felder) |
| `case-briefs.json` | Synthetische Falldaten → als **Dynamic Variables** in den Anruf |
| `first-message-variants.md` | 3 Opener zur Auswahl (warm, KI-Offenlegung drin) |

## Synthetische Falldaten (Dynamic Variables)
Der Agent geht mit erfundenen Falldaten ins Gespräch — **nie echte Userdaten**.
System Prompt und First Message nutzen diese Platzhalter:
`{{lieferstelle}}` · `{{malo}}` · `{{anmeldungsdatum}}` · `{{lieferbeginn}}` · `{{fall_hinweis}}`

Sie kommen aus `case-briefs.json` und werden **beim Anruf** übergeben — zwei Wege:
- **Browser-Demo:** Im Dashboard (`/`) den **Live-Fall** im Dropdown wählen → das
  Widget wird automatisch mit den passenden Variablen eingehängt. Nichts zu tun.
- **Echtes Telefon / Snippet:** `python scripts/start_call.py snippet CASE-A`
  (Widget-Code) oder `python scripts/start_call.py call CASE-A +49…` (Outbound-Call
  über ElevenLabs+Twilio, sobald Telefonie live ist).

> **Wichtig in ElevenLabs:** Unter Agent → **Dynamic variables** für jede der fünf
> Variablen einen **Default** setzen (z. B. `malo` → „liegt mir gerade nicht vor"),
> sonst bricht der Agent ab, wenn mal kein Wert übergeben wird.

## Reihenfolge zum Scharfschalten
1. **First message** + **System prompt** einfügen (KI-Offenlegung steht ganz vorne).
2. **Stimme** wählen: warme, natürliche deutsche Stimme (nicht robotisch).
3. **Tools** aktivieren: `send_dtmf` (Tastendruck im IVR) + `end_call`.
4. **Data collection**: die 4 Felder `malo_id`, `stuck_reason`, `next_step`,
   `ticket_number` mit den Prompts aus `data-collection.md` anlegen
   — **exakt diese Namen**, sonst kommen sie im Backend als `null` an.
5. **Post-call webhook** auf `https://<dein-tunnel>/finalize` setzen
   (siehe Haupt-`../README.md`).
6. Agent auf **Public** stellen, falls das Dashboard-Widget genutzt wird.

## Vertrags-Punkt zwischen Agent und Backend
Der Agent extrahiert genau die vier Felder, die der Close-the-Loop-Backend
erwartet. Selbst wenn ElevenLabs ein Feld nicht füllt, rekonstruiert der
deterministische Extractor die `malo_id` aus dem Ziffern-Readback im
Transkript — die Demo bricht also nicht, wenn die Auto-Extraktion mal patzt.
