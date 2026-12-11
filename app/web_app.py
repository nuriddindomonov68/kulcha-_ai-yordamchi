"""Mavjud backend + Tandircha interfeysi. Eski fayllar o'zgarmaydi."""
from pathlib import Path
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from openai import OpenAI
from pydantic import BaseModel, Field

from app.config import settings
from app.main import app

app.mount("/app", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="ui")


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/app/")


class Said(BaseModel):
    message: str = Field(min_length=1, max_length=10000)


FACES = ("laugh", "happy", "surprised", "sad", "frown", "wink", "idle")


@app.post("/ui/emotion")
def emotion(said: Said):
    """Foydalanuvchi yozganiga personaj qanday mimika qilishini tanlaydi."""
    prompt = (
        "Sen multfilm personajisan. Suhbatdosh xabariga yuzing qanday bo'lishini tanla. "
        "laugh: hazil yoki kulgili voqea; happy: yaxshi xabar, maqtov, salom; "
        "surprised: kutilmagan gap; sad: xafagarchilik, yo'qotish, charchoq; "
        "frown: jahl, haqorat yoki jiddiy muammo; wink: sir yoki shama; "
        "idle: oddiy savol. Faqat bitta inglizcha so'z yoz."
    )
    try:
        client = OpenAI(api_key=settings.API_KEY, base_url=settings.BASE_URL, timeout=8, max_retries=0)
        result = client.chat.completions.create(
            model=settings.MODEL,
            messages=[{"role": "system", "content": prompt}, {"role": "user", "content": said.message[:1000]}],
            temperature=0,
            max_tokens=500,
            reasoning_effort="low",
        )
        answer = (result.choices[0].message.content or "").lower()
        return {"face": next((f for f in FACES if f in answer), "idle")}
    except Exception as exc:
        print("Emotsiya aniqlanmadi:", exc)
        return {"face": "idle"}
