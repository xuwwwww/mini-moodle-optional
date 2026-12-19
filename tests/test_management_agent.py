import unittest

import test_assignments_agent
from optional_app.storage import get_db


class ManagementTests(unittest.TestCase):
    setUp = test_assignments_agent.AssignmentTests.setUp
    sql = test_assignments_agent.AssignmentTests.sql
    visit = test_assignments_agent.AssignmentTests.visit
    url = "/assignments/1"

    def test_invalid_edit_keeps_original(self):
        for title, due, error in [
            ("  ", "2099-01-01T12:00", "作業標題不可空白。"),
            ("changed", "bad", "請確認截止時間。"),
            ("changed", "2020-01-01T12:00", "新的截止時間不可早於現在。"),
        ]:
            with self.subTest(title=title, due=due):
                page = self.visit(1, "/edit", title=title, due_at=due)
                self.assertIn(error, page.text)
                with self.app.app_context():
                    row = get_db().execute("SELECT * FROM assignments WHERE id=1").fetchone()
                    self.assertEqual((row["title"], row["due_at"]), ("HW", "2099-12-31 04:00:00"))

    def test_keep_original_deadline_after_closing(self):
        self.sql("UPDATE assignments SET due_at='2020-02-03 04:05:00'")
        page = self.visit(1, "/edit", title=" Final ", description=" Notes ", due_at="2020-02-03T12:05")
        self.assertIn("作業已更新。", page.text)
        with self.app.app_context():
            row = get_db().execute("SELECT * FROM assignments WHERE id=1").fetchone()
            self.assertEqual((row["title"], row["description"], row["due_at"]),
                             ("Final", "Notes", "2020-02-03 04:05:00"))

    def test_delete_confirmation_and_scope(self):
        self.sql("INSERT INTO assignments VALUES (2,1,'HW2','','2099-12-31 04:00:00')")
        self.assertIn("尚未確認刪除。", self.visit(1, "/delete", confirm="no").text)
        result = self.visit(1, "/delete", confirm="yes")
        self.assertIn("作業已刪除。", result.text)
        self.assertEqual(result.request.path, "/courses/1")
        self.assertIn("HW2", result.text)

    def test_anonymous_and_missing_download(self):
        self.assertEqual(self.client.get(self.url).location, "/login")
        self.assertEqual(self.visit(2, "/download/2").status_code, 404)
