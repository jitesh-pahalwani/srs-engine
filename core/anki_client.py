import os
import re
import time
from typing import Any, Dict, List, Optional
import requests
from core.models import CardCandidate, CoachingTarget, MemoryAudit

COMMON_CSS = """
.card {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  font-size: 17px;
  line-height: 1.55;
  color: #1e293b;
  background-color: #f8fafc;
  padding: 20px;
  text-align: left;
}
.nightMode .card {
  color: #e2e8f0;
  background-color: #0f172a;
}
.badge {
  display: inline-block;
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  padding: 2px 8px;
  border-radius: 4px;
  background: #e0e7ff;
  color: #3730a3;
  margin-bottom: 10px;
}
.nightMode .badge { background: #312e81; color: #c7d2fe; }
.section-label {
  font-size: 12px;
  font-weight: 700;
  text-transform: uppercase;
  color: #64748b;
  margin-top: 14px;
  margin-bottom: 4px;
}
.box {
  background: #ffffff;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 12px 14px;
  margin-top: 6px;
}
.nightMode .box { background: #1e293b; border-color: #334155; }
.cloze { font-weight: 700; color: #2563eb; }
.nightMode .cloze { color: #60a5fa; }
input#typeans { font-size: 18px; padding: 8px; border-radius: 6px; width: 100%; }
"""

NOTE_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "SRS-Exact": {
        "fields": ["Context", "Front", "FormatHint", "Back", "SourceRef"],
        "is_cloze": False,
        "templates": [
            {
                "Name": "Exact Recall",
                "Front": """
                <div class="badge">{{Context}} • Exact Recall</div>
                <div>{{Front}}</div>
                {{#FormatHint}}<div class="section-label">Format: {{FormatHint}}</div>{{/FormatHint}}
                <div style="margin-top:12px;">{{type:ci:Back}}</div>
                """,
                "Back": """
                <div class="badge">{{Context}} • Exact Recall</div>
                <div>{{Front}}</div>
                <hr>
                <div>{{type:ci:Back}}</div>
                {{#SourceRef}}<div class="section-label">Source: {{SourceRef}}</div>{{/SourceRef}}
                """,
            }
        ],
    },
    "SRS-Cloze": {
        "fields": ["Context", "Text", "Extra", "SourceRef"],
        "is_cloze": True,
        "templates": [
            {
                "Name": "Cloze List/Pipeline",
                "Front": """
                <div class="badge">{{Context}} • Ordered / Cloze Recall</div>
                <div>{{cloze:Text}}</div>
                """,
                "Back": """
                <div class="badge">{{Context}} • Ordered / Cloze Recall</div>
                <div>{{cloze:Text}}</div>
                {{#Extra}}<div class="box"><div class="section-label">Why This Order / Detail</div>{{Extra}}</div>{{/Extra}}
                {{#SourceRef}}<div class="section-label">Source: {{SourceRef}}</div>{{/SourceRef}}
                """,
            }
        ],
    },
    "SRS-Compare": {
        "fields": [
            "Context",
            "Question",
            "DecisionRule",
            "WhenToChooseA",
            "WhenToChooseB",
            "KeyTradeoff",
            "SourceRef",
        ],
        "is_cloze": False,
        "templates": [
            {
                "Name": "Compare & Choose",
                "Front": """
                <div class="badge">{{Context}} • Compare & Choose</div>
                <div>{{Question}}</div>
                """,
                "Back": """
                {{FrontSide}}
                <hr id="answer">
                <div class="box"><div class="section-label">Decision Rule</div>{{DecisionRule}}</div>
                <div class="box"><div class="section-label">Option A Wins When</div>{{WhenToChooseA}}</div>
                <div class="box"><div class="section-label">Option B Wins When</div>{{WhenToChooseB}}</div>
                <div class="box"><div class="section-label">Core Trade-off</div>{{KeyTradeoff}}</div>
                """,
            }
        ],
    },
    "SRS-Failure": {
        "fields": [
            "Context",
            "Symptom",
            "LikelyCause",
            "FirstMetricToCheck",
            "ImmediateMitigation",
            "SourceRef",
        ],
        "is_cloze": False,
        "templates": [
            {
                "Name": "Failure Mode Triage",
                "Front": """
                <div class="badge">{{Context}} • Failure Mode Triage</div>
                <div>{{Symptom}}</div>
                """,
                "Back": """
                {{FrontSide}}
                <hr id="answer">
                <div class="box"><div class="section-label">Likely Root Cause</div>{{LikelyCause}}</div>
                <div class="box"><div class="section-label">First Metric / Telemetry to Check</div>{{FirstMetricToCheck}}</div>
                <div class="box"><div class="section-label">Immediate Mitigation</div>{{ImmediateMitigation}}</div>
                """,
            }
        ],
    },
    "SRS-Scenario": {
        "fields": [
            "Context",
            "Scenario",
            "Hint",
            "RequiredPoints",
            "AcceptableAlternatives",
            "DisqualifyingMistakes",
            "SourceRef",
        ],
        "is_cloze": False,
        "templates": [
            {
                "Name": "Constrained Scenario Rubric",
                "Front": """
                <div class="badge">{{Context}} • Architecture / Constraint Scenario</div>
                <div>{{Scenario}}</div>
                {{#Hint}}
                <details style="margin-top:14px;">
                  <summary style="cursor:pointer; color:#64748b; font-size:14px;">Need a hint? (Counts as coaching signal)</summary>
                  <div class="box">{{Hint}}</div>
                </details>
                {{/Hint}}
                """,
                "Back": """
                <div class="badge">{{Context}} • Scenario Rubric</div>
                <div>{{Scenario}}</div>
                <hr id="answer">
                <div class="box"><div class="section-label">Required Rubric Points</div>{{RequiredPoints}}</div>
                <div class="box"><div class="section-label">Acceptable Alternatives</div>{{AcceptableAlternatives}}</div>
                {{#DisqualifyingMistakes}}<div class="box"><div class="section-label">Pitfalls / Disqualifiers</div>{{DisqualifyingMistakes}}</div>{{/DisqualifyingMistakes}}
                """,
            }
        ],
    },
}


