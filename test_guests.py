from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.config import Settings
from backend.main import create_app
import database, guests

def exercise(test,app):
    base="http://127.0.0.1:8766"
    a=TestClient(app,base_url=base)
    b=TestClient(app,base_url=base)
    def chat(client,message,**values):
        action={"cancel":"cancel_order","ticket":"create_ticket","edit":"change_address"}.get(message.split()[0],"track_order")
        with patch("server.generate",return_value=(action,"en","")):
            result=client.post("/chat",json={"message":message,**values})
            test.assertEqual(result.status_code,200)
            return result.json()
    original=database.lookup("2085")["status"]
    edit=chat(a,"edit 2085")
    chat(a,"confirm",detail="Guest A only",token=edit["token"])
    test.assertIn("Guest A only",chat(a,"2085")["reply"])
    test.assertNotIn("Guest A only",chat(b,"2085")["reply"])
    test.assertNotEqual(a.cookies[guests.COOKIE],b.cookies[guests.COOKIE])
    for client in (a,b):
        request=chat(client,"ticket 2085")
        test.assertIn("#1",chat(client,"confirm",detail="Test",token=request["token"])["reply"])
    token=chat(a,"cancel 2085")["token"]
    test.assertIn("expired",chat(b,"confirm",token=token)["reply"])
    test.assertIn("cancelled",chat(a,"confirm",token=token)["reply"])
    test.assertIn("cancelled",chat(a,"2085")["reply"])
    test.assertIn("packed",chat(b,"2085")["reply"])
    with patch("voice.connect",return_value={"url":"fake","token":"fake"}) as connect:
        a.post("/call",json={},headers={"Origin":base})
        voice_answer=connect.call_args.args[0]
        test.assertIn("cancelled",voice_answer("Track order 2085","mock",fast=True)["reply"])
    old=guests.digest(a.cookies[guests.COOKIE])
    test.assertTrue(a.post("/reset",json={}).json()["reset"])
    test.assertIsNone(guests.lookup("2085",old))
    test.assertIn("packed",chat(a,"2085")["reply"])
    test.assertEqual(database.lookup("2085")["status"],original)
    with guests.transaction() as run:
        test.assertEqual(run("SELECT count(*) AS n FROM guest_tickets").fetchone()["n"],1)
    test.assertEqual(b.post("/chat",json={"message":"2085","guest":old}).status_code,422)

class GuestTests(unittest.TestCase):
    def setUp(self):
        root=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(database,"DB",Path(root)/"test.sqlite3"))
        self.app=create_app(Settings(groq="mock"))
        self.client=self.enterContext(TestClient(self.app,base_url="http://127.0.0.1:8766"))

    def test_separate_clients(self):
        exercise(self,self.app)

    def test_expiration(self):
        first,raw=guests.resolve(None)
        with patch("guests.time.time",return_value=9999999999):
            self.assertIsNone(guests.lookup("1042",first))
            self.assertFalse(guests.apply("cancel_order","2085",0,"",first))
            second,_=guests.resolve(raw)
            self.assertNotEqual(first,second)

    def test_cookie(self):
        client=self.client
        cookie=client.post("/reset",json={}).headers["set-cookie"].lower()
        for expected in ("max-age=86400","httponly","samesite=strict"):
            self.assertIn(expected,cookie)
