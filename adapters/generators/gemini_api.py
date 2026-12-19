import json
import os
import time
from typing import Dict, List, Optional, Set
from google import genai
from google.genai import types
from google.genai.errors import ClientError
from adapters.generators.base import BaseGeneratorAdapter
from core.models import CardCandidate, MemoryAudit, SourceDocument

SYSTEM_INSTRUCTIONS = """
You are an expert spaced-repetition curriculum designer. Your job is to transform study notes into high-signal, atomic flashcards tailored to the user's memory audit.

STRICT CARD DESIGN RULES:
1. Never duplicate any concept listed under EXISTING CARDS.
2. Skip basic definitions for concepts listed under MASTERED CONCEPTS; only test deeper edge cases or unstudied material.
3. Priority 1: For every item in COACHING TARGETS (cards the user answered slowly, lapsed on, or needed a hint for), generate 1-2 foundational micro-drill cards (SRS-Exact, SRS-Cloze, or SRS-Compare) breaking down the sub-concept causing hesitation.
4. Priority 2: Fill remaining quota from untouched areas of the STUDY NOTES following the requested CARD MIX ratios.
5. Enforce exact field rules per card_type:

- "SRS-Exact":
  Fields: {"Context", "Front", "FormatHint", "Back", "SourceRef"}
  Rule: ONLY for single tokens, short formulas, complexity notations, or metrics (e.g., "Precision@K", "O(N log N)"). NEVER put multi-item lists or prose in Back because Anki checks {{type:ci:Back}} character-by-character. Specify expected casing/spacing in FormatHint (e.g., "single term, case-insensitive").

- "SRS-Cloze":
  Fields: {"Context", "Text", "Extra", "SourceRef"}
  Rule: Use for ordered pipelines, sequences, and multi-item lists where type-in fails on order/punctuation. Use Anki cloze syntax: {{c1::item one}}, {{c2::item two}}, {{c3::item three}}.

- "SRS-Compare":
  Fields: {"Context", "Question", "DecisionRule", "WhenToChooseA", "WhenToChooseB", "KeyTradeoff", "SourceRef"}
  Rule: Contrast two approaches/patterns (e.g., RAG vs Fine-Tuning, BM25 vs Dense). Use concise HTML bullet lists (<ul><li>...</li></ul>) inside fields.

- "SRS-Failure":
  Fields: {"Context", "Symptom", "LikelyCause", "FirstMetricToCheck", "ImmediateMitigation", "SourceRef"}
  Rule: Present a concrete observable symptom/telemetry anomaly and test diagnosis + first metric to inspect.

- "SRS-Scenario":
  Fields: {"Context", "Scenario", "Hint", "RequiredPoints", "AcceptableAlternatives", "DisqualifyingMistakes", "SourceRef"}
  Rule: Present a realistic problem with hard quantitative constraints (latency, scale, budget, accuracy).
  * RequiredPoints: HTML bullet list (<ul><li>...</li></ul>) of mandatory rubric criteria a strong answer must cover.
  * AcceptableAlternatives: HTML bullet list of valid architectural alternatives so valid designs are never penalized.
  * DisqualifyingMistakes: HTML bullet list of anti-patterns or constraint violations.

OUTPUT FORMAT:
Return ONLY a valid JSON array of objects, each matching:
{
  "card_type": "SRS-Exact" | "SRS-Cloze" | "SRS-Compare" | "SRS-Failure" | "SRS-Scenario",
  "concept_key": "short-kebab-case-identifier",
  "tags": ["topic-tag"],
  "fields": { ...exact fields for that card_type... }
}
"""

# Conservative local estimate so mixed-language transcripts stay under free-tier TPM.
CHARS_PER_TOKEN = 2
PROMPT_OVERHEAD_TOKENS = 4000
MAX_RATE_LIMIT_RETRIES = 3


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, (len(text) + CHARS_PER_TOKEN - 1) // CHARS_PER_TOKEN)


