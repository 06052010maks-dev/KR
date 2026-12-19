import re
import sqlite3
from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = "quizcraft-coursework-secret-key"
DB_PATH = "quiz.db"

CATEGORIES = ["Програмування", "Веб-технології", "Бази даних"]


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quiz_id INTEGER NOT NULL,
            username TEXT NOT NULL DEFAULT 'Гість',
            score INTEGER NOT NULL,
            total INTEGER NOT NULL,
            percentage REAL NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (quiz_id) REFERENCES quizzes (id) ON DELETE CASCADE
        )
    """)
    return conn


def is_admin() -> bool:
    return bool(session.get("username")) and session.get("role") == "admin"


def require_admin():
    if not session.get("username"):
        flash("Увійдіть у систему під обліковим записом адміністратора.", "error")
        return redirect(url_for("login"))
    if session.get("role") != "admin":
        flash("Доступ до адмін-панелі дозволено лише адміністраторам.", "error")
        return redirect(url_for("index"))
    return None


def make_code(title: str, category: str) -> str:
    letters = re.findall(r"[A-Za-zА-Яа-яІіЇїЄєҐґ]+", title)
    if letters:
        word = letters[0].upper()
        if len(word) >= 2:
            return word[:2]
    cat_map = {
        "Програмування": "PR",
        "Веб-технології": "WB",
        "Бази даних": "DB",
    }
    return cat_map.get(category, "QZ")


@app.context_processor
def inject_user():
    return {
        "current_user": session.get("username"),
        "current_role": session.get("role"),
        "is_admin": is_admin(),
    }


@app.route("/")
def index():
    selected_category = request.args.get("category", "Усі")
    search_query = request.args.get("q", "").strip()

    conn = get_db_connection()

    stats_row = conn.execute("""
        SELECT
            (SELECT COUNT(*) FROM quizzes) AS total_quizzes,
            (SELECT COUNT(*) FROM questions) AS total_questions,
            (SELECT COUNT(DISTINCT category) FROM quizzes) AS total_categories
    """).fetchone()

    sql = """
        SELECT
            q.id,
            q.code,
            q.title,
            q.category,
            q.description,
            q.duration_minutes,
            COUNT(ques.id) AS questions_count
        FROM quizzes q
        LEFT JOIN questions ques ON ques.quiz_id = q.id
        WHERE 1=1
    """
    params = []

    if selected_category and selected_category != "Усі":
        sql += " AND q.category = ?"
        params.append(selected_category)

    if search_query:
        sql += " AND (q.title LIKE ? OR q.description LIKE ?)"
        like = f"%{search_query}%"
        params.extend([like, like])

    sql += " GROUP BY q.id ORDER BY q.id ASC"
    quizzes = conn.execute(sql, params).fetchall()
    conn.close()

    filter_categories = ["Усі"] + CATEGORIES
    return render_template(
        "index.html",
        active_page="catalog",
        quizzes=quizzes,
        categories=filter_categories,
        selected_category=selected_category,
        search_query=search_query,
        stats=stats_row,
    )


@app.route("/quiz/<int:quiz_id>", methods=["GET", "POST"])
def take_quiz(quiz_id):
    conn = get_db_connection()
    quiz = conn.execute("SELECT * FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
    questions = conn.execute(
        "SELECT * FROM questions WHERE quiz_id = ? ORDER BY id ASC",
        (quiz_id,),
    ).fetchall()

    if quiz is None:
        conn.close()
        return "Вікторину не знайдено", 404

    score = None
    percentage = None
    total = len(questions)
    user_answers = {}

    if request.method == "POST":
        score = 0
        for q in questions:
            chosen = request.form.get(f"q_{q['id']}")
            user_answers[q["id"]] = chosen
            if chosen == q["correct_option"]:
                score += 1
        percentage = round((score / total) * 100, 1) if total > 0 else 0

        conn.execute(
            """
            INSERT INTO attempts (quiz_id, username, score, total, percentage)
            VALUES (?, ?, ?, ?, ?)
            """,
            (quiz_id, session.get("username") or "Гість", score, total, percentage),
        )
        conn.commit()

    conn.close()

    return render_template(
        "quiz.html",
        active_page="catalog",
        quiz=quiz,
        questions=questions,
        score=score,
        percentage=percentage,
        total=total,
        user_answers=user_answers,
    )


@app.route("/create", methods=["GET", "POST"])
def create_quiz():
    if not session.get("username"):
        flash("Увійдіть у систему, щоб створити нову вікторину.", "error")
        return redirect(url_for("login"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        category = request.form.get("category", "Програмування").strip()
        description = request.form.get("description", "").strip()
        duration_raw = request.form.get("duration_minutes", "10").strip()

        question_text = request.form.get("question_text", "").strip()
        option_a = request.form.get("option_a", "").strip()
        option_b = request.form.get("option_b", "").strip()
        option_c = request.form.get("option_c", "").strip()
        option_d = request.form.get("option_d", "").strip()
        correct_option = request.form.get("correct_option", "a").strip().lower()

        try:
            duration_minutes = max(1, min(180, int(duration_raw)))
        except ValueError:
            duration_minutes = 10

        if not title or not description:
            flash("Заповніть назву та короткий опис вікторини.", "error")
            return render_template("create_quiz.html", active_page="create", categories=CATEGORIES)

        if correct_option not in ("a", "b", "c", "d"):
            correct_option = "a"

        code = make_code(title, category)
        author = session.get("username")

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO quizzes (code, title, category, description, duration_minutes, author)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (code, title, category, description, duration_minutes, author),
        )
        new_quiz_id = cursor.lastrowid

        if question_text and option_a and option_b and option_c and option_d:
            cursor.execute(
                """
                INSERT INTO questions (quiz_id, question_text, option_a, option_b, option_c, option_d, correct_option)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (new_quiz_id, question_text, option_a, option_b, option_c, option_d, correct_option),
            )

        conn.commit()
        conn.close()

        flash(f"Вікторину «{title}» створено!", "success")
        return redirect(url_for("index"))

    return render_template("create_quiz.html", active_page="create", categories=CATEGORIES)


