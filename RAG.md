# VoxDesk policy search

The policies in this demo are fictional. Start AI mode with start-ai.command and open http://127.0.0.1:8766. Try “How long do I have to return a keyboard?” Expand the source below the answer and compare the time window and conditions.

## Follow a question through the code

1. In llm.py, Groq selects search_policies and rewrites the question as a short English query. Specific shipment lookups still go to track_order.
2. In rag.py, chunks() splits policies/*.md at headings starting with two hash marks and a space. Keep each section self-contained and short.
3. embed() runs the local quantized MiniLM model. It averages token vectors and normalizes each passage to a unit vector. search() caches those vectors in policies.sqlite3. A hash of the passages invalidates the cache after edits.
4. The query uses the same encoder. A dot product with each stored vector gives cosine similarity. Search keeps up to three passages scoring at least 0.24. This is a demo threshold, not a confidence percentage.
5. grounded_answer() sends the question and retrieved passages to Groq. It asks for a reply and source IDs. Python rejects missing or invalid IDs and numbers absent from the cited text. These checks cannot prove that every claim is correct.
6. index.html displays expandable excerpts in English. Replies use the selected language. One policy question can use two API calls.

## Experiment

Change a fictional deadline in policies/returns.md, save, then ask again. The next search refreshes the cache automatically. Restore the original wording afterwards. Avoid personal data. Only local Markdown is indexed, and excerpts are sent to Groq.

## Fresh checkout

Run these commands in the project directory after adding GROQ_API_KEY to .env. The model files are downloaded from Xenova/all-MiniLM-L6-v2 on Hugging Face and checked against the original hashes.

    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
    .venv/bin/python setup_model.py
    .venv/bin/python -m unittest test_llm test_rag
    .venv/bin/python server.py --ai
