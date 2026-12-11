import json
from app.memory import save_memory, search_memories
from app.tasks import add_task, list_tasks, complete_task
from app.planning import create_plan, list_plans, complete_plan_step

TOOLS = [
    {"type": "function", "function": {
        "name": "save_memory",
        "description": "Muhim va sezgir bo‘lmagan barqaror faktni saqla. Har bir xabarni saqlama.",
        "parameters": {"type": "object", "properties": {
            "content": {"type": "string"},
            "category": {"type": "string", "enum": ["goal", "preference", "study", "work", "general"]},
            "importance": {"type": "integer", "minimum": 1, "maximum": 5},
            "memory_type": {"type": "string", "enum": ["profile", "episodic", "semantic", "preference"]},
            "tags": {"type": "array", "items": {"type": "string"}},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1}
        }, "required": ["content", "category", "importance"], "additionalProperties": False}
    }},
    {"type": "function", "function": {
        "name": "search_memory", "description": "Oldingi xotiralarni semantik va kalit-so‘z bo‘yicha qidir.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"], "additionalProperties": False}
    }},
    {"type": "function", "function": {
        "name": "add_task", "description": "Foydalanuvchining vazifalar ro‘yxatiga vazifa qo‘sh.",
        "parameters": {"type": "object", "properties": {"title": {"type": "string"}, "due_at": {"type": ["string", "null"]}}, "required": ["title", "due_at"], "additionalProperties": False}
    }},
    {"type": "function", "function": {
        "name": "list_tasks", "description": "Vazifalar ro‘yxatini ko‘rsat.",
        "parameters": {"type": "object", "properties": {"include_done": {"type": "boolean"}}, "required": ["include_done"], "additionalProperties": False}
    }},
    {"type": "function", "function": {
        "name": "complete_task", "description": "Berilgan vazifani bajarilgan deb belgilash.",
        "parameters": {"type": "object", "properties": {"task_id": {"type": "integer"}}, "required": ["task_id"], "additionalProperties": False}
    }},
    {"type": "function", "function": {
        "name": "create_plan", "description": "Foydalanuvchi so‘ragan maqsad uchun 2-20 qadamli reja yarat va bazaga saqla.",
        "parameters": {"type": "object", "properties": {
            "title": {"type": "string"}, "steps": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 20}
        }, "required": ["title", "steps"], "additionalProperties": False}
    }},
    {"type": "function", "function": {
        "name": "list_plans", "description": "Foydalanuvchining rejalari va har bir reja qadamlarini ko‘rsat.",
        "parameters": {"type": "object", "properties": {"include_completed": {"type": "boolean"}}, "required": ["include_completed"], "additionalProperties": False}
    }},
    {"type": "function", "function": {
        "name": "complete_plan_step", "description": "Reja qadamini ID orqali bajarilgan deb belgilash. Faqat foydalanuvchi bajarganini aytsa yoki aniq so‘rasa chaqir.",
        "parameters": {"type": "object", "properties": {"step_id": {"type": "integer"}}, "required": ["step_id"], "additionalProperties": False}
    }},
]


def run_tool(name, args, user_id):
    funcs = {
        "save_memory": lambda: save_memory(user_id=user_id, **args),
        "search_memory": lambda: search_memories(user_id=user_id, **args),
        "add_task": lambda: add_task(user_id=user_id, **args),
        "list_tasks": lambda: list_tasks(user_id=user_id, **args),
        "complete_task": lambda: complete_task(user_id=user_id, **args),
        "create_plan": lambda: create_plan(user_id=user_id, **args),
        "list_plans": lambda: list_plans(user_id=user_id, **args),
        "complete_plan_step": lambda: complete_plan_step(user_id=user_id, **args),
    }
    if name not in funcs:
        return {"ok": False, "error": "Noma’lum funksiya"}
    return funcs[name]()


def as_json(value):
    return json.dumps(value, ensure_ascii=False, default=str)
