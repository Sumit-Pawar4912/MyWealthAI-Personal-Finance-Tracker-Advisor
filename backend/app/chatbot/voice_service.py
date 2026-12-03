"""
FinSage AI — Voice-Enabled Assistant Service
Whisper Speech-to-Text (via Groq Whisper API) and Text-to-Speech (via gTTS).
"""

from __future__ import annotations

import io
from typing import Tuple

from gtts import gTTS
from groq import Groq

from app.core.config import settings


def transcribe_audio_bytes(audio_bytes: bytes, filename: str = "audio.webm") -> Tuple[str, str]:
    """Transcribe speech to text using Groq Whisper. Returns (transcript, engine)."""
    if not settings.GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not configured for Whisper speech-to-text.")

    client = Groq(api_key=settings.GROQ_API_KEY)
    file_obj = io.BytesIO(audio_bytes)
    file_obj.name = filename
    transcription = client.audio.transcriptions.create(
        file=(filename, audio_bytes),
        model=settings.GROQ_WHISPER_MODEL,
        response_format="json",
    )
    text = getattr(transcription, "text", "") or ""
    return text.strip(), settings.GROQ_WHISPER_MODEL


def synthesize_speech_mp3(text: str) -> bytes:
    """Convert text response to MP3 audio bytes using gTTS."""
    buf = io.BytesIO()
    tts = gTTS(text=text[:1500], lang="en", tld="co.in")
    tts.write_to_fp(buf)
    return buf.getvalue()
