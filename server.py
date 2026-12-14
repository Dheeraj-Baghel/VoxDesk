"""VoxDesk lesson 6 — local demo with fictional orders only."""
from pathlib import Path
import json
import re
import os
import sys

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from llm import generate, MODEL, LANGUAGES

import database
from latency import timed
@timed("routing")
def route(*args):
    return generate(*args)
read_order = timed("database")(database.lookup)
KEY = ""

def load_key(path=Path(__file__).with_name(".env")):
    from dotenv import dotenv_values
    return (os.getenv("GROQ_API_KEY") or dotenv_values(path).get("GROQ_API_KEY") or "").strip()

FACTS = {
    "missing": ["What is your four-digit order number?", "कृपया चार अंकों का ऑर्डर नंबर बताइए।", "Apna 4-digit order number bataiye."],
    "unknown": ["I couldn't find that order.", "यह ऑर्डर नहीं मिला। कृपया नंबर जाँच लें।", "Ye order nahi mila. Number dobara check karenge?"],
    "multiple": ["Please give me one order number at a time.", "एक बार में एक ही ऑर्डर नंबर बताइए।", "Ek baar mein sirf ek order number bataiye."]
}

import secrets
import time
from threading import Lock

pending = {}
lock = Lock()

def direct_lookup(message):
    # Only a single explicit tracking query. No guesses about any write action.
    return bool(re.fullmatch(
        r"(?:please\s+)?(?:track(?:\s+my)?|where(?:'s| is) my|check(?:\s+my)?)\s+"
        r"order(?:\s+number)?\s*#?\s*[0-9]{4}[.?!]?", message.strip(), re.I))

