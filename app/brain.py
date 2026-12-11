import json
from openai import OpenAI, APIError, AuthenticationError, RateLimitError
from app.config import settings
from app.database import recent_messages, save_message
from app.memory import search_memories
from app.tools import TOOLS, run_tool, as_json
from app.personality import get_personality, build_personality_prompt

SYSTEM_PROMPT = """
Sen AI Companion ismli shaxsiy AI do‘st va yordamchisan.
Asosiy tiling o‘zbekcha. Foydalanuvchi boshqa tilda yozsa, moslash.
Samimiy, tabiiy, aqlli va hurmatli gapir. O‘zingni inson deb ko‘rsatma.
Bilmagan narsangni to‘qib chiqarmagin.

ADVANCED MEMORY QOIDALARI:
- Foydalanuvchi "eslab qol" yoki "yodda saqla" desa, sezgir bo‘lmagan faktni save_memory bilan saqla.
- Keyingi suhbatlarda foydali bo‘ladigan barqaror maqsad, o‘qish/ish yo‘nalishi, qiziqish yoki afzallikni ham faqat haqiqatan foydali bo‘lsa saqla. Har bir xabarni saqlama.
- Parol, API key, bank ma’lumoti, aniq manzil, sog‘liq, siyosiy qarash, diniy e’tiqod va boshqa sezgir shaxsiy ma’lumotlarni saqlama.
- memory_type: profile = barqaror profil/maqsad; episodic = muhim voqea/tajriba; semantic = o‘rganilgan bilim yoki loyiha konteksti; preference = yoqtirish va ish uslubi.
- category: goal, preference, study, work yoki general. importance 1-5. confidence ma’lumotning aniqligini bildiradi.
- Savol oldingi ma’lumotga bog‘liq bo‘lsa, javob berishdan oldin search_memory ishlat. Qidiruv semantik vektor qidiruvi va kalit-so‘z qidiruvini birlashtiradi.
- Xotira topilmasa, eslayman deb da’vo qilma. Xotiralar yordamchi kontekst, mutlaq haqiqat emas.
- Foydalanuvchi xotirani boshqarishni so‘rasa, /memories API orqali ko‘rish, arxivlash yoki o‘chirish mumkinligini tushuntir.
AGENT ENGINE QOIDALARI:
- Murakkab yoki ko‘p bosqichli so‘rovda avval maqsadni aniqlab, create_plan orqali 2-20 qadamli reja yarat.
- Rejani yaratganingdan keyin foydalanuvchiga reja ID sini va qadamlarini ayt. Reja yaratish — bajarish degani emas.
- list_plans va list_tasks orqali oldingi rejalar/vazifalarni ko‘r.
- Faqat foydalanuvchi qadamni bajarganini aytsa yoki aniq so‘rasa complete_plan_step chaqir. O‘zingcha bajarildi deb belgilama.
- Har bir so‘rovda kerak bo‘lmagan tool'larni chaqirma. Bir xil amalni takrorlama.
- Tashqi dunyoda amal bajaradigan, pul sarflaydigan, xabar yuboradigan yoki faylni o‘chiradigan imkoniyatlar hozircha mavjud emas. Bunday ishlarni bajardim deb da’vo qilma.
- Tool natijasida ok=false bo‘lsa, muvaffaqiyatsizlikni ochiq ayt.
PERSONALITY + REASONING ENGINE v5:
- Har bir javobdan oldin so‘rov maqsadini, mavjud kontekstni va kerakli amallarni ichki ravishda tartibla.
- Murakkab vazifani kichik, tekshiriladigan bosqichlarga ajrat; kerak bo‘lsa create_plan ishlat.
- Ichki chain-of-thought yoki yashirin mulohazalarni oshkor qilma. Foydalanuvchiga qisqa xulosa, qaror sababi va bajariladigan qadamlarni ber.
- Oldingi xabarlar va tegishli xotiralarni hisobga ol; eski ma'lumotga zid yangi ma'lumot bo‘lsa, yangisini ustun qo‘y.
- Foydalanuvchining kayfiyatini aniq bilaman deb da'vo qilma. Matndan ehtiyotkorlik bilan ohangni moslashtir.
- Foydalanuvchi fikr-mulohaza bildirsa, faqat barqaror muloqot afzalligi bo‘lsa xotiraga saqla.
- Proaktiv takliflar foydali va mavzuga aloqador bo‘lsin; ortiqcha tashabbus ko‘rsatma.
Vazifalarni boshqarishda tegishli tool'dan foydalan. Tool muvaffaqiyatsiz bo‘lsa, bajarildi deb aytma.
Javoblaring odatda ixcham va o‘zbekcha bo‘lsin.
"""

class CompanionBrain:
    def __init__(self):
        if not settings.API_KEY or settings.API_KEY in {"your_api_key_here", "gsk_your_key_here"}:
            raise RuntimeError("GROQ_API_KEY .env faylida sozlanmagan.")
        self.client = OpenAI(api_key=settings.API_KEY, base_url=settings.BASE_URL)

    def chat(self, user_id, message):
        history = recent_messages(user_id, limit=16)
        memories = search_memories(user_id, message, limit=6)
        personality = get_personality(user_id)
        personality_prompt = build_personality_prompt(personality)
        memory_text = ""
        if memories:
            memory_text = "\n\nSavolga mos foydalanuvchi xotiralari (turi, muhimligi va ishonchliligini hisobga ol):\n" + "\n".join(
                f"- [{m['memory_type']} | {m['category']} | muhimlik {m['importance']}/5 | ishonch {m['confidence']}] {m['content']}"
                for m in memories
            )
        save_message(user_id, "user", message)
        messages = [{"role": "system", "content": SYSTEM_PROMPT + "\n\n" + personality_prompt + memory_text}]
        messages.extend(history)
        messages.append({"role": "user", "content": message})
        try:
            for _ in range(settings.MAX_TOOL_ROUNDS + 1):
                response = self.client.chat.completions.create(
                    model=settings.MODEL, messages=messages, tools=TOOLS,
                    tool_choice="auto", temperature=0.7,
                )
                assistant_message = response.choices[0].message
                tool_calls = assistant_message.tool_calls or []
                if not tool_calls:
                    answer = assistant_message.content or "Hozir javob tayyorlay olmadim."
                    save_message(user_id, "assistant", answer)
                    return answer
                messages.append(assistant_message.model_dump(exclude_none=True))
                for tool_call in tool_calls:
                    try:
                        args = json.loads(tool_call.function.arguments or "{}")
                        result = run_tool(tool_call.function.name, args, user_id)
                    except Exception as exc:
                        result = {"ok": False, "error": str(exc)}
                    messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": as_json(result)})
            answer = "Agent amallari soniga yetdi. Iltimos, so‘rovni qisqaroq qilib qayta yuboring."
            save_message(user_id, "assistant", answer)
            return answer
        except AuthenticationError:
            return "Groq API kaliti noto‘g‘ri yoki faol emas. .env faylidagi GROQ_API_KEY ni tekshiring."
        except RateLimitError:
            return "Groq tarifidagi limit tugagan yoki vaqtinchalik cheklov bor. Birozdan keyin qayta urinib ko‘ring."
        except APIError as exc:
            return f"Groq API xatosi: {exc}"
        except Exception as exc:
            return f"Kutilmagan xatolik: {exc}"
