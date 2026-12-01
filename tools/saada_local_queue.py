#!/usr/bin/env python3
"""Minimal local-only SAADA task queue. No network, APIs, telemetry, or background daemon."""
import argparse
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_PATH = Path(os.environ.get("SAADA_QUEUE_PATH", Path.home() / ".saada" / "queue.json"))

def now():
    return datetime.now(timezone.utc).isoformat()

def load(path):
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise SystemExit("Queue file format invalid")
    return data

def save(path, items):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(temp, 0o600)
    except OSError:
        pass
    temp.replace(path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=DEFAULT_PATH)
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add", help="Add a local task (not sent to an AI service)")
    add.add_argument("text")
    sub.add_parser("list", help="List local tasks")
    done = sub.add_parser("done", help="Mark a task complete")
    done.add_argument("id")
    args = parser.parse_args()
    items = load(args.file)
    if args.command == "add":
        if not args.text.strip():
            raise SystemExit("Task text cannot be empty")
        item = {"id": uuid.uuid4().hex[:12], "text": args.text.strip(),
                "status": "pending", "created_at": now(), "completed_at": None}
        items.append(item)
        save(args.file, items)
        print(item["id"])
    elif args.command == "list":
        for item in items:
            print(f'{item["id"]} [{item["status"]}] {item["text"]}')
    elif args.command == "done":
        found = False
        for item in items:
            if item["id"] == args.id:
                item["status"] = "done"
                item["completed_at"] = now()
                found = True
        if not found:
            raise SystemExit("Task ID not found")
        save(args.file, items)
        print("updated")

if __name__ == "__main__":
    main()
