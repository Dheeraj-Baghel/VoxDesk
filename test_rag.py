import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import rag
from server import answer

class PolicyTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        db=patch.object(rag,"INDEX",Path(temp.name)/"index.sqlite3")
        db.start()
        self.addCleanup(db.stop)

    def test_retrieval(self):
        for query,topic in [
            ("How long to return headphones?","Headphones"),
            ("When will I get my money back?","Refund timing and method"),
            ("liquid damage warranty","Manufacturing defects"),
            ("shipping fees","Delivery charges"),
            ("return a keyboard","Keyboards"),
            ("how do I get a replacement?","Exchanges")]:
            with self.subTest(query=query):
                self.assertIn(topic,[r["heading"] for r in rag.search(query)])

    def test_refresh(self):
        rag.search("keyboard")
        with patch("rag.chunks",return_value=[("new.md","Repairs","Keyboard repair service")]):
            self.assertEqual(rag.search("keyboard repair")[0]["file"],"new.md")

    @patch("server.generate",return_value=("search_policies","en","keyboard returns"))
    @patch("rag.grounded_answer",return_value=("Policy answer",[]))
    def test_keep_order(self,grounded,generate):
        self.assertEqual(answer("Can I return after 7 days?","fake","2085")["order"],"2085")

    @patch("groq.Groq")
    def test_bad_citations(self,client):
        completion=client.return_value.__enter__.return_value.chat.completions.create.return_value
        for response in ['{"answer":"Return within 999 days","sources":[1]}','{"answer":"Free","sources":[80]}']:
            completion.choices[0].message.content=response
            self.assertEqual(rag.grounded_answer("returns","headphone returns","en","test")[1],[])
