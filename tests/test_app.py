import tempfile
import unittest
from pathlib import Path

from optional_app import create_app
from optional_app.storage import get_db


class AppTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "test-only",
            "DATABASE": str(Path(self.directory.name) / "test.sqlite3"),
        })
        self.client = self.app.test_client()

    def post(self, url, data=None):
        with self.client.session_transaction() as session:
            session["csrf"] = "test-token"
        return self.client.post(url, data={"csrf": "test-token", **(data or {})},
                                follow_redirects=True)

    def register(self, name, role):
        return self.post("/register", {
            "username": name, "password": "sample123",
            "confirm_password": "sample123", "role": role,
        })

    def login(self, name):
        return self.post("/login", {"username": name, "password": "sample123"})

    def setup_course(self):
        self.register("teacher", "teacher")
        self.register("student", "student")
        self.login("teacher")
        result = self.post("/courses/new", {"name": "軟體工程", "department": "CS"})
        self.assertEqual(result.status_code, 200)
        with self.app.app_context():
            row = get_db().execute("SELECT id, code FROM courses").fetchone()
        return row["id"], row["code"]

    def test_registration_login_and_logout(self):
        self.assertIn("註冊成功", self.register("student", "student").text)
        self.assertIn("帳號已存在", self.register("student", "student").text)
        self.assertIn("student", self.login("student").text)
        self.post("/logout")
        self.assertTrue(self.client.get("/").location.endswith("/login"))
        with self.app.app_context():
            row = get_db().execute("SELECT password_hash FROM users").fetchone()
            self.assertNotEqual(row["password_hash"], "sample123")

    def test_invalid_registration_and_password(self):
        result = self.post("/register", {
            "username": "student", "password": "123456",
            "confirm_password": "123456", "role": "student",
        })
        self.assertIn("密碼格式不符", result.text)
        self.assertIn("請選擇教師或學生", self.register("admin", "admin").text)
        self.assertIn("帳號或密碼錯誤", self.login("student").text)

    def test_join_normalizes_and_does_not_duplicate(self):
        course, code = self.setup_course()
        self.assertRegex(code, r"^CS[0-9]{7}$")
        self.login("student")
        self.assertEqual(self.client.get(f"/courses/{course}").status_code, 403)
        self.assertIn("課碼格式不符", self.post("/courses/join", {"code": "CS 123"}).text)
        self.assertIn("成功加入", self.post("/courses/join", {"code": f" {code.lower()} "}).text)
        self.assertIn("已加入", self.post("/courses/join", {"code": code}).text)
        with self.app.app_context():
            amount = get_db().execute("SELECT count(*) FROM enrollments").fetchone()[0]
            self.assertEqual(amount, 1)

    def test_teacher_cannot_join(self):
        _, code = self.setup_course()
        response = self.post("/courses/join", {"code": code})
        self.assertEqual(response.request.path, "/login")
        with self.app.app_context():
            self.assertEqual(get_db().execute("SELECT count(*) FROM enrollments").fetchone()[0], 0)

    def test_member_listing_and_permission(self):
        course, code = self.setup_course()
        self.login("student")
        url = f"/courses/{course}/members"
        self.assertEqual(self.client.get(url).status_code, 403)
        self.post("/courses/join", {"code": code})
        self.assertIn("teacher", self.client.get(url).text)
        self.login("teacher")
        self.assertIn("student", self.client.get(url).text)

    def test_announcement_order_survives_edit(self):
        course, code = self.setup_course()
        base = f"/courses/{course}/announcements"
        self.post(base, {"title": "第一則", "body": "原內容"})
        self.post(base, {"title": "第二則", "body": "新內容"})
        self.post(f"{base}/1/edit", {"title": "第一則更新", "body": "已更新"})
        self.login("student")
        self.post("/courses/join", {"code": code})
        page = self.client.get(f"/courses/{course}").text
        self.assertLess(page.index("第二則"), page.index("第一則更新"))
        self.assertEqual(self.post(base, {"title": "無權限", "body": "無權限"}).status_code, 403)

    def test_message_and_assignment(self):
        course, code = self.setup_course()
        base = f"/courses/{course}"
        self.assertIn("作業已建立", self.post(f"{base}/assignments", {
            "title": "期末作業", "description": "說明", "due_at": "2099-12-20T20:00",
        }).text)
        self.login("student")
        self.post("/courses/join", {"code": code})
        self.assertIn("留言不可空白", self.post(f"{base}/messages", {"body": " "}).text)
        self.post(f"{base}/messages", {"body": "留言一"})
        page = self.post(f"{base}/messages", {"body": "留言二"}).text
        self.assertLess(page.index("留言一"), page.index("留言二"))
        self.assertIn("期末作業", page)

    def test_assignment_uses_taiwan_time_and_rejects_past_deadline(self):
        course, _ = self.setup_course()
        url = f"/courses/{course}/assignments"
        result = self.post(url, {"title": "太早", "due_at": "2000-01-01T00:00"})
        self.assertIn("截止時間不可早於現在", result.text)
        result = self.post(url, {"title": "可留空說明", "due_at": "2099-01-01T20:00"})
        self.assertIn("截止 2099-01-01 20:00", result.text)
        with self.app.app_context():
            rows = get_db().execute("SELECT due_at FROM assignments").fetchall()
            self.assertEqual([r["due_at"] for r in rows], ["2099-01-01 12:00:00"])

    def test_unknown_course_code_and_unrelated_teacher(self):
        course, code = self.setup_course()
        self.register("another", "teacher")
        self.login("another")
        self.assertEqual(self.client.get(f"/courses/{course}/members").status_code, 403)
        self.assertEqual(self.post(f"/courses/{course}/assignments").status_code, 403)
        self.login("student")
        missing_code = "XX0000000"
        self.assertNotEqual(code, missing_code)
        self.assertIn("找不到這個課碼", self.post("/courses/join", {"code": missing_code}).text)
        with self.app.app_context():
            self.assertEqual(get_db().execute("SELECT count(*) FROM enrollments").fetchone()[0], 0)

    def test_stylesheet_is_served(self):
        response = self.client.get("/static/site.css")
        self.assertEqual(response.status_code, 200)
        response.close()

    def test_post_requires_csrf(self):
        self.assertEqual(self.client.post("/register").status_code, 400)

    def test_course_code_generation_can_retry_and_pad(self):
        from optional_app.codes import generate_course_code

        digits = iter((1, 7))
        result = generate_course_code("CS", {"CS0000001"}.__contains__, lambda: next(digits))
        self.assertEqual(result, "CS0000007")
