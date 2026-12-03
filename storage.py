"""Мінімальний шар доступу до даних навчального стенду ЛР8 (SQLite).

Інтерфейс збігається з кодом на слайді 8:
    db.orders.find_one(id=oid, user_id=g.user.id)
    db.users.get(g.user.id).role

"""
import sqlite3
from contextlib import contextmanager
from types import SimpleNamespace

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL DEFAULT 'user'
);
CREATE TABLE IF NOT EXISTS orders (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id  INTEGER NOT NULL,
    item     TEXT    NOT NULL,
    qty      INTEGER NOT NULL,
    address  TEXT    NOT NULL
);
-- стан «default»: з нього команда restore-db відновлює ролі й замовлення
CREATE TABLE IF NOT EXISTS users_base  (id INTEGER PRIMARY KEY, role TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS orders_base (
    id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL,
    item TEXT NOT NULL, qty INTEGER NOT NULL, address TEXT NOT NULL
);
"""

ORDER_COLUMNS = ("id", "user_id", "item", "qty", "address")


class Table:
    def __init__(self, store, name, columns, base_columns):
        self._store = store
        self._name = name
        self._columns = set(columns)
        self._base_columns = base_columns

    def _check(self, keys):
        unknown = set(keys) - self._columns
        if unknown:
            raise ValueError(f"невідомі поля {sorted(unknown)} у таблиці {self._name}")

    def find(self, **filters):
        """Усі рядки, що відповідають умовам (умови поєднуються через AND)."""
        self._check(filters)
        sql = f"SELECT * FROM {self._name}"
        if filters:
            sql += " WHERE " + " AND ".join(f"{k} = ?" for k in filters)
        sql += " ORDER BY id"
        with self._store.connect() as con:
            rows = con.execute(sql, tuple(filters.values())).fetchall()
        return [SimpleNamespace(**dict(r)) for r in rows]

    def find_one(self, **filters):
        """Перший рядок, що відповідає умовам, або None."""
        rows = self.find(**filters)
        return rows[0] if rows else None

    def get(self, id):
        return self.find_one(id=id)

    def insert(self, **values):
        """Додає рядок і запам'ятовує його стан для restore-db. Повертає id."""
        self._check(values)
        cols = ", ".join(values)
        marks = ", ".join("?" for _ in values)
        with self._store.connect() as con:
            cur = con.execute(
                f"INSERT INTO {self._name} ({cols}) VALUES ({marks})", tuple(values.values())
            )
            new_id = cur.lastrowid
            row = con.execute(f"SELECT * FROM {self._name} WHERE id = ?", (new_id,)).fetchone()
            base = {c: row[c] for c in self._base_columns}
            con.execute(
                f"INSERT OR REPLACE INTO {self._name}_base ({', '.join(base)}) "
                f"VALUES ({', '.join('?' for _ in base)})",
                tuple(base.values()),
            )
        return new_id

    def update(self, id, **values):
        self._check(values)
        sets = ", ".join(f"{k} = ?" for k in values)
        with self._store.connect() as con:
            con.execute(f"UPDATE {self._name} SET {sets} WHERE id = ?", (*values.values(), id))

    def delete(self, id):
        with self._store.connect() as con:
            con.execute(f"DELETE FROM {self._name} WHERE id = ?", (id,))


class Store:
    def __init__(self):
        self.path = None
        self.users = Table(self, "users", ("id", "username", "password_hash", "role"), ("id", "role"))
        self.orders = Table(self, "orders", ORDER_COLUMNS, ORDER_COLUMNS)

    @contextmanager
    def connect(self):
        con = sqlite3.connect(self.path)
        con.row_factory = sqlite3.Row
        try:
            yield con
            con.commit()
        finally:
            con.close()

    def configure(self, path):
        self.path = str(path)
        with self.connect() as con:
            con.executescript(SCHEMA)

    def is_empty(self):
        with self.connect() as con:
            return con.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0

    def restore(self):
        """Повертає ролі й замовлення до стану, у якому їх створили. Облікові записи лишаються."""
        cols = ", ".join(ORDER_COLUMNS)
        with self.connect() as con:
            con.execute(
                "UPDATE users SET role = (SELECT b.role FROM users_base b WHERE b.id = users.id) "
                "WHERE id IN (SELECT id FROM users_base)"
            )
            con.execute("DELETE FROM orders")
            con.execute("INSERT INTO orders (id, user_id, item, qty, address) ""SELECT id, user_id, item, qty, address FROM orders_base")

    def reset(self):
        """Видаляє всі дані разом зі схемою і створює схему заново."""
        with self.connect() as con:
            con.executescript(
                "DROP TABLE IF EXISTS users; DROP TABLE IF EXISTS orders;"
                "DROP TABLE IF EXISTS users_base; DROP TABLE IF EXISTS orders_base;"
            )
            con.executescript(SCHEMA)


db = Store()
