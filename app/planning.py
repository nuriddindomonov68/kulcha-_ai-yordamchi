"""Persistent plans and steps for the AI Companion agent."""
from app.database import connect


def create_plan(user_id: str, title: str, steps: list[str]):
    title = (title or "").strip()
    clean_steps = [str(s).strip() for s in (steps or []) if str(s).strip()]
    if not title:
        return {"ok": False, "message": "Reja nomi bo‘sh bo‘lishi mumkin emas."}
    if not clean_steps:
        return {"ok": False, "message": "Rejada kamida bitta qadam bo‘lishi kerak."}
    if len(clean_steps) > 20:
        return {"ok": False, "message": "Bitta rejada ko‘pi bilan 20 ta qadam bo‘lishi mumkin."}
    with connect() as conn:
        cur = conn.execute("INSERT INTO plans(user_id,title) VALUES(?,?)", (user_id, title))
        plan_id = cur.lastrowid
        conn.executemany(
            "INSERT INTO plan_steps(plan_id,step_order,title) VALUES(?,?,?)",
            [(plan_id, i, step[:500]) for i, step in enumerate(clean_steps, 1)],
        )
    return {"ok": True, "plan_id": plan_id, "title": title, "step_count": len(clean_steps), "steps": clean_steps}


def list_plans(user_id: str, include_completed: bool = False):
    with connect() as conn:
        sql = "SELECT id,title,is_done,created_at FROM plans WHERE user_id=?"
        params = [user_id]
        if not include_completed:
            sql += " AND is_done=0"
        sql += " ORDER BY id DESC LIMIT 30"
        plans = conn.execute(sql, params).fetchall()
        result = []
        for plan in plans:
            steps = conn.execute(
                "SELECT id,step_order,title,is_done,completed_at FROM plan_steps WHERE plan_id=? ORDER BY step_order",
                (plan["id"],),
            ).fetchall()
            result.append({**dict(plan), "steps": [dict(s) for s in steps]})
    return result


def complete_plan_step(user_id: str, step_id: int):
    with connect() as conn:
        row = conn.execute(
            "SELECT ps.plan_id FROM plan_steps ps JOIN plans p ON p.id=ps.plan_id WHERE ps.id=? AND p.user_id=?",
            (step_id, user_id),
        ).fetchone()
        if row is None:
            return {"ok": False, "message": "Reja qadami topilmadi."}
        conn.execute(
            "UPDATE plan_steps SET is_done=1, completed_at=CURRENT_TIMESTAMP WHERE id=?",
            (step_id,),
        )
        remaining = conn.execute(
            "SELECT COUNT(*) FROM plan_steps WHERE plan_id=? AND is_done=0", (row["plan_id"],)
        ).fetchone()[0]
        if remaining == 0:
            conn.execute("UPDATE plans SET is_done=1 WHERE id=?", (row["plan_id"],))
    return {"ok": True, "step_id": step_id, "plan_completed": remaining == 0,
            "message": "Qadam bajarildi." if remaining else "Barcha qadamlar bajarildi. Reja yakunlandi."}
