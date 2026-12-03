import sqlite3
from contextlib import closing
from pathlib import Path

from notes import split_sentences

PROJECT_ID = 1
SAMPLE_PAGES = ("Plants grow. Cells release energy.", "The energy moves.")


def connect(database_path):
    db = sqlite3.connect(database_path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize(database_path):
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    with closing(connect(database_path)) as db:
        db.executescript(schema)
        with db:
            db.execute("BEGIN IMMEDIATE")
            exists = db.execute("SELECT 1 FROM Project WHERE project_id = ?", (PROJECT_ID,)).fetchone()
            if exists:
                return
            db.execute(
                "INSERT INTO Project (project_id, title, requested_count) VALUES (?, ?, ?)",
                (PROJECT_ID, "Biology revision", 2),
            )
            for position, text in enumerate(SAMPLE_PAGES, start=1):
                image = db.execute(
                    "INSERT INTO Image (project_id, position, original_name, corrected_text) "
                    "VALUES (?, ?, ?, ?)",
                    (PROJECT_ID, position, f"Page {position}", text),
                )
                insert_sentences(db, image.lastrowid, text)


def get_pages(db):
    return db.execute(
        "SELECT image_id, original_name, corrected_text FROM Image "
        "WHERE project_id = ? ORDER BY position",
        (PROJECT_ID,),
    ).fetchall()


def insert_sentences(db, image_id, text):
    rows = [(image_id, position, sentence) for position, sentence in enumerate(split_sentences(text), 1)]
    db.executemany("INSERT INTO Sentence (image_id, position, text) VALUES (?, ?, ?)", rows)


def replace_changed_text(db, corrected_pages):
    for page, text in zip(get_pages(db), corrected_pages):
        if page["corrected_text"] == text:
            continue
        image_id = page["image_id"]
        db.execute("UPDATE Image SET corrected_text = ? WHERE image_id = ?", (text, image_id))
        db.execute("DELETE FROM Sentence WHERE image_id = ?", (image_id,))
        insert_sentences(db, image_id, text)


def retained_sentences(db):
    return db.execute(
        """
        SELECT s.sentence_id, s.text
        FROM Sentence AS s
        JOIN Image AS i ON i.image_id = s.image_id
        WHERE i.project_id = ? AND s.keep_flag = 1
        ORDER BY i.position, s.position
        """,
        (PROJECT_ID,),
    ).fetchall()


def save_notes(db, requested_count, scores, note_ids):
    db.execute("UPDATE Project SET requested_count = ? WHERE project_id = ?", (requested_count, PROJECT_ID))
    db.execute("DELETE FROM Note WHERE project_id = ?", (PROJECT_ID,))
    db.executemany("UPDATE Sentence SET score = ? WHERE sentence_id = ?", scores)
    db.executemany(
        "INSERT INTO Note (project_id, position, sentence_id) VALUES (?, ?, ?)",
        [(PROJECT_ID, position, sentence_id) for position, sentence_id in enumerate(note_ids, 1)],
    )


def read_project(database_path):
    with closing(connect(database_path)) as db, db:
        db.execute("BEGIN")
        project = db.execute(
            "SELECT title, requested_count FROM Project WHERE project_id = ?", (PROJECT_ID,)
        ).fetchone()
        pages = get_pages(db)
        # Notes store IDs, so this join recovers both the text and its source.
        notes = db.execute(
            """
            SELECT s.text, s.score, s.position AS sentence_position, i.original_name
            FROM Note AS n
            JOIN Sentence AS s ON s.sentence_id = n.sentence_id
            JOIN Image AS i ON i.image_id = s.image_id AND i.project_id = n.project_id
            WHERE n.project_id = ?
            ORDER BY n.position
            """,
            (PROJECT_ID,),
        ).fetchall()
    return project, pages, notes
