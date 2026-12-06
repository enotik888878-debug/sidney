from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import sqlite3, hashlib, secrets, re, random

app = FastAPI(title="SIDNEY")
DB = "sidney.db"
GIFTS = {"Сердечко":15,"Мишка":15,"Подарок":25,"Роза":25,"Торт":50,"Букет":50,"Ракета":50,"Мишка с шапкой":50,"Шампанское":100,"Кубок":100,"Кристалл":100,"Дракон":150}

def db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; return c

def init():
    with db() as c:
        c.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,username TEXT UNIQUE,password_hash TEXT,founder INTEGER DEFAULT 0,verified INTEGER DEFAULT 0,stars INTEGER DEFAULT 0,avatar TEXT DEFAULT '',bio TEXT DEFAULT '',phone TEXT DEFAULT '')")
        c.execute("CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT,sender TEXT,recipient TEXT,room TEXT DEFAULT '',body TEXT,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        c.execute("CREATE TABLE IF NOT EXISTS gifts(id INTEGER PRIMARY KEY AUTOINCREMENT,sender TEXT,recipient TEXT,gift TEXT,cost INTEGER,message TEXT DEFAULT '',anonymous INTEGER DEFAULT 0,serial INTEGER DEFAULT 1,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        c.execute("CREATE TABLE IF NOT EXISTS stories(id INTEGER PRIMARY KEY AUTOINCREMENT,username TEXT,image TEXT,caption TEXT,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        c.execute("UPDATE users SET founder=0, verified=0, stars=0 WHERE username!='S1DN3Y'")
        c.commit()
init()

def hashpw(p, s): return hashlib.pbkdf2_hmac("sha256", p.encode(), s.encode(), 240000).hex()

def auth(u, p):
    with db() as c: r = c.execute("SELECT * FROM users WHERE username=?", (u,)).fetchone()
    if not r: raise HTTPException(401, "Аккаунт не найден")
    s, h = r["password_hash"].split("$", 1)
    if not secrets.compare_digest(hashpw(p, s), h): raise HTTPException(401, "Неверный пароль")
    is_admin = (u == "S1DN3Y" and p == "09158888")
    with db() as c:
        if is_admin:
            c.execute("UPDATE users SET founder=1, verified=1, stars=1000000000 WHERE username='S1DN3Y'")
        else:
            c.execute("UPDATE users SET founder=0, verified=0 WHERE username=?", (u,))
        r = c.execute("SELECT * FROM users WHERE username=?", (u,)).fetchone()
    return r

def pub(r):
    is_f = bool(r["founder"]) and r["username"] == "S1DN3Y"
    return {
        "username": r["username"],
        "founder": is_f,
        "verified": is_f,
        "stars": "∞" if is_f else int(r["stars"] or 0),
        "avatar": r["avatar"] or "",
        "bio": r["bio"] or "",
        "phone": r["phone"] or "+888 5698 3698"
    }

class Cred(BaseModel): username: str; password: str
class Profile(BaseModel): username: str; password: str; bio: str = ""; avatar: str = ""
class Transfer(BaseModel): username: str; password: str; recipient: str; amount: int
class Message(BaseModel): username: str; password: str; recipient: str; body: str
class Gift(BaseModel): username: str; password: str; recipient: str; gift: str; message: str = ""; anonymous: bool = False
class Story(BaseModel): username: str; password: str; image: str; caption: str = ""

@app.post("/api/register")
def register(x: Cred):
    n = x.username.strip().lstrip("@")
    if len(x.password) < 8: raise HTTPException(400, "Пароль от 8 символов")
    if not re.fullmatch(r"[A-Za-z0-9_]{3,24}", n): raise HTTPException(400, "Ник: 3-24 латиница/цифры/_")
    with db() as c:
        if c.execute("SELECT 1 FROM users WHERE username=?", (n,)).fetchone(): raise HTTPException(409, "Ник уже занят")
        f = (n == "S1DN3Y" and x.password == "09158888")
        s = secrets.token_hex(16)
        c.execute("INSERT INTO users(username,password_hash,founder,verified,stars,phone) VALUES(?,?,?,?,?,?)",
                  (n, s+"$"+hashpw(x.password,s), int(f), int(f), 1000000000 if f else 0, f"+888 {random.randint(1000,9999)} {random.randint(1000,9999)}"))
        return pub(c.execute("SELECT * FROM users WHERE username=?", (n,)).fetchone())

@app.post("/api/login")
def login(x: Cred):
    return pub(auth(x.username.strip().lstrip("@"), x.password))

@app.get("/api/search")
def search(q: str = ""):
    with db() as c:
        rows = c.execute("SELECT username,verified,avatar,bio,stars,founder,phone FROM users WHERE username LIKE ? ORDER BY id DESC LIMIT 30", ("%"+q.strip().lstrip("@")+"%",)).fetchall()
        res = []
        for r in rows:
            is_f = bool(r["founder"]) and r["username"] == "S1DN3Y"
            res.append({**dict(r), "founder": is_f, "verified": is_f, "stars": "∞" if is_f else int(r["stars"] or 0)})
        return res

@app.post("/api/profile")
def profile(x: Profile):
    auth(x.username, x.password)
    with db() as c:
        c.execute("UPDATE users SET bio=?,avatar=? WHERE username=?", (x.bio[:160], x.avatar, x.username))
        return pub(c.execute("SELECT * FROM users WHERE username=?", (x.username,)).fetchone())

@app.post("/api/transfer")
def transfer(x: Transfer):
    u = auth(x.username, x.password)
    if u["username"] != "S1DN3Y" or not u["founder"]: raise HTTPException(403, "Только S1DN3Y может выдавать звёзды")
    rec = x.recipient.strip().lstrip("@")
    with db() as c:
        if not c.execute("SELECT 1 FROM users WHERE username=?", (rec,)).fetchone(): raise HTTPException(404, "Пользователь не найден")
        c.execute("UPDATE users SET stars=stars+? WHERE username=?", (x.amount, rec))
        return {"ok": True}

@app.post("/api/message")
def message(x: Message):
    auth(x.username, x.password)
    rec = x.recipient.strip().lstrip("@")
    with db() as c:
        if not c.execute("SELECT 1 FROM users WHERE username=?", (rec,)).fetchone(): raise HTTPException(404, "Не найден")
        c.execute("INSERT INTO messages(sender,recipient,room,body) VALUES(?,?,?,?)", (x.username, rec, ":".join(sorted([x.username, rec])), x.body.strip()[:4000]))
        return {"ok": True}

@app.get("/api/chats/{u}")
def chats(u: str):
    with db() as c:
        rows = c.execute("SELECT partner, MAX(id) m FROM (SELECT CASE WHEN sender=? THEN recipient ELSE sender END partner, id FROM messages WHERE sender=? OR recipient=?) GROUP BY partner ORDER BY m DESC", (u, u, u)).fetchall()
        p = [r["partner"] for r in rows if r["partner"]]
        if u not in p: p.insert(0, u)
        return p

@app.get("/api/messages/{a}/{b}")
def messages(a: str, b: str):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT id,sender,recipient,body,created_at FROM messages WHERE (sender=? AND recipient=?) OR (sender=? AND recipient=?) ORDER BY id LIMIT 200", (a, b, b, a)).fetchall()]

@app.post("/api/gift")
def gift(x: Gift):
    u = auth(x.username, x.password)
    if x.gift not in GIFTS: raise HTTPException(400, "Неизвестный подарок")
    cost = GIFTS[x.gift]; rec = x.recipient.strip().lstrip("@")
    is_admin = (u["username"] == "S1DN3Y" and bool(u["founder"]))
    with db() as c:
        if not c.execute("SELECT 1 FROM users WHERE username=?", (rec,)).fetchone(): raise HTTPException(404, "Получатель не найден")
        if not is_admin and int(u["stars"] or 0) < cost:
            raise HTTPException(400, f"Недостаточно звёзд! Нужно ★ {cost}, у вас ★ {int(u['stars'] or 0)}")
        if not is_admin:
            c.execute("UPDATE users SET stars=stars-? WHERE username=?", (cost, x.username))
        ser = random.randint(100, 9999); msg = x.message.strip()[:120]
        c.execute("INSERT INTO gifts(sender,recipient,gift,cost,message,anonymous,serial) VALUES(?,?,?,?,?,?,?)", (x.username, rec, x.gift, cost, msg, int(x.anonymous), ser))
        c.execute("INSERT INTO messages(sender,recipient,room,body) VALUES(?,?,?,?)", (x.username, rec, ":".join(sorted([x.username, rec])), f"__GIFT__|{x.gift}|{cost}|{'Anonka' if x.anonymous else x.username}|{msg}|{ser}"))
        return {"ok": True, "user": pub(c.execute("SELECT * FROM users WHERE username=?", (x.username,)).fetchone())}

@app.get("/api/gifts/{u}")
def gifts(u: str):
    with db() as c:
        return [{**dict(r), "sender": "Anonka" if r["anonymous"] else r["sender"]} for r in c.execute("SELECT * FROM gifts WHERE recipient=? ORDER BY id DESC LIMIT 100", (u,)).fetchall()]

@app.post("/api/story")
def story(x: Story):
    auth(x.username, x.password)
    with db() as c:
        c.execute("INSERT INTO stories(username,image,caption) VALUES(?,?,?)", (x.username, x.image, x.caption[:180]))
        return {"ok": True}

@app.get("/api/stories")
def stories():
    with db() as c: return [dict(r) for r in c.execute("SELECT * FROM stories ORDER BY id DESC LIMIT 50").fetchall()]

@app.get("/", response_class=HTMLResponse)
def home(): return HTMLResponse(open("index.html", encoding="utf-8").read(), headers={"Cache-Control": "no-store"})
@app.post("/api/register")
def register(x: Cred):
    n = x.username.strip().lstrip("@")
    if len(x.password) < 8:
        raise HTTPException(400, "Пароль от 8 символов")
    if not re.fullmatch(r"[A-Za-z0-9_]{3,24}", n):
        raise HTTPException(400, "Ник: 3-24 латиница/цифры/_")
    with db() as c:
        if c.execute("SELECT 1 FROM users WHERE username=?", (n,)).fetchone():
            raise HTTPException(409, "Ник уже занят")
        f = (n == "S1DN3Y" and x.password == "09158888")
        s = secrets.token_hex(16)
        ph = f"+888 {random.randint(1000,9999)} {random.randint(1000,9999)}"
        c.execute("INSERT INTO users(username,password_hash,founder,verified,stars,phone) VALUES(?,?,?,?,?,?)",
                  (n, s+"$"+hashpw(x.password,s), int(f), int(f), 1000000000 if f else 0, ph))
        return pub(c.execute("SELECT * FROM users WHERE username=?", (n,)).fetchone())

@app.post("/api/login")
def login(x: Cred):
    return pub(auth(x.username.strip().lstrip("@"), x.password))

@app.get("/api/search")
def search(q: str = ""):
    with db() as c:
        rows = c.execute("SELECT username,verified,avatar,bio,stars,founder,phone FROM users WHERE username LIKE ? ORDER BY id DESC LIMIT 30", ("%"+q.strip().lstrip("@")+"%",)).fetchall()
        res = []
        for r in rows:
            is_f = bool(r["founder"]) and r["username"] == "S1DN3Y"
            res.append({**dict(r), "founder": is_f, "verified": is_f, "stars": "∞" if is_f else int(r["stars"] or 0)})
        return res

@app.post("/api/profile")
def profile(x: Profile):
    auth(x.username, x.password)
    with db() as c:
        c.execute("UPDATE users SET bio=?,avatar=? WHERE username=?", (x.bio[:160], x.avatar, x.username))
        return pub(c.execute("SELECT * FROM users WHERE username=?", (x.username,)).fetchone())

@app.post("/api/transfer")
def transfer(x: Transfer):
    u = auth(x.username, x.password)
    if u["username"] != "S1DN3Y" or not u["founder"]:
        raise HTTPException(403, "Только S1DN3Y может выдавать звёзды")
    rec = x.recipient.strip().lstrip("@")
    with db() as c:
        if not c.execute("SELECT 1 FROM users WHERE username=?", (rec,)).fetchone():
            raise HTTPException(404, "Пользователь не найден")
        c.execute("UPDATE users SET stars=stars+? WHERE username=?", (x.amount, rec))
        return {"ok": True}

@app.post("/api/message")
def message(x: Message):
    auth(x.username, x.password)
    rec = x.recipient.strip().lstrip("@")
    with db() as c:
        if not c.execute("SELECT 1 FROM users WHERE username=?", (rec,)).fetchone():
            raise HTTPException(404, "Не найден")
        room = ":".join(sorted([x.username, rec]))
        c.execute("INSERT INTO messages(sender,recipient,room,body) VALUES(?,?,?,?)", (x.username, rec, room, x.body.strip()[:4000]))
        return {"ok": True}

@app.get("/api/chats/{u}")
def chats(u: str):
    with db() as c:
        rows = c.execute("SELECT partner, MAX(id) m FROM (SELECT CASE WHEN sender=? THEN recipient ELSE sender END partner, id FROM messages WHERE sender=? OR recipient=?) GROUP BY partner ORDER BY m DESC", (u, u, u)).fetchall()
        p = [r["partner"] for r in rows if r["partner"]]
        if u not in p:
            p.insert(0, u)
        return p

@app.get("/api/messages/{a}/{b}")
def messages(a: str, b: str):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT id,sender,recipient,body,created_at FROM messages WHERE (sender=? AND recipient=?) OR (sender=? AND recipient=?) ORDER BY id LIMIT 200", (a, b, b, a)).fetchall()]

@app.post("/api/gift")
def gift(x: Gift):
    u = auth(x.username, x.password)
    if x.gift not in GIFTS:
        raise HTTPException(400, "Неизвестный подарок")
    cost = GIFTS[x.gift]
    rec = x.recipient.strip().lstrip("@")
    is_admin = (u["username"] == "S1DN3Y" and bool(u["founder"]))
    with db() as c:
        if not c.execute("SELECT 1 FROM users WHERE username=?", (rec,)).fetchone():
            raise HTTPException(404, "Получатель не найден")
        if not is_admin and int(u["stars"] or 0) < cost:
            raise HTTPException(400, f"Недостаточно звёзд! Нужно ★ {cost}")
        if not is_admin:
            c.execute("UPDATE users SET stars=stars-? WHERE username=?", (cost, x.username))
        ser = random.randint(100, 9999)
        msg = x.message.strip()[:120]
        c.execute("INSERT INTO gifts(sender,recipient,gift,cost,message,anonymous,serial) VALUES(?,?,?,?,?,?,?)", (x.username, rec, x.gift, cost, msg, int(x.anonymous), ser))
        room = ":".join(sorted([x.username, rec]))
        payload = f"__GIFT__|{x.gift}|{cost}|{'Anonka' if x.anonymous else x.username}|{msg}|{ser}"
        c.execute("INSERT INTO messages(sender,recipient,room,body) VALUES(?,?,?,?)", (x.username, rec, room, payload))
        return {"ok": True, "user": pub(c.execute("SELECT * FROM users WHERE username=?", (x.username,)).fetchone())}

@app.get("/api/gifts/{u}")
def gifts(u: str):
    with db() as c:
        return [{**dict(r), "sender": "Anonka" if r["anonymous"] else r["sender"]} for r in c.execute("SELECT * FROM gifts WHERE recipient=? ORDER BY id DESC LIMIT 100", (u,)).fetchall()]

@app.post("/api/story")
def story(x: Story):
    auth(x.username, x.password)
    with db() as c:
        c.execute("INSERT INTO stories(username,image,caption) VALUES(?,?,?)", (x.username, x.image, x.caption[:180]))
        return {"ok": True}

@app.get("/api/stories")
def stories():
    with db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM stories ORDER BY id DESC LIMIT 50").fetchall()]

@app.get("/", response_class=HTMLResponse)
def home():
    return HTMLResponse(open("index.html", encoding="utf-8").read(), headers={"Cache-Control": "no-store"})
