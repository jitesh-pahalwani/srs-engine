from pathlib import Path
from typing import List
from adapters.sources.base import BaseSourceAdapter
from core.models import SourceDocument


class MarkdownDirSourceAdapter(BaseSourceAdapter):
    def fetch_documents(self, source_id: str) -> List[SourceDocument]:
        root = Path(source_id).expanduser().resolve()
        if not root.exists():
            raise FileNotFoundError(f"Markdown directory not found: {root}")

        docs: List[SourceDocument] = list()
        for md_file in sorted(root.rglob("*.md")):
            text = md_file.read_text(encoding="utf-8").strip()
            if text:
                docs.append(
                    SourceDocument(
                        doc_id=str(md_file.relative_to(root)),
                        title=md_file.stem,
                        content=text,
                    )
                )
        return docs