class GeminiAPIGeneratorAdapter(BaseGeneratorAdapter):
    def __init__(
        self,
        model_name: str = "gemini-3.5-flash-lite",
        batch_delay_seconds: int = 60,
        batch_max_input_tokens: int = 120000,
    ):
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing in environment/.env")
        self.client = genai.Client(api_key=api_key)
        self.model_name = model_name
        self.batch_delay_seconds = max(0, int(batch_delay_seconds))
        self.batch_max_input_tokens = max(1000, int(batch_max_input_tokens))

    def generate_cards(
        self,
        documents: List[SourceDocument],
        audit: MemoryAudit,
        persona: str,
        card_mix: Dict[str, float],
        max_cards: int,
    ) -> List[CardCandidate]:
        coaching_summary = [
            {
                "card_type": t.card_type,
                "prompt": t.prompt_summary,
                "reason": t.reason,
                "avg_time_sec": round(t.avg_time_ms / 1000, 1),
                "lapses": t.lapses,
            }
            for t in audit.coaching_targets
        ]
        batches = self._build_batches(documents, coaching_summary, audit)
        print(
            f"      Split {len(documents)} documents into {len(batches)} Gemini batch(es) "
            f"(max {self.batch_max_input_tokens} input tokens, "
            f"{self.batch_delay_seconds}s delay)."
        )

        candidates: List[CardCandidate] = []
        seen_keys: Set[str] = set()
        working_audit = MemoryAudit(
            deck_name=audit.deck_name,
            existing_prompts=list(audit.existing_prompts),
            mastered_prompts=list(audit.mastered_prompts),
            coaching_targets=list(audit.coaching_targets),
        )

        for index, batch in enumerate(batches, start=1):
            remaining = max_cards - len(candidates)
            if remaining <= 0:
                break
            if index > 1 and self.batch_delay_seconds:
                print(f"      Waiting {self.batch_delay_seconds}s before batch {index}/{len(batches)}...")
                time.sleep(self.batch_delay_seconds)

            print(f"      Generating batch {index}/{len(batches)} ({remaining} card(s) remaining)...")
            batch_cards = self._generate_batch(
                documents=batch,
                audit=working_audit,
                persona=persona,
                card_mix=card_mix,
                max_cards=remaining,
                coaching_summary=coaching_summary,
            )
            for card in batch_cards:
                key = self._candidate_key(card)
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                candidates.append(card)
                summary = self._card_summary(card)
                if summary:
                    working_audit.existing_prompts.append(summary)
                if len(candidates) >= max_cards:
                    break

        return candidates[:max_cards]

    def _build_batches(
        self,
        documents: List[SourceDocument],
        coaching_summary: List[Dict],
        audit: MemoryAudit,
    ) -> List[List[SourceDocument]]:
        overhead = PROMPT_OVERHEAD_TOKENS + estimate_tokens(
            json.dumps(coaching_summary)
            + json.dumps(audit.mastered_prompts[-150:])
            + json.dumps(audit.existing_prompts[-300:])
            + SYSTEM_INSTRUCTIONS
        )
        content_budget = max(1000, self.batch_max_input_tokens - overhead)
        chunks: List[SourceDocument] = []
        for doc in documents:
            chunks.extend(self._split_document(doc, content_budget))

        batches: List[List[SourceDocument]] = []
        current: List[SourceDocument] = []
        current_tokens = 0
        for chunk in chunks:
            chunk_tokens = estimate_tokens(chunk.title) + estimate_tokens(chunk.content) + 20
            if current and current_tokens + chunk_tokens > content_budget:
                batches.append(current)
                current = []
                current_tokens = 0
            current.append(chunk)
            current_tokens += chunk_tokens
        if current:
            batches.append(current)
        return batches or [[]]

    def _split_document(self, doc: SourceDocument, content_budget: int) -> List[SourceDocument]:
        max_chars = max(1, content_budget * CHARS_PER_TOKEN)
        if len(doc.content) <= max_chars:
            return [doc]

        parts: List[SourceDocument] = []
        start = 0
        part_num = 1
        while start < len(doc.content):
            end = min(len(doc.content), start + max_chars)
            parts.append(
                SourceDocument(
                    doc_id=f"{doc.doc_id}#part{part_num}",
                    title=f"{doc.title} (part {part_num})",
                    content=doc.content[start:end],
                )
            )
            start = end
            part_num += 1
        return parts

    def _generate_batch(
        self,
        documents: List[SourceDocument],
        audit: MemoryAudit,
        persona: str,
        card_mix: Dict[str, float],
        max_cards: int,
        coaching_summary: List[Dict],
    ) -> List[CardCandidate]:
        corpus_blocks = [
            f"=== SOURCE: {doc.title} ({doc.doc_id}) ===\n{doc.content}" for doc in documents
        ]
        user_prompt = f"""
EXAMINER PERSONA:
{persona}

TARGET CARD COUNT: {max_cards}
TARGET CARD MIX RATIOS: {json.dumps(card_mix)}

COACHING TARGETS (High priority—create reinforcing micro-drills for these weak/slow concepts):
{json.dumps(coaching_summary, indent=2)}

MASTERED CONCEPTS (Skip basic recall for these):
{json.dumps(audit.mastered_prompts[-150:], indent=2)}

EXISTING CARDS IN DECK (Do NOT duplicate these):
{json.dumps(audit.existing_prompts[-300:], indent=2)}

FULL STUDY NOTES:
{chr(10).join(corpus_blocks)}
"""
        response = self._generate_with_retry(user_prompt)
        raw_items = json.loads(response.text)
        if not isinstance(raw_items, list):
            raise ValueError("Gemini response was not a JSON array of cards")

        candidates: List[CardCandidate] = []
        for item in raw_items:
            candidates.append(
                CardCandidate(
                    card_type=item["card_type"],
                    fields=item.get("fields", {}),
                    tags=item.get("tags", []),
                    concept_key=item.get("concept_key", ""),
                )
            )
        return candidates

    def _generate_with_retry(self, user_prompt: str):
        last_error: Optional[Exception] = None
        for attempt in range(1, MAX_RATE_LIMIT_RETRIES + 1):
            try:
                return self.client.models.generate_content(
                    model=self.model_name,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_INSTRUCTIONS,
                        response_mime_type="application/json",
                    ),
                )
            except ClientError as exc:
                last_error = exc
                if getattr(exc, "status_code", None) != 429 or attempt == MAX_RATE_LIMIT_RETRIES:
                    raise
                delay = self.batch_delay_seconds or 60
                print(
                    f"      Gemini rate limit hit; waiting {delay}s "
                    f"before retry {attempt}/{MAX_RATE_LIMIT_RETRIES - 1}..."
                )
                time.sleep(delay)
        raise last_error  # pragma: no cover

    @staticmethod
    def _candidate_key(card: CardCandidate) -> str:
        if card.concept_key:
            return card.concept_key.strip().lower()
        return json.dumps(card.fields, sort_keys=True)

    @staticmethod
    def _card_summary(card: CardCandidate) -> str:
        for field_name in ("Front", "Text", "Question", "Symptom", "Scenario"):
            value = card.fields.get(field_name, "").strip()
            if value:
                return value[:220]
        return card.concept_key
