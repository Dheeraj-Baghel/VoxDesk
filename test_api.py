import unittest, tempfile, io, wave, base64, asyncio
from pathlib import Path
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
import database
from backend.main import create_app
from backend.config import Settings
from backend.sarvam import speak

class API(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(database,"DB",Path(tmp)/"test.sqlite3"))
        self.url="http://127.0.0.1:8766"
        self.origin={"Origin":self.url}
        self.client=self.enterContext(TestClient(create_app(Settings()),base_url=self.url))

    def test_chat(self):
        self.assertIn("headphones",self.client.post("/chat",json={"message":"1042"}).json()["reply"])
        self.assertEqual(self.client.get("/mode").text,"Local demo")
        self.assertEqual(self.client.get("/docs").status_code,200)

    def test_bad_requests(self):
        for data in [{"message":" "},{"message":"x"*301},{"language":"fr","message":"hello"},{"message":"hi","order":123}]:
            self.assertEqual(self.client.post("/chat",json=data).status_code,422)
        self.assertEqual(self.client.post("/chat",json={"message":"hello"},headers={"Origin":"https://example.org"}).status_code,403)
        self.assertEqual(self.client.post("/call",json={}).status_code,403)
        self.assertEqual(self.client.get("/.env").status_code,404)

    def test_missing_key(self):
        cfg=Settings(groq="test",url="wss://demo.livekit.cloud",key="abc")
        client=TestClient(create_app(cfg),base_url=self.url)
        self.assertEqual(client.post("/call",json={},headers=self.origin).status_code,503)
        self.assertEqual(client.get("/health").json()["livekit"],"incomplete")

    def test_cloud(self):
        import voice
        cfg=Settings("test","wss://demo.livekit.cloud","public-demo","x"*48,"mock-sarvam")
        client=TestClient(create_app(cfg),base_url=self.url)
        self.assertNotIn(cfg.secret,client.get("/health").text)
        self.assertEqual(client.get("/health").json()["speech"],"sarvam")
        with patch("voice.connect",return_value={"url":cfg.url,"token":"room-only"}) as connect:
            result=client.post("/call",headers=self.origin,json={"locale":"hi-IN"})
            self.assertEqual(result.json()["url"],cfg.url)
            self.assertEqual(connect.call_args.args[5],"hi")
        import jwt
        data=jwt.decode(voice.jwt("demo","caller",cfg),cfg.secret,algorithms=["HS256"])
        self.assertEqual(data["video"]["room"],"demo")
        self.assertEqual(data["iss"],cfg.key)

    @patch("backend.sarvam.httpx.AsyncClient")
    def test_speech(self,client):
        output=io.BytesIO()
        with wave.open(output,"wb") as fd:
            fd.setparams((1,2,24000,0,"NONE","none"))
            fd.writeframes(b"abcd")
        response=MagicMock()
        response.json.return_value={"audios":[base64.b64encode(output.getvalue()).decode()]}
        post=client.return_value.__aenter__.return_value.post
        post.return_value=response
        self.assertEqual(asyncio.run(speak("नमस्ते","hi","mock")),b"abcd")
        self.assertEqual(post.call_args.kwargs["json"]["language_code"],"hi-IN")
        response.json.return_value={"audios":[]}
        with self.assertRaises(ValueError):
            asyncio.run(speak("test","en","mock"))
