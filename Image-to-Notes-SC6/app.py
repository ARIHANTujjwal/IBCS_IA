import sqlite3
from contextlib import closing
from pathlib import Path

from flask import Flask, redirect, render_template, request, url_for

#import storage
#from notes import rank_sentences

MAX_PAGE_LENGTH = 4000
MAX_SQLITE_INTEGER = 2**63 - 1


def validate_count(value):
    digits = value.strip().lstrip("0")
    if not digits.isascii() or not digits.isdecimal():
        raise ValueError("Enter a positive whole number for the note count.")
    if len(digits) > 19 or int(digits) > MAX_SQLITE_INTEGER:
        raise ValueError("This note count is too large. Enter a smaller number.")
    return int(digits)


def create_app(database_path=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 128_000
    if database_path is None:
        database_path = Path(__file__).with_name("image_to_notes.db")
    storage.initialize(database_path)

    def show_project(error=None, count_input=None, page_inputs=None, status=200):
        try:
            project, pages, notes = storage.read_project(database_path)
        except sqlite3.Error:
            app.logger.exception("Could not open the project database")
            return render_template("index.html", error="Could not open the saved project."), 503
        if count_input is None:
            count_input = str(project["requested_count"])
        if page_inputs is None:
            page_inputs = [page["corrected_text"] for page in pages]
        return render_template(
            "index.html",
            project=project, notes=notes, count_input=count_input,
            pages=pages, page_inputs=page_inputs, error=error,
            max_page_length=MAX_PAGE_LENGTH,
        ), status

    @app.get("/")
    def project_page():
        return show_project()

    @app.post("/generate")
    def generate():
        count_input = request.form.get("requested_count", "")
        page_inputs = [request.form.get("page_1", ""), request.form.get("page_2", "")]
        try:
            count = validate_count(count_input)
            corrected_pages = [page.strip() for page in page_inputs]
            if any(len(text) > MAX_PAGE_LENGTH for text in corrected_pages):
                raise ValueError(f"Each page can contain up to {MAX_PAGE_LENGTH:,} characters.")
            with closing(storage.connect(database_path)) as db, db:
                # Save text and notes together. An error leaves the last save intact.
                db.execute("BEGIN IMMEDIATE")
                storage.replace_changed_text(db, corrected_pages)
                sentences = storage.retained_sentences(db)
                if not sentences:
                    raise ValueError("Enter at least one retained sentence with a letter or number.")
                scores, note_ids = rank_sentences(sentences, count)
                storage.save_notes(db, count, scores, note_ids)
        except ValueError as error:
            return show_project(str(error), count_input, page_inputs, 400)
        except sqlite3.Error:
            app.logger.exception("Could not save the notes")
            return show_project("Could not save the notes. Try again.", count_input, page_inputs, 503)
        return redirect(url_for("project_page"), code=303)

    @app.errorhandler(413)
    def input_too_large(error):
        return show_project("Input is too large. Paste less text and try again.", status=413)

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5050)