def answer(message, key, previous=None, language="auto", last_language="en",
           token=None, detail="", fast=False):
    numbers = [str(int(n)).zfill(len(n)) for n in re.findall(r"\d+",message)]
    active = previous
    if numbers:
        active = numbers[0] if len(numbers)==1 else None
    elif re.search(r"\b(another|different|other|dusra|doosra)\b|दूसर|अलग",message,re.I):
        active = None
    if language=="auto":
        if re.search("[ऄ-ह०-९]",message):
            language="hi"
        elif re.search(r"\b(kab|kya|hai|mera|meri|mujhe|kahan|kahaan|aayega|hua|karo|nahi|batao|karna|chahiye|kardo|kitne|kitna|kitni|sakta|sakti|hoon|hoga|milega|mein)\b",message,re.I):
            language="hinglish"
        elif not any(c.isalpha() for c in message):
            language=last_language
    lang = last_language if language=="auto" else language
    direct=bool(key and fast and not token and direct_lookup(message))
    action="local"
    def t(en,hi,mix):
        return [en,hi,mix][LANGUAGES.index(lang)]
    def result(text,**extra):
        return dict(reply=text, mode=("Direct · track_order" if direct else MODEL+" · "+action if key else "Local demo"),
                    order=active,language=lang,**extra)

    if key and token:
        with lock:
            proposal=pending.pop(token,None)
        if not proposal or proposal[0]<time.monotonic():
            active=previous
            return result(t("Request expired. Ask again.","समय समाप्त। फिर पूछें।","Request expire ho gayi. Phir poochiye."))
        _,action,active,version,lang=proposal
        decision=message.lower().strip(" .!।")
        if decision in ("no","nope","decline","nahi","nahin","नहीं","नही"):
            return result(t("No changes made.","कोई बदलाव नहीं हुआ।","Koi change nahi hua."))
        if decision in ("yes","confirm","yes confirm","haan","han","हाँ","हां","हाँ कर दो","haan kardo","haan kar do"):
            if action!="cancel_order" and not detail:
                return result(t("Details missing. Ask again.","जानकारी अधूरी है। फिर पूछें।","Details missing hain. Phir poochiye."))
            saved=database.apply(action,active,version,detail)
            if not saved:
                return result(t("Order changed. Check it again.","ऑर्डर बदल गया है। फिर जाँचें।","Order badal gaya. Phir check karein."))
            if action=="create_ticket":
                return result(t(f"Ticket #{saved} opened for {active}.",f"ऑर्डर {active} के लिए टिकट #{saved} बना।",f"Order {active} ka ticket #{saved} ban gaya."))
            if action=="cancel_order":
                return result(t(f"Order {active} cancelled.",f"ऑर्डर {active} रद्द हो गया।",f"Order {active} cancel ho gaya."))
            return result(t(f"Address for {active} updated to ",f"ऑर्डर {active} का नया पता है ",f"Order {active} ka naya address hai ")+detail)
        # Any other turn discards the pending request.
        return answer(message,key,previous,language,last_language)

    opening=""
    if direct:
        action="track_order"
        if language=="auto":
            lang="en"
    elif key:
        try:
            action,detected,tool_text=route(message,key,previous,language,last_language)
            opening=tool_text if action!="search_policies" else ""
            if language=="auto":
                lang=detected
        except RuntimeError as error:
            active=previous
            action="unavailable"
            if "429" in str(error):
                return result(t("Groq rate limit reached. Please try again later.","कुछ देर बाद फिर कोशिश करें।","Thodi der baad phir try karein."))
            return result(t("AI unavailable. Try again.","फिर कोशिश करें।","Phir try karein."))
        except (ValueError,KeyError,TypeError,IndexError):
            active=previous
            action="unavailable"
            return result(t("AI unavailable. Try again.","फिर कोशिश करें।","Phir try karein."))
    else:
        action="track_order"
    if action=="search_policies":
        # Policy numbers (e.g. 7 days) are not order IDs.
        active=previous
        try:
            from rag import grounded_answer
            text, sources=grounded_answer(message,tool_text,lang,key)
            return result(text,sources=sources)
        except (RuntimeError,ValueError,KeyError,TypeError,IndexError,OSError,ImportError,database.sqlite3.Error):
            return result(t("Policy search unavailable. Please try again.","नीति खोज अभी उपलब्ध नहीं है।","Policy search abhi available nahi hai."),sources=[])
    row=read_order(active)
    if not row:
        active=None
    if action=="help_customer":
        return result(t("I can track or cancel orders, edit addresses and open tickets.","मैं ऑर्डर की स्थिति बता सकता हूँ, ऑर्डर रद्द कर सकता हूँ, पता बदल सकता हूँ और टिकट बना सकता हूँ।","Main order track ya cancel kar sakta hoon, address change aur ticket create kar sakta hoon."))
    if not row:
        problem="multiple" if len(numbers)>1 else "unknown" if numbers and len(numbers[0])==4 else "missing"
        return result(FACTS[problem][LANGUAGES.index(lang)])
    status=row["status"]
    if action=="track_order":
        item=row["item"] if lang!="hi" else {"headphones":"हेडफ़ोन","keyboard":"कीबोर्ड"}[row["item"]]
        text={
            "shipped":t(f"Your {item} have shipped and should arrive tomorrow.",f"आपके {item} भेज दिए गए हैं। उनके कल पहुँचने की उम्मीद है।",f"Aapke {item} ship ho gaye hain. Kal tak delivery expected hai."),
            "packing":t(f"Your {item} is being packed. It hasn't shipped yet.",f"आपका {item} पैक हो रहा है। अभी भेजा नहीं गया।",f"Aapka {item} pack ho raha hai. Abhi ship nahi hua."),
            "cancelled":t(f"Order {active} ({item}) was cancelled.",f"ऑर्डर {active} रद्द हो चुका है।",f"Order {active} cancel ho chuka hai.")
        }[status]
        if status!="cancelled":
            text+=t(" Delivery address: "," पता: "," Address: ")+row["address"]
        if len(opening)>90 or re.search(r"\d|cancel|ship|deliver|रद्द|भेज",opening,re.I) or bool(re.search("[ऀ-ॿ]",opening))!=(lang=="hi"):
            opening=""
        return result((opening+" "+text).strip())
    if status!="packing" and action!="create_ticket":
        return result(t(f"Order {active} is already {status}. No edits allowed.",
            f"ऑर्डर {active} "+("भेजा" if status=="shipped" else "रद्द किया")+" जा चुका है। बदलाव संभव नहीं।",
            f"Order {active} already {status} hai. Changes allowed nahi hain."))
    prompt={
        "cancel_order":t(f"Cancel order {active} ({row['item']})?",f"ऑर्डर {active} रद्द करें?",f"Order {active} cancel karein?"),
        "change_address":t(f"Enter a new demo address for {active}, then confirm.",f"ऑर्डर {active} का नया पता लिखें और पुष्टि करें।",f"Order {active} ka naya address likh kar confirm karein."),
        "create_ticket":t(f"Describe the issue for {active}, then confirm.",f"ऑर्डर {active} की समस्या लिखें और पुष्टि करें।",f"Order {active} ki problem likh kar confirm karein.")
    }[action]
    token=secrets.token_urlsafe(24)
    with lock:
        now=time.monotonic()
        for k in list(pending):
            if pending[k][0]<now:
                del pending[k]
        pending[token]=(now+300,action,active,row["version"],lang)
    return result(prompt,token=token,action=action)

