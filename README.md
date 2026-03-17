# PDF to Trello Task Extractor

Automatically extract actionable tasks from any PDF and push them as Trello cards using Claude AI.

## How it works

1. **PDF parsing** – `pdfplumber` extracts all text from the uploaded PDF
2. **Task extraction** – Claude (`claude-sonnet-4-6`) reads the text and identifies every actionable task, preserving title, description, due dates, and labels
3. **Trello push** – Each task becomes a Trello card on the board/list you choose

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
```

Edit `.env` and fill in:

| Variable | Description |
|---|---|
| `ANTHROPIC_API_KEY` | Your Anthropic API key |
| `TRELLO_API_KEY` | Trello API key (from https://trello.com/app-key) |
| `TRELLO_TOKEN` | Trello token (generated from API key page) |
| `TRELLO_BOARD_ID` | Default board ID (optional) |
| `TRELLO_LIST_ID` | Default list ID (optional) |

**Getting Trello credentials:**
1. Visit https://trello.com/app-key to get your API key
2. Click "Token" on the same page and authorize to get your token
3. Board/list IDs can be found in Trello URLs or via the `/boards` endpoint

---

## Usage

### CLI

```bash
# Extract tasks and push to Trello
python main.py report.pdf --board-id <BOARD_ID>

# Choose a specific list
python main.py report.pdf --board-id <BOARD_ID> --list-id <LIST_ID>

# Dry-run: extract only, no Trello push
python main.py report.pdf --dry-run

# Save extracted tasks as JSON
python main.py report.pdf --dry-run --output-json tasks.json
```

### Web interface

```bash
python app.py
# Open http://localhost:5000
```

The web UI lets you upload a PDF, specify board/list IDs, and see extracted tasks before (or after) pushing to Trello.

---

## Project structure

```
.
├── main.py                  # CLI entry point
├── app.py                   # Flask web interface
├── pdf_task_extractor.py    # PDF parsing + Claude task extraction
├── trello_client.py         # Trello REST API client
├── requirements.txt
├── .env.example
└── README.md
```

---

## Example output

Given a PDF containing:

> "Q1 Planning – Action items: 1) Update the dashboard by March 31st. 2) Review the API security audit report. 3) Schedule onboarding for new hires."

Claude extracts:

```json
[
  {
    "name": "Update the dashboard",
    "description": "Q1 Planning action item",
    "due_date": "2026-03-31",
    "labels": ["q1-planning"]
  },
  {
    "name": "Review the API security audit report",
    "description": "Q1 Planning action item",
    "due_date": null,
    "labels": ["security", "review"]
  },
  {
    "name": "Schedule onboarding for new hires",
    "description": "Q1 Planning action item",
    "due_date": null,
    "labels": ["hr"]
  }
]
```

Each item becomes a Trello card with the appropriate labels and due date.
