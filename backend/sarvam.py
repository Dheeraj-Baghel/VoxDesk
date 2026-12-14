"""Convert Sarvam's base64 WAV response into LiveKit's mono 24 kHz PCM."""
import base64
import io
import wave
import httpx

async def speak(text, language, key):
    request = {
        "text": text,
        "model": "bulbul:v4-flash",
        "language_code": "hi-IN" if language in ("hi","hinglish") else "en-IN",
        "speaker": "shubh_enhi_ads",
        "speech_sample_rate": 24000,
        "output_audio_codec": "wav",
    }
    async with httpx.AsyncClient(timeout=18) as client:
        response = await client.post("https://api.sarvam.ai/text-to-speech",
            headers={"api-subscription-key":key}, json=request)
        response.raise_for_status()
        parts = response.json()["audios"]
    pcm = bytearray()
    for part in parts:
        with wave.open(io.BytesIO(base64.b64decode(part,validate=True))) as wav:
            if (wav.getframerate(),wav.getnchannels(),wav.getsampwidth())!=(24000,1,2):
                raise ValueError("Unexpected Sarvam audio format")
            pcm.extend(wav.readframes(wav.getnframes()))
    if not pcm:
        raise ValueError("No speech returned")
    return bytes(pcm)