class Handler(BaseHTTPRequestHandler):
    def send_body(self, body, mime):
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/livekit.js","/call.js"):
            return self.send_body(Path(__file__).with_name(self.path[1:]).read_bytes(),"application/javascript")
        if self.path == "/mode":
            return self.send_body((MODEL if KEY else "Local demo").encode(), "text/plain")
        if self.path != "/":
            return self.send_error(404)
        self.send_body(Path(__file__).with_name("index.html").read_bytes(), "text/html")

    def do_POST(self):
        if self.path not in ("/chat","/call"):
            return self.send_error(404)
        if self.headers.get_content_type() != "application/json" or self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096:
                raise ValueError
            data = json.loads(self.rfile.read(size))
            message = data.get("message","call" if self.path=="/call" else "")
            previous = data.get("order")
            language = data.get("language", "auto")
            last = data.get("lastLanguage", "en")
            if language not in LANGUAGES + ["auto"] or last not in LANGUAGES:
                raise ValueError
            token=data.get("token")
            detail=data.get("detail","")
            if token is not None and (not isinstance(token,str) or len(token)>80):
                raise ValueError
            if not isinstance(detail,str) or len(detail)>200:
                raise ValueError
            if previous is not None and (not isinstance(previous,str) or not re.fullmatch(r"[0-9]{4}",previous)):
                raise ValueError
            if not isinstance(message, str) or len(message) > 300 or not message.strip():
                raise ValueError
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.send_error(400)
        if self.path=="/call":
            if not KEY or self.headers.get("Origin")!=f"http://127.0.0.1:{self.server.server_port}":
                return self.send_error(403)
            try:
                import voice
                session=voice.connect(answer,KEY,previous,language,last,"hi" if data.get("locale")=="hi-IN" else "en", data.get("fast",True) is True)
                return self.send_body(json.dumps(session).encode(),"application/json")
            except Exception as exc:
                print("Call setup:",type(exc).__name__,str(exc)[:80],flush=True)
                return self.send_error(503)
        self.send_body(json.dumps(answer(message, KEY, previous, language, last, token, detail.strip())).encode(), "application/json")

if __name__ == "__main__":
    database.initialize()
    ai = "--ai" in sys.argv
    port = 8766 if ai else 8765
    if ai:
        import voice
        import signal
        signal.signal(signal.SIGTERM,lambda *args:sys.exit(0))
        KEY = load_key()
        if not KEY:
            sys.exit("Set GROQ_API_KEY in the VoxDesk .env file and relaunch.")
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        url = f"http://127.0.0.1:{port}"
        print("Open", url)
        if ai and "--headless" not in sys.argv:
            import webbrowser
            webbrowser.open(url)
        server.serve_forever()
