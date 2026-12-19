import os
from typing import Any, Dict
from core.anki_client import AnkiClient
from adapters.sources.notebooklm import NotebookLMSourceAdapter
from adapters.sources.markdown_dir import MarkdownDirSourceAdapter
from adapters.generators.gemini_api import GeminiAPIGeneratorAdapter


SOURCE_REGISTRY = {
    "notebooklm": NotebookLMSourceAdapter,
    "markdown_dir": MarkdownDirSourceAdapter,
}


def run_pipeline(config: Dict[str, Any]) -> None:
    anki = AnkiClient()
    print("[1/5] Syncing AnkiDesktop <- AnkiWeb to pull latest mobile & laptop reviews...")
    anki.sync()

    print("[2/5] Ensuring 5 specialized SRS note types exist...")
    anki.ensure_note_types()

    model_name = config.get("gemini_model", "gemini-3.5-flash-lite")
    generator = GeminiAPIGeneratorAdapter(
        model_name=model_name,
        batch_delay_seconds=int(config.get("batch_delay_seconds", 60)),
        batch_max_input_tokens=int(config.get("batch_max_input_tokens", 120000)),
    )

    latency_thresholds = config.get("latency_thresholds_ms", {})
    leech_threshold = int(os.getenv("LEECH_LAPSE_THRESHOLD", "3"))
    max_cards = int(os.getenv("NEW_CARDS_PER_RUN", "10"))

    for subj in config.get("subjects", []):
        if not subj.get("enabled", True):
            continue

        name = subj["name"]
        deck = subj["anki_deck"]
        source_type = subj["source_type"]
        source_id = subj["source_id"]
        max_sec = int(subj.get("max_answer_seconds", 180))

        print(f"\n--- Processing Subject: {name} -> Deck: {deck} ---")
        anki.ensure_deck_and_preset(deck, max_answer_seconds=max_sec)

        print(f"[3/5] Auditing review latencies, lapses, and hint-used flags in '{deck}'...")
        audit = anki.audit_deck(
            deck_name=deck,
            latency_thresholds_ms=latency_thresholds,
            leech_threshold=leech_threshold,
        )
        print(
            f"      Existing: {len(audit.existing_prompts)} | "
            f"Mastered: {len(audit.mastered_prompts)} | "
            f"Coaching targets: {len(audit.coaching_targets)}"
        )

        source_cls = SOURCE_REGISTRY.get(source_type)
        if not source_cls:
            raise ValueError(f"Unsupported source_type: {source_type}")

        print(f"[4/5] Fetching full study content via '{source_type}'...")
        docs = source_cls().fetch_documents(source_id)
        if not docs:
            print(f"      No documents found for '{name}'. Skipping.")
            continue

        print(f"[5/5] Generating up to {max_cards} calibrated cards via {model_name}...")
        candidates = generator.generate_cards(
            documents=docs,
            audit=audit,
            persona=subj.get("persona", "Rigorous technical interviewer"),
            card_mix=subj.get("card_mix", {}),
            max_cards=max_cards,
        )
        added = anki.add_cards(deck, candidates)
        print(f"      Added {added}/{len(candidates)} new cards to '{deck}'.")

    print("\n[Done] Pushing updated decks & FSRS state -> AnkiWeb...")
    anki.sync()
