"""Disposable SQLite API checks and PostgreSQL migration contract checks."""
import hashlib
import gc
from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import dbcompat, main, wallet
from app.session_tokens import hash_session_token, migrate_session_tokens


class MigrationTest(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.addCleanup(self.conn.close)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(
            "CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT);"
            "INSERT INTO users VALUES (1, 'han@example.test');"
            "CREATE TABLE sessions (token TEXT PRIMARY KEY, user_id INTEGER NOT NULL "
            "REFERENCES users(id), expires_at INTEGER NOT NULL);"
        )
        # Also cover hash-looking legacy tokens and transient PK collisions.
        self.tokens = ["old-session", hash_session_token("old-session"), "expired"]
        self.expiry = int(time.time()) + 3600
        self.conn.executemany("INSERT INTO sessions VALUES (?, 1, ?)",
                              [(t, 0 if t == "expired" else self.expiry) for t in self.tokens])
        self.conn.commit()

    def test_preserves_existing_sessions_and_repeat_is_noop(self):
        migrate_session_tokens(self.conn)
        first = [tuple(r) for r in self.conn.execute("SELECT * FROM sessions ORDER BY token_hash")]
        self.assertEqual(dbcompat.column_names(self.conn, "sessions"),
                         {"token_hash", "user_id", "expires_at"})
        for token in self.tokens[:2]:
            self.assertEqual(main.current_user(self.conn, token)["id"], 1)
        for token in (self.tokens[1], "unrelated-token"):
            with self.assertRaises(HTTPException):
                main.current_user(self.conn, hash_session_token(token))
        with self.assertRaises(HTTPException):
            main.current_user(self.conn, "expired")
        for _ in range(2):
            migrate_session_tokens(self.conn)
        self.assertEqual(first, [tuple(r) for r in self.conn.execute(
            "SELECT * FROM sessions ORDER BY token_hash")])
        self.assertEqual({r[0] for r in first},
                         {hashlib.sha256(t.encode()).hexdigest() for t in self.tokens})
        self.assertEqual({r[2] for r in first}, {0, self.expiry})

    def test_failure_rolls_back_schema_and_data_then_retry_succeeds(self):
        # Fail after the rename and delete, when the new rows are inserted.
        self.conn.execute("CREATE TRIGGER fail_insert BEFORE INSERT ON sessions "
                          "BEGIN SELECT RAISE(ABORT, 'injected failure'); END")
        self.conn.commit()
        with self.assertRaises(sqlite3.IntegrityError):
            migrate_session_tokens(self.conn)
        self.assertIn("token", dbcompat.column_names(self.conn, "sessions"))
        self.assertEqual({r[0] for r in self.conn.execute("SELECT token FROM sessions")}, set(self.tokens))
        self.conn.execute("DROP TRIGGER fail_insert")
        self.conn.commit()
        migrate_session_tokens(self.conn)
        self.assertEqual(main.current_user(self.conn, self.tokens[0])["id"], 1)

    def test_postgres_uses_lock_metadata_translation_and_digest_parameters(self):
        raw = MagicMock()
        conn = dbcompat.PgConnection(raw)
        cursor = raw.cursor.return_value
        cursor.__iter__.return_value = iter([("token",), ("user_id",), ("expires_at",)])
        cursor.fetchall.return_value = [("legacy", 1, self.expiry)]
        migrate_session_tokens(conn)
        statements = [c.args[0] for c in cursor.execute.call_args_list]
        self.assertEqual(statements[0], "LOCK TABLE sessions IN ACCESS EXCLUSIVE MODE")
        self.assertTrue(any("information_schema.columns" in sql for sql in statements))
        cursor.executemany.assert_called_once_with(
            "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (%s, %s, %s)",
            [(hash_session_token("legacy"), 1, self.expiry)])
        raw.commit.assert_called_once()
        cursor.__iter__.return_value = iter([("token_hash",), ("user_id",), ("expires_at",)])
        migrate_session_tokens(conn)
        self.assertEqual(cursor.executemany.call_count, 1)

    def test_startup_migrates_legacy_database_and_restart_preserves_cookie(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "legacy.db")
            conn = sqlite3.connect(path)
            conn.executescript(main.SCHEMA.replace("token_hash TEXT PRIMARY KEY", "token TEXT PRIMARY KEY", 1))
            conn.execute("INSERT INTO users VALUES (1, 'legacy@example.test', 'unused', 0)")
            conn.execute("INSERT INTO sessions VALUES (?, 1, ?)", ("legacy-cookie", self.expiry))
            conn.commit()
            conn.close()
            script = """
from fastapi.testclient import TestClient
from app import main
with TestClient(main.app) as client:
    client.cookies.set('session', 'legacy-cookie')
    assert client.get('/api/me').status_code == 200
with main.db() as conn:
    assert conn.execute('SELECT token_hash FROM sessions').fetchone()[0] == main.hash_session_token('legacy-cookie')
"""
            for _ in range(2):
                result = subprocess.run([sys.executable, "-c", script],
                                        env=dict(os.environ, PLANWISE_DB=path, DATABASE_URL=""),
                                        cwd=Path(__file__).parents[1], capture_output=True,
                                        text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class AuthApiTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = str(Path(directory.name) / "auth.db")
        env = patch.dict(os.environ, {"PLANWISE_DB": path, "COOKIE_SECURE": "0"})
        env.start()
        self.addCleanup(env.stop)
        db_path = patch.object(main, "DB_PATH", path)
        db_path.start()
        self.addCleanup(db_path.stop)
        @contextmanager
        def disposable_db():
            conn = dbcompat.connect(path)
            try:
                with conn:
                    yield conn
            finally:
                conn.close()
        db_patch = patch.object(main, "db", disposable_db)
        db_patch.start()
        self.addCleanup(db_patch.stop)
        self.addCleanup(gc.collect)
        with main.db() as conn:
            conn.executescript(main.SCHEMA)
            wallet.init_schema(conn)
            main.idempotency.init_schema(conn)
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)
        self.credentials = {"email": "Han@example.test", "password": "secure-password123"}

    def register(self):
        response = self.client.post("/api/auth/register", json=self.credentials)
        self.assertEqual(response.status_code, 200)
        return response

    def test_registration_login_authentication_logout_and_no_token_in_audit(self):
        response = self.register()
        cookie = response.headers["set-cookie"].lower()
        for flag in ("httponly", "samesite=lax", "path=/", "max-age=604800"):
            self.assertIn(flag, cookie)
        token = self.client.cookies.get("session")
        self.assertEqual(self.client.get("/api/me").json()["email"], "han@example.test")
        self.assertEqual(self.client.get("/api/wallet").json()["balance"], 1000)
        with main.db() as conn:
            row = conn.execute("SELECT * FROM sessions").fetchone()
            self.assertEqual(row["token_hash"], hashlib.sha256(token.encode()).hexdigest())
            stored_hash = row["token_hash"]
            self.assertNotEqual(stored_hash, token)
        self.client.cookies.clear()
        self.client.cookies.set("session", stored_hash)
        self.assertEqual(self.client.get("/api/me").status_code, 401)
        self.client.cookies.clear()
        self.assertEqual(self.client.post("/api/auth/login", json=self.credentials).status_code, 200)
        login_token = self.client.cookies.get("session")
        self.assertNotEqual(token, login_token)
        self.assertEqual(self.client.get("/api/me").status_code, 200)
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 200)
        self.assertIsNone(self.client.cookies.get("session"))
        self.client.cookies.set("session", login_token)
        self.assertEqual(self.client.get("/api/me").status_code, 401)
        self.client.cookies.clear()
        self.client.cookies.set("session", token)
        self.assertEqual(self.client.get("/api/me").status_code, 200)
        with main.db() as conn:
            events = repr([tuple(r) for r in conn.execute("SELECT * FROM auth_events")])
            self.assertNotIn(token, events)
            self.assertNotIn(login_token, events)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0], 1)

    def test_rejections_rate_limit_expiry_and_cookie_security(self):
        with patch.dict(os.environ, {"COOKIE_SECURE": "1", "APP_ENV": "production"}):
            self.assertIn("Secure", self.register().headers["set-cookie"])
        self.client.cookies.clear()
        self.assertEqual(self.client.get("/api/me").status_code, 401)
        self.assertEqual(self.client.post("/api/auth/register", json=self.credentials).status_code, 409)
        wrong = dict(self.credentials, password="wrong-password")
        for _ in range(main.MAX_LOGIN_FAILURES):
            response = self.client.post("/api/auth/login", json=wrong)
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.json(), {"detail": "Wrong email or password"})
        self.assertEqual(self.client.post("/api/auth/login", json=self.credentials).status_code, 429)
        with main.db() as conn:
            conn.execute("DELETE FROM login_failures")
        self.assertEqual(self.client.post("/api/auth/login", json=self.credentials).status_code, 200)
        with main.db() as conn:
            conn.execute("UPDATE sessions SET expires_at = 0")
        self.assertEqual(self.client.get("/api/me").status_code, 401)
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 200)
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 200)

    def test_password_reset_is_single_use_and_revokes_all_hashed_sessions(self):
        self.register()
        self.client.post("/api/auth/login", json=self.credentials)
        reset_token = "disposable-reset-token-at-least-32-characters"
        with main.db() as conn:
            user_id = conn.execute("SELECT id FROM users").fetchone()[0]
            conn.execute("INSERT INTO password_reset_tokens VALUES (?, ?, ?, NULL)",
                         (hashlib.sha256(reset_token.encode()).hexdigest(), user_id, int(time.time()) + 60))
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0], 2)
        body = {"token": reset_token, "new_password": "new-secure-password"}
        self.assertEqual(self.client.post("/api/auth/reset-password", json=body).status_code, 200)
        self.assertEqual(self.client.post("/api/auth/reset-password", json=body).status_code, 400)
        with main.db() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0], 0)
        self.assertEqual(self.client.post("/api/auth/login", json=self.credentials).status_code, 401)
        updated = dict(self.credentials, password=body["new_password"])
        self.assertEqual(self.client.post("/api/auth/login", json=updated).status_code, 200)
        unknown = dict(updated, email="unknown@example.test")
        self.assertEqual(self.client.post("/api/auth/login", json=unknown).json(),
                         {"detail": "Wrong email or password"})


if __name__ == "__main__":
    unittest.main()
