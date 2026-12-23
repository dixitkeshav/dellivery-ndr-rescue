"""One process and one serialized writer. Encrypted records, opaque lookup IDs."""

import base64, hashlib, json, os, secrets, sqlite3
from pathlib import Path
from cryptography.fernet import Fernet

path = os.getenv("DB", "rescue.db")
url = os.getenv("DATABASE_URL")
secret = os.getenv("DATA_KEY")
if not secret:
    if url or os.getenv("RENDER"):
        raise RuntimeError("DATA_KEY required")
    if path == ":memory:":
        secret = secrets.token_hex(32)
    else:
        keyfile = Path(path + ".key")
        if not keyfile.exists():
            with keyfile.open("x") as f:
                f.write(secrets.token_hex(32))
        secret = keyfile.read_text()
if len(secret) < 32:
    raise RuntimeError("DATA_KEY too short")
cipher = Fernet(base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest()))
if url:
    import psycopg2

    db = psycopg2.connect(url, connect_timeout=10)
else:
    db = sqlite3.connect(path, check_same_thread=False)


def query(sql, args=()):
    with db:
        cur = db.cursor()
        cur.execute(sql.replace("?", "%s") if url else sql, args)
        return cur.fetchall() if cur.description else []


query("create table if not exists chats(id text primary key, body text)")


def pack(c):
    return cipher.encrypt(json.dumps(c, ensure_ascii=False).encode()).decode()


def unpack(body):
    return json.loads(cipher.decrypt(body.encode()))


def save(c):
    query(
        "insert into chats(id,body) values(?,?) on conflict(id) do update set body=excluded.body",
        (c["id"], pack(c)),
    )


def allchats():
    return [unpack(x[0]) for x in query("select body from chats")]


def load(cid):
    rows = query("select body from chats where id=?", (cid,))
    if not rows:
        raise KeyError
    return unpack(rows[0][0])


if not url:
    legacy = query("select body from chats where body like '{%'")
    for (v,) in legacy:
        save(json.loads(v))
    if legacy:
        db.execute("vacuum")

query("create table if not exists suppression(contact text primary key)")


def contact_id(tenant, phone):
    import hmac, re

    digits = re.sub(r"[^0-9]", "", str(phone or ""))
    if len(digits) < 10:
        return None
    return hmac.digest(
        secret.encode(), ("contact|" + tenant + "|" + digits[-10:]).encode(), "sha256"
    ).hex()


def blocked(contact):
    return bool(
        contact and query("select 1 from suppression where contact=?", (contact,))
    )


def suppress(contact):
    if contact:
        query(
            "insert into suppression(contact) values(?) on conflict(contact) do nothing",
            (contact,),
        )
