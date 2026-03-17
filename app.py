"""
Flask web interface for the PDF-to-Trello task extractor.

Endpoints:
  GET  /              – upload form
  POST /upload        – process PDF and push to Trello
  GET  /boards        – list available Trello boards (JSON)
  GET  /lists/<board> – list board lists (JSON)
"""

import json
import os
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template_string, request, url_for

from pdf_task_extractor import extract_tasks_with_claude, extract_text_from_pdf
from trello_client import TrelloClient

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB limit

UPLOAD_FORM = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>PDF to Trello</title>
  <style>
    body { font-family: sans-serif; max-width: 700px; margin: 60px auto; padding: 0 20px; }
    h1 { color: #0052CC; }
    label { display: block; margin-top: 16px; font-weight: bold; }
    input, select { width: 100%; padding: 8px; margin-top: 4px; box-sizing: border-box; }
    button { margin-top: 20px; padding: 10px 24px; background: #0052CC; color: white;
             border: none; border-radius: 4px; cursor: pointer; font-size: 16px; }
    button:hover { background: #0043A8; }
    .flash { padding: 12px; border-radius: 4px; margin-bottom: 16px; }
    .success { background: #E3FCEF; color: #006644; }
    .error   { background: #FFEBE6; color: #BF2600; }
    .task-list { list-style: none; padding: 0; }
    .task-list li { padding: 8px; border: 1px solid #DDD; border-radius: 4px;
                    margin-bottom: 6px; background: #FAFAFA; }
    .dry-run-note { color: #777; font-style: italic; }
  </style>
</head>
<body>
  <h1>📄 PDF to Trello</h1>
  <p>Upload a PDF and Claude will extract all actionable tasks and create Trello cards automatically.</p>

  {% if message %}
  <div class="flash {{ 'success' if success else 'error' }}">{{ message }}</div>
  {% endif %}

  {% if tasks %}
  <h2>{{ tasks|length }} task(s) extracted{% if dry_run %} (dry-run – not pushed to Trello){% endif %}</h2>
  <ul class="task-list">
    {% for t in tasks %}
    <li>
      <strong>{{ t.name }}</strong>
      {% if t.description %}<br><small>{{ t.description[:200] }}{% if t.description|length > 200 %}…{% endif %}</small>{% endif %}
      {% if t.due_date %}<br><small>📅 Due: {{ t.due_date }}</small>{% endif %}
      {% if t.labels %}<br><small>🏷️ {{ t.labels | join(', ') }}</small>{% endif %}
    </li>
    {% endfor %}
  </ul>
  {% endif %}

  <form method="post" action="/upload" enctype="multipart/form-data">
    <label>PDF File
      <input type="file" name="pdf" accept=".pdf" required>
    </label>

    <label>Trello Board ID
      <input type="text" name="board_id"
             value="{{ board_id or '' }}"
             placeholder="e.g. 5f3a2b1c0d9e8f7a6b5c4d3e"
             required>
    </label>

    <label>Trello List ID
      <input type="text" name="list_id"
             value="{{ list_id or '' }}"
             placeholder="e.g. 5f3a2b1c0d9e8f7a6b5c4d3f">
    </label>
    <small>Leave blank to use the first list on the board.</small>

    <label>
      <input type="checkbox" name="dry_run" value="1"> Dry run (extract only, don't push to Trello)
    </label>

    <button type="submit">Extract &amp; Add to Trello</button>
  </form>
</body>
</html>
"""


@app.get("/")
def index():
    board_id = os.environ.get("TRELLO_BOARD_ID", "")
    list_id = os.environ.get("TRELLO_LIST_ID", "")
    return render_template_string(UPLOAD_FORM, board_id=board_id, list_id=list_id)


@app.post("/upload")
def upload():
    pdf_file = request.files.get("pdf")
    board_id = request.form.get("board_id", "").strip()
    list_id = request.form.get("list_id", "").strip() or None
    dry_run = bool(request.form.get("dry_run"))

    if not pdf_file or not pdf_file.filename:
        return render_template_string(
            UPLOAD_FORM,
            message="No PDF file provided.",
            success=False,
        )

    if not pdf_file.filename.lower().endswith(".pdf"):
        return render_template_string(
            UPLOAD_FORM,
            message="Only PDF files are supported.",
            success=False,
        )

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        pdf_file.save(tmp.name)
        tmp_path = tmp.name

    try:
        pdf_text = extract_text_from_pdf(tmp_path)
        if not pdf_text.strip():
            return render_template_string(
                UPLOAD_FORM,
                message="Could not extract any text from the PDF.",
                success=False,
            )

        tasks = extract_tasks_with_claude(pdf_text, pdf_file.filename)

        if dry_run or not board_id:
            return render_template_string(
                UPLOAD_FORM,
                message=f"Extracted {len(tasks)} task(s) successfully.",
                success=True,
                tasks=tasks,
                dry_run=True,
                board_id=board_id,
                list_id=list_id or "",
            )

        client = TrelloClient()

        if not list_id:
            lists = client.get_lists(board_id)
            if not lists:
                return render_template_string(
                    UPLOAD_FORM,
                    message="No lists found on the board.",
                    success=False,
                )
            list_id = lists[0]["id"]

        client.add_tasks_to_list(
            list_id=list_id,
            board_id=board_id,
            tasks=tasks,
            source_filename=pdf_file.filename,
        )

        return render_template_string(
            UPLOAD_FORM,
            message=f"Successfully added {len(tasks)} card(s) to Trello!",
            success=True,
            tasks=tasks,
            dry_run=False,
            board_id=board_id,
            list_id=list_id,
        )

    except Exception as exc:
        return render_template_string(
            UPLOAD_FORM,
            message=f"Error: {exc}",
            success=False,
        )
    finally:
        Path(tmp_path).unlink(missing_ok=True)


@app.get("/boards")
def list_boards():
    try:
        client = TrelloClient()
        boards = client.get_boards()
        return jsonify([{"id": b["id"], "name": b["name"]} for b in boards])
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.get("/lists/<board_id>")
def list_board_lists(board_id: str):
    try:
        client = TrelloClient()
        lists = client.get_lists(board_id)
        return jsonify([{"id": lst["id"], "name": lst["name"]} for lst in lists])
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)
