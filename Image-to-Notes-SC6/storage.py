from pathlib import Path
import sqlite3

from notes import split_sentences, rank_sentences


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize(path):
    db = connect(path)
    schema = Path(__file__).with_name("schema.sql")
    db.executescript(schema.read_text(encoding="utf-8"))
    db.close()


def search(db, subject, topic):
    return db.execute("""
        SELECT p.*, count(i.id) AS pages FROM project p
        LEFT JOIN image i ON i.project_id = p.id
        WHERE (? = '' OR subject = ? COLLATE NOCASE)
          AND (? = '' OR topic = ? COLLATE NOCASE)
        GROUP BY p.id ORDER BY updated DESC, p.id DESC
    """, (subject, subject, topic, topic)).fetchall()


def get_pages(db, pid):
    rows = db.execute("SELECT * FROM image WHERE project_id = ? ORDER BY position", (pid,))
    return [dict(row) for row in rows]


def start_change(db, pid, version):
    result = db.execute("""
        UPDATE project SET version = version + 1, updated = CURRENT_TIMESTAMP
        WHERE id = ? AND version = ?
    """, (pid, version))
    if result.rowcount != 1:
        raise ValueError("This project changed. Reopen it before saving.")


def save_pages(db, pid, pages):
    if len(pages) > 10:
        raise ValueError("A project can have up to 10 images.")
    pieces = []
    total = 0
    for page in pages:
        if len(page["corrected"]) > 12000:
            raise ValueError("Keep each page under 12,001 characters.")
        lines = split_sentences(page["corrected"])
        total += len(lines)
        pieces.append(lines)
    if total > 350:
        raise ValueError("Split this into smaller projects of at most 350 sentences.")

    db.execute("DELETE FROM image WHERE project_id = ?", (pid,))
    for i, page in enumerate(pages):
        result = db.execute("""
            INSERT INTO image(id, project_id, position, name, content, raw, corrected, state)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (page["id"], pid, i + 1, page["name"], page["content"],
              page["raw"], page["corrected"], page["state"]))
        for position, text in enumerate(pieces[i], 1):
            db.execute("INSERT INTO sentence(image_id, position, text) VALUES (?, ?, ?)",
                       (result.lastrowid, position, text))


def get_sentences(db, pid):
    return db.execute("""
        SELECT s.*, i.name, i.position AS page
        FROM sentence s JOIN image i ON i.id = s.image_id
        WHERE i.project_id = ? ORDER BY i.position, s.position
    """, (pid,)).fetchall()


def save_notes(db, pid, rows, excluded, count):
    kept = []
    for row in rows:
        keep = row["id"] not in excluded
        db.execute("UPDATE sentence SET keep = ?, score = 0 WHERE id = ?", (keep, row["id"]))
        if keep:
            kept.append(row)
    if not kept:
        raise ValueError("No sentences available. Keep at least one sentence.")

    scores, winners = rank_sentences(kept, count)
    db.execute("UPDATE project SET requested = ? WHERE id = ?", (count, pid))
    db.execute("DELETE FROM note WHERE project_id = ?", (pid,))
    db.executemany("UPDATE sentence SET score = ? WHERE id = ?", scores)
    for position, sid in enumerate(winners, 1):
        db.execute("INSERT INTO note VALUES (?, ?, ?)", (pid, position, sid))


def get_notes(db, pid):
    return db.execute("""
        SELECT s.*, i.name, i.position AS page, n.position AS number
        FROM note n JOIN sentence s ON s.id = n.sentence_id
        JOIN image i ON i.id = s.image_id AND i.project_id = n.project_id
        WHERE n.project_id = ? ORDER BY n.position
    """, (pid,)).fetchall()
