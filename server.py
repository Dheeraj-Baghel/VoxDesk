"""VoxDesk conversation logic and local FastAPI launcher."""
from pathlib import Path
import json
import re
import os
import sys


from llm import generate, MODEL, LANGUAGES

import database
import guests

from latency import timed
@timed("routing")
def route(*args):
    return generate(*args)
read_guest = timed("database")(guests.lookup)
read_order = timed("database")(database.lookup)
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
           token=None, detail="", fast=False, guest=None):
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
            proposal=pending.pop((guest,token),None)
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
            saved=(guests.apply(action,active,version,detail,guest) if guest else database.apply(action,active,version,detail))
            if not saved:
                return result(t("Order changed. Check it again.","ऑर्डर बदल गया है। फिर जाँचें।","Order badal gaya. Phir check karein."))
            if action=="create_ticket":
                return result(t(f"Ticket #{saved} opened for {active}.",f"ऑर्डर {active} के लिए टिकट #{saved} बना।",f"Order {active} ka ticket #{saved} ban gaya."))
            if action=="cancel_order":
                return result(t(f"Order {active} cancelled.",f"ऑर्डर {active} रद्द हो गया।",f"Order {active} cancel ho gaya."))
            return result(t(f"Address for {active} updated to ",f"ऑर्डर {active} का नया पता है ",f"Order {active} ka naya address hai ")+detail)
        # Any other turn discards the pending request.
        return answer(message,key,previous,language,last_language,guest=guest)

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
    row=read_guest(active,guest) if guest else read_order(active)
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
        pending[guest,token]=(now+300,action,active,row["version"],lang)
    return result(prompt,token=token,action=action)


if __name__ == "__main__":
    import uvicorn
    from backend.main import create_app
    from backend.config import Settings
    ai = "--ai" in sys.argv
    settings = Settings.load() if ai else Settings()
    if ai and not settings.groq:
        sys.exit("Set GROQ_API_KEY in the VoxDesk .env file and relaunch.")
    port = 8766 if ai else 8765
    if ai and "--headless" not in sys.argv:
        import webbrowser, threading
        threading.Timer(3,webbrowser.open,args=[f"http://127.0.0.1:{port}"]).start()
    uvicorn.run(create_app(settings,answer),host="127.0.0.1",port=port)
