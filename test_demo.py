import json
from urllib.request import Request, urlopen

url = "http://127.0.0.1:8765"
assert b"Order support" in urlopen(url).read()
for message, expected in [
    ("Where is order 1042?", "headphones"),
    ("2085", "keyboard"),
    ("9999", "couldn't find"),
    ("Track my order", "four-digit"),
    ("1042 and 2085", "one order"),
    ("11042", "four-digit"),
]:
    data = json.dumps({"message": message}).encode()
    answer = json.load(urlopen(Request(url + "/chat", data, {"Content-Type":"application/json"})))["reply"]
    assert expected in answer, answer
    print(message, "->", answer)
