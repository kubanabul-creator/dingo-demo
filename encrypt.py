"""Шифрует отчёт (out/*.json) в data.enc и ведёт архив отчётов по дням.

- data.enc — последний отчёт + список дней, за которые есть архив (_dates).
- days/ГГГГ-ММ-ДД.enc — отчёт за конкретный день (для календаря на странице).
- Незашифрованный архив хранится только на сервере: ../amocrm-report/archive/ (вне git).
Всё шифруется AES-256-GCM, ключ из пароля через PBKDF2.

После смены пароля перешифровать весь архив: DINGO_REENCRYPT=1 (иначе старые дни не откроются).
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
ARCHIVE = HERE.parent / "amocrm-report" / "archive"
DAYS = HERE / "days"
PW_FILE = Path(os.environ.get("DINGO_PW_FILE", Path.home() / ".config" / "dingo-report" / "password"))
ITER = 600_000

pw = PW_FILE.read_text(encoding="utf-8").strip()
if len(pw) < 16:
    raise SystemExit("Пароль короче 16 символов — слишком слабый, не шифрую.")


def encrypt(obj: dict, path: Path) -> None:
    salt, iv = os.urandom(16), os.urandom(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITER).derive(pw.encode())
    ct = AESGCM(key).encrypt(iv, json.dumps(obj, ensure_ascii=False).encode(), None)
    enc = lambda b: base64.b64encode(b).decode()
    path.write_text(json.dumps({"v": 1, "iter": ITER, "salt": enc(salt), "iv": enc(iv), "ct": enc(ct)}), encoding="utf-8")


data = {}
for name in ["managers", "daily", "funnel", "issues", "questions"]:
    data[name] = json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))["rows"]
# Threads (таблица маркетологов, threads.py) — необязательно: в старых днях архива его нет
if (OUT / "threads.json").exists():
    data["threads"] = json.loads((OUT / "threads.json").read_text(encoding="utf-8"))["rows"]

# день отчёта — последний день графика (дата сбора по Бишкеку)
day = data["daily"][-1]["date"]
ARCHIVE.mkdir(exist_ok=True)
DAYS.mkdir(exist_ok=True)
(ARCHIVE / f"{day}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

# шифруем сегодняшний день и те дни архива, которых ещё нет в days/
dates = sorted(p.stem for p in ARCHIVE.glob("????-??-??.json"))
for d in dates:
    target = DAYS / f"{d}.enc"
    if d == day or not target.exists() or os.environ.get("DINGO_REENCRYPT"):
        encrypt(json.loads((ARCHIVE / f"{d}.json").read_text(encoding="utf-8")), target)

encrypt({**data, "_dates": dates}, HERE / "data.enc")
print("data.enc записан:", sum(len(v) for v in data.values()), "строк; дней в архиве:", len(dates))
