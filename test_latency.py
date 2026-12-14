from unittest import TestCase
from unittest.mock import patch
import asyncio
import server
from latency import trace,timed

class LatencyTests(TestCase):
    def test_narrow_match(self):
        for text in ("Please track order 1042.", "Where is my order 2085?", "Track order #1042"):
            self.assertTrue(server.direct_lookup(text))
        for text in ("Cancel order 2085", "track order 1042 and cancel it", "order 1042 2085", "track order 12345", "return policy", "confirm"):
            self.assertFalse(server.direct_lookup(text))

    @patch("server.generate",side_effect=AssertionError("unexpected LLM"))
    @patch("server.read_order",return_value={"status":"cancelled","item":"keyboard"})
    def test_live_status(self,db,model):
        r=server.answer("Track order 2085","demo",fast=True)
        self.assertIn("cancelled",r["reply"])
        db.assert_called_once_with("2085")

    def test_thread_isolation(self):
        async def run():
            async def turn(key):
                current={}
                trace.set(current)
                await asyncio.to_thread(timed(key)(lambda:None))
                return set(current)
            return await asyncio.gather(turn("a"),turn("b"))
        self.assertEqual(asyncio.run(run()),[{"a"},{"b"}])
