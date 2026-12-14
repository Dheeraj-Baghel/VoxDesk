from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import database
from server import answer

class Tests(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        db=patch.object(database,"DB",Path(temp.name)/"test.sqlite3")
        db.start()
        self.addCleanup(db.stop)
        database.initialize()

    def request(self,action,msg="2085",previous=None):
        with patch("server.generate",return_value=(action,"en","Sure.")):
            return answer(msg,"test",previous)

    def test_track(self):
        self.assertIn("headphones",self.request("track_order","Has it shipped?","1042")["reply"])
        self.assertIn("हेडफ़ोन",self.request("track_order","१०४२")["reply"])
        self.assertIsNone(self.request("track_order","9999","1042")["order"])

    def test_shipped(self):
        for tool in ("cancel_order","change_address"):
            self.assertNotIn("token",self.request(tool,"1042"))

    def test_decline(self):
        token=self.request("cancel_order")["token"]
        answer("no","test",token=token)
        answer("yes","test",token=token)
        self.assertEqual(database.lookup("2085")["status"],"packing")

    def test_edit_and_stale(self):
        token=self.request("cancel_order")["token"]
        edit=self.request("change_address")["token"]
        answer("yes","test",token=edit,detail="42 Fiction Ave")
        answer("yes","test",token=token)
        self.assertEqual(database.lookup("2085")["address"],"42 Fiction Ave")
        self.assertEqual(database.lookup("2085")["status"],"packing")

    def test_cancel(self):
        token=self.request("cancel_order")["token"]
        self.assertEqual(database.lookup("2085")["status"],"packing")
        answer("हाँ","test",token=token)
        database.initialize()
        self.assertEqual(database.lookup("2085")["status"],"cancelled")

    def test_ticket(self):
        token=self.request("create_ticket")["token"]
        for _ in range(2):
            answer("confirm","test",token=token,detail="Demo problem")
        with database.connection() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM tickets").fetchone()[0],1)

    def test_expired(self):
        token=self.request("cancel_order")["token"]
        with patch("server.time.monotonic",return_value=float("inf")):
            answer("yes","test",token=token)
        self.assertEqual(database.lookup("2085")["status"],"packing")
