"""
PDF Task Extractor using Claude API.
Parses PDF content and uses Claude to identify actionable tasks.
"""

import anthropic
import pdfplumber
import json
from pathlib import Path


def extract_text_from_pdf(pdf_path: str) -> str:
    """Extract all text from a PDF file."""
    text_parts = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages, 1):
            page_text = page.extract_text()
            if page_text:
                text_parts.append(f"--- Page {i} ---\n{page_text}")
    return "\n\n".join(text_parts)


def extract_tasks_with_claude(pdf_text: str, filename: str) -> list[dict]:
    """
    Use Claude to extract actionable tasks from PDF text.
    Returns a list of task dicts with name, description, and optional due_date/labels.
    """
    client = anthropic.Anthropic()

    prompt = f"""You are a task extraction assistant. Analyze the following document content from "{filename}" and extract all actionable tasks, action items, to-dos, or work items.

For each task found, return a JSON array where each item has:
- "name": short task title (max 100 chars)
- "description": detailed description or context (can be empty string if none)
- "due_date": ISO date string (YYYY-MM-DD) if a deadline is mentioned, otherwise null
- "labels": array of relevant label strings (e.g., ["urgent", "bug", "feature"]), empty array if none

Only return the JSON array, no other text.

Document content:
{pdf_text}"""

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )

    response_text = message.content[0].text.strip()

    # Strip markdown code blocks if present
    if response_text.startswith("```"):
        lines = response_text.split("\n")
        response_text = "\n".join(lines[1:-1])

    tasks = json.loads(response_text)
    return tasks