class AnkiClient:
    def __init__(self, url: Optional[str] = None):
        self.url = url or os.getenv("ANKI_CONNECT_URL", "http://localhost:8765")

    def invoke(self, action: str, **params: Any) -> Any:
        payload = {"action": action, "version": 6, "params": params}
        resp = requests.post(self.url, json=payload, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        if data.get("error"):
            raise RuntimeError(f"AnkiConnect error on '{action}': {data['error']}")
        return data.get("result")

    def sync(self) -> None:
        self.invoke("sync")

    def ensure_note_types(self) -> None:
        existing_models = set(self.invoke("modelNames"))
        for model_name, spec in NOTE_SCHEMAS.items():
            if model_name in existing_models:
                continue
            self.invoke(
                "createModel",
                modelName=model_name,
                inOrderFields=spec["fields"],
                css=COMMON_CSS,
                isCloze=spec["is_cloze"],
                cardTemplates=spec["templates"],
            )

    def ensure_deck_and_preset(self, deck_name: str, max_answer_seconds: int = 180) -> None:
        self.invoke("createDeck", deck=deck_name)
        config = self.invoke("getDeckConfig", deck=deck_name)
        if config and config.get("maxTaken", 60) < max_answer_seconds:
            config["maxTaken"] = max_answer_seconds
            self.invoke("saveDeckConfig", config=config)

    @staticmethod
    def _extract_prompt_summary(note_info: Dict[str, Any]) -> str:
        fields = note_info.get("fields", {})
        for candidate_field in ("Front", "Text", "Question", "Symptom", "Scenario"):
            if candidate_field in fields and fields[candidate_field]["value"]:
                raw = fields[candidate_field]["value"]
                clean = re.sub(r"<[^>]+>", " ", raw)
                clean = re.sub(r"\{\{c\d+::(.*?)(?::.*?)?\}\}", r"\1", clean)
                return " ".join(clean.split())[:220]
        return ""

    def audit_deck(
        self,
        deck_name: str,
        latency_thresholds_ms: Dict[str, int],
        leech_threshold: int = 3,
    ) -> MemoryAudit:
        audit = MemoryAudit(deck_name=deck_name)
        note_ids = self.invoke("findNotes", query=f'deck:"{deck_name}"') or list()
        if not note_ids:
            return audit

        notes_info = self.invoke("notesInfo", notes=note_ids) or list()
        card_ids = self.invoke("findCards", query=f'deck:"{deck_name}"') or list()
        cards_info = self.invoke("cardsInfo", cards=card_ids) or list()
        reviews_map = self.invoke("getReviewsOfCards", cards=card_ids) or dict()

        cards_by_note: Dict[int, List[Dict[str, Any]]] = dict()
        for c in cards_info:
            cards_by_note.setdefault(c["note"], list()).append(c)

        cutoff_ms = int((time.time() - 7 * 86400) * 1000)

        for note in notes_info:
            nid = note["noteId"]
            model_name = note["modelName"]
            tags = set(note.get("tags", list()))
            summary = self._extract_prompt_summary(note)
            if not summary:
                continue

            audit.existing_prompts.append(summary)
            note_cards = cards_by_note.get(nid, list())
            if not note_cards:
                continue

            max_interval = max(c.get("interval", 0) for c in note_cards)
            total_lapses = sum(c.get("lapses", 0) for c in note_cards)
            if max_interval >= 21 and total_lapses == 0 and "hint-used" not in tags:
                audit.mastered_prompts.append(summary)
            recent_good_times: List[int] = list()
            for c in note_cards:
                cid_str = str(c["cardId"])
                for rev in reviews_map.get(cid_str, list()):
                    if rev.get("id", 0) >= cutoff_ms and rev.get("ease") == 3:
                        recent_good_times.append(rev.get("time", 0))
            avg_time = (
                int(sum(recent_good_times) / len(recent_good_times))
                if recent_good_times
                else 0
            )
            threshold = latency_thresholds_ms.get(model_name, 30000)
            reason: Optional[str] = None
            if "hint-used" in tags:
                reason = "hint_used"
            elif total_lapses >= leech_threshold:
                reason = "high_lapses"
            elif recent_good_times and avg_time > threshold:
                reason = "slow_recall"
            if reason:
                audit.coaching_targets.append(
                    CoachingTarget(
                        note_id=nid,
                        card_type=model_name,
                        prompt_summary=summary,
                        reason=reason,  # type: ignore[arg-type]
                        avg_time_ms=avg_time,
                        lapses=total_lapses,
                    )
                )
        return audit

    def add_cards(self, deck_name: str, candidates: List[CardCandidate]) -> int:
        if not candidates:
            return 0
        notes_payload = list()
        for cand in candidates:
            schema = NOTE_SCHEMAS.get(cand.card_type)
            if not schema:
                continue
            fields = {f: cand.fields.get(f, "") for f in schema["fields"]}
            first_field = schema["fields"][0]
            if not fields.get(first_field):
                fields[first_field] = deck_name.split("::")[-1]
            notes_payload.append(
                {
                    "deckName": deck_name,
                    "modelName": cand.card_type,
                    "fields": fields,
                    "options": {
                        "allowDuplicate": False,
                        "duplicateScope": "deck",
                    },
                    "tags": list(set(cand.tags + ["auto-srs", cand.card_type.lower()])),
                }
            )
        results = self.invoke("addNotes", notes=notes_payload) or list()
        added_count = sum(1 for r in results if r is not None)
        return added_count
