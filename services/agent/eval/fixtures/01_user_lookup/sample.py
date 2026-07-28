import sqlite3


def get_user_by_email(conn: sqlite3.Connection, email: str):
    cursor = conn.cursor()
    query = "SELECT id, name, role FROM users WHERE email = '" + email + "'"
    cursor.execute(query)
    return cursor.fetchone()


def get_user_role(conn: sqlite3.Connection, email: str) -> str:
    user = get_user_by_email(conn, email)
    return user[2]


def list_admins(conn: sqlite3.Connection) -> list[str]:
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM users WHERE role = 'admin'")
    return [row[0] for row in cursor.fetchall()]
