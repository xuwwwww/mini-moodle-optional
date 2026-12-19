import re
import secrets
from datetime import datetime, timedelta, timezone
from io import BytesIO

from flask import Blueprint, abort, flash, g, redirect, render_template, request, send_file, url_for

from .storage import get_db

LIMIT = 10 * 1024 * 1024
TAIPEI = timezone(timedelta(hours=8))


def parse_deadline(value):
    local = datetime.strptime(value, "%Y-%m-%dT%H:%M")
    return local.replace(tzinfo=TAIPEI)


def utc_timestamp(value):
    return value.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def now():
    return utc_timestamp(datetime.now(timezone.utc))


def back(message):
    flash(message)
    return redirect(url_for(".detail", aid=g.work["id"]))


def assignment_pages(course_access):
    bp = Blueprint("work", __name__, url_prefix="/assignments/<int:aid>")

    @bp.before_request
    def access():
        if g.user is None:
            return redirect(url_for("login"))
        db = get_db()
        if request.method == "POST":
            db.execute("BEGIN IMMEDIATE")
        g.work = db.execute("SELECT * FROM assignments WHERE id=?", (request.view_args["aid"],)).fetchone()
        if g.work is None:
            abort(404)
        g.course, g.owner = course_access(g.work["course_id"])

    @bp.get("")
    def detail(aid):
        rows = get_db().execute("""
            SELECT u.id, u.username, s.filename, s.submitted, s.score, s.feedback, s.version
            FROM enrollments e JOIN users u ON u.id=e.student_id
            LEFT JOIN submissions s ON s.student_id=u.id AND s.assignment_id=?
            WHERE e.course_id=? AND (? OR u.id=?) ORDER BY u.username
        """, (aid, g.course["id"], g.owner, g.user["id"])).fetchall()
        return render_template("assignment.html", work=g.work, rows=rows, closed=now() >= g.work["due_at"])

    @bp.post("/submit")
    def submit(aid):
        if g.owner or g.user["role"] != "student":
            abort(403)
        file = request.files.get("file")
        name = (file.filename or "").replace("\\", "/").split("/")[-1].strip() if file else ""
        if not re.fullmatch(r"[^\x00-\x1f]{1,250}\.(pdf|docx|zip|txt)", name, re.I):
            return back("請選擇 PDF、DOCX、ZIP 或 TXT 檔案。")
        data = file.read(LIMIT + 1)
        if not data or len(data) > LIMIT:
            return back("檔案不可為空，大小上限為 10 MB。")
        submitted = now()
        if submitted >= g.work["due_at"]:
            return back("已截止，無法繳交。")
        with get_db() as db:
            db.execute("""
                INSERT INTO submissions (assignment_id,student_id,filename,content,submitted,version)
                VALUES (?,?,?,?,?,?)
                ON CONFLICT(assignment_id,student_id) DO UPDATE SET
                filename=excluded.filename, content=excluded.content, submitted=excluded.submitted,
                version=excluded.version, score=NULL, feedback=NULL
            """, (aid, g.user["id"], name, data, submitted, secrets.token_hex(16)))
        return back("作業已繳交。")

    @bp.get("/download/<int:sid>")
    def download(aid, sid):
        if not g.owner and sid != g.user["id"]:
            abort(403)
        row = get_db().execute("SELECT filename,content FROM submissions WHERE assignment_id=? AND student_id=?",
                               (aid, sid)).fetchone()
        if not row:
            abort(404)
        response = send_file(BytesIO(row["content"]), as_attachment=True, download_name=row["filename"],
                             mimetype="application/octet-stream")
        response.cache_control.no_store = True
        return response

    @bp.post("/grade/<int:sid>")
    def grade(aid, sid):
        if not g.owner:
            abort(403)
        score = request.form.get("score", "").strip()
        if not re.fullmatch(r"[0-9]{1,3}", score) or int(score) > 100:
            return back("成績請填 0 到 100 的整數。")
        db = get_db()
        row = db.execute("SELECT version FROM submissions WHERE assignment_id=? AND student_id=?",
                         (aid, sid)).fetchone()
        if not row:
            abort(404)
        if request.form.get("version", row["version"]) != row["version"]:
            return back("學生已重新繳交，請重新下載後再批改。")
        with db:
            db.execute("UPDATE submissions SET score=?, feedback=? WHERE assignment_id=? AND student_id=?",
                       (int(score), request.form.get("feedback", "").strip(), aid, sid))
        return back("成績已儲存。")

    from .assignment_management import delete, edit

    bp.post("/edit")(edit)
    bp.post("/delete")(delete)
    return bp
