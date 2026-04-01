"""Whisper speech-to-text transcription via Groq API."""
import logging
import os
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

logger = logging.getLogger("dbai.whisper")

router = APIRouter(prefix="/transcribe", tags=["whisper"])


class TranscriptionResponse(BaseModel):
    text: str
    language: Optional[str] = None
    duration: Optional[float] = None


@router.post("", response_model=TranscriptionResponse)
async def transcribe_audio(
    file: UploadFile = File(...),
    language: Optional[str] = Form(None),
):
    """
    Transcribe an audio file to text using Groq Whisper.

    Accepts any audio format supported by Groq (mp3, mp4, mpeg, mpga, m4a, wav, webm).
    Returns the transcribed text and detected language.
    """
    groq_api_key = os.getenv("GROQ_API_KEY", "")
    if not groq_api_key:
        raise HTTPException(status_code=400, detail="GROQ_API_KEY not configured.")

    # Validate file type
    allowed_types = {
        "audio/mpeg", "audio/mp4", "audio/wav", "audio/webm",
        "audio/x-m4a", "audio/mpga", "audio/ogg", "video/mp4",
        "application/octet-stream",
    }
    content_type = file.content_type or "application/octet-stream"
    if content_type not in allowed_types and not file.filename.endswith(
        (".mp3", ".mp4", ".wav", ".webm", ".m4a", ".ogg", ".mpga", ".mpeg")
    ):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {content_type}. Use mp3, wav, webm, m4a, ogg.",
        )

    try:
        from groq import Groq

        groq_client = Groq(api_key=groq_api_key)
        audio_bytes = await file.read()

        logger.info(f"Transcribing {file.filename} ({len(audio_bytes)} bytes)")

        kwargs = {
            "model": "whisper-large-v3",
            "response_format": "verbose_json",
        }
        if language:
            kwargs["language"] = language

        transcription = groq_client.audio.transcriptions.create(
            file=(file.filename or "audio.mp3", audio_bytes),
            **kwargs,
        )

        text = getattr(transcription, "text", "") or ""
        detected_language = getattr(transcription, "language", None)
        duration = getattr(transcription, "duration", None)

        logger.info(f"Transcription complete: {len(text)} chars, lang={detected_language}")

        return TranscriptionResponse(
            text=text,
            language=detected_language,
            duration=duration,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Transcription error: {e}")
        raise HTTPException(status_code=500, detail=f"Transcription failed: {str(e)}")
