"""Session digests and the atomic, repeatable legacy-session migration."""
import hashlib

from .dbcompat import column_names, is_pg


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def migrate_session_tokens(conn) -> None:
    """Own a startup transaction; deploy with all old backend workers stopped.

    The column name is the migration marker, never the token's appearance.
    DDL and data changes commit together, or roll back together on either DB.
    """
    with conn:
        if is_pg(conn):
            conn.execute("LOCK TABLE sessions IN ACCESS EXCLUSIVE MODE")
        else:
            conn.execute("BEGIN IMMEDIATE")
        if "token" not in column_names(conn, "sessions"):
            return
        rows = conn.execute("SELECT token, user_id, expires_at FROM sessions").fetchall()
        digests = [(hash_session_token(row[0]), row[1], row[2]) for row in rows]
        conn.execute("ALTER TABLE sessions RENAME COLUMN token TO token_hash")
        # Reinsert only digests, avoiding transient primary-key collisions with
        # legacy tokens that happen to equal another session's digest.
        conn.execute("DELETE FROM sessions")
        conn.executemany(
            "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
            digests,
        )
