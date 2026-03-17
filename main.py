"""
CLI entry point: extract tasks from a PDF and push them to Trello.

Usage:
  python main.py <pdf_file> [--board-id BOARD_ID] [--list-id LIST_ID] [--dry-run]

Environment variables (or .env file):
  ANTHROPIC_API_KEY   - Anthropic API key
  TRELLO_API_KEY      - Trello API key
  TRELLO_TOKEN        - Trello token
  TRELLO_BOARD_ID     - Default Trello board ID
  TRELLO_LIST_ID      - Default Trello list ID
"""

import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from pdf_task_extractor import extract_text_from_pdf, extract_tasks_with_claude
from trello_client import TrelloClient


def parse_args():
    parser = argparse.ArgumentParser(
        description="Extract tasks from a PDF and add them to Trello."
    )
    parser.add_argument("pdf", help="Path to the PDF file")
    parser.add_argument("--board-id", help="Trello board ID (overrides env var)")
    parser.add_argument("--list-id", help="Trello list ID (overrides env var)")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Extract tasks but do NOT push to Trello (prints JSON)",
    )
    parser.add_argument(
        "--output-json",
        metavar="FILE",
        help="Save extracted tasks to a JSON file",
    )
    return parser.parse_args()


def resolve_list_id(client: TrelloClient, board_id: str, list_id: str | None) -> str:
    """If list_id is not provided, prompt user to choose from board lists."""
    if list_id:
        return list_id
    lists = client.get_lists(board_id)
    if not lists:
        print("ERROR: No lists found on the board.", file=sys.stderr)
        sys.exit(1)
    print("\nAvailable lists on the board:")
    for idx, lst in enumerate(lists):
        print(f"  [{idx}] {lst['name']}  (id: {lst['id']})")
    choice = input("Select list number: ").strip()
    return lists[int(choice)]["id"]


def main():
    load_dotenv()

    args = parse_args()
    pdf_path = Path(args.pdf)
    if not pdf_path.exists():
        print(f"ERROR: File not found: {pdf_path}", file=sys.stderr)
        sys.exit(1)

    # ── Step 1: Extract text from PDF ────────────────────────────────────────
    print(f"[1/3] Extracting text from '{pdf_path.name}' …")
    pdf_text = extract_text_from_pdf(str(pdf_path))
    if not pdf_text.strip():
        print("ERROR: No text could be extracted from the PDF.", file=sys.stderr)
        sys.exit(1)
    print(f"      Extracted {len(pdf_text):,} characters.")

    # ── Step 2: Identify tasks with Claude ───────────────────────────────────
    print("[2/3] Sending to Claude for task extraction …")
    tasks = extract_tasks_with_claude(pdf_text, pdf_path.name)
    print(f"      Found {len(tasks)} task(s).")

    if not tasks:
        print("No tasks found in the document. Exiting.")
        sys.exit(0)

    # Print tasks summary
    print("\nExtracted tasks:")
    for i, task in enumerate(tasks, 1):
        due = f"  due: {task['due_date']}" if task.get("due_date") else ""
        labels = f"  labels: {task['labels']}" if task.get("labels") else ""
        print(f"  {i}. {task['name']}{due}{labels}")

    # Optionally save to JSON
    if args.output_json:
        with open(args.output_json, "w") as f:
            json.dump(tasks, f, indent=2)
        print(f"\n      Tasks saved to {args.output_json}")

    if args.dry_run:
        print("\nDry-run mode: skipping Trello upload.")
        sys.exit(0)

    # ── Step 3: Push to Trello ────────────────────────────────────────────────
    print("[3/3] Pushing tasks to Trello …")
    board_id = args.board_id or os.environ.get("TRELLO_BOARD_ID")
    list_id = args.list_id or os.environ.get("TRELLO_LIST_ID")

    if not board_id:
        print("ERROR: Trello board ID required (--board-id or TRELLO_BOARD_ID).", file=sys.stderr)
        sys.exit(1)

    client = TrelloClient()
    list_id = resolve_list_id(client, board_id, list_id)

    created = client.add_tasks_to_list(
        list_id=list_id,
        board_id=board_id,
        tasks=tasks,
        source_filename=pdf_path.name,
    )

    print(f"\nDone! {len(created)} card(s) added to Trello.")


if __name__ == "__main__":
    main()
