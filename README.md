# 🧠 Closed-Loop Spaced Repetition System Engine (NotebookLM / Notes → AI Quality Filter → Anki FSRS)

An open-source, pluggable spaced-repetition pipeline that turns your study notes into **interview-grade, rubric-evaluated flashcards** in Anki—and continuously adapts future cards based on what you actually forget, hesitate on, or need hints for.

Built to run **100% hands-off** on a schedule at **$0/month** (using Google AI Studio's free Gemini API tier and Anki's free FSRS + AnkiWeb sync).

---

## Why This Exists (vs. Just Gemini Notebook or Just Anki)

| Capability | Just Gemini Notebook (NotebookLM) | Just Anki | **This Closed-Loop SRS Engine** |
| :--- | :--- | :--- | :--- |
| **Spaced Repetition Engine** | ❌ Basic "Got it / Missed it" + manual reminders | ✅ Gold-standard **FSRS** scheduling | ✅ **True FSRS** scheduling synced across Desktop, Android, & iOS |
| **Card Generation** | ⚠️ Manual click per source; generic Q&As | ❌ Manual card writing (slow) | ✅ **Automated full-corpus generation** on a schedule |
| **Card Shapes** | ⚠️ Single Q&A format | ⚠️ Manual template setup | ✅ **5 cognitive card shapes** (Exact, Cloze, Compare, Failure Triage, Constrained Scenarios) |
| **Memory Awareness** | ❌ Blind to what you already know or keep failing | ⚠️ Schedules reviews, but never rewrites weak cards | ✅ **Audits lapses, hints, and response latency** to spawn targeted micro-drills |
| **Objective Grading** | ❌ Self-reported | ⚠️ Self-reported flip (prone to *illusion of competence*) | ✅ **Rubric-based grading**, case-insensitive type-in (`{{type:ci:Back}}`), & **AI Voice/Chat Mock Interviews** |

---

## Major Selling Points

### 1. Five Specialized Card Shapes (Beyond Basic Q&A)
Real mastery—especially for technical interviews, system design, trading, or complex subjects—requires testing knowledge from multiple angles:
* **`SRS-Exact`:** Case-insensitive type-in recall (`{{type:ci:Back}}`) for single tokens, metrics, and formulas.
* **`SRS-Cloze`:** Ordered cloze deletions (`{{c1::...}}`) for multi-step pipelines and lists where exact punctuation shouldn't cause false failures.
* **`SRS-Compare`:** Structured trade-off matrices (*Decision Rule*, *When Option A Wins*, *When Option B Wins*, *Core Trade-off*).
* **`SRS-Failure`:** Symptom-to-root-cause triage cards (*Observable Symptom* → *Likely Cause*, *First Metric to Check*, *Immediate Mitigation*).
* **`SRS-Scenario`:** Open-ended architecture/constraint problems graded against **Required Rubric Points** and **Acceptable Alternatives** (so valid alternative designs are never penalized).

### 2. Memory-Aware Feedback Loop (Latency + Lapses + Hints)
Every run queries your Anki review history via **AnkiConnect** before generating new cards:
* **Skips Mastered Material:** Concepts with high FSRS intervals and zero lapses aren't regenerated.
* **Calibrated Speed Coaching:** Tracks response times per card type (e.g., `>15s` for exact terms vs. `>120s` for complex scenarios) and `hint-used` tags. Slow or high-lapse cards automatically trigger foundational micro-drills targeting your exact bottleneck.
* **Binary Grading Policy (`Again` vs. `Good`):** Eliminates the ambiguity of "Hard/Easy" self-rating.

### 3. Voice & Typed Mock-Interview Skill (`SKILL.md`)
Includes a portable **Agent Skill** (`skills/mock-interview/SKILL.md`) compatible with **Gemini CLI, Claude Code, and Codex** via Anki MCP. Speak or type your answers in plain English, get graded against the card's structured rubric, and automatically sync `Again`/`Good` ratings back to FSRS.

### 4. Multi-Device Sync Architecture
* **Always-On Hub (Desktop / Mac mini / Linux):** Runs the scheduled script + Anki Desktop + AnkiConnect.
* **Laptop (Mock-Interview Station):** Pulls due cards via AnkiWeb for live AI-graded voice/chat practice.
* **Mobile (AnkiDroid / AnkiMobile):** Full offline study, `{{type:ci:Back}}` drills, and response-time logging synced back to your hub.

