"""
TTS Service - FastAPI Compatible Version

Generates speech audio from text using gTTS.
Returns audio bytes to be used in StreamingResponse.
"""

from gtts import gTTS
import io
import re
import pypandoc
from typing import Optional

from . import vtt_utils  # make sure vtt_utils.py exists in same folder


# ============================================================
# GENERATE SPEECH
# ============================================================

def generate_speech(
    text: str,
    language_name: str,
    language_csv: str
) -> Optional[bytes]:
    """
    Generates speech audio bytes for given text.

    Args:
        text: Text to convert to speech
        language_name: Language name (e.g., English)
        language_csv: Path to CSV file containing language mapping

    Returns:
        Audio bytes (mp3) or None if failed
    """

    try:
        # Load language mapping
        lang_map = vtt_utils.load_languages(language_csv)
        lang_code = lang_map.get(language_name, "en")

        # ---------------------------------------------------
        # Clean Markdown
        # ---------------------------------------------------

        try:
            clean_text = pypandoc.convert_text(text, to="plain", format="md")
        except Exception:
            clean_text = re.sub(r"[*#_~`>]", "", text)

        # Remove URLs
        clean_text = re.sub(r"http\S+", "", clean_text).strip()

        if not clean_text:
            return None

        # ---------------------------------------------------
        # Generate Speech
        # ---------------------------------------------------

        tts = gTTS(text=clean_text, lang=lang_code, slow=False)

        audio_buffer = io.BytesIO()
        tts.write_to_fp(audio_buffer)
        audio_buffer.seek(0)

        return audio_buffer.getvalue()

    except Exception as e:
        print(f"TTS Generation Error: {e}")
        return None