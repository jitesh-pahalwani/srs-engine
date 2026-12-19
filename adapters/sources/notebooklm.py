import json
import os
import subprocess
from typing import Any, List, Optional
from adapters.sources.base import BaseSourceAdapter
from core.models import SourceDocument


class NotebookLMSourceAdapter(BaseSourceAdapter):
    def __init__(self, cli_bin: Optional[str] = None):
        self.cli_bin = cli_bin or os.getenv("NOTEBOOKLM_CLI_BIN", "nlm")

    def _run_cli(self, args: List[str]) -> str:
        cmd = [self.cli_bin] + args
        proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return proc.stdout.strip()

    @staticmethod
    def _as_list(payload: Any, key: str) -> List[Any]:
        if isinstance(payload, list):
            return payload
        if isinstance(payload, dict):
            value = payload.get(key, [])
            return value if isinstance(value, list) else []
        return []

    def _source_content(self, source_id: str) -> str:
        raw = self._run_cli(["source", "get", source_id, "--json"])
        if not raw:
            return ""
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            return raw
        if isinstance(payload, dict):
            return str(payload.get("content") or "")
        return raw

    def fetch_documents(self, source_id: str) -> List[SourceDocument]:
        """
        Fetches all sources and notes inside a NotebookLM notebook using `nlm`.
        """
        docs: List[SourceDocument] = list()

        # 1. List sources in the notebook
        raw_sources = self._run_cli(["source", "list", source_id, "--json"])
        sources = self._as_list(json.loads(raw_sources) if raw_sources else list(), "sources")

        for src in sources:
            if not isinstance(src, dict):
                continue
            sid = src.get("id") or src.get("source_id")
            title = src.get("title", f"Source-{sid}")
            if not sid:
                continue
            content = self._source_content(str(sid))
            if content:
                docs.append(SourceDocument(doc_id=str(sid), title=title, content=content))

        # 2. Pull saved study notes inside the notebook if available
        try:
            raw_notes = self._run_cli(["note", "list", source_id, "--json"])
            notes = self._as_list(json.loads(raw_notes) if raw_notes else list(), "notes")
            for n in notes:
                if not isinstance(n, dict):
                    continue
                nid = n.get("id", "note")
                title = n.get("title", "Notebook Note")
                body = n.get("content") or n.get("text", "")
                if body:
                    docs.append(SourceDocument(doc_id=f"note-{nid}", title=title, content=body))
        except Exception:
            pass

        return docs
