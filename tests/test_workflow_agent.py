import io
import re
import unittest

import test_app


class WorkflowTests(unittest.TestCase):
    setUp = test_app.AppTests.setUp
    post = test_app.AppTests.post
    register = test_app.AppTests.register
    login = test_app.AppTests.login
    setup_course = test_app.AppTests.setup_course

    def test_course_to_grades(self):
        course, code = self.setup_course()
        base = f"/courses/{course}"
        page = self.post(base + "/assignments", {"title": "HW", "due_at": "2099-12-01T12:00"})
        link = re.search(r'href="(/assignments/\d+)">HW', page.text)[1]
        teacher = self.client
        self.client = self.app.test_client()
        self.login("student")
        self.assertIn("未繳交", self.post("/courses/join", {"code": code}).text)
        upload = re.search(r'action="([^"]+/submit)"', self.client.get(link).text)[1]
        self.post(upload, {"file": (io.BytesIO(b"one"), "one.txt")})
        self.assertIn("待批改", self.client.get(base).text)
        old = teacher.get(link).text
        action = re.search(r'action="([^"]+/grade/\d+)"', old)[1]
        version = re.search(r'name="version" value="([^"]+)"', old)[1]
        self.post(upload, {"file": (io.BytesIO(b"two"), "two.txt")})
        student = self.client
        self.client = teacher
        result = self.post(action, {"version": version, "score": "50"})
        self.assertIn("學生已重新繳交", result.text)
        self.assertIn("待批改", student.get(link).text)
        current = re.search(r'name="version" value="([^"]+)"', result.text)[1]
        self.post(action, {"version": current, "score": "99", "feedback": "完成"})
        self.assertIn("已批改", student.get(base).text)
        self.assertIn("99 分", student.get(link).text)
        self.assertEqual(student.post(upload, data={}).status_code, 400)
