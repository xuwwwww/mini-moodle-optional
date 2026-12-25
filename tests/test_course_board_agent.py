import unittest

import test_assignments_agent as fixtures


class CourseBoard(unittest.TestCase):
    setUp, sql, visit = fixtures.AssignmentTests.setUp, fixtures.AssignmentTests.sql, fixtures.AssignmentTests.visit
    url = "/courses/1"

    def post(self, user, path, **data):
        return self.visit(user, path, confirm="yes", **data)

    def test_leave_preserves_history_and_blocks_access(self):
        self.post(2, "/messages", body="原留言")
        self.assertIn("已退選", self.post(2, "/leave").text)
        self.assertEqual(self.visit(2).status_code, 403)
        for path in ("/messages", "/messages/1/edit", "/messages/1/delete"):
            self.assertEqual(self.post(2, path, body="更新").status_code, 403)
        self.assertIn("原留言", self.visit(1).text)

    def test_add_student(self):
        self.assertIn("outside", self.post(1, "/members", username=" outside ").text)
        self.assertIn("已加入", self.post(1, "/members", username="outside").text)
        self.assertEqual(self.visit(5).status_code, 200)

    def test_only_owner_adds_students(self):
        for user in (2, 4, 5):
            self.assertEqual(self.post(user, "/members", username="outside").status_code, 403)
        for name in ("other", "notfound", ""):
            self.assertIn("找不到學生", self.post(1, "/members", username=name).text)
        self.assertEqual(self.post(1, "/leave").status_code, 403)

    def test_author_changes(self):
        self.post(2, "/messages", body="初稿")
        self.assertIn("新內容", self.post(2, "/messages/1/edit", body="新內容").text)
        self.assertNotIn("新內容", self.post(2, "/messages/1/delete").text)

    def test_teacher_can_delete_but_not_rewrite(self):
        self.post(2, "/messages", body="原留言")
        for user in (1, 3):
            self.assertEqual(self.post(user, "/messages/1/edit", body="改寫").status_code, 403)
        self.assertEqual(self.post(3, "/messages/1/delete").status_code, 403)
        self.assertEqual(self.post(1, "/messages/1/delete").status_code, 200)
        self.assertNotIn("原留言", self.visit(1).text)

    def test_other_course(self):
        self.sql("INSERT INTO courses VALUES (2,1,'B','','CS1234568'); INSERT INTO messages (course_id,author_id,body) VALUES (2,1,'另一門');")
        for action in ("edit", "delete"):
            self.assertEqual(self.post(1, "/messages/1/" + action, body="改寫").status_code, 404)

    def test_invalid_edit(self):
        self.post(2, "/messages", body="初稿")
        for body in (" ", "x"*2001):
            response = self.post(2, "/messages/1/edit", body=body)
            self.assertIn("留言不可空白", response.text)
            self.assertIn("初稿", response.text)
