import whisper
import tempfile
import os
from fastapi import UploadFile

# -------------------------------------------------------
# Load Whisper model once (important for performance)
# -------------------------------------------------------
model = whisper.load_model("small")


# -------------------------------------------------------
# Convert Audio File → Text
# -------------------------------------------------------
async def audio_file_to_text(audio: UploadFile):

    temp_path = None

    try:
        contents = await audio.read()

        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as temp:
            temp.write(contents)
            temp_path = temp.name

        result = model.transcribe(
            temp_path,
            task="transcribe",      # do not translate
            language=None,          # auto detect language
            temperature=0.0,
            best_of=5,
            beam_size=5
        )

        text = result["text"].strip()
        language = result["language"]

        return text, language

    except Exception as e:
        print("Whisper error:", e)
        return None, None

    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


# -------------------------------------------------------
# Load Supported Languages
# (Fix for regulator-chat API)
# -------------------------------------------------------
def load_languages(*args, **kwargs):

    return [
        {"code": "en", "name": "English"},
        {"code": "hi", "name": "Hindi"},
        {"code": "ta", "name": "Tamil"},
        {"code": "te", "name": "Telugu"},
        {"code": "ml", "name": "Malayalam"},
        {"code": "kn", "name": "Kannada"},
        {"code": "bn", "name": "Bengali"},
        {"code": "mr", "name": "Marathi"},
        {"code": "gu", "name": "Gujarati"},
        {"code": "pa", "name": "Punjabi"},
        {"code": "ur", "name": "Urdu"}
    ]