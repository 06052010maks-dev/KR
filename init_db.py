import sqlite3
from werkzeug.security import generate_password_hash

conn = sqlite3.connect("quiz.db")
conn.execute("PRAGMA foreign_keys = ON")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user'
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS quizzes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    duration_minutes INTEGER NOT NULL,
    author TEXT NOT NULL DEFAULT 'Макс'
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER NOT NULL,
    question_text TEXT NOT NULL,
    option_a TEXT NOT NULL,
    option_b TEXT NOT NULL,
    option_c TEXT NOT NULL,
    option_d TEXT NOT NULL,
    correct_option TEXT NOT NULL,
    FOREIGN KEY (quiz_id) REFERENCES quizzes (id) ON DELETE CASCADE
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER NOT NULL,
    username TEXT NOT NULL DEFAULT 'Макс',
    score INTEGER NOT NULL,
    total INTEGER NOT NULL,
    percentage REAL NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (quiz_id) REFERENCES quizzes (id) ON DELETE CASCADE
)
""")

cursor.execute("SELECT COUNT(*) FROM users")
if cursor.fetchone()[0] == 0:
    sample_users = [
        ("Макс", "maks@example.com", generate_password_hash("123456"), "admin"),
        ("admin_quiz", "admin@quizcraft.local", generate_password_hash("admin123"), "admin"),
    ]
    cursor.executemany(
        "INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, ?)",
        sample_users,
    )

cursor.execute("SELECT COUNT(*) FROM quizzes")
if cursor.fetchone()[0] == 0:
    sample_quizzes = [
        ("PY", "Основи мови Python", "Програмування", "Перевірка знань синтаксису, типів даних та функцій у Python", 10, "Макс"),
        ("FL", "Веб-розробка на Flask та Jinja2", "Веб-технології", "Маршрутизація, обробка запитів GET/POST, шаблони та сесії", 8, "Макс"),
        ("SQL", "Реляційні бази даних SQLite", "Бази даних", "SQL-запити SELECT, INSERT, UPDATE, DELETE та первинні ключі", 15, "Макс"),
        ("WEB", "Семантична верстка HTML5 та CSS3", "Веб-технології", "Адаптивна сітка Grid/Flexbox, форми та доступність інтерфейсу", 10, "Макс"),
    ]
    cursor.executemany(
        """
        INSERT INTO quizzes (code, title, category, description, duration_minutes, author)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        sample_quizzes,
    )

cursor.execute("SELECT COUNT(*) FROM questions")
if cursor.fetchone()[0] == 0:
    sample_questions = [
        (1, "Який тип даних повертає функція input() у Python?", "int", "str", "bool", "list", "b"),
        (1, "Яким ключовим словом оголошується функція в Python?", "func", "function", "def", "lambda", "c"),
        (1, "Яка структура даних у Python є змінюваною та впорядкованою?", "tuple", "set", "dict", "list", "d"),

        (2, "Який декоратор пов'язує функцію з URL у Flask?", "@app.route", "@app.template", "@app.session", "@app.redirect", "a"),
        (2, "Який HTTP-метод використовується для безпечної відправки конфіденційних даних форми на сервер?", "GET", "POST", "HEAD", "OPTIONS", "b"),
        (2, "Яка функція Flask рендерить HTML-шаблони з папки templates?", "send_file()", "url_for()", "render_template()", "jsonify()", "c"),

        (3, "Яка команда SQL використовується для вибірки даних з таблиці?", "SELECT", "FETCH", "PULL", "GET", "a"),
        (3, "Яке обмеження автоматично збільшує числовий ключ у SQLite?", "AUTO_ID", "AUTOINCREMENT", "SERIAL", "IDENTITY", "b"),
        (3, "Яка команда видаляє рядки з таблиці за умовою?", "DROP ROW", "REMOVE", "DELETE", "TRUNCATE", "c"),

        (4, "Який тег HTML5 позначає основний самостійний контент сторінки?", "<div>", "<section>", "<main>", "<span>", "c"),
        (4, "Яка властивість CSS вмикає гнучку одномірну розкладку?", "display: grid", "display: flex", "position: sticky", "float: left", "b"),
        (4, "Який атрибут робить поле форми обов'язковим для заповнення?", "placeholder", "readonly", "required", "disabled", "c"),
    ]
    cursor.executemany(
        """
        INSERT INTO questions (quiz_id, question_text, option_a, option_b, option_c, option_d, correct_option)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        sample_questions,
    )

conn.commit()
conn.close()
print("Базу даних quiz.db оновлено!")