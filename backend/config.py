"""Read private configuration once per server startup."""
from dataclasses import dataclass, field
from pathlib import Path
import os
from urllib.parse import urlsplit
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent

@dataclass(frozen=True)
class Settings:
    groq: str = field(repr=False, default="")
    url: str = ""
    key: str = field(repr=False, default="")
    secret: str = field(repr=False, default="")
    sarvam: str = field(repr=False, default="")
    database_url: str = field(repr=False, default="")

    @classmethod
    def load(cls):
        values = {**dotenv_values(ROOT / ".env"), **os.environ}
        return cls(*[(values.get(k) or "").strip() for k in (
            "GROQ_API_KEY","LIVEKIT_URL","LIVEKIT_API_KEY","LIVEKIT_API_SECRET","SARVAM_API_KEY","DATABASE_URL")])

    @property
    def transport(self):
        if not any((self.url,self.key,self.secret)):
            return "local"
        try:
            url = urlsplit(self.url)
            if (url.scheme=="wss" and url.hostname and not url.username and
                not url.password and not url.query and not url.fragment and
                url.path in ("","/") and self.key and self.secret):
                return "cloud"
        except ValueError:
            pass
        return "incomplete"

    @property
    def speech(self):
        return "sarvam" if self.sarvam else ("macOS" if Path("/usr/bin/say").exists() else "missing")
