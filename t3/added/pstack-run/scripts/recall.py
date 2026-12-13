"""Read local T3 user and assistant messages for the current project. Never write an index."""

import argparse
import contextlib
import json
from pathlib import Path
import sqlite3
import sys
import time


def search(db, root, query, message, history, limit, archived=False):
    projects = db.execute(
        "SELECT project_id FROM projection_projects WHERE workspace_root=? AND deleted_at IS NULL",
        (str(root),)).fetchall()
    if len(projects) != 1:
        raise ValueError("run from the exact root of one registered T3 project")
    # T3's active index excludes archived conversations. History scans the
    # primary message records only when explicitly requested.
    fields = """SELECT m.message_id, m.role, m.created_at, t.archived_at,
                       json_extract(m.payload_json, '$.text')
                FROM orchestration_v2_projection_messages m
                JOIN orchestration_v2_projection_threads t ON m.thread_id=t.thread_id"""
    filters = """ WHERE t.project_id=? AND t.deleted_at IS NULL AND m.streaming=0
                  AND json_valid(m.payload_json)
                  AND json_type(m.payload_json, '$.text')='text'
                  AND (m.role='assistant' OR
                       (m.role='user' AND coalesce(json_extract(m.payload_json, '$.createdBy'),'user')='user'))"""
    params = [projects[0][0]]
    if archived:
        filters += " AND t.archived_at IS NOT NULL"
    elif not history:
        filters += " AND t.archived_at IS NULL"
    if message is not None:
        filters += " AND m.message_id=?"
        params.append(message)
    else:
        query = normalize(query.strip())
        if len(query) < 3 or len(query) > 256 or "\0" in query:
            raise ValueError("use 3 to 256 characters")
        if not history:
            fields += " JOIN orchestration_v2_message_search s ON s.rowid=m.rowid"
            filters += " AND s.text MATCH ?"
            params.append('"' + query.replace('"', '""') + '"')
        else:
            db.create_function("contains_text", 1, lambda value: query in normalize(value) if isinstance(value, str) else 0)
            filters += " AND contains_text(json_extract(m.payload_json, '$.text'))"
    sql = fields + filters + " ORDER BY m.created_at DESC, m.message_id DESC LIMIT ?"
    rows = []
    for key, role, date, archived, text in db.execute(sql, (*params, limit)):
        if message is None:
            start = normalize(text).find(query)
            if start < 0:
                continue
            text = text[max(0, start - 100):start + len(query) + 140]
        rows.append(dict(message=key, role=role, date=date, archived=archived is not None, text=text))
    return rows


def normalize(text):
    return text.replace("’", "'").replace("‘", "'").lower()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--find", help="Literal phrase in indexed messages, at least three characters.")
    target.add_argument("--message", help="Read one full message by its returned key.")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--archived", action="store_true", help="Search archived project conversations only.")
    scope.add_argument("--history", action="store_true", help="Include archived and delegated project messages.")
    parser.add_argument("--limit", type=int, default=5, help="Maximum matching messages, 1 to 25.")
    parser.add_argument("--database", type=Path, help="Override the local T3 state database path.")
    args = parser.parse_args(argv)
    if not 1 <= args.limit <= 25:
        parser.error("limit must be 1 to 25")
    history = args.history or args.archived
    path = args.database or Path.home() / ".t3/userdata/statev2.sqlite"
    try:
        with contextlib.closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro",
                                               uri=True, timeout=1)) as db:
            db.execute("PRAGMA query_only=ON")
            deadline = time.monotonic() + (20 if history else 4)
            db.set_progress_handler(lambda: int(time.monotonic() >= deadline), 10000)
            rows = search(db, Path.cwd(), args.find, args.message, history, args.limit, args.archived)
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.error(f"local search unavailable ({error}). Check the T3 database and project root.")
    print(json.dumps(rows))
    return 0 if rows else 1


if __name__ == "__main__":
    sys.exit(main())
