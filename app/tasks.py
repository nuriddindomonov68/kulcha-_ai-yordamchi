from app.database import connect

def add_task(user_id, title, due_at=None):
    title = title.strip()
    if not title:
        return {"ok": False, "message": "Vazifa nomi bo‘sh."}
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO tasks(user_id,title,due_at) VALUES(?,?,?)",
            (user_id, title, due_at)
        )
        task_id = cur.lastrowid
    return {"ok": True, "task_id": task_id, "title": title, "due_at": due_at}

def list_tasks(user_id, include_done=False):
    sql = "SELECT id,title,due_at,is_done FROM tasks WHERE user_id=?"
    params = [user_id]
    if not include_done:
        sql += " AND is_done=0"
    sql += " ORDER BY is_done,id DESC LIMIT 30"
    with connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]

def complete_task(user_id, task_id):
    with connect() as conn:
        cur = conn.execute(
            "UPDATE tasks SET is_done=1 WHERE id=? AND user_id=?",
            (task_id, user_id)
        )
    return {"ok": cur.rowcount > 0, "message": "Bajarildi." if cur.rowcount else "Vazifa topilmadi."}
