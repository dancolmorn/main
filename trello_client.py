"""
Trello API client for creating cards from extracted tasks.
"""

import os
import requests
from typing import Optional


TRELLO_BASE_URL = "https://api.trello.com/1"


class TrelloClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        token: Optional[str] = None,
    ):
        self.api_key = api_key or os.environ["TRELLO_API_KEY"]
        self.token = token or os.environ["TRELLO_TOKEN"]
        self._auth = {"key": self.api_key, "token": self.token}

    def _get(self, path: str, params: dict = None) -> dict:
        params = {**(params or {}), **self._auth}
        resp = requests.get(f"{TRELLO_BASE_URL}{path}", params=params, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def _post(self, path: str, data: dict = None) -> dict:
        data = {**(data or {}), **self._auth}
        resp = requests.post(f"{TRELLO_BASE_URL}{path}", params=data, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def get_boards(self) -> list[dict]:
        return self._get("/members/me/boards")

    def get_lists(self, board_id: str) -> list[dict]:
        return self._get(f"/boards/{board_id}/lists")

    def get_or_create_label(self, board_id: str, name: str, color: str = "blue") -> str:
        """Return label ID, creating the label if it doesn't exist."""
        labels = self._get(f"/boards/{board_id}/labels")
        for label in labels:
            if label.get("name", "").lower() == name.lower():
                return label["id"]
        new_label = self._post(
            "/labels",
            {"name": name, "color": color, "idBoard": board_id},
        )
        return new_label["id"]

    def create_card(
        self,
        list_id: str,
        name: str,
        description: str = "",
        due_date: Optional[str] = None,
        label_ids: Optional[list[str]] = None,
    ) -> dict:
        """Create a Trello card and return the created card data."""
        data: dict = {"idList": list_id, "name": name, "desc": description}
        if due_date:
            data["due"] = due_date
        if label_ids:
            data["idLabels"] = ",".join(label_ids)
        return self._post("/cards", data)

    def add_tasks_to_list(
        self,
        list_id: str,
        board_id: str,
        tasks: list[dict],
        source_filename: str = "",
    ) -> list[dict]:
        """
        Add a list of task dicts to a Trello list.
        Each task: {name, description, due_date, labels}
        Returns list of created card data.
        """
        created = []
        label_color_cycle = ["blue", "green", "orange", "red", "purple", "pink"]

        for i, task in enumerate(tasks):
            label_ids = []
            for j, label_name in enumerate(task.get("labels") or []):
                color = label_color_cycle[j % len(label_color_cycle)]
                lid = self.get_or_create_label(board_id, label_name, color)
                label_ids.append(lid)

            desc = task.get("description", "")
            if source_filename:
                desc = f"{desc}\n\n_Extracted from: {source_filename}_".strip()

            card = self.create_card(
                list_id=list_id,
                name=task["name"],
                description=desc,
                due_date=task.get("due_date"),
                label_ids=label_ids or None,
            )
            created.append(card)
            print(f"  [+] Created card: {task['name']}")

        return created
