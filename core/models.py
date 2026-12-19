from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional

CardType = Literal[
    "SRS-Exact",
    "SRS-Cloze",
    "SRS-Compare",
    "SRS-Failure",
    "SRS-Scenario",
]


@dataclass
class SourceDocument:
    doc_id: str
    title: str
    content: str


@dataclass
class CoachingTarget:
    note_id: int
    card_type: str
    prompt_summary: str
    reason: Literal["slow_recall", "high_lapses", "hint_used"]
    avg_time_ms: int
    lapses: int


@dataclass
class MemoryAudit:
    deck_name: str
    existing_prompts: List[str] = field(default_factory=list)
    mastered_prompts: List[str] = field(default_factory=list)
    coaching_targets: List[CoachingTarget] = field(default_factory=list)


@dataclass
class CardCandidate:
    card_type: CardType
    fields: Dict[str, str]
    tags: List[str] = field(default_factory=list)
    concept_key: str = ""
