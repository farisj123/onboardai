"""OnboardAI — new-starter IT setup checklist and chatbot.

Copyright (c) 2026 Faris Ali Javed. All rights reserved.
Privacy/security: passwords PBKDF2-hashed, reset codes hashed, HttpOnly
SameSite session cookies, security headers, aggregate-only public stats,
plans visible only to their creator or IT admin/agent, audit admin-only,
no personal data in code, secrets only from environment variables.
"""
import hashlib, hmac, json, os, re, secrets, sqlite3, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlparse
from onboard_engine import build_plan, chat_answer

ROOT = Path(__file__).parent
DB = os.environ.get("DATABASE_PATH", str(ROOT / "onboardai.db"))
ADMIN = {e.strip().lower() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()}
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+$")


def db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; return c


def hashpw(p):
    s = secrets.token_hex(16)
    return s + "$" + hashlib.pbkdf2_hmac("sha256", p.encode(), bytes.fromhex(s), 200000).hex()


def checkpw(p, h):
    try:
        s, x = h.split("$")
        return hmac.compare_digest(
            hashlib.pbkdf2_hmac("sha256", p.encode(), bytes.fromhex(s), 200000).hex(), x)
    except Exception:
        return False


def init():
    c = db()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT,email TEXT UNIQUE,pass TEXT,role TEXT,created REAL);
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,user_id INTEGER,expires REAL);
    CREATE TABLE IF NOT EXISTS plans(id INTEGER PRIMARY KEY,owner INTEGER,starter TEXT,department TEXT,role_title TEXT,
      start_date TEXT,work_mode TEXT,status TEXT,readiness INTEGER,tasks TEXT,risks TEXT,recommendations TEXT,created REAL);
    CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,actor TEXT,action TEXT,detail TEXT,created REAL);
    CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY,user_id INTEGER,title TEXT,body TEXT,created REAL);
    CREATE TABLE IF NOT EXISTS resets(email TEXT,code TEXT,expires REAL);
    """)
    for name, email, pw, role in [
        ("Demo User", "demo@onboardai.app", "DemoUser2026!", "user"),
        ("Demo IT Admin", "admin@onboardai.app", "DemoAdmin2026!", "agent"),
    ]:
        if not c.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            c.execute("INSERT INTO users(name,email,pass,role,created) VALUES(?,?,?,?,?)",
                      (name, email, hashpw(pw), role, time.time()))
    c.commit(); c.close()


def audit(c, actor, action, detail):
    c.execute("INSERT INTO audit(actor,action,detail,created) VALUES(?,?,?,?)",
              (actor, action, detail, time.time()))


def notify(c, uid, title, body):
    c.execute("INSERT INTO notes(user_id,title,body,created) VALUES(?,?,?,?)",
              (uid, title, body, time.time()))


DEMO_RECIPIENTS = {"demo@onboardai.app", "admin@onboardai.app"}
RESERVED = {"example.com", "example.net", "example.org", "onboardai.app"}


def is_demo(to):
    addr = (to or "").strip().lower()
    domain = addr.rsplit("@", 1)[-1] if "@" in addr else ""
    return addr in DEMO_RECIPIENTS or domain in RESERVED or domain.endswith(
        (".example", ".invalid", ".localhost", ".test"))


def send_email(to, subject, body):
    if is_demo(to):
        return "skipped (demo account)"
    key, sender = os.environ.get("BREVO_API_KEY"), os.environ.get("BREVO_SENDER_EMAIL")
    if not key or not sender:
        return "logged"
    try:
        req = urllib.request.Request(
            "https://api.brevo.com/v3/smtp/email",
            data=json.dumps({"sender": {"email": sender, "name": "OnboardAI"},
                             "to": [{"email": to}], "subject": subject,
                             "textContent": body}).encode(),
            headers={"api-key": key, "Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=10)
        return "sent"
    except Exception:
        return "failed"


def truthy(v):
    return v is True or str(v).lower() in ("1", "true", "yes", "on")


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def headers_secure(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; script-src 'self'; style-src 'self'; "
                         "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")

    def sendj(self, obj, code=200, cookie=None):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.headers_secure()
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers(); self.wfile.write(b)

    def body(self):
        try:
            length = min(int(self.headers.get("Content-Length", 0)), 65536)
            return json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            return {}

    def user(self):
        ck = SimpleCookie(self.headers.get("Cookie", ""))
        t = ck.get("session")
        if not t:
            return None
        c = db()
        r = c.execute("SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id "
                      "WHERE s.token=? AND s.expires>?", (t.value, time.time())).fetchone()
        c.close()
        return dict(r) if r else None

    def cookie(self, uid):
        t = secrets.token_urlsafe(32)
        c = db()
        c.execute("INSERT INTO sessions VALUES(?,?,?)", (t, uid, time.time() + 30 * 86400))
        c.commit(); c.close()
        return (f"session={t}; Path=/; HttpOnly; SameSite=Lax; Max-Age=2592000"
                + ("; Secure" if os.environ.get("SECURE_COOKIES") else ""))

    def do_GET(self):
        p = urlparse(self.path).path
        if p in ("/api/health", "/health"):
            try:
                c = db(); c.execute("SELECT 1").fetchone(); c.close(); ok = True
            except Exception:
                ok = False
            return self.sendj({"ok": ok, "app": "OnboardAI",
                               "email_configured": bool(os.environ.get("BREVO_API_KEY")
                                                        and os.environ.get("BREVO_SENDER_EMAIL"))},
                              200 if ok else 503)
        if p == "/api/me":
            u = self.user()
            return self.sendj({"user": {k: u[k] for k in ("id", "name", "email", "role")} if u else None})
        if p == "/api/stats":  # aggregate only — no names ever leave here
            c = db(); q = lambda s: c.execute(s).fetchone()[0]
            return self.sendj({
                "plans": q("SELECT COUNT(*) FROM plans"),
                "ready": q("SELECT COUNT(*) FROM plans WHERE status='Ready'"),
                "in_progress": q("SELECT COUNT(*) FROM plans WHERE status!='Ready'"),
                "users": q("SELECT COUNT(*) FROM users")})
        if p == "/api/plans":
            u = self.user()
            if not u:
                return self.sendj({"error": "Please sign in."}, 401)
            c = db()
            rows = (c.execute("SELECT * FROM plans ORDER BY id DESC").fetchall()
                    if u["role"] in ("agent", "admin")
                    else c.execute("SELECT * FROM plans WHERE owner=? ORDER BY id DESC",
                                   (u["id"],)).fetchall())
            out = []
            for r in rows:
                d = dict(r)
                for k in ("tasks", "risks", "recommendations"):
                    d[k] = json.loads(d[k])
                d["progress"] = (round(100 * sum(1 for t in d["tasks"] if t["done"])
                                       / max(1, len(d["tasks"]))))
                out.append(d)
            return self.sendj({"plans": out})
        if p == "/api/audit":
            u = self.user()
            if not u:
                return self.sendj({"error": "Please sign in to view the audit trail."}, 401)
            if u["role"] not in ("agent", "admin"):
                return self.sendj({"error": "Audit trail is available to IT admin/agent users only."}, 403)
            c = db()
            return self.sendj({"audit": [dict(r) for r in
                                         c.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 30")]})
        if p == "/api/notes":
            u = self.user()
            if not u:
                return self.sendj({"error": "Sign in for notifications."}, 401)
            c = db()
            return self.sendj({"notes": [dict(r) for r in c.execute(
                "SELECT * FROM notes WHERE user_id=? ORDER BY id DESC LIMIT 20", (u["id"],))]})
        if p in ("/", "/signup", "/signin", "/forgot"):
            p = "/index.html"
        f = ROOT / "static" / p.lstrip("/")
        if f.is_file() and ROOT in f.resolve().parents:
            b = f.read_bytes()
            ct = {".html": "text/html", ".css": "text/css", ".js": "application/javascript",
                  ".svg": "image/svg+xml", ".webmanifest": "application/manifest+json"}.get(f.suffix, "text/plain")
            self.send_response(200)
            self.send_header("Content-Type", ct)
            self.send_header("Content-Length", str(len(b)))
            self.headers_secure()
            self.end_headers(); self.wfile.write(b); return
        self.sendj({"error": "Not found"}, 404)

    def do_POST(self):
        p = urlparse(self.path).path; d = self.body(); c = db()
        if p == "/api/chat":
            msg = (d.get("message") or "").strip()[:500]
            if not msg:
                return self.sendj({"error": "Please type a question."}, 400)
            return self.sendj({"answer": chat_answer(msg)})
        if p == "/api/signup":
            name = (d.get("name") or "").strip()[:80]
            emailv = (d.get("email") or "").strip().lower()
            pw = d.get("password") or ""
            if not name or not EMAIL_RE.match(emailv) or len(pw) < 8:
                return self.sendj({"error": "Enter name, valid email and password (8+ characters)."}, 400)
            if c.execute("SELECT 1 FROM users WHERE email=?", (emailv,)).fetchone():
                return self.sendj({"error": "Already registered. Please sign in."}, 409)
            role = "admin" if emailv in ADMIN else "user"
            cur = c.execute("INSERT INTO users(name,email,pass,role,created) VALUES(?,?,?,?,?)",
                            (name, emailv, hashpw(pw), role, time.time())); c.commit()
            return self.sendj({"message": "Welcome to OnboardAI."}, 201, self.cookie(cur.lastrowid))
        if p == "/api/signin":
            emailv = (d.get("email") or "").strip().lower(); pw = d.get("password") or ""
            if not emailv or not pw:
                return self.sendj({"error": "Email and password are required."}, 400)
            r = c.execute("SELECT * FROM users WHERE email=?", (emailv,)).fetchone()
            if not r or not checkpw(pw, r["pass"]):
                return self.sendj({"error": "Invalid email or password."}, 401)
            return self.sendj({"message": f"Welcome back, {r['name']}"}, 200, self.cookie(r["id"]))
        if p == "/api/signout":
            return self.sendj({"message": "Signed out."}, 200,
                              "session=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0")
        if p == "/api/forgot":
            emailv = (d.get("email") or "").strip().lower()
            if not EMAIL_RE.match(emailv):
                return self.sendj({"error": "Please enter your registered email."}, 400)
            if c.execute("SELECT 1 FROM users WHERE email=?", (emailv,)).fetchone():
                code = f"{secrets.randbelow(900000) + 100000}"
                c.execute("INSERT INTO resets VALUES(?,?,?)",
                          (emailv, hashlib.sha256(code.encode()).hexdigest(), time.time() + 900))
                c.commit()
                send_email(emailv, "OnboardAI reset code",
                           f"Your OnboardAI reset code is {code}. It expires in 15 minutes. "
                           "Never share this code.")
            return self.sendj({"message": "If that email is registered, a reset code has been sent. "
                                          "Enter the code and a new password below."})
        if p == "/api/reset":
            emailv = (d.get("email") or "").strip().lower()
            code = (d.get("code") or "").strip(); pw = d.get("password") or ""
            if not emailv or not code or len(pw) < 8:
                return self.sendj({"error": "Enter email, reset code and a new password (8+ characters)."}, 400)
            r = c.execute("SELECT * FROM resets WHERE email=? AND code=? AND expires>?",
                          (emailv, hashlib.sha256(code.encode()).hexdigest(), time.time())).fetchone()
            if not r:
                return self.sendj({"error": "Reset code is invalid or expired."}, 400)
            c.execute("UPDATE users SET pass=? WHERE email=?", (hashpw(pw), emailv))
            c.execute("DELETE FROM resets WHERE email=?", (emailv,)); c.commit()
            return self.sendj({"message": "Password reset. Please sign in."})
        # Everything below needs sign-in.
        u = self.user()
        if not u:
            return self.sendj({"error": "Please sign in."}, 401)
        if p == "/api/plans":
            starter = (d.get("starter") or "").strip()[:80]
            dept = (d.get("department") or "Other").strip()
            role_title = (d.get("role_title") or "").strip()[:80]
            start = (d.get("start_date") or "").strip()
            mode = (d.get("work_mode") or "On-site").strip()
            if not starter or not role_title or not re.match(r"\d{4}-\d{2}-\d{2}$", start):
                return self.sendj({"error": "Enter starter name, role and start date."}, 400)
            if c.execute("SELECT 1 FROM plans WHERE lower(starter)=lower(?) AND start_date=? "
                         "AND status!='Ready'", (starter, start)).fetchone():
                return self.sendj({"error": "An open onboarding plan for this starter and start date "
                                            "already exists."}, 409)
            plan = build_plan(dept, role_title, start, mode,
                              truthy(d.get("laptop_ready")), truthy(d.get("manager_named")))
            cur = c.execute(
                "INSERT INTO plans(owner,starter,department,role_title,start_date,work_mode,status,"
                "readiness,tasks,risks,recommendations,created) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (u["id"], starter, dept, role_title, start, mode, "In progress",
                 plan["readiness"], json.dumps(plan["tasks"]), json.dumps(plan["risks"]),
                 json.dumps(plan["recommendations"]), time.time()))
            audit(c, u["email"], "plan_created", f"Plan #{cur.lastrowid} for {dept}")
            notify(c, u["id"], f"Onboarding plan #{cur.lastrowid} created",
                   f"Readiness {plan['readiness']}/100. {len(plan['tasks'])} checklist tasks.")
            c.commit()
            result = send_email(u["email"], "OnboardAI plan created",
                                f"Your onboarding plan #{cur.lastrowid} was created. "
                                f"Readiness {plan['readiness']}/100.")
            return self.sendj({"message": f"Plan created. Email update: {result}.",
                               "id": cur.lastrowid, "readiness": plan["readiness"],
                               "risks": plan["risks"]}, 201)
        if p == "/api/plans/task":
            plan_id, index = d.get("plan_id"), d.get("index")
            r = c.execute("SELECT * FROM plans WHERE id=?", (plan_id,)).fetchone()
            if not r:
                return self.sendj({"error": "Plan not found."}, 404)
            if r["owner"] != u["id"] and u["role"] not in ("agent", "admin"):
                return self.sendj({"error": "You can only update your own plans."}, 403)
            tasks = json.loads(r["tasks"])
            if not isinstance(index, int) or not (0 <= index < len(tasks)):
                return self.sendj({"error": "Task not found."}, 400)
            tasks[index]["done"] = not tasks[index]["done"]
            done = sum(1 for t in tasks if t["done"])
            status = "Ready" if done == len(tasks) else "In progress"
            c.execute("UPDATE plans SET tasks=?,status=? WHERE id=?",
                      (json.dumps(tasks), status, plan_id))
            audit(c, u["email"], "task_updated", f"Plan #{plan_id} {done}/{len(tasks)}")
            if status == "Ready":
                notify(c, r["owner"], f"Onboarding plan #{plan_id} ready",
                       "All checklist tasks are complete.")
            c.commit()
            return self.sendj({"message": f"{done}/{len(tasks)} tasks complete.",
                               "status": status})
        return self.sendj({"error": "Not found"}, 404)


if __name__ == "__main__":
    init()
    port = int(os.environ.get("PORT", "8000"))
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
