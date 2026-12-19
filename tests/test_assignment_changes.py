import sys
import unittest
from unittest.mock import patch

import test_assignments_agent
from optional_app.storage import get_db


class AssignmentChanges(unittest.TestCase):
    setUp = test_assignments_agent.AssignmentTests.setUp
    sql = test_assignments_agent.AssignmentTests.sql
    visit = test_assignments_agent.AssignmentTests.visit
    url = "/assignments/1"

    def assignment(self):
        with self.app.app_context():
            return tuple(get_db().execute(
                "SELECT title, description, due_at FROM assignments WHERE id=1"
            ).fetchone())

    def test_incomplete_edit_is_not_saved(self):
        original = self.assignment()
        for fields, message in [
            ({"due_at": "2099-01-01T08:00"}, "作業標題不可空白。"),
            ({"title": "   ", "due_at": "2099-01-01T08:00"}, "作業標題不可空白。"),
            ({"title": "HW2"}, "請確認截止時間。"),
            ({"title": "HW2", "due_at": "2099-02-29T08:00"}, "請確認截止時間。"),
        ]:
            with self.subTest(fields=fields):
                page = self.visit(1, "/edit", description="修改", **fields)
                self.assertIn(message, page.text)
                self.assertEqual(self.assignment(), original)

    def test_deadline_at_current_minute(self):
        module = sys.modules.get("optional_app.assignment_management", sys.modules["optional_app.assignments"])
        clock = patch.object(module, "now", return_value="2030-01-01 00:00:00")
        clock.start()
        self.addCleanup(clock.stop)
        original = self.assignment()
        page = self.visit(1, "/edit", title="早一分鐘", due_at="2030-01-01T07:59")
        self.assertIn("新的截止時間不可早於現在。", page.text)
        self.assertEqual(self.assignment(), original)
        page = self.visit(1, "/edit", title=" 期末 ", due_at="2030-01-01T08:00")
        self.assertIn("作業已更新。", page.text)
        self.assertEqual(self.assignment(), ("期末", "", "2030-01-01 00:00:00"))

    def test_correct_notes_after_deadline(self):
        self.sql("UPDATE assignments SET due_at='2020-12-31 16:15:00'")
        page = self.visit(1, "/edit", title=" HW ", description=" 附上原始碼 ",
                          due_at="2021-01-01T00:15")
        self.assertIn("作業已更新。", page.text)
        self.assertEqual(self.assignment(), ("HW", "附上原始碼", "2020-12-31 16:15:00"))

    def test_delete_requires_confirmation_and_only_removes_its_submissions(self):
        self.sql("""
            INSERT INTO assignments VALUES (2,1,'HW2','','2099-12-31 04:00:00');
            INSERT INTO submissions VALUES
                (1,2,'a.txt',X'41','2025-01-01 00:00:00','v1',80,'A'),
                (2,2,'b.txt',X'42','2025-01-02 00:00:00','v2',90,'B');
        """)
        self.visit(1)
        page = self.client.post(self.url + "/delete", data={"csrf": "test"}, follow_redirects=True)
        self.assertIn("尚未確認刪除。", page.text)
        self.assertEqual(self.visit(2, "/download/2").data, b"A")
        page = self.visit(1, "/delete", confirm="yes")
        self.assertEqual(page.request.path, "/courses/1")
        self.assertIn("作業已刪除。", page.text)
        self.assertEqual(self.visit(1).status_code, 404)
        with self.app.app_context():
            rows = get_db().execute("SELECT assignment_id, content, score, feedback FROM submissions")
            self.assertEqual([tuple(row) for row in rows], [(2, b"B", 90, "B")])
