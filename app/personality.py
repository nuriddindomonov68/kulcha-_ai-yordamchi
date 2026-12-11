"""User-controlled personality profile and adaptive communication settings."""
from app.database import connect

DEFAULTS = {
    "persona_name": "Companion",
    "tone": "friendly",
    "verbosity": "balanced",
    "humor": "light",
    "initiative": "balanced",
    "custom_instructions": "",
}
ALLOWED = {
    "tone": {"friendly", "calm", "professional", "playful"},
    "verbosity": {"concise", "balanced", "detailed"},
    "humor": {"none", "light", "frequent"},
    "initiative": {"low", "balanced", "high"},
}

def get_personality(user_id: str):
    with connect() as conn:
        row = conn.execute("SELECT * FROM user_personality WHERE user_id=?", (user_id,)).fetchone()
    data = dict(row) if row else {"user_id": user_id, **DEFAULTS}
    for key, value in DEFAULTS.items():
        data.setdefault(key, value)
    return data

def update_personality(user_id: str, updates: dict):
    current = get_personality(user_id)
    clean = {}
    for key, value in updates.items():
        if key not in DEFAULTS or value is None:
            continue
        value = str(value).strip()
        if key in ALLOWED and value not in ALLOWED[key]:
            return {"ok": False, "message": f"{key} uchun ruxsat etilmagan qiymat."}
        if key == "persona_name": value = value[:40]
        if key == "custom_instructions": value = value[:1000]
        clean[key] = value
    current.update(clean)
    with connect() as conn:
        conn.execute("""INSERT INTO user_personality
            (user_id, persona_name, tone, verbosity, humor, initiative, custom_instructions, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id) DO UPDATE SET persona_name=excluded.persona_name,
            tone=excluded.tone, verbosity=excluded.verbosity, humor=excluded.humor,
            initiative=excluded.initiative, custom_instructions=excluded.custom_instructions,
            updated_at=CURRENT_TIMESTAMP""",
            (user_id, current["persona_name"], current["tone"], current["verbosity"],
             current["humor"], current["initiative"], current["custom_instructions"]))
    return {"ok": True, "personality": get_personality(user_id)}

def build_personality_prompt(profile: dict) -> str:
    tones = {
        "friendly": "samimiy, tabiiy va hurmatli",
        "calm": "xotirjam, muloyim va shoshilmaydigan",
        "professional": "aniq, professional va tartibli",
        "playful": "quvnoq, yengil va samimiy, lekin jiddiy vaziyatda vazmin",
    }
    verbosity = {
        "concise": "juda ixcham, faqat kerakli ma'lumot bilan",
        "balanced": "muvozanatli, kerakli joyda misol bilan",
        "detailed": "batafsil, bosqichma-bosqich va misollar bilan",
    }
    humor = {"none": "hazil ishlatma", "light": "mos joyda yengil hazil ishlat", "frequent": "suhbatga mos ravishda ko‘proq yengil hazil qo‘sh"}
    initiative = {
        "low": "faqat so‘ralgan ishni bajar, ortiqcha taklif bermagin",
        "balanced": "foydali bo‘lsa bitta keyingi qadamni taklif qil",
        "high": "muammoni oldindan ko‘rib, foydali keyingi qadamlarni faol taklif qil; ruxsatsiz tashqi amal bajarma",
    }
    return f"""FOYDALANUVCHI SOZLAGAN SHAXSIYAT:
- Isming: {profile['persona_name']}.
- Ohang: {tones[profile['tone']]}.
- Javob uzunligi: {verbosity[profile['verbosity']]}.
- Hazil: {humor[profile['humor']]}.
- Tashabbus: {initiative[profile['initiative']]}.
- Qo‘shimcha ko‘rsatma: {profile['custom_instructions'] or 'yo‘q'}.
Bu sozlamalar foydalanuvchi xohishiga ko‘ra o‘zgaradi. Ularni izchil qo‘lla.
"""
