"""Quick offline checks for the close-the-loop pipeline (no server needed).

Run:  python test_pipeline.py
"""
import json
from pathlib import Path

from app.pipeline import process_call
from app.schema import WebhookPayload

FIXTURES = json.loads((Path(__file__).parent / "fixtures.json").read_text(encoding="utf-8"))


def run(case):
    payload = WebhookPayload.model_validate(FIXTURES[case]["payload"])
    rec = process_call(payload)
    f = rec.facts
    print(f"\n=== {case}: {FIXTURES[case]['label']} ===")
    print(f"  malo_id          : {f.malo_id}")
    print(f"  stuck_reason     : {f.stuck_reason}")
    print(f"  next_step        : {f.next_step}")
    print(f"  ticket_number    : {f.ticket_number}")
    print(f"  needs_human      : {f.needs_human}")
    print(f"  confidence       : {f.analysis_confidence}")
    print(f"  source           : {f.source}")
    if f.grounding_notes:
        print("  grounding_notes  :")
        for n in f.grounding_notes:
            print(f"     - {n}")
    print(f"  NOTE             : {rec.note}")
    print("  ACTIONS          :")
    for a in rec.actions:
        print(f"     [{a.status}] {a.type} -> {a.detail}")
    return rec


def assert_eq(label, got, want):
    ok = got == want
    print(f"  {'PASS' if ok else 'FAIL'}: {label} (got={got!r}, want={want!r})")
    assert ok, f"{label}: got {got!r}, want {want!r}"


if __name__ == "__main__":
    a = run("CASE-A")
    b = run("CASE-B")
    c = run("CASE-C")
    g = run("CASE-GAP")

    print("\n--- Assertions ---")
    # CASE-A: clean MaLo, real reason, resolved-ish but customer step -> email agent
    assert_eq("A malo", a.facts.malo_id, "50312478901")
    assert_eq("A email-agent fired",
              any(x.type == "start_email_agent" and x.status == "fired" for x in a.actions), True)

    # CASE-C curveball: agent corrected from 10-digit to final 11-digit -> last value wins
    assert_eq("C malo (corrected)", c.facts.malo_id, "88765432103")

    # CASE-GAP: clerk gave no diagnosis -> needs_human, malo null (never fabricated)
    assert_eq("GAP malo is null", g.facts.malo_id, None)
    assert_eq("GAP needs_human", g.facts.needs_human, True)
    assert_eq("GAP human flagged",
              any(x.type == "flag_human_review" for x in g.actions), True)

    print("\nAll assertions passed ✅")