### 5. Pluggable & Subject-Isolated
* **1 Subject = 1 Isolated Deck:** Study *AI System Design*, *Intraday Trading*, and *English Literature* simultaneously—each with its own FSRS parameters, examiner persona, and card-type ratios.
* **Swap Sources Easily:** Ships with **Gemini Notebook (`notebooklm-mcp-cli`)** and **Local Markdown/Obsidian** adapters, with a clean `BaseSourceAdapter` interface to add Notion, Google Docs, or PDFs.

---

## Architecture

```text
[Study Notes: NotebookLM / Markdown]
                 │
                 ▼
  ┌──────────────────────────────┐      ┌─────────────────────────────────┐
  │   Scheduled Python Pipeline  │◄────►│  Anki Desktop + AnkiConnect     │
  │  (Audit -> Generate -> Push) │      │  (5 Note Types + FSRS + Logs)   │
  └──────────────┬───────────────┘      └────────────────┬────────────────┘
                 │                                       │
                 ▼                                       ▼
      [Gemini API (Free Tier)]                   [AnkiWeb Cloud Sync]
  (Rubrics, Deduplication, Drills)                       │
                                           ┌─────────────┴─────────────┐
                                           ▼                           ▼
                                 [AnkiDroid / Mobile]      [AI Mock Interview]
                                 (On-the-go Reviews)      (Gemini CLI / Claude)
```

Large notebooks are split into Gemini batches so free-tier token limits are respected. The pause between batches is configurable in `config.yaml` via `batch_delay_seconds`.

---

## Quick Start

### Prerequisites
1. **Python 3.11+**
2. **[Anki Desktop](https://apps.ankiweb.net)** with **FSRS enabled** (*Deck Options → FSRS → Enable FSRS*) and a free **AnkiWeb** account.
3. **[AnkiConnect](https://ankiweb.net/shared/info/2055492159)** add-on installed in Anki (`Tools → Add-ons → Get Add-ons` → code `2055492159`).
4. A free **[Google AI Studio API Key](https://aistudio.google.com/apikey)**.
5. *(Optional, for Gemini Notebook)* Authenticate the bundled NotebookLM CLI after install: `nlm login`.

### Installation

```bash
git clone https://github.com/jitesh-pahalwani/srs-engine.git
cd srs-engine

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
cp config.yaml.example config.yaml
```

### Configuration
1. **Add your API key in `.env`:**
   ```env
   GEMINI_API_KEY=your_google_ai_studio_key
   ANKI_CONNECT_URL=http://localhost:8765
   NOTEBOOKLM_CLI_BIN=nlm
   ```
   If you run the pipeline from cron, set `NOTEBOOKLM_CLI_BIN` to the absolute path of `.venv/bin/nlm`.
2. **Configure your notebooks/folders in `config.yaml`:**
   ```yaml
   subjects:
     - name: "AI & System Design"
       enabled: true
       source_type: "notebooklm"       # or "markdown_dir"
       source_id: "your_notebook_id"
       anki_deck: "Interview::AI-SystemDesign"
       persona: "Staff Software Engineer conducting a rigorous technical interview"
   ```
   `.env` and `config.yaml` are gitignored. Commit only the `.example` files.
3. **Run manually to verify (keep Anki Desktop open):**
   ```bash
   python run_pipeline.py
   ```
4. **Schedule overnight runs via `cron`:**
   ```bash
   0 2 * * * cd /path/to/srs-engine && /path/to/srs-engine/.venv/bin/python run_pipeline.py >> /tmp/srs-engine.log 2>&1
   ```

---

## Using the AI Mock-Interview Skill
Copy `skills/mock-interview/SKILL.md` into your CLI agent's global skills folder (e.g., `~/.gemini/skills/mock-interview/` or `~/.claude/skills/mock-interview/`), connect an **Anki MCP server**, and prompt:
> *"Run a 5-card mock interview on my `Interview::AI-SystemDesign` deck."*

---

## Contributing
PRs are welcome—especially new `SourceAdapter` plugins (Notion, Google Drive, Readwise, PDFs) and `GeneratorAdapter` backends (Ollama, Anthropic, OpenAI).

## License
MIT
