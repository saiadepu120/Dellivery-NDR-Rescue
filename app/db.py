"""SQLite storage. Small on purpose: one file, plain SQL, easy to inspect."""
import json
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations(
  id TEXT PRIMARY KEY, tenant TEXT, tms_key TEXT, ndr_id TEXT, awb TEXT, brand TEXT,
  reason TEXT, lang TEXT, city TEXT, customer_name TEXT, phone_masked TEXT, phone_hash TEXT,
  status TEXT, state TEXT, outcome TEXT, ctx TEXT, takeover INTEGER DEFAULT 0, token TEXT,
  created_at TEXT, attempted_at TEXT, resolved_at TEXT, last_outbound_at TEXT,
  last_inbound_at TEXT, reminded INTEGER DEFAULT 0,
  UNIQUE(tenant, ndr_id));
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY, conv_id TEXT, sender TEXT, text TEXT, ts TEXT);
CREATE TABLE IF NOT EXISTS timeline(
  id INTEGER PRIMARY KEY, conv_id TEXT, ts TEXT, type TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS writes(
  id INTEGER PRIMARY KEY, conv_id TEXT, tenant TEXT, ndr_id TEXT, awb TEXT, action TEXT,
  payload TEXT, idem_key TEXT UNIQUE, status TEXT, attempts INTEGER DEFAULT 0,
  error TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS optouts(tenant TEXT, phone_hash TEXT, ts TEXT,
  PRIMARY KEY(tenant, phone_hash));
CREATE TABLE IF NOT EXISTS llm_usage(
  id INTEGER PRIMARY KEY, conv_id TEXT, input_tokens INTEGER, output_tokens INTEGER, ts TEXT);
"""


class DB:
    def __init__(self, path: str) -> None:
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        with self.lock:
            self.conn.executescript(SCHEMA)

    def run(self, sql: str, *args) -> None:
        with self.lock:
            self.conn.execute(sql, args)

    def all(self, sql: str, *args) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, args).fetchall()]

    def one(self, sql: str, *args) -> dict | None:
        rows = self.all(sql, *args)
        return rows[0] if rows else None

    def insert(self, table: str, **values) -> None:
        cols, marks = ",".join(values), ",".join("?" * len(values))
        self.run(f"INSERT INTO {table}({cols}) VALUES({marks})", *values.values())

    def conversation(self, conv_id: str) -> dict | None:
        row = self.one("SELECT * FROM conversations WHERE id=?", conv_id)
        if row:
            row["ctx"] = json.loads(row["ctx"] or "{}")
        return row

    def save(self, conv: dict) -> None:
        values = {k: v for k, v in conv.items() if k != "id"}
        values["ctx"] = json.dumps(values.get("ctx") or {}, ensure_ascii=False)
        sets = ",".join(f"{k}=?" for k in values)
        self.run(f"UPDATE conversations SET {sets} WHERE id=?", *values.values(), conv["id"])
