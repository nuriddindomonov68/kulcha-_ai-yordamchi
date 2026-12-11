from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
import os
import tempfile
from pathlib import Path
from pydantic import BaseModel, Field
from app.database import init_db
from app.brain import CompanionBrain
from app.memory import list_memories, delete_memory, archive_memory, memory_stats
from app.tasks import list_tasks
from app.planning import list_plans
from app.vector_memory import status as vector_memory_status
from app.personality import get_personality, update_personality
from app.voice import transcribe_audio, synthesize_speech, voice_status

brain = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global brain
    init_db()
    brain = CompanionBrain()
    yield

app = FastAPI(title="AI Companion Brain — Autonomous Agent", version="6.0.0", lifespan=lifespan)

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=10000)
    user_id: str = Field(default="owner", min_length=1, max_length=100)


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    voice: str | None = None


class PersonalityUpdate(BaseModel):
    persona_name: str | None = Field(default=None, max_length=40)
    tone: str | None = None
    verbosity: str | None = None
    humor: str | None = None
    initiative: str | None = None
    custom_instructions: str | None = Field(default=None, max_length=1000)

@app.get("/personality")
def personality(user_id: str = "owner"):
    return get_personality(user_id)

@app.put("/personality")
def set_personality(request: PersonalityUpdate, user_id: str = "owner"):
    result = update_personality(user_id, request.model_dump(exclude_none=True))
    if not result["ok"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return result

@app.get("/health")
def health():
    return {"status": "ok", "service": "AI Companion Brain", "version": "6.0.0"}

@app.post("/chat")
def chat(request: ChatRequest):
    if brain is None:
        raise HTTPException(status_code=503, detail="AI Brain ishga tushmagan.")
    try:
        return {"user_id": request.user_id, "reply": brain.chat(request.user_id, request.message)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

@app.get("/memories")
def memories(user_id: str = "owner", memory_type: str | None = None, include_archived: bool = False):
    return {"items": list_memories(user_id, memory_type, include_archived)}

@app.get("/memory/stats")
def memories_stats(user_id: str = "owner"):
    return memory_stats(user_id)

@app.delete("/memories/{memory_id}")
def remove_memory(memory_id: int, user_id: str = "owner"):
    result = delete_memory(user_id, memory_id)
    if not result["ok"]:
        raise HTTPException(status_code=404, detail=result["message"])
    return result

@app.post("/memories/{memory_id}/archive")
def archive_one_memory(memory_id: int, user_id: str = "owner"):
    result = archive_memory(user_id, memory_id)
    if not result["ok"]:
        raise HTTPException(status_code=404, detail=result["message"])
    return result

@app.get("/tasks")
def tasks(user_id: str = "owner", include_done: bool = False):
    return {"items": list_tasks(user_id, include_done)}


@app.get("/memory/vector-status")
def vector_status():
    return vector_memory_status()


@app.get("/plans")
def plans(user_id: str = "owner", include_completed: bool = False):
    return {"items": list_plans(user_id, include_completed)}


@app.get("/voice/status")
def get_voice_status():
    return voice_status()


@app.post("/voice/transcribe")
async def voice_transcribe(audio: UploadFile = File(...)):
    """Upload a short audio recording and receive its Uzbek transcript."""
    suffix = Path(audio.filename or "recording.wav").suffix or ".wav"
    content = await audio.read()
    if not content:
        raise HTTPException(status_code=400, detail="Audio fayl bo'sh.")
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Audio fayl 20 MB dan kichik bo'lishi kerak.")
    fd, temp_path = tempfile.mkstemp(prefix="companion_input_", suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(content)
        return await run_in_threadpool(transcribe_audio, temp_path)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Ovozni matnga aylantirishda xatolik: {exc}")
    finally:
        try:
            os.remove(temp_path)
        except OSError:
            pass


@app.post("/voice/speak")
async def voice_speak(request: SpeechRequest):
    """Convert Uzbek text to a local WAV voice response."""
    output_path = None
    try:
        output_path = await run_in_threadpool(synthesize_speech, request.text, request.voice)
        return FileResponse(
            output_path,
            media_type="audio/wav",
            filename="companion_reply.wav",
            background=BackgroundTask(os.remove, output_path),
        )
    except Exception as exc:
        if output_path and os.path.exists(output_path):
            os.remove(output_path)
        raise HTTPException(status_code=500, detail=f"Ovoz yaratishda xatolik: {exc}")
