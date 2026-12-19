from abc import ABC, abstractmethod
from typing import List
from core.models import SourceDocument


class BaseSourceAdapter(ABC):
    @abstractmethod
    def fetch_documents(self, source_id: str) -> List[SourceDocument]:
        """Fetch the full study corpus for a given source identifier."""
        raise NotImplementedError
