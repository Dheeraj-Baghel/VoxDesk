"""Download the pinned local search assets when setting up a fresh checkout."""
from pathlib import Path
from hashlib import sha256
from urllib.request import urlopen
directory = Path(__file__).resolve().parent / "models/minilm"
directory.mkdir(parents=True,exist_ok=True)
for remote, local, digest in [
    ("onnx/model_quantized.onnx","model.onnx","afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1"),
    ("tokenizer.json","tokenizer.json","da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0")]:
    path=directory/local
    if path.exists() and sha256(path.read_bytes()).hexdigest()==digest:
        continue
    with urlopen("https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/main/"+remote,timeout=90) as response:
        content=response.read()
    if sha256(content).hexdigest()!=digest:
        raise ValueError("Model checksum changed")
    path.write_bytes(content)
