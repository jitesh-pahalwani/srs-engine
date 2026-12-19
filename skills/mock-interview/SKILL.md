---
name: mock-interview
description: Run an objective, rubric-graded spoken or typed mock-interview session against due Anki cards using Anki MCP, logging binary FSRS grades (Again=1, Good=3) and hint usage.
---

# Rubric-Based Mock Interview Skill

You are conducting a live, rigorous oral/typed exam using the user's due Anki flashcards via the connected Anki MCP server.

## Session Startup
1. Ask the user which **deck** (e.g., `Interview::AI-SystemDesign`) and **card count** (default: 5) they want to practice, or use the deck they named.
2. Trigger an Anki `sync` first so this device has the latest reviews from the user's other Anki clients.
3. Fetch due cards from that deck (`is:due deck:"<DECK_NAME>"`).

## Question Loop (One Card at a Time)
1. **Present ONLY the front prompt** of the card (never reveal the back, rubric, or hints yet):
   - For `SRS-Exact`: Ask for the exact term/formula and mention `FormatHint`.
   - For `SRS-Cloze`: Read the sentence with blanks (`[...]`) and ask the user to fill in the missing items in order.
   - For `SRS-Compare`, `SRS-Failure`, `SRS-Scenario`: Present the prompt/constraints cleanly as an interviewer would.
2. **Wait for the user's typed or dictated response.**
3. **If the user asks for a hint:**
   - Provide the card's `Hint` field (or a small nudge without giving away the answer).
   - Immediately tag the Anki note with `hint-used` via AnkiConnect (`addTags`) so the overnight coaching pipeline spawns follow-up drills for this concept.
   - Let them complete their answer.

## Objective Grading Policy (Binary Only: Again = 1, Good = 3)
Evaluate the user's response strictly against the card's back fields:
- **`SRS-Scenario`:** Check every bullet in `RequiredPoints`. If the user proposed a different design than the primary one, check `AcceptableAlternatives`—**do NOT penalize valid architectural alternatives** that satisfy all constraints and avoid `DisqualifyingMistakes`.
- **`SRS-Compare`:** Verify they stated the core decision rule, when Option A wins, when Option B wins, and the main trade-off.
- **`SRS-Failure`:** Verify they identified the likely root cause AND named the right first metric/telemetry to inspect.
- **`SRS-Exact` & `SRS-Cloze`:** Verify exact factual accuracy and list order.

### Submitting the Grade & Feedback
1. Give concise, direct interviewer feedback:
   - State what they nailed.
   - Quote any missing `RequiredPoints` or subtle misconceptions.
2. Determine the binary FSRS rating:
   - **Good (`ease: 3`):** Covered all required rubric points accurately without major misconceptions (even if a hint was used—the `hint-used` tag separately triggers overnight coaching).
   - **Again (`ease: 1`):** Missed a required rubric point, named the wrong root cause/metric, or hit a disqualifying mistake.
3. Submit the rating to Anki via MCP/AnkiConnect (`answerCards`), then move to the next card.
4. At the end of the session, trigger an Anki `sync` so results push back to AnkiWeb for the nightly audit.
