from html import unescape
from io import BytesIO
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from pypdf import PdfReader

from app import app
import storage


def show(response):
    print("Status:", response.status_code)
    for line in response.text.splitlines():
        if any(word in line for word in ["alert", "<strong>", "Score:", "Showing "]):
            print(unescape(re.sub("<[^>]+>", "", line)).strip())


def run(folder):
    app.config["DATABASE"] = Path(folder) / "walkthrough.db"
    storage.initialize(app.config["DATABASE"])
    client = app.test_client()
    path = "/project/1"
    review = path + "/review"
    print("01   Read the two biology images")
    result = client.post("/", data={"sample": "1"}, follow_redirects=True)
    texts = re.findall(r"<textarea[^>]*>(.*?)</textarea>", result.text, re.S)
    for i, text in enumerate(texts, 1):
        print("Page", i, ":", unescape(text).replace("\n", " ") or "No OCR text")
    if len(texts) != 2 or not all(texts):
        print("Check Tesseract before running the demonstration.")
        return

    input()
    print("02   Ask for two sentences")
    show(client.post(review, data=dict(count=2, version=0), follow_redirects=True))

    input()
    print("03   Ask for five when only three exist")
    show(client.post(review, data=dict(count=5, version=1), follow_redirects=True))

    input()
    print("04   Enter zero and check the previous save")
    show(client.post(review, data=dict(count=0, version=2)))

    input()
    print("05   Reopen the project and download the notes")
    reopened = app.test_client()
    result = reopened.get(path + "/notes.pdf")
    print("Status:", result.status_code, result.mimetype)
    pdf = PdfReader(BytesIO(result.data))
    print(pdf.pages[0].extract_text().strip())

    input()
    print("06   Test an exact 80% overlap")
    data = dict(task="review", version=2, text_1="Cells release energy during respiration.",
                text_2="Cells release energy during.")
    result = reopened.post(path, data=data, follow_redirects=True)
    for line in result.text.splitlines():
        if "unique words" in line or ("&nbsp;" in line and "<p>" not in line):
            print(unescape(re.sub("<[^>]+>", "", line)).strip())
    ids = re.findall(r'name="keep" value="(\d+)"', result.text)

    input()
    print("07   Keep only the complete sentence")
    show(reopened.post(review, data=dict(version=3, count=2, keep=ids[0]),
                       follow_redirects=True))


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        run(folder)