@app.route("/admin")
def admin_panel():
    guard = require_admin()
    if guard:
        return guard

    conn = get_db_connection()
    stats = conn.execute("""
        SELECT
            (SELECT COUNT(*) FROM quizzes) AS total_quizzes,
            (SELECT COUNT(*) FROM questions) AS total_questions,
            (SELECT COUNT(*) FROM attempts) AS total_attempts
    """).fetchone()

    quizzes = conn.execute("""
        SELECT
            q.id,
            q.code,
            q.title,
            q.category,
            q.author,
            q.duration_minutes,
            COUNT(ques.id) AS questions_count
        FROM quizzes q
        LEFT JOIN questions ques ON ques.quiz_id = q.id
        GROUP BY q.id
        ORDER BY q.id ASC
    """).fetchall()
    conn.close()

    return render_template(
        "admin.html",
        active_page="admin",
        stats=stats,
        quizzes=quizzes,
    )


@app.route("/admin/edit/<int:quiz_id>", methods=["GET", "POST"])
def edit_quiz(quiz_id):
    guard = require_admin()
    if guard:
        return guard

    conn = get_db_connection()
    quiz = conn.execute("SELECT * FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
    if quiz is None:
        conn.close()
        return "Вікторину не знайдено", 404

    if request.method == "POST":
        action = request.form.get("action", "update_quiz")

        if action == "update_quiz":
            title = request.form.get("title", "").strip()
            category = request.form.get("category", "Програмування").strip()
            description = request.form.get("description", "").strip()
            duration_raw = request.form.get("duration_minutes", "10").strip()

            try:
                duration_minutes = max(1, min(180, int(duration_raw)))
            except ValueError:
                duration_minutes = 10

            if not title or not description:
                flash("Назва та опис вікторини не можуть бути порожніми.", "error")
            else:
                conn.execute(
                    """
                    UPDATE quizzes
                    SET title = ?, category = ?, description = ?, duration_minutes = ?
                    WHERE id = ?
                    """,
                    (title, category, description, duration_minutes, quiz_id),
                )
                conn.commit()
                flash("Параметри вікторини оновлено.", "success")

        elif action == "add_question":
            question_text = request.form.get("question_text", "").strip()
            option_a = request.form.get("option_a", "").strip()
            option_b = request.form.get("option_b", "").strip()
            option_c = request.form.get("option_c", "").strip()
            option_d = request.form.get("option_d", "").strip()
            correct_option = request.form.get("correct_option", "a").strip().lower()

            if correct_option not in ("a", "b", "c", "d"):
                correct_option = "a"

            if not (question_text and option_a and option_b and option_c and option_d):
                flash("Заповніть текст запитання та всі чотири варіанти відповіді.", "error")
            else:
                conn.execute(
                    """
                    INSERT INTO questions (quiz_id, question_text, option_a, option_b, option_c, option_d, correct_option)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (quiz_id, question_text, option_a, option_b, option_c, option_d, correct_option),
                )
                conn.commit()
                flash("Нове запитання додано до вікторини.", "success")

        elif action == "delete_question":
            question_id_raw = request.form.get("question_id", "").strip()
            try:
                question_id = int(question_id_raw)
                cur = conn.execute(
                    "DELETE FROM questions WHERE id = ? AND quiz_id = ?",
                    (question_id, quiz_id),
                )
                conn.commit()
                if cur.rowcount > 0:
                    flash("Запитання видалено.", "success")
                else:
                    flash("Запитання не знайдено.", "error")
            except ValueError:
                flash("Некоректний ідентифікатор запитання.", "error")

        conn.close()
        return redirect(url_for("edit_quiz", quiz_id=quiz_id))

    questions = conn.execute(
        "SELECT * FROM questions WHERE quiz_id = ? ORDER BY id ASC",
        (quiz_id,),
    ).fetchall()
    conn.close()

    return render_template(
        "edit_quiz.html",
        active_page="admin",
        quiz=quiz,
        questions=questions,
        categories=CATEGORIES,
    )


@app.route("/admin/delete/<int:quiz_id>", methods=["POST"])
def delete_quiz(quiz_id):
    guard = require_admin()
    if guard:
        return guard

    conn = get_db_connection()
    quiz = conn.execute("SELECT title FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
    if quiz:
        conn.execute("DELETE FROM questions WHERE quiz_id = ?", (quiz_id,))
        conn.execute("DELETE FROM quizzes WHERE id = ?", (quiz_id,))
        conn.commit()
        flash(f"Вікторину «{quiz['title']}» видалено.", "success")
    conn.close()

    return redirect(url_for("admin_panel"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")

        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM users WHERE username = ? OR email = ?",
            (identifier, identifier),
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            flash(f"Вітаємо, {user['username']}!", "success")
            return redirect(url_for("index"))

        flash("Невірний логін/email або пароль.", "error")

    return render_template("auth.html", active_page="login", mode="login")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not username or not email or not password:
            flash("Заповніть усі обов'язкові поля реєстрації.", "error")
            return render_template("auth.html", active_page="login", mode="register")

        if password != confirm_password:
            flash("Паролі не співпадають.", "error")
            return render_template("auth.html", active_page="login", mode="register")

        conn = get_db_connection()
        existing = conn.execute(
            "SELECT id FROM users WHERE username = ? OR email = ?",
            (username, email),
        ).fetchone()

        if existing:
            conn.close()
            flash("Користувач з таким ім'ям або email вже існує.", "error")
            return render_template("auth.html", active_page="login", mode="register")

        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, 'user')",
            (username, email, generate_password_hash(password)),
        )
        new_user_id = cursor.lastrowid
        conn.commit()
        conn.close()

        session["user_id"] = new_user_id
        session["username"] = username
        session["role"] = "user"
        flash(f"Акаунт «{username}» створено!", "success")
        return redirect(url_for("index"))

    return render_template("auth.html", active_page="login", mode="register")


@app.route("/logout")
def logout():
    session.clear()
    flash("Ви вийшли з облікового запису.", "success")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)