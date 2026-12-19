from flask import abort, flash, g, redirect, request, url_for

from .assignments import back, now, parse_deadline, utc_timestamp
from .storage import get_db


def edit(aid):
    if not g.owner:
        abort(403)
    title = request.form.get("title", "").strip()
    if not title:
        return back("作業標題不可空白。")
    try:
        due = utc_timestamp(parse_deadline(request.form.get("due_at", "")))
    except (ValueError, OverflowError):
        return back("請確認截止時間。")
    if due != g.work["due_at"] and due < now():
        return back("新的截止時間不可早於現在。")
    with get_db() as db:
        db.execute("UPDATE assignments SET title=?, description=?, due_at=? WHERE id=?",
                   (title, request.form.get("description", "").strip(), due, aid))
    return back("作業已更新。")


def delete(aid):
    if not g.owner:
        abort(403)
    if request.form.get("confirm") != "yes":
        return back("尚未確認刪除。")
    with get_db() as db:
        db.execute("DELETE FROM assignments WHERE id=?", (aid,))
    flash("作業已刪除。")
    return redirect(url_for("course_detail", course_id=g.course["id"]))
