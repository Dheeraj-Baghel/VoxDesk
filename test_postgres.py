"""Integration test. Creates a fresh, empty database on a private test socket only."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import secrets
import tempfile
import unittest
from unittest.mock import patch
import psycopg
from fastapi.testclient import TestClient
from backend.main import create_app
from backend.config import Settings
from migrate import migrate
import database

class PostgresIntegration(unittest.TestCase):
    @unittest.skipUnless(os.getenv("VOXDESK_TEST_SOCKET"), "Set VOXDESK_TEST_SOCKET to a private test socket")
    def test_copy_and_use(self):
        socket=Path(os.environ["VOXDESK_TEST_SOCKET"]).resolve()
        admin=self.enterContext(psycopg.connect(host=str(socket),user='vox',dbname='postgres',autocommit=True))
        name='test_'+secrets.token_hex(8)
        admin.execute(f"CREATE DATABASE {name}")
        self.addCleanup(admin.execute,f"DROP DATABASE {name}")
        url=f"host={socket} user=vox dbname={name}"
        temp=self.enterContext(tempfile.TemporaryDirectory())
        source=Path(temp)/"sample.sqlite3"
        self.enterContext(patch.object(database,"DB",source))
        database.initialize()
        with database.connection() as db:
            db.execute("INSERT INTO tickets(id,order_id,issue) VALUES(12,'2085','Original ticket')")
        initial=source.read_bytes()
        for _ in range(2):
            self.assertEqual(migrate(source,url),{"customers":1,"orders":2,"tickets":1})
        with TestClient(create_app(Settings(database_url=url)),base_url="http://127.0.0.1:8766") as api:
            from test_guests import exercise
            exercise(self,create_app(Settings(groq="mock")))
            self.assertEqual(api.get("/health").json()["database"],"postgresql")
            self.assertIn("headphones",api.post("/chat",json={"message":"1042"}).json()["reply"])
            self.assertIsNone(database.apply("cancel_order","1042",0,""))
            self.assertEqual(database.apply("create_ticket","2085",0,"Second ticket"),13)
            with ThreadPoolExecutor(2) as workers:
                edits=list(workers.map(lambda address:database.apply("change_address","2085",0,address),["Demo one","Demo two"]))
            self.assertEqual(edits.count(True),1)
            self.assertEqual(database.lookup("2085")["version"],1)
            self.assertIsNone(database.apply("cancel_order","2085",0,""))
            self.assertTrue(database.apply("cancel_order","2085",1,""))
            with self.assertRaises(FileExistsError):
                migrate(source,url)
            self.assertEqual(database.lookup("2085")["status"],"cancelled")
        self.assertEqual(initial,source.read_bytes())
