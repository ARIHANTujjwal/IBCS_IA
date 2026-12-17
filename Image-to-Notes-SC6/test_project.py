from contextlib import closing
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image
from pypdf import PdfReader

from app import app, ROOT
from capture import read_page
from notes import find_pairs, split_sentences
import storage

S1 = "Plants grow."
S2 = "Cells release energy."
S3 = "The energy moves."
A = (ROOT / "samples/page-1.png").read_bytes()
B = (ROOT / "samples/page-2.png").read_bytes()


def picture(text, data=A, name="sheet.png"):
    return dict(id=None, name=name, content=data, raw=text, corrected=text, state="ready")


def pairs(a, b):
    return find_pairs([{"text": a}, {"text": b}])


class ProjectTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "test.db"
        app.config.update(TESTING=True, DATABASE=self.file)
        storage.initialize(self.file)
        self.client = app.test_client()
        self.client.post("/", data=dict(title="Review", subject="Biology", topic="Energy"))
        self.path = "/project/1"

    def load(self, a=S1 + " " + S2, b=S3):
        pages = [picture(a)]
        if b:
            pages.append(picture(b, B, "sheet2.png"))
        with closing(storage.connect(self.file)) as db, db:
            storage.save_pages(db, 1, pages)

    def post(self, task, **data):
        with closing(storage.connect(self.file)) as db:
            version = db.execute("SELECT version FROM project WHERE id=1").fetchone()[0]
        path = self.path
        if task == "rank":
            path += "/review"
        data.setdefault("version", version)
        data["task"] = task
        return self.client.post(path, data=data, follow_redirects=True)

    def saved(self):
        with closing(storage.connect(self.file)) as db:
            return [row["text"] for row in storage.get_notes(db, 1)]

    def test_01_06_real_ocr(self):
        jpeg = BytesIO()
        Image.open(BytesIO(B)).convert("RGB").save(jpeg, "JPEG", quality=95)
        files = [(BytesIO(A), "one.png"), (BytesIO(jpeg.getvalue()), "two.jpg")]
        response = self.post("add", files=files)
        self.assertEqual(response.status_code, 200)
        with closing(storage.connect(self.file)) as db:
            rows = storage.get_sentences(db, 1)
            self.assertEqual([r["text"] for r in rows], [S1, S2, S3])
        self.post("save", text_1="Plants release energy.")
        page = self.client.get(self.path).text
        self.assertIn("Plants release energy.", page)
        self.assertIn(S2, page)

    def test_02_03_25_image_limits(self):
        self.assertEqual(self.post("review").status_code, 400)
        many = [(BytesIO(A), "p.png") for i in range(11)]
        self.assertEqual(self.post("add", files=many).status_code, 400)
        self.assertIn("1 / 10", self.post("add", files=(BytesIO(A), "p.png")).text)
        more = [(BytesIO(B), "p.png") for i in range(9)]
        self.assertIn("10 / 10", self.post("add", files=more).text)
        self.assertEqual(self.post("add", files=(BytesIO(A), "x.png")).status_code, 400)
        response = self.post("replace:1", new_1=(BytesIO(B), "new.png"))
        self.assertIn("10 / 10", response.text)
        self.assertIn("new.png", response.text)
        self.assertEqual(response.text.count("Open original image"), 10)

    def test_04_bad_batch_is_atomic(self):
        self.load()
        for name, data in [("p.txt", A), ("bad.jpg", b"bad"), ("wrong.jpg", A)]:
            files = [(BytesIO(A), "extra.png"), (BytesIO(data), name)]
            response = self.post("add", files=files)
            self.assertEqual(response.status_code, 400)
            self.assertIn("2 / 10", response.text)
            self.assertNotIn("extra.png", response.text)

    @patch("capture.subprocess.run", side_effect=FileNotFoundError)
    def test_05_no_camera_or_ocr(self, command):
        self.load()
        self.assertIn("Camera unavailable", self.post("capture").text)
        self.assertIn("2 / 10", self.post("retake:1").text)
        self.assertEqual(read_page("file.png", A)["state"], "error")

    def test_07_white_page(self):
        out = BytesIO()
        Image.new("RGB", (900, 400), "white").save(out, "PNG")
        self.assertEqual(read_page("blank.png", out.getvalue())["state"], "empty")

    def test_08_19_order_and_sources(self):
        self.load()
        self.post("up:2")
        result = self.post("rank", count="3")
        self.assertEqual(self.saved(), [S3, S1, S2])
        self.assertIn("1. " + S3, result.text)
        self.assertIn("/project/1/source/2", result.text)
        self.assertEqual(self.client.get(self.path + "/source/2").data, B)
        self.assertEqual(self.client.get(self.path + "/source/1").data, A)
        self.assertEqual(self.client.get("/project/2/source/1").status_code, 404)

    def test_09_10_11_threshold(self):
        self.assertEqual(pairs(S2, "ENERGY, cells release release!")[0][2:], (3, 3))
        line = "Cells release energy during respiration."
        self.assertEqual(pairs(line, "Cells release energy during.")[0][2:], (4, 5))
        self.assertEqual(pairs(line, S2), [])
        self.assertEqual(pairs("", "!!!"), [])

    def test_12_13_keep_and_exclude(self):
        self.load(S2, S2)
        self.assertIn("100.0%", self.client.get(self.path + "/review").text)
        self.post("rank", count=2, keep=["1", "2"])
        self.assertEqual(self.saved(), [S2, S2])
        self.post("rank", count=2, keep=["1"])
        self.assertEqual(self.saved(), [S2])
        response = self.post("rank", count=2)
        self.assertEqual(response.status_code, 400)
        self.assertIn("No sentences available", response.text)
        self.assertEqual(self.saved(), [S2])

    def test_14_sample_from_images_to_pdf(self):
        self.client.post("/", data={"sample": 1})
        result = self.client.post("/project/2/review", data=dict(count=2, version=0),
                                  follow_redirects=True)
        self.assertIn("Score: 1.333", result.text)
        self.assertIn("Score: 1.500", result.text)
        with closing(storage.connect(self.file)) as db:
            scores = [s["score"] for s in storage.get_sentences(db, 2)]
            self.assertEqual(scores, [1, 4/3, 3/2])
        file = self.client.get("/project/2/notes.pdf")
        text = PdfReader(BytesIO(file.data)).pages[0].extract_text()
        self.assertLess(text.index(S2), text.index(S3))
        self.assertIn("page-1.png", text)
        self.assertIn("page-2.png", text)
        self.assertNotIn(S1, text)

    def test_15_count_limits(self):
        self.load()
        for n, target in [(1, [S3]), (3, [S1, S2, S3]), (5, [S1, S2, S3])]:
            self.post("rank", count=n)
            self.assertEqual(self.saved(), target)

    def test_16_17_tie_and_zero(self):
        self.load("Plants grow. Cells divide.", "")
        self.post("rank", count=1)
        self.assertEqual(self.saved(), [S1])
        self.load("The and the.", "")
        self.assertIn("Score: 0.000", self.post("rank", count=1).text)

    def test_18_bad_counts(self):
        self.load()
        self.post("rank", count=2)
        for n in ["0", "-1", "2.5", "two", "", "9223372036854775808"]:
            response = self.post("rank", count=n)
            self.assertEqual(response.status_code, 400)
            self.assertEqual(self.saved(), [S2, S3])

    def test_20_reopen(self):
        self.load()
        self.post("save", text_1="Cells absorb energy.")
        self.post("rank", count=2)
        storage.initialize(self.file)
        new_client = app.test_client()
        self.assertIn("Cells absorb energy.", new_client.get(self.path).text)
        page = new_client.get(self.path + "/review").text
        self.assertIn("1. Cells absorb energy.", page)
        self.assertIn("2. " + S3, page)
        self.assertEqual(new_client.get(self.path + "/source/1").data, A)

    def test_21_22_search(self):
        self.client.post("/", data=dict(title="B", subject="Biology", topic="Genes"))
        self.client.post("/", data=dict(title="C", subject="Chemistry", topic="Energy"))
        with closing(storage.connect(self.file)) as db:
            for subject, topic, ids in [("biology", "", {1, 2}), ("", "Energy", {1, 3}),
                                        ("Biology", "Energy", {1}), ("Physics", "", set())]:
                rows = storage.search(db, subject, topic)
                self.assertEqual({r["id"] for r in rows}, ids)
        self.assertIn("No matching projects", self.client.get("/?subject=Physics").text)

    def test_24_26_edit_invalidates_notes(self):
        self.load()
        self.post("rank", count=2)
        self.post("save", text_2="Water flows.")
        self.assertEqual(self.saved(), [])
        self.assertEqual(self.client.get(self.path + "/notes.pdf").status_code, 400)
        self.post("rank", count=2)
        self.assertEqual(self.saved(), [S1, S2])

    def test_27_failed_write(self):
        self.load()
        self.post("rank", count=2)
        with closing(storage.connect(self.file)) as db, db:
            db.execute("""
                CREATE TRIGGER stop_insert BEFORE INSERT ON note
                BEGIN SELECT RAISE(ABORT, 'test failure'); END
            """)
        with self.assertLogs(app.logger, level="ERROR"):
            response = self.post("rank", count=1)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.saved(), [S2, S3])
        self.assertIn("Showing 2 of 2", self.client.get(self.path + "/review").text)

    def test_28_page_breaks(self):
        sentences = [f"Term {i} has a different definition." for i in range(1, 41)]
        self.load(" ".join(sentences), "")
        self.post("rank", count=40, keep=[str(i) for i in range(1, 41)])
        file = self.client.get(self.path + "/notes.pdf")
        pages = PdfReader(BytesIO(file.data)).pages
        self.assertGreater(len(pages), 1)
        text = " ".join(page.extract_text() for page in pages)
        self.assertEqual(text.count("sheet.png"), 40)
        for sentence in sentences:
            self.assertEqual(text.count(sentence), 1)

    def test_29_old_tab(self):
        self.load()
        self.post("rank", count=2, version="0")
        self.assertEqual(self.post("rank", count=1, version="0").status_code, 400)
        self.assertEqual(self.saved(), [S2, S3])


    def test_30_figure_reference(self):
        text = "See Fig. 2 for mitosis. Mitosis produces two cells."
        self.assertEqual(split_sentences(text),
                         ["See Fig. 2 for mitosis.", "Mitosis produces two cells."])
        self.assertEqual(split_sentences("One cell. 2 remain."), ["One cell.", "2 remain."])
        self.assertEqual(split_sentences("Why? Yes! Done"), ["Why?", "Yes!", "Done"])


if __name__ == "__main__":
    unittest.main()
