# Навчальний стенд ЛР8 «Контроль доступу: BOLA і BFLA»

> **Навмисно вразливий застосунок для лабораторної роботи.**
> Запускайте його лише на власному комп'ютері (`localhost`). Не розгортайте в мережі
> й не застосовуйте прийоми з роботи до чужих систем: це підпадає під ст. 361 ККУ.

## Встановлення

Потрібен Python 3.10 або новіший.

**macOS і Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows.** Команди зі слайдів написані для bash, тому на Windows найпростіше працювати
в **Git Bash** (входить до Git for Windows). Тоді все в цьому файлі й на слайдах працює без змін,
крім двох рядків:

```bash
py -m venv .venv                   # замість python3 -m venv .venv
source .venv/Scripts/activate      # замість source .venv/bin/activate
pip install -r requirements.txt
```

Стенд можна запустити і з PowerShell (`py -m venv .venv`, потім `.venv\Scripts\Activate.ps1`;
якщо PowerShell забороняє запуск скриптів — один раз виконайте
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`). Але цикл curl зі слайда 6
у PowerShell не запуститься: для нього потрібен Git Bash або WSL.

## Запуск

```bash
flask --app app run --port 5001
```

Відкрийте в браузері <http://localhost:5001>.

Порт 5001 обрано тому, що на macOS порт 5000 займає системний AirPlay Receiver.

Перевірка готовності (очікується `200`):

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:5001/api/health
```

У PowerShell те саме: `curl.exe -s -o NUL -w "%{http_code}\n" http://localhost:5001/api/health`
(саме `curl.exe` — у Windows PowerShell слово `curl` означає іншу команду).

Під час першого запуску стенд створює базу з демо-даними і друкує в терміналі пароль адміністратора.
Для роботи він вам не потрібен.

## Підготовка до заняття

1. На сторінці стенду зареєструйте трьох користувачів **A, B і C** (латиницею),
   наприклад `user_a`, `user_b`, `user_c`. Пароль — від 8 символів.
2. Збережіть токени A і B у змінні середовища. Токен можна скопіювати зі сторінки
   після входу (кнопка «Копіювати токен») або отримати командою в терміналі
   з активованим venv (macOS, Linux, Git Bash):

```bash
export TOKEN_A=$(curl -s http://localhost:5001/api/login \
  -H "Content-Type: application/json" \
  -d '{"username":"user_a","password":"ВАШ_ПАРОЛЬ"}' \
  | python -c "import sys,json; print(json.load(sys.stdin)['token'])")
```

Для `TOKEN_B` — те саме з логіном `user_b`. Токен дійсний 8 годин.

3. У завданні 1 створюйте замовлення **по черзі: A → B → C**.
   Тоді їхні номери будуть 1023, 1024 і 1025 — як на слайдах.

## Команди стенду

| Команда | Що робить |
|---|---|
| `flask --app app restore-db` | Повертає ролі й замовлення до стану, у якому їх створили. Облікові записи й токени зберігаються. **Виконується перед завданням 5.** |
| `flask --app app reset-db` | Повне скидання до демо-даних. Усі ваші облікові записи зникнуть. |

Сервер перед командою зупиняти не обов'язково.

## Якщо стенд не запускається

- **«Address already in use» або «доступ до сокета заборонено» на Windows.** Windows резервує
  діапазони портів під Hyper-V, WSL і Docker. Перевірте:
  `netsh interface ipv4 show excludedportrange protocol=tcp`. Якщо 5001 потрапляє в діапазон,
  запустіть стенд на іншому порту (наприклад, `--port 8001`) і замініть порт у командах.
- **Windows питає дозвіл брандмауера.** Стенду він не потрібен: сервер слухає лише 127.0.0.1,
  тож запит можна скасувати.
- **Сторінка порожня, кнопки не працюють.** Оновіть сторінку з очищенням кешу (Ctrl+Shift+R)
  і перевірте вкладку Console у DevTools.

## API

Усі маршрути, крім перших трьох, вимагають заголовок `Authorization: Bearer <токен>`.

| Метод і шлях | Призначення |
|---|---|
| `GET /api/health` | Перевірка, що стенд працює |
| `POST /api/register` | Реєстрація: `{"username": "...", "password": "..."}` |
| `POST /api/login` | Вхід, повертає токен |
| `GET /api/me` | Поточний користувач |
| `GET /api/orders` | Мої замовлення |
| `POST /api/orders` | Нове замовлення: `{"item": "...", "qty": 1, "address": "..."}` |
| `GET / PUT / PATCH / DELETE /api/orders/<id>` | Одне замовлення |

## Структура

```
app.py          маршрути — цей файл ви виправляєте в завданні 4
storage.py      шар доступу до даних: db.orders, db.users
static/         фронтенд: index.html і app.js
instance/       база й ключ підпису токенів (створюються автоматично, у git не додавати)
```

Методи шару даних: `find(**умови)`, `find_one(**умови)`, `get(id)`, `insert(...)`, `update(id, ...)`, `delete(id)`.
Кілька умов поєднуються через AND: `db.orders.find_one(id=1023, user_id=5)`.
