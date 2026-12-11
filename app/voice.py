"""Local voice services for AI Companion Brain v6.0."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path
from threading import Lock
from typing import Any

from app.config import settings

_whisper_model = None
_tts_model = None
_whisper_lock = Lock()
_tts_lock = Lock()


def _get_whisper():
    global _whisper_model
    if _whisper_model is None:
        with _whisper_lock:
            if _whisper_model is None:
                from faster_whisper import WhisperModel
                _whisper_model = WhisperModel(
                    settings.STT_MODEL,
                    device=settings.STT_DEVICE,
                    compute_type=settings.STT_COMPUTE_TYPE,
                )
    return _whisper_model


def _get_tts():
    global _tts_model
    if _tts_model is None:
        with _tts_lock:
            if _tts_model is None:
                from gapiring import Gapiring
                _tts_model = Gapiring(settings.TTS_MODEL)
    return _tts_model


def transcribe_audio(audio_path: str) -> dict[str, Any]:
    model = _get_whisper()
    segments, info = model.transcribe(
        audio_path,
        language=settings.STT_LANGUAGE,
        beam_size=5,
        vad_filter=True,
    )
    text = " ".join(segment.text.strip() for segment in segments).strip()
    return {
        "text": text,
        "language": info.language,
        "language_probability": round(float(info.language_probability), 4),
        "model": settings.STT_MODEL,
    }


def synthesize_speech(text: str, voice: str | None = None) -> str:
    tts = _get_tts()
    fd, output_path = tempfile.mkstemp(prefix="companion_voice_", suffix=".wav")
    os.close(fd)
    try:
        tts.save(
            output_path,
            text,
            voice=voice or settings.TTS_VOICE,
            role="assistant",
            manner=settings.TTS_MANNER,
        )
        return output_path
    except Exception:
        try:
            os.remove(output_path)
        except OSError:
            pass
        raise


def voice_status() -> dict[str, Any]:
    return {
        "stt": "faster-whisper",
        "stt_model": settings.STT_MODEL,
        "stt_language": settings.STT_LANGUAGE,
        "stt_device": settings.STT_DEVICE,
        "tts": "Gapiring Uzbek TTS",
        "tts_model": settings.TTS_MODEL,
        "tts_voice": settings.TTS_VOICE,
        "tts_manner": settings.TTS_MANNER,
        "models_loaded": {
            "stt": _whisper_model is not None,
            "tts": _tts_model is not None,
        },
    }
