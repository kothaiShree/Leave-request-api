"""All database (SQLite) code lives here."""
import os
import sqlite3
from contextlib import contextmanager


@contextmanager
def get_connection():
    # Path comes from an environment variable (not hard-coded).
    conn = sqlite3.connect(os.getenv("DATABASE_PATH", "leaves.db"))
    conn.row_factory = sqlite3.Row  # lets us read columns by name
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS leaves (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id TEXT NOT NULL,
            start_date  TEXT NOT NULL,
            end_date    TEXT NOT NULL,
            reason      TEXT,
            status      TEXT NOT NULL DEFAULT 'pending'
        )
        """
    )
    try:
        yield conn
        conn.commit()      # success -> save changes
    except Exception:
        conn.rollback()    # any error -> undo changes
        raise
    finally:
        conn.close()


def create_leave(conn, employee_id, start_date, end_date, reason):
    cur = conn.execute(
        "INSERT INTO leaves (employee_id, start_date, end_date, reason) VALUES (?, ?, ?, ?)",
        (employee_id, start_date.isoformat(), end_date.isoformat(), reason),
    )
    return get_leave(conn, cur.lastrowid)


def get_leave(conn, leave_id):
    row = conn.execute("SELECT * FROM leaves WHERE id = ?", (leave_id,)).fetchone()
    return dict(row) if row else None


def list_leaves(conn, employee_id=None):
    if employee_id:
        rows = conn.execute(
            "SELECT * FROM leaves WHERE employee_id = ? ORDER BY start_date", (employee_id,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM leaves ORDER BY start_date").fetchall()
    return [dict(r) for r in rows]


def find_overlap(conn, employee_id, start_date, end_date, exclude_id):
    """Return an APPROVED leave of the same employee that overlaps, else None.

    Two ranges overlap when:  new_start <= existing_end  AND  new_end >= existing_start
    (dates are stored as YYYY-MM-DD text, so comparing them as text works).
    """
    row = conn.execute(
        """
        SELECT * FROM leaves
        WHERE employee_id = ? AND status = 'approved' AND id != ?
          AND start_date <= ? AND end_date >= ?
        LIMIT 1
        """,
        (employee_id, exclude_id, end_date, start_date),
    ).fetchone()
    return dict(row) if row else None


def mark_approved(conn, leave_id):
    conn.execute("UPDATE leaves SET status = 'approved' WHERE id = ?", (leave_id,))
    return get_leave(conn, leave_id)
