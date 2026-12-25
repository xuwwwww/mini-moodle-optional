import hmac
import os
import re
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .assignments import LIMIT, TAIPEI, assignment_pages, parse_deadline, utc_timestamp
from .codes import generate_course_code, normalize_course_code
from .storage import SCHEMA, close_db, get_db


ROLE_NAMES = {"teacher": "教師", "student": "學生"}


def create_app(config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("OPTIONAL_SECRET_KEY") or secrets.token_hex(32),
        DATABASE=str(Path(app.instance_path) / "optional.sqlite3"),
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    if config:
        app.config.update(config)
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    app.teardown_appcontext(close_db)
    with app.app_context():
        get_db().executescript(SCHEMA)

    @app.before_request
    def load_user():
        if request.endpoint == "work.submit":
            request.max_content_length = LIMIT + 64 * 1024
        csrf = session.setdefault("csrf", secrets.token_urlsafe(24))
        if request.method == "POST":
            token = request.form.get("csrf", "")
            if not hmac.compare_digest(csrf.encode(), token.encode()):
                abort(400)
        user_id = session.get("user_id")
        g.user = get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone() if user_id else None

    def local_deadline(value):
        utc = datetime.fromisoformat(value).replace(tzinfo=timezone.utc)
        return utc.astimezone(TAIPEI).strftime("%Y-%m-%d %H:%M")

    @app.context_processor
    def template_values():
        return {"role_names": ROLE_NAMES, "local_deadline": local_deadline}

    @app.get("/")
    def dashboard():
        if g.user is None:
            return redirect(url_for("login"))
        courses = get_db().execute(
            """SELECT * FROM courses WHERE teacher_id = ? OR id IN
               (SELECT course_id FROM enrollments WHERE student_id = ?) ORDER BY id DESC""",
            (g.user["id"], g.user["id"]),
        ).fetchall()
        return render_template("dashboard.html", courses=courses)

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            role = request.form.get("role")
            if role not in ROLE_NAMES:
                flash("請選擇教師或學生")
            elif not username or len(username) > 80:
                flash("請輸入 1 到 80 字的帳號")
            elif not (6 <= len(password) <= 20 and re.search(r"[a-zA-Z]", password)
                      and re.search(r"[0-9]", password)):
                flash("密碼格式不符，請輸入 6 到 20 字，含英文字母和數字")
            elif password != request.form.get("confirm_password"):
                flash("兩次輸入的密碼不同")
            else:
                db = get_db()
                try:
                    with db:
                        db.execute(
                            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                            (username, generate_password_hash(password), role),
                        )
                except sqlite3.IntegrityError:
                    flash("帳號已存在")
                else:
                    flash("註冊成功，請登入")
                    return redirect(url_for("login"))
        return render_template("auth.html", registering=True)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            user = get_db().execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
            if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
                session.clear()
                session["user_id"] = user["id"]
                return redirect(url_for("dashboard"))
            flash("帳號或密碼錯誤")
        return render_template("auth.html", registering=False)

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.route("/courses/new", methods=["GET", "POST"])
    def create_course():
        if g.user is None:
            return redirect(url_for("login"))
        if g.user["role"] != "teacher":
            abort(403)
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            description = request.form.get("description", "").strip()
            department = request.form.get("department", "").strip().upper()
            if not name or len(name) > 100 or len(description) > 2000:
                flash("課程名稱不可空白，名稱最多 100 字，說明最多 2,000 字")
            elif not re.fullmatch(r"[A-Z]{2}", department):
                flash("系所代碼須為兩個英文字母")
            else:
                db = get_db()
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    def is_taken(code):
                        row = db.execute("SELECT 1 FROM courses WHERE code = ?", (code,))
                        return row.fetchone() is not None

                    code = generate_course_code(department, is_taken)
                    course = db.execute(
                        "INSERT INTO courses (teacher_id, name, description, code) VALUES (?, ?, ?, ?)",
                        (g.user["id"], name, description, code),
                    )
                return redirect(url_for("course_detail", course_id=course.lastrowid))
        return render_template("course_new.html")

    @app.post("/courses/join")
    def join_course():
        if g.user is None:
            return redirect(url_for("login"))
        if g.user["role"] != "student":
            return redirect(url_for("login"))
        code = normalize_course_code(request.form.get("code", ""))
        if code is None:
            flash("課碼格式不符")
            return redirect(url_for("dashboard"))
        db = get_db()
        with db:
            course = db.execute("SELECT id FROM courses WHERE code = ?", (code,)).fetchone()
            if course is None:
                flash("找不到這個課碼")
                return redirect(url_for("dashboard"))
            added = db.execute(
                """INSERT INTO enrollments (course_id, student_id) VALUES (?, ?)
                   ON CONFLICT(course_id, student_id) DO NOTHING""",
                (course["id"], g.user["id"]),
            )
        flash("成功加入" if added.rowcount else "你已加入這門課程")
        return redirect(url_for("course_detail", course_id=course["id"]))

    def course_access(course_id, *, teacher_only=False):
        db = get_db()
        course = db.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()
        if course is None:
            abort(404)
        owner = course["teacher_id"] == g.user["id"]
        if not owner:
            member = db.execute(
                "SELECT 1 FROM enrollments WHERE course_id = ? AND student_id = ?",
                (course_id, g.user["id"]),
            ).fetchone()
            if teacher_only or member is None:
                abort(403)
        return course, owner

    @app.get("/courses/<int:course_id>")
    def course_detail(course_id):
        if g.user is None:
            return redirect(url_for("login"))
        course, owner = course_access(course_id)
        db = get_db()
        announcements = db.execute(
            "SELECT * FROM announcements WHERE course_id = ? ORDER BY id DESC", (course_id,),
        ).fetchall()
        messages = db.execute(
            """SELECT messages.*, users.username FROM messages JOIN users ON users.id = messages.author_id
               WHERE messages.course_id = ? ORDER BY messages.id""", (course_id,),
        ).fetchall()
        assignments = db.execute(
            """SELECT a.*, s.student_id AS submitted_by, s.score
               FROM assignments a LEFT JOIN submissions s ON s.assignment_id=a.id AND s.student_id=?
               WHERE a.course_id=? ORDER BY a.due_at, a.id""", (g.user["id"], course_id),
        ).fetchall()
        return render_template("course.html", course=course, owner=owner, announcements=announcements,
                               messages=messages, assignments=assignments)

    @app.post("/courses/<int:course_id>/leave")
    def leave_course(course_id):
        if g.user is None:
            return redirect(url_for("login"))
        _, owner = course_access(course_id)
        if owner:
            abort(403)
        db = get_db()
        with db:
            db.execute("DELETE FROM enrollments WHERE course_id=? AND student_id=?",
                       (course_id, g.user["id"]))
        flash("已退選，原有留言和作業紀錄會保留")
        return redirect(url_for("dashboard"))

    @app.post("/courses/<int:course_id>/members")
    def add_student(course_id):
        if g.user is None:
            return redirect(url_for("login"))
        course_access(course_id, teacher_only=True)
        db = get_db()
        name = request.form.get("username", "").strip()
        with db:
            student = db.execute("SELECT id FROM users WHERE username=? AND role='student'",
                                 (name,)).fetchone()
            if not student:
                flash("找不到學生帳號")
            else:
                added = db.execute(
                    """INSERT INTO enrollments (course_id, student_id) VALUES (?, ?)
                       ON CONFLICT(course_id, student_id) DO NOTHING""", (course_id, student["id"]))
                flash("已新增學生" if added.rowcount else "學生已加入這門課程")
        return redirect(url_for("members", course_id=course_id))

    @app.get("/courses/<int:course_id>/members")
    def members(course_id):
        if g.user is None:
            return redirect(url_for("login"))
        course, _ = course_access(course_id)
        members = get_db().execute(
            """SELECT username, role FROM users WHERE id = ? OR id IN
               (SELECT student_id FROM enrollments WHERE course_id = ?)
               ORDER BY role DESC, username""", (course["teacher_id"], course_id),
        ).fetchall()
        return render_template("members.html", course=course, members=members)

    @app.post("/courses/<int:course_id>/announcements")
    @app.route("/courses/<int:course_id>/announcements/<int:announcement_id>/edit", methods=["GET", "POST"])
    def announcement(course_id, announcement_id=None):
        if g.user is None:
            return redirect(url_for("login"))
        course, _ = course_access(course_id, teacher_only=True)
        db = get_db()
        existing = None
        if announcement_id is not None:
            existing = db.execute(
                "SELECT * FROM announcements WHERE id = ? AND course_id = ?", (announcement_id, course_id),
            ).fetchone()
            if existing is None:
                abort(404)
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            body = request.form.get("body", "").strip()
            if not title or not body or len(title) > 200 or len(body) > 10000:
                flash("請填公告標題與內容，標題最多 200 字，內容最多 10,000 字")
                return render_template("announcement.html", course=course, announcement=existing)
            with db:
                if existing:
                    db.execute(
                        "UPDATE announcements SET title = ?, body = ? WHERE id = ? AND course_id = ?",
                        (title, body, announcement_id, course_id),
                    )
                else:
                    db.execute("INSERT INTO announcements (course_id, title, body) VALUES (?, ?, ?)",
                               (course_id, title, body))
            return redirect(url_for("course_detail", course_id=course_id))
        return render_template("announcement.html", course=course, announcement=existing)

    @app.post("/courses/<int:course_id>/messages")
    @app.post("/courses/<int:course_id>/messages/<int:message_id>/edit")
    def post_message(course_id, message_id=None):
        if g.user is None:
            return redirect(url_for("login"))
        course_access(course_id)
        db = get_db()
        body = request.form.get("body", "").strip()
        with db:
            if message_id is not None:
                check_message(db, course_id, message_id)
            if not body or len(body) > 2000:
                flash("留言不可空白，最多 2,000 字")
                if message_id is None:
                    return render_template("message.html", course_id=course_id)
            elif message_id is None:
                db.execute("INSERT INTO messages (course_id, author_id, body) VALUES (?, ?, ?)",
                           (course_id, g.user["id"], body))
            else:
                db.execute("UPDATE messages SET body=? WHERE id=? AND course_id=?",
                           (body, message_id, course_id))
        return redirect(url_for("course_detail", course_id=course_id))

    def check_message(db, course_id, message_id, *, allow_teacher=False):
        row = db.execute("SELECT author_id FROM messages WHERE id=? AND course_id=?",
                         (message_id, course_id)).fetchone()
        if row is None:
            abort(404)
        if row["author_id"] != g.user["id"] and not allow_teacher:
            abort(403)

    @app.post("/courses/<int:course_id>/messages/<int:message_id>/delete")
    def delete_message(course_id, message_id):
        if g.user is None:
            return redirect(url_for("login"))
        _, owner = course_access(course_id)
        db = get_db()
        with db:
            check_message(db, course_id, message_id, allow_teacher=owner)
            db.execute("DELETE FROM messages WHERE id=? AND course_id=?", (message_id, course_id))
        return redirect(url_for("course_detail", course_id=course_id))

    @app.post("/courses/<int:course_id>/assignments")
    def create_assignment(course_id):
        if g.user is None:
            return redirect(url_for("login"))
        course_access(course_id, teacher_only=True)
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        due_input = request.form.get("due_at", "")
        if not title or not due_input:
            flash("作業標題與截止時間不可空白")
            return redirect(url_for("course_detail", course_id=course_id))
        try:
            due_at = parse_deadline(due_input)
        except ValueError:
            flash("截止時間格式不正確")
            return redirect(url_for("course_detail", course_id=course_id))
        if due_at < datetime.now(TAIPEI):
            flash("截止時間不可早於現在")
            return redirect(url_for("course_detail", course_id=course_id))
        db = get_db()
        with db:
            db.execute("INSERT INTO assignments (course_id, title, description, due_at) VALUES (?, ?, ?, ?)",
                       (course_id, title, description, utc_timestamp(due_at)))
        flash("作業已建立")
        return redirect(url_for("course_detail", course_id=course_id))

    app.register_blueprint(assignment_pages(course_access))

    @app.errorhandler(413)
    def too_large(error):
        if request.endpoint == "work.submit":
            return "檔案過大，請選擇 10 MB 以內的檔案。", 413
        return error

    return app
