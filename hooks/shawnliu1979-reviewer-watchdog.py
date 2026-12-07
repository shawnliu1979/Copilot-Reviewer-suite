#!/usr/bin/env python3
import hashlib
import json
import os
import sqlite3
import sys
import time
from pathlib import Path


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def main():
    event = json.load(sys.stdin)
    if (
        event.get("agentType") != "shawnliu1979-reviewer"
        or not isinstance(event.get("agentId"), str)
        or event.get("toolName") != "view"
    ):
        print("{}")
        return

    args = event.get("toolArgs")
    if not isinstance(args, dict) or not isinstance(args.get("path"), str):
        raise ValueError("reviewer view hook received an invalid path")
    view_range = args.get("view_range")
    if view_range is not None and (
        not isinstance(view_range, list)
        or len(view_range) != 2
        or any(type(value) is not int for value in view_range)
    ):
        raise ValueError("reviewer view hook received an invalid view_range")
    force_read = args.get("forceReadLargeFiles", False)
    if not isinstance(force_read, bool):
        raise ValueError("reviewer view hook received an invalid forceReadLargeFiles")

    root = Path(event.get("cwd") or ".")
    file_path = (root / args["path"]).resolve()
    fingerprint = digest(json.dumps([str(file_path), view_range, force_read]))
    agent = digest(event["agentId"])
    home = Path(os.environ.get("COPILOT_HOME") or Path.home() / ".copilot")
    state_dir = Path(os.environ.get("REVIEWER_WATCHDOG_DIR") or home / "reviewer-watchdog")
    os.umask(0o077)
    state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)

    with sqlite3.connect(state_dir / "state.sqlite3", timeout=2) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS reads ("
            "agent TEXT NOT NULL, fingerprint TEXT NOT NULL, seen_at REAL NOT NULL, "
            "PRIMARY KEY (agent, fingerprint))"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS rereads ("
            "agent TEXT NOT NULL, fingerprint TEXT NOT NULL, seen_at REAL NOT NULL, "
            "used INTEGER NOT NULL, PRIMARY KEY (agent, fingerprint))"
        )
        db.execute("BEGIN IMMEDIATE")
        cutoff = time.time() - 86400
        db.execute("DELETE FROM reads WHERE seen_at < ?", (cutoff,))
        db.execute("DELETE FROM rereads WHERE seen_at < ?", (cutoff,))
        read = db.execute(
            "SELECT seen_at FROM reads WHERE agent = ? AND fingerprint = ?",
            (agent, fingerprint),
        ).fetchone()
        reason = None
        if not read:
            db.execute(
                "INSERT INTO reads VALUES (?, ?, ?)", (agent, fingerprint, time.time())
            )
        else:
            reread = db.execute(
                "SELECT used FROM rereads WHERE agent = ? AND fingerprint = ?",
                (agent, fingerprint),
            ).fetchone()
            if reread is None:
                db.execute(
                    "INSERT INTO rereads VALUES (?, ?, ?, 0)",
                    (agent, fingerprint, read[0]),
                )
                reason = (
                    "Duplicate reviewer read blocked. Reuse the earlier result and continue. "
                    "If it is unavailable or no longer valid, and the batch read budget "
                    "permits, you may retry this exact read once. If required evidence "
                    "remains unavailable, report it under Unverified and end with "
                    "REVIEW: INCOMPLETE."
                )
            elif not reread[0]:
                db.execute(
                    "UPDATE rereads SET used = 1 WHERE agent = ? AND fingerprint = ?",
                    (agent, fingerprint),
                )
            else:
                reason = (
                    "Duplicate reviewer read blocked; the one reread has already been used. "
                    "Reuse a valid earlier result and continue; if required evidence remains "
                    "unavailable, report it under Unverified and end with REVIEW: INCOMPLETE."
                )

    if reason:
        print(json.dumps({
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }))
    else:
        print("{}")


if __name__ == "__main__":
    main()
