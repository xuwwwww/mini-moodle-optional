import io
import tempfile
import unittest
from pathlib import Path

from optional_app import create_app
from optional_app.storage import get_db


class AssignmentTests(unittest.TestCase):
    url = "/assignments/1"

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.app = create_app(dict(TESTING=True, DATABASE=str(Path(folder.name) / "test.db")))
        self.client = self.app.test_client()
        self.sql("""
            INSERT INTO users VALUES (1,'teacher','','teacher'),(2,'amy','','student'),
                (3,'sam','','student'),(4,'other','','teacher'),(5,'outside','','student');
            INSERT INTO courses VALUES (1,1,'課程','','CS1234567');
            INSERT INTO enrollments VALUES (1,2),(1,3);
            INSERT INTO assignments VALUES (1,1,'HW','','2099-12-31 04:00:00');
        """)

    def sql(self, script):
        with self.app.app_context():
            get_db().executescript(script)

    def visit(self, user, path="", **data):
        with self.client.session_transaction() as session:
            session.update(user_id=user, csrf="test")
        if data:
            return self.client.post(self.url + path, data=dict(csrf="test", **data),
                                    follow_redirects=True)
        return self.client.get(self.url + path)

    def upload(self, content=b"first", name="練習.txt", user=2):
        return self.visit(user, "/submit", file=(io.BytesIO(content), name))

    def grade(self, score="85", feedback="評語", user=1):
        return self.visit(user, "/grade/2", score=score, feedback=feedback)

    def test_student_and_teacher(self):
        self.assertIn("未繳交", self.visit(1).text)
        self.assertIn("待批改", self.upload().text)
        for user in (1, 2):
            self.assertEqual(self.visit(user, "/download/2").data, b"first")
        self.assertIn("已批改", self.grade().text)
        self.assertIn("評語", self.visit(2).text)
        self.assertNotIn("評語", self.visit(3).text)

    def test_replacement(self):
        self.upload()
        self.grade()
        self.assertIn("待批改", self.upload(b"second", "new.ZIP").text)
        self.assertNotIn("評語", self.visit(2).text)
        self.assertEqual(self.visit(1, "/download/2").data, b"second")

    def test_file_constraints(self):
        limit = 10 * 1024 * 1024
        self.assertIn("待批改", self.upload(b"a" * limit, "a.pdf").text)
        self.upload(b"valid", "file.docx")
        self.grade()
        for content, name in [(b"", "a.txt"), (b"a", "a.exe"), (b"x" * (limit+1), "a.txt")]:
            self.upload(content, name)
            self.assertEqual(self.visit(2, "/download/2").data, b"valid")
            self.assertIn("評語", self.visit(2).text)

    def test_access(self):
        self.upload()
        for user in (3, 4, 5):
            self.assertEqual(self.visit(user, "/download/2").status_code, 403)
        for user in (1, 4, 5):
            self.assertEqual(self.upload(user=user).status_code, 403)
        for user in (2, 4, 5):
            self.assertEqual(self.grade(user=user).status_code, 403)
            self.assertEqual(self.visit(user, "/edit", title="bad").status_code, 403)
            self.assertEqual(self.visit(user, "/delete", confirm="yes").status_code, 403)

    def test_score(self):
        self.assertEqual(self.grade().status_code, 404)
        self.upload()
        for value in ("-1", "101", "1.5", ""):
            self.grade(value)
            self.assertIn("待批改", self.visit(2).text)
        for value in ("0", "100"):
            self.grade(value, "")
            self.assertIn(value + " 分", self.visit(2).text)

    def test_deadline_and_edit(self):
        self.upload()
        self.grade()
        self.sql("UPDATE assignments SET due_at='2020-01-01 00:00:00'")
        self.upload(b"late")
        self.assertEqual(self.visit(2, "/download/2").data, b"first")
        self.visit(1, "/edit", title="bad", due_at="2021-01-01T12:00")
        self.assertNotIn("bad", self.visit(2).text)
        self.visit(1, "/edit", title="新版", due_at="2099-01-01T16:00")
        page = self.visit(2).text
        for expected in ("新版", "評語", "2099-01-01 16:00"):
            self.assertIn(expected, page)
        self.upload(b"new")
        self.assertEqual(self.visit(2, "/download/2").data, b"new")

    def test_delete(self):
        self.upload()
        self.grade()
        self.visit(1, "/delete", confirm="no")
        self.assertIn("評語", self.visit(2).text)
        self.visit(1, "/delete", confirm="yes")
        self.assertEqual(self.visit(1).status_code, 404)
        with self.app.app_context():
            self.assertEqual(get_db().execute("SELECT COUNT(*) FROM submissions").fetchone()[0], 0)
