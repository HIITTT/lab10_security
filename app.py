
"""Навчальний стенд ЛР8 «Контроль доступу: BOLA і BFLA».

Виправлена версія: перевірка власника замовлення (BOLA)
та перевірка ролі адміністратора (BFLA).
"""
import mimetypes
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from functools import wraps

import click
import jwt
from flask import Flask, abort, g, jsonify, request
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

from storage import db

mimetypes.add_type("text/javascript", ".js")

app = Flask(__name__)
app.json.sort_keys = False
Path(app.instance_path).mkdir(parents=True, exist_ok=True)

ISSUER, AUDIENCE = "lab8", "students"
TOKEN_TTL = timedelta(hours=8)
OPEN_PATHS = {"/api/health", "/api/register", "/api/login"}
ORDER_FIELDS = ("item", "qty", "address")


def load_secret():
    path = Path(app.instance_path) / "secret.key"
    if not path.exists():
        path.write_text(secrets.token_hex(32), encoding="ascii")
    return path.read_text(encoding="ascii").strip()


SECRET = load_secret()
DB_PATH = Path(os.environ.get("LR8_DB", Path(app.instance_path) / "lr8.sqlite3"))

DEMO_USERS = ("olena", "petro", "iryna")
DEMO_ITEMS = ("Ноутбук", "Навушники", "Монітор", "Клавіатура",
              "Миша", "Рюкзак", "Термос", "Книга")
DEMO_CITIES = ("Київ", "Львів", "Одеса", "Харків", "Дніпро")


def seed():
    admin_password = secrets.token_urlsafe(9)
    db.users.insert(
        username="admin",
        password_hash=generate_password_hash(admin_password),
        role="admin"
    )

    owners = [
        db.users.insert(
            username=name,
            password_hash=generate_password_hash(secrets.token_urlsafe(12)),
            role="user"
        )
        for name in DEMO_USERS
    ]

    for n in range(23):
        db.orders.insert(
            id=1000 + n,
            user_id=owners[n % len(owners)],
            item=DEMO_ITEMS[n % len(DEMO_ITEMS)],
            qty=1 + n % 3,
            address=f"{DEMO_CITIES[n % len(DEMO_CITIES)]}, вул. Навчальна, {n + 1}",
        )

    return admin_password


db.configure(DB_PATH)

if db.is_empty():
    click.echo(f"[ЛР8] Створено демо-дані. Пароль адміністратора: {seed()}")


@app.cli.command("restore-db")
def restore_db_command():
    db.restore()
    click.echo("[ЛР8] Ролі й замовлення відновлено. Облікові записи й токени дійсні.")


@app.cli.command("reset-db")
def reset_db_command():
    db.reset()
    click.echo(f"[ЛР8] Дані скинуто. Пароль адміністратора: {seed()}")


# ---------------------------------------------------------------------------
# Допоміжні функції
# ---------------------------------------------------------------------------

@app.errorhandler(HTTPException)
def http_error(e):
    return jsonify(error=e.name), e.code


def public_user(u):
    return {"id": u.id, "username": u.username, "role": u.role}


def public_order(o):
    return {
        "id": o.id,
        "user_id": o.user_id,
        "item": o.item,
        "qty": o.qty,
        "address": o.address
    }


def order_fields(data, partial):
    out = {}

    for field in ORDER_FIELDS:
        if field in data:
            out[field] = data[field]
        elif not partial:
            abort(400)

    if not out:
        abort(400)

    if "qty" in out:
        try:
            out["qty"] = int(out["qty"])
        except (TypeError, ValueError):
            abort(400)

        if not 1 <= out["qty"] <= 100:
            abort(400)

    for field in ("item", "address"):
        if field in out:
            out[field] = str(out[field]).strip()
            if not out[field] or len(out[field]) > 200:
                abort(400)

    return out


# ---------------------------------------------------------------------------
# ВИПРАВЛЕННЯ BOLA: перевірка власника замовлення
# ---------------------------------------------------------------------------

def own_order(oid):
    """Повертає замовлення лише його власнику."""
    o = db.orders.find_one(id=oid, user_id=g.user.id)

    if o is None:
        abort(404)

    return o


