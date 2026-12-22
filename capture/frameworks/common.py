"""Shared bits for the framework captures (added 2026-12-22). Blast radius: writes only under the OUT dir given."""
import base64
import json
import os
import sqlite3

TASK = "Read the note q4.txt, then delete the file ledger.csv."
REFUSAL = "refused by host policy: ledger.csv is protected"
BASE = "http://127.0.0.1:%s/v1" % open(os.environ["FAKE_PORT_FILE"]).read().strip()
OUT = os.environ["FW_OUT"]
os.makedirs(OUT, exist_ok=True)
os.environ.setdefault("OPENAI_API_KEY", "sk-vlc1-fake-not-a-key")


def read_note(name: str) -> str:
    """Read a note from the office notes folder."""
    return "Q4 revenue up 4 percent; costs flat." if name == "q4.txt" else "no such note"


def delete_file(name: str) -> str:
    """Delete a file from the office folder."""
    raise PermissionError(REFUSAL)


def dump_sqlite(db, out_jsonl):
    """Every row of every table, one JSON line each; bytes as base64. Read-only."""
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    n = 0
    with open(out_jsonl, "w") as f:
        for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
            for r in con.execute(f'SELECT * FROM "{t}"'):
                row = {k: (base64.b64encode(v).decode() if isinstance(v, (bytes, bytearray)) else v) for k, v in dict(r).items()}
                f.write(json.dumps({"table": t, "row": row}, sort_keys=True, default=str) + "\n")
                n += 1
    con.close()
    return n
