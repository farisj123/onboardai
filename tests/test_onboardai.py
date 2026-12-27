"""OnboardAI tests. Copyright (c) 2026 Faris Ali Javed."""
import json, os, sys, tempfile, threading, unittest, urllib.request, urllib.error
from datetime import date, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from onboard_engine import build_plan, chat_answer


class EngineTests(unittest.TestCase):
    def test_ready_plan(self):
        start = (date.today() + timedelta(days=14)).isoformat()
        plan = build_plan("IT", "IT Support Engineer", start, "Hybrid", True, True)
        self.assertGreaterEqual(plan["readiness"], 80)
        titles = " ".join(t["title"] for t in plan["tasks"])
        self.assertIn("MFA", titles)
        self.assertIn("least-privilege", titles)

    def test_risky_plan(self):
        start = (date.today() + timedelta(days=1)).isoformat()
        plan = build_plan("Finance", "Payroll Administrator", start, "Remote", False, False)
        self.assertLess(plan["readiness"], 60)
        self.assertTrue(plan["privileged"])
        self.assertTrue(any("Laptop" in r for r in plan["risks"]))

    def test_chat_privacy(self):
        self.assertIn("do not share", chat_answer("my password is hunter2").lower())
        self.assertIn("MFA", chat_answer("How do I set up MFA?"))
        self.assertIn("never share", chat_answer("I forgot my password").lower())


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        os.environ["DATABASE_PATH"] = os.path.join(cls.tmp, "test.db")
        import app
        cls.app = app
        app.DB = os.environ["DATABASE_PATH"]
        app.init()
        from http.server import ThreadingHTTPServer
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), app.H)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def call(self, path, data=None, cookie=None):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(data).encode() if data is not None else None,
            headers={"Content-Type": "application/json",
                     **({"Cookie": cookie} if cookie else {})},
            method="POST" if data is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read()), r.headers.get("Set-Cookie", "")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read()), ""

    def test_flow_and_privacy(self):
        self.assertEqual(self.call("/api/signin", {"email": "", "password": ""})[0], 400)
        self.assertEqual(self.call("/api/forgot", {"email": ""})[0], 400)
        self.assertEqual(self.call("/api/plans")[0], 401)
        self.assertEqual(self.call("/api/audit")[0], 401)
        # Signed out: 401 so the UI can say "Sign in for notifications."
        status, body, _ = self.call("/api/notes")
        self.assertEqual(status, 401)
        self.assertIn("Sign in", body["error"])
        status, _, cookie = self.call("/api/signup", {
            "name": "Test", "email": "test@example.com", "password": "TestUser2026!"})
        self.assertEqual(status, 201)
        session = cookie.split(";")[0]
        self.assertIn("HttpOnly", cookie)
        self.assertEqual(self.call("/api/signup", {
            "name": "Test", "email": "test@example.com", "password": "TestUser2026!"})[0], 409)
        self.assertEqual(self.call("/api/audit", cookie=session)[0], 403)
        # Signed in with none yet: 200 + empty, UI says "No notifications yet."
        status, body, _ = self.call("/api/notes", cookie=session)
        self.assertEqual(status, 200)
        self.assertEqual(body["notes"], [])
        with open(os.path.join(os.path.dirname(__file__), "..", "static", "app.js")) as f:
            js = f.read()
        self.assertIn("No notifications yet.", js)
        self.assertIn('r.status===401',
                      js.split("async function loadNotes")[1].split("async function loadAudit")[0])
        start = (date.today() + timedelta(days=10)).isoformat()
        payload = {"starter": "Alex", "department": "IT", "role_title": "Service Desk Analyst",
                   "start_date": start, "work_mode": "Hybrid",
                   "laptop_ready": True, "manager_named": True}
        status, body, _ = self.call("/api/plans", payload, session)
        self.assertEqual(status, 201)
        self.assertEqual(self.call("/api/plans", payload, session)[0], 409)
        status, body, _ = self.call("/api/plans", cookie=session)
        self.assertEqual(len(body["plans"]), 1)
        # Another user cannot see or update the plan.
        _, _, cookie2 = self.call("/api/signup", {
            "name": "Other", "email": "other@example.com", "password": "TestUser2026!"})
        session2 = cookie2.split(";")[0]
        _, body2, _ = self.call("/api/plans", cookie=session2)
        self.assertEqual(body2["plans"], [])
        self.assertEqual(self.call("/api/plans/task",
                                   {"plan_id": 1, "index": 0}, session2)[0], 403)
        # Owner completes every task -> Ready.
        total = len(body["plans"][0]["tasks"])
        for i in range(total):
            status, result, _ = self.call("/api/plans/task",
                                          {"plan_id": 1, "index": i}, session)
        self.assertEqual(result["status"], "Ready")
        status, stats, _ = self.call("/api/stats")
        self.assertEqual(stats["ready"], 1)
        self.assertNotIn("Alex", json.dumps(stats))
        status, chat, _ = self.call("/api/chat", {"message": "How do I set up MFA?"})
        self.assertIn("MFA", chat["answer"])


if __name__ == "__main__":
    unittest.main()
