"""One process and one serialized writer. Encrypted records, opaque lookup IDs."""

import threading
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


mutex = threading.RLock()


def query(sql, args=()):
    with mutex, db:
        cur = db.cursor()
        cur.execute(sql.replace("?", "%s") if url else sql, args)
        return cur.fetchall() if cur.description else []


query("create table if not exists chats(id text primary key, body text)")


def pack(c):
    return cipher.encrypt(json.dumps(c, ensure_ascii=False).encode()).decode()


def unpack(body):
    return json.loads(cipher.decrypt(body.encode()))


def digest(value):
    import hmac

    return hmac.digest(secret.encode(), value.encode(), "sha256").hex()


# Keyed lookup values avoid decrypting 2,000 records for each request.
query(
    "create table if not exists lookup(id text primary key, tenant text, shipment text, visitor text, state text)"
)
query("create index if not exists lookup_tenant on lookup(tenant,shipment)")
query("create index if not exists lookup_visitor on lookup(visitor)")
query("create table if not exists preferences(name text primary key, body text)")


def setting(name, default=None):
    rows = query("select body from preferences where name=?", (digest(name),))
    return unpack(rows[0][0]) if rows else default


def configure(name, body):
    query(
        "insert into preferences(name,body) values(?,?) on conflict(name) do update set body=excluded.body",
        (digest(name), pack(body)),
    )


query("create table if not exists jobs(id text primary key,due bigint)")


def due(c):
    if c["state"] == "Waiting" and not any(e[1] == "Customer" for e in c["events"]):
        return c.get("reminded", c["created"]) + int(
            os.getenv("REMINDER_SECONDS", "600")
        )
    if c["state"] == "Pending" and c.get("rechecks", 0) < 2:
        return c["events"][-1][0] + 121
    if c["state"] == "Stopped" and c.get("action") not in ("opt-out", "suppressed"):
        return c["events"][-1][0] + 301


def lookup(c):
    return (
        c["id"],
        digest(c["scope"] + "|" + c["key"]),
        digest(c["awb"]),
        c.get("visitor", ""),
        c["state"],
    )


def scoped(scope, key, awb=None):
    where = "tenant=?"
    args = [digest(scope + "|" + key)]
    if awb:
        where += " and shipment=?"
        args.append(digest(awb))
    return related(where, args)


def related(where, args=()):
    return [
        unpack(x[0])
        for x in query(
            "select chats.body from chats join lookup using(id) where " + where, args
        )
    ]


def save(c):
    with mutex, db:
        cur = db.cursor()

        def write(sql, params):
            cur.execute(sql.replace("?", "%s") if url else sql, params)

        when = due(c)
        if when is None:
            write("delete from jobs where id=?", (c["id"],))
        else:
            write(
                "insert into jobs(id,due) values(?,?) on conflict(id) do update set due=excluded.due",
                (c["id"], when),
            )
        write(
            "insert into lookup(id,tenant,shipment,visitor,state) values(?,?,?,?,?) on conflict(id) do update set state=excluded.state",
            lookup(c),
        )
        write(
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


for (body,) in query(
    "select body from chats left join lookup using(id) where lookup.id is null"
):
    save(unpack(body))
