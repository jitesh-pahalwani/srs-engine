from abc import ABC, abstractmethod
from typing import Dict, List
from core.models import CardCandidate, MemoryAudit, SourceDocument


class BaseGeneratorAdapter(ABC):
    @abstractmethod
    def generate_cards(
        self,
        documents: List[SourceDocument],
        audit: MemoryAudit,
        persona: str,
        card_mix: Dict[str, float],
        max_cards: int,
    ) -> List[CardCandidate]:
        raise NotImplementedError
