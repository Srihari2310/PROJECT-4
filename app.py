import json
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "coffee_ratings.db"
INDEX_PATH = ROOT / "index.html"


def init_db() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            description TEXT NOT NULL,
            votes INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    conn.executemany(
        "INSERT OR IGNORE INTO items (name, description, votes) VALUES (?, ?, ?)",
        [
            ("Espresso", "Bold and concentrated roast", 18),
            ("Latte", "Creamy milk with smooth coffee", 27),
            ("Cappuccino", "Espresso topped with foam", 14),
            ("Cold Brew", "Slow-steeped and refreshing", 21),
        ],
    )
    conn.commit()
    conn.close()


class CoffeeHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/items":
            self.send_json(self.get_items())
        elif parsed.path == "/":
            self.serve_file(INDEX_PATH)
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/vote":
            self.send_response(404)
            self.end_headers()
            return

        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length).decode("utf-8")
        try:
            payload = json.loads(body) if body else {}
        except json.JSONDecodeError:
            self.send_json({"error": "Invalid JSON"}, status=400)
            return

        item_id = payload.get("id")
        if not isinstance(item_id, int):
            self.send_json({"error": "Item id is required"}, status=400)
            return

        item = self.increment_vote(item_id)
        if item is None:
            self.send_json({"error": "Item not found"}, status=404)
            return

        self.send_json(item)

    def get_items(self) -> list[dict]:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT id, name, description, votes FROM items ORDER BY votes DESC, name ASC").fetchall()
        conn.close()
        return [dict(row) for row in rows]

    def increment_vote(self, item_id: int) -> dict | None:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.execute("UPDATE items SET votes = votes + 1 WHERE id = ?", (item_id,))
        conn.commit()
        if cursor.rowcount == 0:
            conn.close()
            return None
        row = conn.execute("SELECT id, name, description, votes FROM items WHERE id = ?", (item_id,)).fetchone()
        conn.close()
        return dict(row) if row is not None else None

    def serve_file(self, file_path: Path) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(file_path.read_bytes())

    def send_json(self, payload, status=200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        return


if __name__ == "__main__":
    init_db()
    server = ThreadingHTTPServer(("127.0.0.1", 8000), CoffeeHandler)
    print("Coffee rating app running at http://127.0.0.1:8000")
    server.serve_forever()
