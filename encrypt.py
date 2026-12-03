"""Шифрует out/*.json отчёта в data.enc (AES-256-GCM, ключ из пароля через PBKDF2).

Пароль берётся из файла ~/.config/dingo-report/password (вне git).
Запуск: uv run --no-project --with cryptography python encrypt.py
"""
import base64, json, os
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "amocrm-report" / "out"
PW_FILE = Path(os.environ.get("DINGO_PW_FILE", Path.home() / ".config" / "dingo-report" / "password"))
ITER = 600_000

pw = PW_FILE.read_text(encoding="utf-8").strip()
if len(pw) < 16:
    raise SystemExit("Пароль короче 16 символов — слишком слабый, не шифрую.")
data = {}
for name in ["managers", "daily", "funnel", "issues", "questions"]:
    data[name] = json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))["rows"]
salt, iv = os.urandom(16), os.urandom(12)
key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITER).derive(pw.encode())
ct = AESGCM(key).encrypt(iv, json.dumps(data, ensure_ascii=False).encode(), None)
enc = lambda b: base64.b64encode(b).decode()
(HERE / "data.enc").write_text(json.dumps({"v": 1, "iter": ITER, "salt": enc(salt), "iv": enc(iv), "ct": enc(ct)}), encoding="utf-8")
print("data.enc записан:", sum(len(v) for v in data.values()), "строк")
