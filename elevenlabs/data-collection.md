# ElevenLabs Data Collection — Extraktionsfelder

> In ElevenLabs einfügen unter: **Agent → Analysis → Data collection**.
> Lege **exakt** diese vier Felder mit **genau diesen Namen** an — mein Backend
> liest `analysis.data_collection_results.<name>.value`. Andere Namen ⇒ das Feld
> kommt als `null` an.
>
> Goldene Regel für jedes Feld: **Nichts erfinden. Wenn die Information nicht
> eindeutig im Gespräch genannt wurde, gib `null` zurück.** Das Backend verlässt
> sich darauf und markiert fehlende Infos als `needs_human`.

---

### 1. `malo_id`
- **Type:** `String`
- **Prompt:**
  > Die 11-stellige Marktlokations-ID (MaLo), die im Gespräch final bestätigt
  > wurde. Falls die Nummer im Verlauf korrigiert wurde, gib die **zuletzt
  > bestätigte** Version zurück. Nur Ziffern, keine Leerzeichen. Wenn keine
  > vollständige, bestätigte 11-stellige Nummer genannt wurde, gib `null` zurück.

### 2. `stuck_reason`
- **Type:** `String`
- **Prompt:**
  > Die konkrete Ursache, warum die Registrierung hängt — in einem kurzen
  > deutschen Satz, so wie der Sachbearbeiter sie genannt hat (z. B.
  > „Baustromzähler Mitte Mai ausgebaut, Marktlokation stillgelegt" oder
  > „Vorgang in manueller Klärung wegen unklarem Zählertyp"). Gib **nicht** nur
  > einen Status oder eine Ticketnummer zurück. Wenn der Sachbearbeiter keine
  > echte Ursache genannt hat, gib `null` zurück.

### 3. `next_step`
- **Type:** `String`
- **Prompt:**
  > Der konkrete nächste Schritt, der vereinbart wurde, in einem kurzen
  > deutschen Satz (z. B. „neue Anlage mit Kunde klären und neu anmelden" oder
  > „Zählertyp bestätigen und an Netzbetreiber liefern"). Wenn kein klarer
  > nächster Schritt besprochen wurde, gib `null` zurück.

### 4. `ticket_number`
- **Type:** `String`
- **Prompt:**
  > Die Vorgangs- oder Ticketnummer, falls der Sachbearbeiter eine genannt hat,
  > genau wie zurückgelesen und bestätigt (z. B. „V2026-08815"). Wenn keine
  > Nummer genannt wurde, gib `null` zurück — niemals eine erfinden.

---

## Optional, aber empfohlen: Evaluation Criteria
Unter **Analysis → Evaluation criteria** kannst du zusätzlich ein Kriterium
anlegen, das die Demo-Story „never fabricate" sichtbar macht:

- **Name:** `disclosed_ai`
  **Prompt:** „Hat der Agent sich zu Beginn als künstliche Intelligenz zu
  erkennen gegeben? success = ja."
- **Name:** `readback_done`
  **Prompt:** „Hat der Agent mindestens eine Nummer Ziffer für Ziffer
  zurückgelesen und bestätigen lassen? success = ja."
