import html
import re
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import storage
from app import create_app


S1 = "Plants grow."
S2 = "Cells release energy."
S3 = "The energy moves."


def rendered_notes(response):
    matches = re.findall(r'<p class="note-text">(.*?)</p>', response.get_data(as_text=True))
    return [html.unescape(text) for text in matches]


class NotesCheckpointTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.db = Path(workspace.name) / "test_notes.db"
        self.app = create_app(self.db)
        self.app.testing = True
        self.client = self.app.test_client()

    def generate(self, count="2", page1=storage.SAMPLE_PAGES[0], page2=storage.SAMPLE_PAGES[1]):
        return self.client.post(
            "/generate", data={"requested_count": count, "page_1": page1, "page_2": page2},
            follow_redirects=True,
        )

    def test_tc14_ranks_and_displays_in_source_order(self):
        response = self.generate()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(rendered_notes(response), [S2, S3])
        self.assertIn("Page 1, sentence 2", response.get_data(as_text=True))
        self.assertIn("Page 2, sentence 1", response.get_data(as_text=True))
        with closing(storage.connect(self.db)) as db:
            rows = db.execute("SELECT score FROM Sentence ORDER BY image_id, position").fetchall()
        self.assertEqual([row["score"] for row in rows], [1, 4 / 3, 3 / 2])

    def test_tc15_handles_one_exactly_enough_and_more_than_available(self):
        for count, expected in [("1", [S3]), ("3", [S1, S2, S3]), ("5", [S1, S2, S3])]:
            with self.subTest(count=count):
                response = self.generate(count)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(rendered_notes(response), expected)

    def test_tc16_tie_goes_to_the_earlier_sentence(self):
        response = self.generate("1", "Plants grow. Cells divide.", "")
        self.assertEqual(rendered_notes(response), [S1])

    def test_tc17_common_words_score_zero(self):
        response = self.generate("1", "The and the.", "")
        self.assertEqual(rendered_notes(response), ["The and the."])
        self.assertIn("Score: 0.000", response.get_data(as_text=True))

    def test_tc18_invalid_counts_do_not_change_saved_data(self):
        self.assertEqual(rendered_notes(self.generate()), [S2, S3])
        for count in ("0", "-1", "2.5", "two", "", "9223372036854775808"):
            with self.subTest(count=count):
                response = self.generate(count, "The change must not be saved.", "")
                self.assertEqual(response.status_code, 400)
                self.assertIn('role="alert"', response.get_data(as_text=True))
                self.assertEqual(rendered_notes(response), [S2, S3])
        project, pages, _ = storage.read_project(self.db)
        self.assertEqual(project["requested_count"], 2)
        self.assertEqual([page["corrected_text"] for page in pages], list(storage.SAMPLE_PAGES))

    def test_empty_or_punctuation_only_batch_rolls_back_edits(self):
        self.assertEqual(rendered_notes(self.generate()), [S2, S3])
        response = self.generate("1", "!!!", "  ")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(rendered_notes(self.client.get("/")), [S2, S3])
        project, pages, _ = storage.read_project(self.db)
        self.assertEqual(project["requested_count"], 2)
        self.assertEqual([page["corrected_text"] for page in pages], list(storage.SAMPLE_PAGES))

    def test_tc26_corrected_text_replaces_outdated_notes(self):
        self.assertEqual(rendered_notes(self.generate()), [S2, S3])
        updated = self.generate("2", storage.SAMPLE_PAGES[0], "Water flows.")
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(rendered_notes(updated), [S1, S2])

    def test_scores_use_only_retained_sentences(self):
        with closing(storage.connect(self.db)) as db, db:
            db.execute("UPDATE Sentence SET keep_flag = 0 WHERE text = ?", (S3,))
        response = self.generate("1")
        self.assertEqual(rendered_notes(response), [S1])

    def test_saved_notes_reopen_from_disk_in_a_new_app_instance(self):
        self.assertEqual(rendered_notes(self.generate()), [S2, S3])
        another_app = create_app(self.db)
        response = another_app.test_client().get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(rendered_notes(response), [S2, S3])
        self.assertIn("Page 2, sentence 1", response.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