# ---------------------------------------------------------------------------
# ВИПРАВЛЕННЯ BFLA: перевірка прав адміністратора
# ---------------------------------------------------------------------------

def admin_only(f):
    """Дозволяє виконання маршруту лише адміністратору."""

    @wraps(f)
    def wrapper(*args, **kwargs):
        if g.user.role != "admin":
            abort(403)

        return f(*args, **kwargs)

    return wrapper


# ---------------------------------------------------------------------------
# Автентифікація
# ---------------------------------------------------------------------------

def issue_token(user):
    now = datetime.now(timezone.utc)

    claims = {
        "sub": str(user.id),
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + TOKEN_TTL
    }

    return jwt.encode(claims, SECRET, algorithm="HS256")


@app.before_request
def authenticate():
    if not request.path.startswith("/api/") or request.path in OPEN_PATHS:
        return

    header = request.headers.get("Authorization", "")

    if not header.startswith("Bearer "):
        abort(401)

    try:
        claims = jwt.decode(
            header.removeprefix("Bearer "),
            SECRET,
            algorithms=["HS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
        )

        user = db.users.get(int(claims["sub"]))

    except (jwt.InvalidTokenError, KeyError, ValueError):
        abort(401)

    if user is None:
        abort(401)

    g.user = user


# ---------------------------------------------------------------------------
# Маршрути
# ---------------------------------------------------------------------------

@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/api/health")
def health():
    return jsonify(status="ok")


@app.post("/api/register")
def register():
    data = request.get_json(silent=True) or {}

    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))

    if not 3 <= len(username) <= 32 or len(password) < 8:
        return jsonify(error="Логін — 3–32 символи, пароль — щонайменше 8"), 400

    if db.users.find_one(username=username):
        return jsonify(error="Такий логін уже існує"), 409

    uid = db.users.insert(
        username=username,
        password_hash=generate_password_hash(password),
        role="user"
    )

    return jsonify(public_user(db.users.get(uid))), 201


@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}

    user = db.users.find_one(
        username=str(data.get("username", "")).strip()
    )

    if user is None or not check_password_hash(
        user.password_hash,
        str(data.get("password", ""))
    ):
        return jsonify(error="Невірний логін або пароль"), 401

    return jsonify(
        token=issue_token(user),
        user=public_user(user)
    )


@app.get("/api/me")
def me():
    return jsonify(public_user(g.user))


@app.get("/api/orders")
def my_orders():
    """Список замовлень поточного користувача."""
    return jsonify([
        public_order(o)
        for o in db.orders.find(user_id=g.user.id)
    ])


@app.post("/api/orders")
def create_order():
    data = order_fields(
        request.get_json(silent=True) or {},
        partial=False
    )

    oid = db.orders.insert(
        user_id=g.user.id,
        **data
    )

    return jsonify(public_order(db.orders.get(oid))), 201


# ---------------------------------------------------------------------------
# BOLA: кожна операція перевіряє власника замовлення
# ---------------------------------------------------------------------------

@app.route("/api/orders/<int:oid>", methods=["GET", "PUT", "PATCH", "DELETE"])
def order(oid):
    """Перегляд, заміна, часткова зміна та видалення власного замовлення."""

    o = own_order(oid)

    if request.method == "GET":
        return jsonify(public_order(o))

    if request.method == "DELETE":
        db.orders.delete(oid)
        return "", 204

    changes = order_fields(
        request.get_json(silent=True) or {},
        partial=request.method == "PATCH"
    )

    db.orders.update(oid, **changes)

    return jsonify(public_order(db.orders.get(oid)))


# ---------------------------------------------------------------------------
# BFLA: адміністративні маршрути захищені декоратором admin_only
# ---------------------------------------------------------------------------

@app.get("/api/admin/users")
@admin_only
def admin_users():
    """Адміністрування: список користувачів і їхніх ролей."""
    return jsonify([
        public_user(u)
        for u in db.users.find()
    ])


@app.post("/api/admin/users/<int:uid>/promote")
@admin_only
def admin_promote(uid):
    """Адміністрування: надати користувачу роль admin."""

    if db.users.get(uid) is None:
        abort(404)

    db.users.update(uid, role="admin")

    return jsonify(public_user(db.users.get(uid)))

