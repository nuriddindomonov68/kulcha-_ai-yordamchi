import json
import re

from app.database import connect

MEMORY_TYPES = {"profile", "episodic", "semantic", "preference"}
CATEGORIES = {"goal", "preference", "study", "work", "general"}
STOPWORDS = {
    "men", "sen", "uning", "bilan", "uchun", "haqida", "qanday", "nima",
    "qachon", "qayerda", "menga", "meni", "mening", "ham", "esa", "shu",
    "that", "this", "with", "from", "have", "your", "you", "the", "and",
    "are", "was", "what", "when", "where", "how", "about", "into",
}


def _tokens(text):
    words = re.findall(r"[a-zA-ZА-Яа-яЁёЎўҚқҒғҲҳ0-9']+", (text or "").lower())
    return [w for w in words if len(w) > 2 and w not in STOPWORDS]


def _decode_row(row):
    item = dict(row)
    try:
        item["tags"] = json.loads(item.pop("tags_json") or "[]")
    except (TypeError, json.JSONDecodeError):
        item["tags"] = []
    return item


def save_memory(user_id, content, category="general", importance=3,
                memory_type=None, tags=None, confidence=0.9, source="conversation"):
    content = (content or "").strip()
    if not content:
        return {"ok": False, "message": "Xotira bo‘sh."}
    category = category if category in CATEGORIES else "general"
    if memory_type not in MEMORY_TYPES:
        memory_type = "preference" if category == "preference" else (
            "profile" if category in {"goal", "study", "work"} else "semantic")
    importance = max(1, min(5, int(importance)))
    confidence = max(0.0, min(1.0, float(confidence)))
    clean_tags = []
    for tag in (tags or []):
        tag = str(tag).strip().lower()[:40]
        if tag and tag not in clean_tags:
            clean_tags.append(tag)
    tags_json = json.dumps(clean_tags[:12], ensure_ascii=False)
    with connect() as conn:
        conn.execute(
            """INSERT INTO memories
            (user_id,content,category,importance,memory_type,tags_json,confidence,source)
            VALUES(?,?,?,?,?,?,?,?)
            ON CONFLICT(user_id,content) DO UPDATE SET
              category=excluded.category,
              importance=MAX(memories.importance, excluded.importance),
              memory_type=excluded.memory_type,
              tags_json=excluded.tags_json,
              confidence=MAX(memories.confidence, excluded.confidence),
              source=excluded.source, updated_at=CURRENT_TIMESTAMP, archived=0""",
            (user_id, content, category, importance, memory_type, tags_json, confidence, source)
        )
    return {"ok": True, "message": "Xotira saqlandi.", "memory_type": memory_type}


def search_memories(user_id, query, limit=6, memory_type=None):
    query_tokens = set(_tokens(query))
    with connect() as conn:
        sql = """SELECT id,content,category,importance,memory_type,tags_json,confidence,
                 created_at,updated_at,last_accessed FROM memories
                 WHERE user_id=? AND archived=0"""
        params = [user_id]
        if memory_type in MEMORY_TYPES:
            sql += " AND memory_type=?"
            params.append(memory_type)
        sql += " ORDER BY importance DESC, updated_at DESC LIMIT 1000"
        rows = conn.execute(sql, params).fetchall()

    decoded = [_decode_row(row) for row in rows]
    lexical = {}
    for item in decoded:
        content_tokens = set(_tokens(item["content"]))
        tag_tokens = set(_tokens(" ".join(item["tags"])))
        overlap = query_tokens & (content_tokens | tag_tokens)
        if overlap:
            precision = len(overlap) / max(1, len(query_tokens))
            recall = len(overlap) / max(1, len(content_tokens | tag_tokens))
            score = 0.7 * precision + 0.3 * recall
            score += (int(item["importance"]) / 5) * 0.12
            score += float(item["confidence"]) * 0.05
            if query.strip().lower() in item["content"].lower():
                score += 0.08
            lexical[item["id"]] = score

    vector_scores = {}
    vector_error = None
    try:
        from app.vector_memory import sync_user_memories, search_vector_memories
        sync_user_memories(user_id, decoded)
        vector_results = search_vector_memories(
            user_id, query, limit=max(12, min(int(limit) * 3, 60)),
            memory_type=memory_type if memory_type in MEMORY_TYPES else None,
        )
        vector_scores = {item["id"]: item["vector_score"] for item in vector_results}
    except Exception as exc:
        # Lexical retrieval remains available if local model/dependencies are unavailable.
        vector_error = str(exc)

    by_id = {item["id"]: item for item in decoded}
    candidate_ids = set(lexical) | set(vector_scores)
    ranked = []
    for memory_id in candidate_ids:
        item = by_id.get(memory_id)
        if not item:
            continue
        v_score = vector_scores.get(memory_id, 0.0)
        l_score = lexical.get(memory_id, 0.0)
        if vector_scores:
            combined = 0.72 * v_score + 0.28 * min(1.0, l_score)
        else:
            combined = l_score
        item["vector_score"] = round(v_score, 4)
        item["lexical_score"] = round(l_score, 4)
        item["relevance"] = round(combined, 4)
        ranked.append(item)

    ranked.sort(key=lambda x: (x["relevance"], x["importance"], x["updated_at"]), reverse=True)
    selected = ranked[:max(1, min(int(limit), 20))]
    if selected:
        ids = [x["id"] for x in selected]
        placeholders = ",".join("?" for _ in ids)
        with connect() as conn:
            conn.execute(
                f"UPDATE memories SET last_accessed=CURRENT_TIMESTAMP WHERE id IN ({placeholders}) AND user_id=?",
                (*ids, user_id)
            )
    return selected


def list_memories(user_id, memory_type=None, include_archived=False):
    with connect() as conn:
        sql = """SELECT id,content,category,importance,memory_type,tags_json,confidence,
                 source,created_at,updated_at,last_accessed,archived FROM memories WHERE user_id=?"""
        params = [user_id]
        if memory_type in MEMORY_TYPES:
            sql += " AND memory_type=?"
            params.append(memory_type)
        if not include_archived:
            sql += " AND archived=0"
        sql += " ORDER BY importance DESC, updated_at DESC"
        rows = conn.execute(sql, params).fetchall()
    return [_decode_row(row) for row in rows]


def delete_memory(user_id, memory_id):
    with connect() as conn:
        cur = conn.execute("DELETE FROM memories WHERE id=? AND user_id=?", (memory_id, user_id))
    return {"ok": cur.rowcount > 0, "message": "Xotira o‘chirildi." if cur.rowcount else "Xotira topilmadi."}


def archive_memory(user_id, memory_id):
    with connect() as conn:
        cur = conn.execute("UPDATE memories SET archived=1, updated_at=CURRENT_TIMESTAMP WHERE id=? AND user_id=?", (memory_id, user_id))
    return {"ok": cur.rowcount > 0, "message": "Xotira arxivlandi." if cur.rowcount else "Xotira topilmadi."}


def memory_stats(user_id):
    with connect() as conn:
        total = conn.execute("SELECT COUNT(*) FROM memories WHERE user_id=? AND archived=0", (user_id,)).fetchone()[0]
        rows = conn.execute("SELECT memory_type, COUNT(*) AS count FROM memories WHERE user_id=? AND archived=0 GROUP BY memory_type", (user_id,)).fetchall()
    return {"total": total, "by_type": {r["memory_type"]: r["count"] for r in rows}}
