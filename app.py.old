
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import sqlite3, hashlib, secrets, re

app=FastAPI(title="SIDNEY")
DB="sidney.db"
def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
def init():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, founder INTEGER DEFAULT 0, verified INTEGER DEFAULT 0, stars INTEGER DEFAULT 0, avatar TEXT DEFAULT '', bio TEXT DEFAULT '')""")
        c.execute("""CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT, recipient TEXT, body TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        c.execute("""CREATE TABLE IF NOT EXISTS gifts(id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT, recipient TEXT, gift TEXT, cost INTEGER, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        c.execute("""CREATE TABLE IF NOT EXISTS stories(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, image TEXT, caption TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        cols={r["name"] for r in c.execute("PRAGMA table_info(users)")}
        for n,d in [("founder","INTEGER DEFAULT 0"),("verified","INTEGER DEFAULT 0"),("stars","INTEGER DEFAULT 0"),("avatar","TEXT DEFAULT ''"),("bio","TEXT DEFAULT ''")]:
            if n not in cols: c.execute(f"ALTER TABLE users ADD COLUMN {n} {d}")
        mc={r["name"] for r in c.execute("PRAGMA table_info(messages)")}
        if "recipient" not in mc: c.execute("ALTER TABLE messages ADD COLUMN recipient TEXT DEFAULT ''")
        first=c.execute("SELECT id,username FROM users ORDER BY id LIMIT 1").fetchone()
        if first:
            # Preserve the first existing account as founder; keep ENOT if it is already the founder.
            c.execute("UPDATE users SET founder=1,verified=1,username='ENOT',stars=1000000000 WHERE id=?",(first["id"],))
        c.commit()
init()
def hashpw(p,s): return hashlib.pbkdf2_hmac("sha256",p.encode(),s.encode(),240000).hex()
def auth(u,p):
    with db() as c: r=c.execute("SELECT * FROM users WHERE username=?",(u,)).fetchone()
    if not r: raise HTTPException(401,"Аккаунт не найден")
    s,h=r["password_hash"].split("$",1)
    if not secrets.compare_digest(hashpw(p,s),h): raise HTTPException(401,"Неверный пароль")
    return r
def pub(r): return {"username":r["username"],"founder":bool(r["founder"]),"verified":bool(r["verified"]),"stars":"∞" if r["founder"] else r["stars"],"avatar":r["avatar"],"bio":r["bio"]}
class Cred(BaseModel): username:str; password:str
class Profile(BaseModel): username:str; password:str; bio:str=""; avatar:str=""
class Transfer(BaseModel): username:str; password:str; recipient:str; amount:int
class Message(BaseModel): username:str; password:str; recipient:str; body:str
class Gift(BaseModel): username:str; password:str; recipient:str; gift:str
class Story(BaseModel): username:str; password:str; image:str; caption:str=""
@app.post("/api/register")
def register(x:Cred):
    n=x.username.strip().lstrip("@")
    if len(x.password)<8: raise HTTPException(400,"Пароль должен быть не короче 8 символов")
    if not re.fullmatch(r"[A-Za-z0-9_]{3,24}",n): raise HTTPException(400,"Ник: 3–24 символа, латиница, цифры и _")
    with db() as c:
        founder=c.execute("SELECT 1 FROM users LIMIT 1").fetchone() is None
        if founder: n="ENOT"
        if c.execute("SELECT 1 FROM users WHERE username=?",(n,)).fetchone(): raise HTTPException(409,"Ник уже занят")
        s=secrets.token_hex(16); h=s+"$"+hashpw(x.password,s)
        c.execute("INSERT INTO users(username,password_hash,founder,verified,stars) VALUES(?,?,?,?,?)",(n,h,int(founder),int(founder),1000000000 if founder else 0))
        return pub(c.execute("SELECT * FROM users WHERE username=?",(n,)).fetchone())
@app.post("/api/login")
def login(x:Cred): return pub(auth(x.username.strip().lstrip("@"),x.password))
@app.get("/api/search")
def search(q:str):
    with db() as c: rows=c.execute("SELECT username,verified,avatar,bio FROM users WHERE username LIKE ? LIMIT 25",("%"+q.strip().lstrip("@")+"%",)).fetchall()
    return [dict(r) for r in rows]
@app.post("/api/profile")
def profile(x:Profile):
    auth(x.username,x.password)
    if len(x.bio)>160: raise HTTPException(400,"Описание максимум 160 символов")
    if x.avatar and (not x.avatar.startswith("data:image/") or len(x.avatar)>1500000): raise HTTPException(400,"Аватар слишком большой или неверного формата")
    with db() as c:
        c.execute("UPDATE users SET bio=?,avatar=? WHERE username=?",(x.bio,x.avatar,x.username))
        return pub(c.execute("SELECT * FROM users WHERE username=?",(x.username,)).fetchone())
@app.post("/api/transfer")
def transfer(x:Transfer):
    u=auth(x.username,x.password)
    if not u["founder"]: raise HTTPException(403,"Передавать звёзды может только ENOT")
    if x.amount<1 or x.amount>1000000000: raise HTTPException(400,"Некорректное количество")
    with db() as c:
        if not c.execute("SELECT 1 FROM users WHERE username=?",(x.recipient,)).fetchone(): raise HTTPException(404,"Получатель не найден")
        c.execute("UPDATE users SET stars=stars+? WHERE username=?",(x.amount,x.recipient))
    return {"ok":True}
@app.post("/api/message")
def message(x:Message):
    auth(x.username,x.password)
    if not x.body.strip() or len(x.body)>4000: raise HTTPException(400,"Пустое или слишком длинное сообщение")
    with db() as c:
        if not c.execute("SELECT 1 FROM users WHERE username=?",(x.recipient,)).fetchone(): raise HTTPException(404,"Пользователь не найден")
        c.execute("INSERT INTO messages(sender,recipient,room,body) VALUES(?,?,?,?)",(x.username,x.recipient,":".join(sorted([x.username,x.recipient])),x.body.strip()))
    return {"ok":True}

@app.get("/api/chats/{u}")
def chats(u:str):
    with db() as c:
        rows=c.execute("SELECT DISTINCT CASE WHEN sender=? THEN recipient ELSE sender END as partner FROM messages WHERE sender=? OR recipient=? ORDER BY id DESC",(u,u,u)).fetchall()
        return [r["partner"] for r in rows]

@app.get("/api/messages/{a}/{b}")
def messages(a:str,b:str):
    with db() as c: rows=c.execute("SELECT sender,recipient,body,created_at FROM messages WHERE (sender=? AND recipient=?) OR (sender=? AND recipient=?) ORDER BY id LIMIT 200",(a,b,b,a)).fetchall()
    return [dict(r) for r in rows]
@app.post("/api/gift")
def gift(x:Gift):
    u=auth(x.username,x.password); prices={"Сердечко":15,"Мишка с новогодней шапочкой":50,"Ракета":50,"Дракон":150}
    if x.gift not in prices: raise HTTPException(400,"Неизвестный подарок")
    with db() as c:
        if not c.execute("SELECT 1 FROM users WHERE username=?",(x.recipient,)).fetchone(): raise HTTPException(404,"Получатель не найден")
        cost=prices[x.gift]
        if not u["founder"] and u["stars"]<cost: raise HTTPException(400,"Недостаточно звёзд")
        if not u["founder"]: c.execute("UPDATE users SET stars=stars-? WHERE username=?",(cost,x.username))
        c.execute("INSERT INTO gifts(sender,recipient,gift,cost) VALUES(?,?,?,?)",(x.username,x.recipient,x.gift,cost))
    return {"ok":True}
@app.get("/api/gifts/{u}")
def gifts(u:str):
    with db() as c: rows=c.execute("SELECT sender,recipient,gift,cost,created_at FROM gifts WHERE sender=? OR recipient=? ORDER BY id DESC LIMIT 100",(u,u)).fetchall()
    return [dict(r) for r in rows]
@app.post("/api/story")
def story(x:Story):
    auth(x.username,x.password)
    if not x.image.startswith("data:image/") or len(x.image)>2500000: raise HTTPException(400,"Выбери изображение подходящего размера")
    with db() as c: c.execute("INSERT INTO stories(username,image,caption) VALUES(?,?,?)",(x.username,x.image,x.caption[:180]))
    return {"ok":True}
@app.get("/api/stories")
def stories():
    with db() as c: rows=c.execute("SELECT username,image,caption,created_at FROM stories ORDER BY id DESC LIMIT 50").fetchall()
    return [dict(r) for r in rows]
@app.get("/",response_class=HTMLResponse)
def home(): return HTMLResponse(open("index.html",encoding="utf-8").read(), headers={"Cache-Control": "no-store"})
