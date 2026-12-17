from pathlib import Path
import sqlite3
import sys

from flask import Flask, abort, g, redirect, render_template, request, send_file, url_for
from io import BytesIO

import storage
from capture import read_page, take_photo
from export import make_pdf
from notes import find_pairs

ROOT = Path(__file__).resolve().parent
app = Flask(__name__)
app.config["DATABASE"] = ROOT / "handouts.db"
app.config["MAX_CONTENT_LENGTH"] = 85 * 1024 * 1024


def db():
    if "connection" not in g:
        g.connection = storage.connect(app.config["DATABASE"])
    return g.connection


@app.teardown_appcontext
def close_db(error):
    if "connection" in g:
        g.connection.close()


def project(pid):
    row = db().execute("SELECT * FROM project WHERE id = ?", (pid,)).fetchone()
    if not row:
        abort(404)
    return row


def positive_number(value):
    value = value.strip().lstrip("0")
    if not value.isascii() or not value.isdecimal() or len(value) > 19:
        raise ValueError("Enter a positive whole number.")
    if int(value) > 9223372036854775807:
        raise ValueError("This number is too large.")
    return int(value)


@app.errorhandler(413)
def too_large(error):
    return render_template("error.html", message="Upload smaller images."), 413


@app.errorhandler(sqlite3.Error)
def database_error(error):
    app.logger.error("Database error: %s", error)
    return render_template("error.html", message="Database unavailable. Check storage and try again."), 503


@app.route("/", methods=["GET", "POST"])
def home():
    subject = request.args.get("subject", "").strip()
    topic = request.args.get("topic", "").strip()
    error = ""
    if request.method == "POST":
        try:
            pages = []
            if "sample" in request.form:
                fields = ["Biology revision", "Biology", "Energy"]
                for name in ["page-1.png", "page-2.png"]:
                    pages.append(read_page(name, (ROOT / "samples" / name).read_bytes()))
            else:
                fields = []
                for field in ["title", "subject", "topic"]:
                    value = request.form.get(field, "").strip()
                    if not 1 <= len(value) <= 80:
                        raise ValueError("Enter a title, subject and topic of 1 to 80 characters.")
                    fields.append(value)
            with db():
                result = db().execute("INSERT INTO project(title, subject, topic) VALUES (?,?,?)", fields)
                pid = result.lastrowid
                if pages:
                    storage.save_pages(db(), pid, pages)
            return redirect(url_for("edit", pid=pid), 303)
        except ValueError as problem:
            error = str(problem)
    matches = storage.search(db(), subject, topic)
    return render_template("home.html", projects=matches, error=error,
                           subject=subject, topic=topic), 400 if error else 200


def change_pages(pages, task):
    changed = False
    for page in pages:
        key = "text_" + str(page["id"])
        text = request.form.get(key, page["corrected"]).strip()
        text = text.replace("\r\n", "\n")
        if text != page["corrected"]:
            page["corrected"] = text
            changed = True

    action, _, number = task.partition(":")
    if action in ["up", "down", "remove", "replace", "retake"]:
        index = positive_number(number) - 1
        if index >= len(pages):
            raise ValueError("Page not found.")
        if action == "remove":
            pages.pop(index)
        elif action == "retake":
            pages[index] = read_page(*take_photo())
        elif action == "replace":
            file = request.files.get("new_" + number)
            if not file or not file.filename:
                raise ValueError("Select a replacement image for that page.")
            pages[index] = read_page(file.filename, file.read())
        else:
            other = index - 1 if action == "up" else index + 1
            if not 0 <= other < len(pages):
                raise ValueError("Cannot move that page any further.")
            pages[index], pages[other] = pages[other], pages[index]
        return True

    if action in ["add", "capture"]:
        uploads = [f for f in request.files.getlist("files") if f.filename]
        count = 1 if action == "capture" else len(uploads)
        if count == 0 or len(pages) + count > 10:
            raise ValueError("Select at least one file and keep the batch at 1 to 10 images.")
        if action == "capture":
            pages.append(read_page(*take_photo()))
        else:
            for file in uploads:
                pages.append(read_page(file.filename, file.read()))
        return True
    if action not in ["save", "review"]:
        raise ValueError("Unknown action.")
    if action == "review" and not pages:
        raise ValueError("Add 1 to 10 images before reviewing.")
    return changed

@app.route("/project/<int:pid>", methods=["GET", "POST"])
def edit(pid):
    current = project(pid)
    pages = storage.get_pages(db(), pid)
    error = ""
    if request.method == "POST":
        action = request.form.get("task", "")
        try:
            changed = change_pages(pages, action)
            with db():
                storage.start_change(db(), pid, request.form.get("version"))
                if changed:
                    storage.save_pages(db(), pid, pages)
            target = "review" if action == "review" else "edit"
            return redirect(url_for(target, pid=pid), 303)
        except ValueError as problem:
            error = str(problem)
            pages = storage.get_pages(db(), pid)
            if request.form.get("version") == str(current["version"]):
                for page in pages:
                    key = "text_" + str(page["id"])
                    page["corrected"] = request.form.get(key, page["corrected"])
    return render_template("edit.html", p=current, pages=pages, error=error,
                           saved=storage.get_notes(db(), pid)), 400 if error else 200


@app.route("/project/<int:pid>/review", methods=["GET", "POST"])
def review(pid):
    current = project(pid)
    rows = storage.get_sentences(db(), pid)
    pairs = find_pairs(rows)
    flagged = set()
    for first, second, shared, total in pairs:
        flagged.add(first["id"])
        flagged.add(second["id"])
    excluded = {row["id"] for row in rows if not row["keep"]}
    error = ""
    count = current["requested"]
    if request.method == "POST":
        try:
            count = request.form.get("count", "")
            selected = request.form.getlist("keep")
            excluded = {sid for sid in flagged if str(sid) not in selected}
            with db():
                storage.start_change(db(), pid, request.form.get("version"))
                storage.save_notes(db(), pid, rows, excluded, positive_number(count))
            return redirect(url_for("review", pid=pid, _anchor="results"), 303)
        except ValueError as problem:
            error = str(problem)
    return render_template("review.html", p=current, rows=rows, flagged=flagged,
                           excluded=excluded, pairs=pairs, count=count, error=error,
                           saved=storage.get_notes(db(), pid)), 400 if error else 200


@app.get("/project/<int:pid>/source/<int:image_id>")
def source(pid, image_id):
    row = db().execute("SELECT content, name FROM image WHERE project_id = ? AND id = ?",
                       (pid, image_id)).fetchone()
    if not row:
        abort(404)
    kind = "image/png" if row["name"].lower().endswith(".png") else "image/jpeg"
    return send_file(BytesIO(row["content"]), mimetype=kind, download_name=row["name"])


@app.get("/project/<int:pid>/notes.pdf")
def download(pid):
    current = project(pid)
    notes = storage.get_notes(db(), pid)
    if not notes:
        return render_template("error.html", message="Generate notes before exporting."), 400
    return send_file(make_pdf(current, notes), mimetype="application/pdf",
                     as_attachment=True, download_name=f"study-notes-{pid}.pdf")


if __name__ == "__main__":
    storage.initialize(app.config["DATABASE"])
    address = "0.0.0.0" if "--lan" in sys.argv else "127.0.0.1"
    app.run(host=address, port=5050)
