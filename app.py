import os
import sqlite3
import calendar
import math
from datetime import date, datetime
from functools import wraps

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, g, jsonify
)

from werkzeug.security import generate_password_hash, check_password_hash


# =========================================================
# APP CONFIGURATION
# =========================================================

app = Flask(__name__)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

app.secret_key = os.environ.get(
    "SPENDORA_SECRET_KEY",
    "spendora-dev-key-change-before-deployment"
)

DATABASE = os.environ.get(
    "SPENDORA_DATABASE",
    os.path.join(BASE_DIR, "database.db")
)

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=(
        os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"
    )
)


# =========================================================
# CATEGORIES
# =========================================================

DEFAULT_CATEGORIES = [
    "Food & Dining",
    "Transportation",
    "Shopping",
    "Housing & Rent",
    "Bills & Utilities",
    "Healthcare",
    "Education",
    "Entertainment",
    "Personal Care",
    "Clothing & Accessories",
    "Electronics",
    "Family & Gifts",
    "Fitness & Sports",
    "EMI & Loan Payments",
    "Loan",
    "Insurance",
    "Other Expenses"
]

INCOME_CATEGORIES = [
    "Salary",
    "Freelancing",
    "Business",
    "Investments",
    "Interest",
    "Rental Income",
    "Scholarship",
    "Gifts",
    "Refunds",
    "Other Income"
]


# =========================================================
# AVATARS
# =========================================================

AVATAR_CHOICES = [
    {"filename": "boy_1.png", "name": "Boy 1"},
    {"filename": "boy_2.png", "name": "Boy 2"},
    {"filename": "boy_3.png", "name": "Boy 3"},
    {"filename": "boy_4.png", "name": "Boy 4"},
    {"filename": "girl_1.png", "name": "Girl 1"},
    {"filename": "girl_2.png", "name": "Girl 2"},
    {"filename": "girl_3.png", "name": "Girl 3"},
    {"filename": "girl_4.png", "name": "Girl 4"}
]

VALID_AVATARS = {
    avatar["filename"] for avatar in AVATAR_CHOICES
}

DEFAULT_AVATAR = "girl_1.png"


# =========================================================
# DATABASE CONNECTION
# =========================================================

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE, timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")

    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)

    if db is not None:
        db.close()


# =========================================================
# DATABASE TABLES
# =========================================================

def create_tables():
    db = get_db()

    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            avatar TEXT NOT NULL DEFAULT 'girl_1.png'
        );

        CREATE TABLE IF NOT EXISTS income (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            source TEXT NOT NULL,
            amount REAL NOT NULL,
            date TEXT NOT NULL,
            notes TEXT DEFAULT '',
            category TEXT DEFAULT 'Other Income',
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            description TEXT NOT NULL,
            category TEXT NOT NULL,
            amount REAL NOT NULL,
            date TEXT NOT NULL,
            notes TEXT DEFAULT '',
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount REAL NOT NULL DEFAULT 0,
            month INTEGER NOT NULL,
            year INTEGER NOT NULL,
            UNIQUE(user_id, month, year),
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS todos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            due_date TEXT,
            completed INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            category_type TEXT NOT NULL DEFAULT 'expense',
            UNIQUE(user_id, name, category_type),
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            notification_type TEXT NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            link TEXT DEFAULT '/dashboard',
            dedupe_key TEXT,
            is_read INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
                ON DELETE CASCADE
        );
    """)

    # Notifications: prevent repeated alerts for the same event.
    db.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_notifications_dedupe
        ON notifications(user_id, dedupe_key)
        WHERE dedupe_key IS NOT NULL
    """)

    # Users compatibility
    user_columns = {
        row["name"]
        for row in db.execute("PRAGMA table_info(users)").fetchall()
    }

    if "avatar" not in user_columns:
        db.execute("""
            ALTER TABLE users
            ADD COLUMN avatar TEXT NOT NULL DEFAULT 'girl_1.png'
        """)

    db.execute("""
        UPDATE users
        SET avatar = ?
        WHERE avatar IS NULL
           OR avatar = ''
           OR avatar = 'doll1.png'
    """, (DEFAULT_AVATAR,))

    # Income and expense compatibility
    for table in ("income", "expenses"):
        columns = {
            row["name"]
            for row in db.execute(
                f"PRAGMA table_info({table})"
            ).fetchall()
        }

        if "notes" not in columns:
            db.execute(
                f"ALTER TABLE {table} ADD COLUMN notes TEXT DEFAULT ''"
            )

    income_columns = {
        row["name"]
        for row in db.execute("PRAGMA table_info(income)").fetchall()
    }

    if "category" not in income_columns:
        db.execute("""
            ALTER TABLE income
            ADD COLUMN category TEXT DEFAULT 'Other Income'
        """)

    # Budget compatibility
    budget_columns = {
        row["name"]
        for row in db.execute("PRAGMA table_info(budgets)").fetchall()
    }

    if "month" not in budget_columns:
        db.execute(
            "ALTER TABLE budgets ADD COLUMN month INTEGER DEFAULT 1"
        )

    if "year" not in budget_columns:
        db.execute(
            "ALTER TABLE budgets ADD COLUMN year INTEGER"
        )
        db.execute(
            "UPDATE budgets SET year = ? WHERE year IS NULL",
            (date.today().year,)
        )

    if "amount" not in budget_columns:
        db.execute(
            "ALTER TABLE budgets ADD COLUMN amount REAL DEFAULT 0"
        )

    if "user_id" not in budget_columns:
        db.execute(
            "ALTER TABLE budgets ADD COLUMN user_id INTEGER"
        )

    # Category compatibility
    category_columns = {
        row["name"]
        for row in db.execute("PRAGMA table_info(categories)").fetchall()
    }

    if "category_type" not in category_columns:
        db.execute("ALTER TABLE categories RENAME TO categories_old")

        db.execute("""
            CREATE TABLE categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                category_type TEXT NOT NULL DEFAULT 'expense',
                UNIQUE(user_id, name, category_type),
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)

        db.execute("""
            INSERT INTO categories (id, user_id, name, category_type)
            SELECT id, user_id, name, 'expense'
            FROM categories_old
        """)

        db.execute("DROP TABLE categories_old")

    # To-do compatibility
    todo_columns = {
        row["name"]
        for row in db.execute("PRAGMA table_info(todos)").fetchall()
    }

    if "title" not in todo_columns:
        db.execute("ALTER TABLE todos ADD COLUMN title TEXT")

        if "task" in todo_columns:
            db.execute("""
                UPDATE todos
                SET title = task
                WHERE title IS NULL
            """)

    if "task" in todo_columns:
        db.execute("""
            UPDATE todos
            SET title = task
            WHERE title IS NULL AND task IS NOT NULL
        """)

    db.commit()


# =========================================================
# NOTIFICATION HELPERS
# =========================================================

def create_notification(
    user_id,
    notification_type,
    title,
    message,
    link="/dashboard",
    dedupe_key=None
):
    db = get_db()

    try:
        db.execute("""
            INSERT OR IGNORE INTO notifications (
                user_id,
                notification_type,
                title,
                message,
                link,
                dedupe_key,
                is_read,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, 0, ?)
        """, (
            user_id,
            notification_type,
            title,
            message,
            link,
            dedupe_key,
            datetime.now().isoformat(timespec="seconds")
        ))

        db.commit()

    except sqlite3.Error:
        db.rollback()
        app.logger.exception("Could not create notification")


def check_budget_notification(user_id):
    db = get_db()
    today = date.today()
    month_key = today.strftime("%Y-%m")

    budget_row = db.execute("""
        SELECT amount
        FROM budgets
        WHERE user_id = ?
          AND month = ?
          AND year = ?
        ORDER BY id DESC
        LIMIT 1
    """, (user_id, today.month, today.year)).fetchone()

    if not budget_row:
        return

    budget_amount = float(budget_row["amount"] or 0)

    if budget_amount <= 0:
        return

    spent_row = db.execute("""
        SELECT COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE user_id = ?
          AND substr(date, 1, 7) = ?
    """, (user_id, month_key)).fetchone()

    spent = float(spent_row["total"] or 0)
    remaining = budget_amount - spent

    if remaining <= 0:
        create_notification(
            user_id,
            "budget_exceeded",
            "Budget exceeded!",
            "You have exceeded your monthly budget.",
            "/budget",
            f"budget-exceeded-{month_key}"
        )

    elif remaining <= 1000:
        create_notification(
            user_id,
            "budget_low",
            "Low budget alert",
            f"Only ₹{remaining:,.2f} remains in your monthly budget.",
            "/budget",
            f"budget-low-{month_key}"
        )


def sync_task_notifications(user_id):
    db = get_db()
    today = date.today().isoformat()

    tasks = db.execute("""
        SELECT id, title, due_date
        FROM todos
        WHERE user_id = ?
          AND completed = 0
          AND due_date IS NOT NULL
          AND due_date <= ?
    """, (user_id, today)).fetchall()

    for task in tasks:
        due_date = task["due_date"]
        task_id = task["id"]
        task_title = task["title"] or "Untitled task"

        if due_date < today:
            create_notification(
                user_id,
                "task_overdue",
                "Task overdue",
                f'"{task_title}" is overdue.',
                "/todos",
                f"task-overdue-{task_id}"
            )

        elif due_date == today:
            create_notification(
                user_id,
                "task_due",
                "Task due today",
                f'"{task_title}" is due today.',
                "/todos",
                f"task-due-{task_id}"
            )


# =========================================================
# GLOBAL TEMPLATE DATA
# =========================================================

@app.context_processor
def inject_global_layout():
    reminders = []

    if session.get("user_id"):
        try:
            db = get_db()
            today = date.today().isoformat()

            rows = db.execute("""
                SELECT id, title, due_date, completed
                FROM todos
                WHERE user_id = ?
                  AND completed = 0
                  AND due_date IS NOT NULL
                  AND due_date <= ?
                ORDER BY due_date ASC
                LIMIT 10
            """, (session["user_id"], today)).fetchall()

            reminders = [dict(row) for row in rows]

        except sqlite3.Error:
            app.logger.exception("Could not load reminders")

    return {
        "current_date": date.today().strftime("%A, %d %B %Y"),
        "reminders": reminders,
        "reminder_tasks": reminders,
        "reminder_count": len(reminders),
        "today_iso": date.today().isoformat()
    }


# =========================================================
# CATEGORY HELPERS
# =========================================================

def add_default_categories(user_id):
    db = get_db()

    db.executemany("""
        INSERT OR IGNORE INTO categories
            (user_id, name, category_type)
        VALUES (?, ?, 'expense')
    """, [(user_id, name) for name in DEFAULT_CATEGORIES])

    db.executemany("""
        INSERT OR IGNORE INTO categories
            (user_id, name, category_type)
        VALUES (?, ?, 'income')
    """, [(user_id, name) for name in INCOME_CATEGORIES])

    db.commit()


def get_categories(user_id):
    return list(DEFAULT_CATEGORIES)


def get_income_categories(user_id):
    return list(INCOME_CATEGORIES)


# =========================================================
# GENERAL HELPERS
# =========================================================

def get_balance(user_id):
    db = get_db()

    income_total = db.execute("""
        SELECT COALESCE(SUM(amount), 0)
        FROM income
        WHERE user_id = ?
    """, (user_id,)).fetchone()[0]

    expense_total = db.execute("""
        SELECT COALESCE(SUM(amount), 0)
        FROM expenses
        WHERE user_id = ?
    """, (user_id,)).fetchone()[0]

    return float(income_total or 0) - float(expense_total or 0)


def valid_iso_date(value):
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except (ValueError, TypeError):
        return False


def get_all_transactions(user_id):
    db = get_db()

    income_rows = db.execute("""
        SELECT
            id,
            source AS description,
            'Income' AS transaction_type,
            COALESCE(NULLIF(category, ''), 'Other Income') AS category,
            amount,
            date,
            notes
        FROM income
        WHERE user_id = ?
    """, (user_id,)).fetchall()

    expense_rows = db.execute("""
        SELECT
            id,
            description,
            'Expense' AS transaction_type,
            category,
            amount,
            date,
            notes
        FROM expenses
        WHERE user_id = ?
    """, (user_id,)).fetchall()

    transactions = [dict(row) for row in income_rows]
    transactions.extend(dict(row) for row in expense_rows)

    transactions.sort(
        key=lambda item: (item.get("date") or "", item["id"]),
        reverse=True
    )

    return transactions


# =========================================================
# LOGIN PROTECTION
# =========================================================

def login_required(view_function):
    @wraps(view_function)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "error")
            return redirect(url_for("login"))

        return view_function(*args, **kwargs)

    return wrapped


# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))


@app.route("/home")
def index():
    return home()


# =========================================================
# REGISTER
# =========================================================

@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not all([username, email, password, confirm_password]):
            flash("Please fill in all fields.", "error")

        elif len(password) < 6:
            flash("Password must be at least 6 characters.", "error")

        elif password != confirm_password:
            flash("Passwords do not match.", "error")

        else:
            db = get_db()

            exists = db.execute(
                "SELECT id FROM users WHERE email = ?",
                (email,)
            ).fetchone()

            if exists:
                flash(
                    "An account with this email already exists.",
                    "error"
                )
            else:
                try:
                    cursor = db.execute("""
                        INSERT INTO users
                            (username, email, password, avatar)
                        VALUES (?, ?, ?, ?)
                    """, (
                        username,
                        email,
                        generate_password_hash(password),
                        DEFAULT_AVATAR
                    ))

                    db.commit()
                    add_default_categories(cursor.lastrowid)

                    flash("Account created! Please log in.", "success")
                    return redirect(url_for("login"))

                except sqlite3.IntegrityError:
                    db.rollback()
                    flash("That email is already registered.", "error")

    return render_template("register.html")


# =========================================================
# LOGIN
# =========================================================

@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()

        user = db.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        valid = False

        if user:
            try:
                valid = check_password_hash(user["password"], password)
            except (ValueError, TypeError):
                valid = False

            if not valid and user["password"] == password:
                valid = True

                db.execute(
                    "UPDATE users SET password = ? WHERE id = ?",
                    (generate_password_hash(password), user["id"])
                )
                db.commit()

        if user and valid:
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]

            avatar = user["avatar"]

            if avatar not in VALID_AVATARS:
                avatar = DEFAULT_AVATAR

            session["avatar"] = avatar

            add_default_categories(user["id"])

            flash("Welcome back to SPENDORA!", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "error")

    return render_template("login.html")


# =========================================================
# LOGOUT
# =========================================================

@app.route("/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


# =========================================================
# FORGOT PASSWORD
# =========================================================

@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not email or not password or not confirm_password:
            flash("Please fill in all fields.", "error")
            return redirect(url_for("forgot_password"))

        if len(password) < 8:
            flash("Password must be at least 8 characters.", "error")
            return redirect(url_for("forgot_password"))

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(url_for("forgot_password"))

        db = get_db()

        user = db.execute(
            "SELECT id FROM users WHERE lower(email) = ?",
            (email,)
        ).fetchone()

        if user is None:
            flash("No account found with this email address.", "error")
            return redirect(url_for("forgot_password"))

        hashed_password = generate_password_hash(password)

        db.execute(
            "UPDATE users SET password = ? WHERE id = ?",
            (hashed_password, user["id"])
        )

        db.commit()

        flash("Password updated successfully! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("forgot_password.html")


# =========================================================
# CHOOSE AVATAR
# =========================================================

@app.route("/choose-avatar", methods=["GET", "POST"])
@login_required
def choose_avatar():
    db = get_db()
    user_id = session["user_id"]

    if request.method == "POST":
        chosen_avatar = request.form.get("avatar", "").strip()

        if chosen_avatar not in VALID_AVATARS:
            flash(
                "Please choose one of the available pixel dolls.",
                "error"
            )
            return redirect(url_for("choose_avatar"))

        db.execute(
            "UPDATE users SET avatar = ? WHERE id = ?",
            (chosen_avatar, user_id)
        )

        db.commit()
        session["avatar"] = chosen_avatar

        create_notification(
            user_id,
            "avatar_updated",
            "Avatar updated",
            "Your SPENDORA pixel doll has been changed.",
            "/choose-avatar"
        )

        flash("Your pixel doll avatar has been saved!", "success")
        return redirect(url_for("dashboard"))

    user = db.execute(
        "SELECT avatar FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()

    current_avatar = (
        user["avatar"]
        if user and user["avatar"] in VALID_AVATARS
        else DEFAULT_AVATAR
    )

    session["avatar"] = current_avatar

    return render_template(
        "choose_avatar.html",
        avatars=AVATAR_CHOICES,
        current_avatar=current_avatar
    )


# =========================================================
# DASHBOARD
# =========================================================

@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    user_id = session["user_id"]

    sync_task_notifications(user_id)
    check_budget_notification(user_id)

    today = date.today()
    current_year = today.year

    try:
        selected_month = int(request.args.get("month", today.month))

        if not 1 <= selected_month <= 12:
            selected_month = today.month

    except (TypeError, ValueError):
        selected_month = today.month

    selected_month_name = calendar.month_name[selected_month]
    selected_period = f"{current_year:04d}-{selected_month:02d}"

    income_total = db.execute("""
        SELECT COALESCE(SUM(amount), 0)
        FROM income
        WHERE user_id = ?
    """, (user_id,)).fetchone()[0]

    expense_total = db.execute("""
        SELECT COALESCE(SUM(amount), 0)
        FROM expenses
        WHERE user_id = ?
    """, (user_id,)).fetchone()[0]

    monthly_income = db.execute("""
        SELECT COALESCE(SUM(amount), 0)
        FROM income
        WHERE user_id = ?
          AND substr(date, 1, 7) = ?
    """, (user_id, selected_period)).fetchone()[0]

    monthly_expenses = db.execute("""
        SELECT COALESCE(SUM(amount), 0)
        FROM expenses
        WHERE user_id = ?
          AND substr(date, 1, 7) = ?
    """, (user_id, selected_period)).fetchone()[0]

    monthly_rows = db.execute("""
        SELECT
            CAST(substr(date, 6, 2) AS INTEGER) AS month,
            COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE user_id = ?
          AND substr(date, 1, 4) = ?
        GROUP BY CAST(substr(date, 6, 2) AS INTEGER)
    """, (user_id, str(current_year))).fetchall()

    monthly_totals = {
        int(row["month"]): float(row["total"])
        for row in monthly_rows
    }

    monthly_expense_labels = [
        "Jan", "Feb", "Mar", "Apr", "May", "Jun",
        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"
    ]

    monthly_expense_data = [
        monthly_totals.get(month, 0.0)
        for month in range(1, 13)
    ]

    category_rows = db.execute("""
        SELECT
            COALESCE(NULLIF(category, ''), 'Other Expenses') AS category,
            COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE user_id = ?
          AND substr(date, 1, 7) = ?
        GROUP BY COALESCE(NULLIF(category, ''), 'Other Expenses')
        ORDER BY total DESC
    """, (user_id, selected_period)).fetchall()

    category_labels = [row["category"] for row in category_rows]
    category_data = [float(row["total"]) for row in category_rows]

    recent_transactions = get_all_transactions(user_id)[:5]

    return render_template(
        "dashboard.html",
        income_total=float(income_total or 0),
        expense_total=float(expense_total or 0),
        total_income=float(income_total or 0),
        total_expenses=float(expense_total or 0),
        balance=float(income_total or 0) - float(expense_total or 0),
        recent_transactions=recent_transactions,
        monthly_income=float(monthly_income or 0),
        monthly_expenses=float(monthly_expenses or 0),
        monthly_expense_labels=monthly_expense_labels,
        monthly_expense_data=monthly_expense_data,
        category_labels=category_labels,
        category_data=category_data,
        current_year=current_year,
        selected_month=selected_month,
        selected_month_name=selected_month_name,
        today_label=today.strftime("%d %b %Y")
    )


# =========================================================
# ADD INCOME
# =========================================================

@app.route("/add-income", methods=["GET", "POST"])
@login_required
def add_income():
    db = get_db()
    user_id = session["user_id"]
    today_date = date.today().isoformat()

    if request.method == "POST":
        source = (
            request.form.get("source")
            or request.form.get("description")
            or ""
        ).strip()

        category = request.form.get("category", "").strip()
        amount_text = request.form.get("amount", "").strip()
        income_date = (request.form.get("date") or today_date).strip()

        notes = (
            request.form.get("notes")
            or request.form.get("description")
            or ""
        ).strip()

        if not source:
            flash("Please enter an income source.", "error")
            return redirect(url_for("add_income"))

        if category not in INCOME_CATEGORIES:
            flash("Please select a valid income category.", "error")
            return redirect(url_for("add_income"))

        try:
            amount = float(amount_text)

            if not math.isfinite(amount) or amount <= 0:
                raise ValueError

        except (ValueError, TypeError):
            flash("Please enter a valid positive amount.", "error")
            return redirect(url_for("add_income"))

        if not valid_iso_date(income_date):
            flash("Please choose a valid date.", "error")
            return redirect(url_for("add_income"))

        try:
            db.execute("""
                INSERT INTO income
                    (user_id, source, amount, date, notes, category)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (user_id, source, amount, income_date, notes, category))

            db.execute("""
                INSERT OR IGNORE INTO categories
                    (user_id, name, category_type)
                VALUES (?, ?, 'income')
            """, (user_id, category))

            db.commit()

            create_notification(
                user_id,
                "income_added",
                "Income added",
                f"₹{amount:,.2f} received from {source}.",
                "/transactions"
            )

            flash("Income added successfully!", "success")
            return redirect(url_for("dashboard"))

        except sqlite3.Error:
            db.rollback()
            app.logger.exception("Could not save income")
            flash("Unable to save income. Please try again.", "error")
            return redirect(url_for("add_income"))

    return render_template(
        "add_income.html",
        today_date=today_date,
        income_categories=get_income_categories(user_id),
        selected_category=""
    )


# =========================================================
# ADD EXPENSE
# =========================================================

@app.route("/add-expense", methods=["GET", "POST"])
@login_required
def add_expense():
    user_id = session["user_id"]
    db = get_db()
    categories = get_categories(user_id)

    if request.method == "POST":
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "").strip()
        amount_text = request.form.get("amount", "").strip()

        expense_date = (
            request.form.get("date") or date.today().isoformat()
        ).strip()

        notes = request.form.get("notes", "").strip()

        try:
            amount = float(amount_text)

            if not math.isfinite(amount) or amount <= 0:
                raise ValueError

        except (ValueError, TypeError):
            flash("Please enter a valid positive expense amount.", "error")
            return redirect(url_for("add_expense"))

        if not description or not category:
            flash("Enter a description and category.", "error")
            return redirect(url_for("add_expense"))

        if category not in categories:
            flash("Please select a valid expense category.", "error")
            return redirect(url_for("add_expense"))

        if not valid_iso_date(expense_date):
            flash("Please choose a valid date.", "error")
            return redirect(url_for("add_expense"))

        try:
            db.execute("""
                INSERT INTO expenses
                    (user_id, description, category, amount, date, notes)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (user_id, description, category, amount, expense_date, notes))

            db.commit()

            create_notification(
                user_id,
                "expense_added",
                "Expense added",
                f"₹{amount:,.2f} spent on {description}.",
                "/transactions"
            )

            check_budget_notification(user_id)

            flash("Expense added successfully!", "success")
            return redirect(url_for("dashboard"))

        except sqlite3.Error:
            db.rollback()
            app.logger.exception("Could not save expense")
            flash("Unable to save expense. Please try again.", "error")
            return redirect(url_for("add_expense"))

    return render_template(
        "add_expense.html",
        categories=categories,
        today_date=date.today().isoformat()
    )


# =========================================================
# TRANSACTIONS
# =========================================================

@app.route("/transactions")
@login_required
def transactions():
    user_id = session["user_id"]
    all_transactions = get_all_transactions(user_id)

    total_income = sum(
        float(t["amount"])
        for t in all_transactions
        if t["transaction_type"] == "Income"
    )

    total_expenses = sum(
        float(t["amount"])
        for t in all_transactions
        if t["transaction_type"] == "Expense"
    )

    balance = total_income - total_expenses

    return render_template(
        "transactions.html",
        transactions=all_transactions,
        recent_transactions=all_transactions,
        total_income=total_income,
        total_expenses=total_expenses,
        balance=balance,
        sidebar_balance=balance,
        today_label=date.today().strftime("%d %b %Y")
    )


# =========================================================
# EDIT TRANSACTION
# =========================================================

@app.route(
    "/transactions/edit/<transaction_type>/<int:transaction_id>",
    methods=["GET", "POST"]
)
@login_required
def edit_transaction(transaction_type, transaction_id):
    db = get_db()
    user_id = session["user_id"]
    kind = transaction_type.lower()

    if kind not in ("income", "expense"):
        flash("Invalid transaction type.", "error")
        return redirect(url_for("transactions"))

    if kind == "income":
        row = db.execute("""
            SELECT *
            FROM income
            WHERE id = ? AND user_id = ?
        """, (transaction_id, user_id)).fetchone()

        if not row:
            flash("Income transaction not found.", "error")
            return redirect(url_for("transactions"))

        categories = get_income_categories(user_id)
        description = row["source"]
        source = row["source"]
        notes = row["notes"] or ""
        category = row["category"] or "Other Income"

    else:
        row = db.execute("""
            SELECT *
            FROM expenses
            WHERE id = ? AND user_id = ?
        """, (transaction_id, user_id)).fetchone()

        if not row:
            flash("Expense transaction not found.", "error")
            return redirect(url_for("transactions"))

        categories = get_categories(user_id)
        description = row["description"]
        source = ""
        notes = row["notes"] or ""
        category = row["category"] or "Other Expenses"

    if request.method == "POST":
        amount_text = request.form.get("amount", "").strip()
        selected_category = request.form.get("category", "").strip()
        transaction_date = request.form.get("date", "").strip()

        notes = (
            request.form.get("notes")
            or request.form.get("description")
            or ""
        ).strip()

        try:
            amount = float(amount_text)

            if not math.isfinite(amount) or amount <= 0:
                raise ValueError

        except (ValueError, TypeError):
            flash("Enter a valid positive amount.", "error")
            return redirect(url_for(
                "edit_transaction",
                transaction_type=kind,
                transaction_id=transaction_id
            ))

        if selected_category not in categories:
            flash("Please select a valid category.", "error")
            return redirect(url_for(
                "edit_transaction",
                transaction_type=kind,
                transaction_id=transaction_id
            ))

        if not valid_iso_date(transaction_date):
            flash("Please choose a valid date.", "error")
            return redirect(url_for(
                "edit_transaction",
                transaction_type=kind,
                transaction_id=transaction_id
            ))

        if kind == "income":
            source = (
                request.form.get("source")
                or request.form.get("description")
                or ""
            ).strip()

            if not source:
                flash("Please enter an income source.", "error")
                return redirect(url_for(
                    "edit_transaction",
                    transaction_type=kind,
                    transaction_id=transaction_id
                ))

            db.execute("""
                UPDATE income
                SET source = ?,
                    category = ?,
                    amount = ?,
                    date = ?,
                    notes = ?
                WHERE id = ? AND user_id = ?
            """, (
                source, selected_category, amount,
                transaction_date, notes, transaction_id, user_id
            ))

        else:
            description = request.form.get("description", "").strip()

            if not description:
                flash("Please enter an expense description.", "error")
                return redirect(url_for(
                    "edit_transaction",
                    transaction_type=kind,
                    transaction_id=transaction_id
                ))

            db.execute("""
                UPDATE expenses
                SET description = ?,
                    category = ?,
                    amount = ?,
                    date = ?,
                    notes = ?
                WHERE id = ? AND user_id = ?
            """, (
                description, selected_category, amount,
                transaction_date, notes, transaction_id, user_id
            ))

        db.commit()

        create_notification(
            user_id,
            "transaction_edited",
            "Transaction updated",
            f"Your {kind} transaction has been updated.",
            "/transactions"
        )

        if kind == "expense":
            check_budget_notification(user_id)

        flash("Transaction updated successfully!", "success")
        return redirect(url_for("transactions"))

    transaction = {
        "id": row["id"],
        "type": kind,
        "transaction_type": kind,
        "amount": row["amount"],
        "date": row["date"],
        "category": category,
        "source": source,
        "description": description,
        "notes": notes
    }

    return render_template(
        "edit_transaction.html",
        transaction=transaction,
        transaction_type=kind,
        categories=categories,
        income_categories=get_income_categories(user_id),
        expense_categories=get_categories(user_id),
        today_date=date.today().isoformat(),
        sidebar_balance=get_balance(user_id)
    )


# =========================================================
# DELETE TRANSACTION
# =========================================================

@app.route(
    "/transactions/delete/<transaction_type>/<int:transaction_id>",
    methods=["POST", "GET"]
)
@login_required
def delete_transaction(transaction_type, transaction_id):
    db = get_db()
    user_id = session["user_id"]
    kind = transaction_type.lower()

    if kind == "income":
        old_row = db.execute("""
            SELECT source AS description, amount
            FROM income
            WHERE id = ? AND user_id = ?
        """, (transaction_id, user_id)).fetchone()

        cursor = db.execute("""
            DELETE FROM income
            WHERE id = ? AND user_id = ?
        """, (transaction_id, user_id))

    elif kind == "expense":
        old_row = db.execute("""
            SELECT description, amount
            FROM expenses
            WHERE id = ? AND user_id = ?
        """, (transaction_id, user_id)).fetchone()

        cursor = db.execute("""
            DELETE FROM expenses
            WHERE id = ? AND user_id = ?
        """, (transaction_id, user_id))

    else:
        flash("Invalid transaction type.", "error")
        return redirect(url_for("transactions"))

    db.commit()

    if cursor.rowcount:
        create_notification(
            user_id,
            "transaction_deleted",
            "Transaction deleted",
            f"Your {kind} transaction was deleted.",
            "/transactions"
        )

        if kind == "expense":
            check_budget_notification(user_id)

        flash("Transaction deleted.", "success")
    else:
        flash("Transaction not found.", "error")

    return redirect(url_for("transactions"))


# =========================================================
# BUDGET
# =========================================================

@app.route("/budget", methods=["GET", "POST"])
@login_required
def budget():
    db = get_db()
    user_id = session["user_id"]

    today = date.today()
    current_month = today.month
    current_year = today.year
    current_month_name = today.strftime("%B")

    try:
        budget_columns = {
            row["name"]
            for row in db.execute("PRAGMA table_info(budgets)").fetchall()
        }

        expense_columns = {
            row["name"]
            for row in db.execute("PRAGMA table_info(expenses)").fetchall()
        }

        if not {"user_id", "amount"}.issubset(budget_columns):
            raise RuntimeError("Unexpected budgets table columns.")

        if not {"user_id", "amount", "date"}.issubset(expense_columns):
            raise RuntimeError("Unexpected expenses table columns.")

        has_month = "month" in budget_columns
        has_year = "year" in budget_columns
        has_month_year = has_month and has_year

        if request.method == "POST":
            raw_amount = request.form.get("budget_amount", "").strip()

            try:
                budget_amount_input = float(raw_amount)

                if (
                    not math.isfinite(budget_amount_input)
                    or budget_amount_input <= 0
                ):
                    raise ValueError

            except (ValueError, TypeError):
                flash(
                    "Please enter a valid budget greater than zero.",
                    "error"
                )
                return redirect(url_for("budget"))

            if has_month_year:
                existing = db.execute("""
                    SELECT id
                    FROM budgets
                    WHERE user_id = ?
                      AND month = ?
                      AND year = ?
                    ORDER BY id DESC
                    LIMIT 1
                """, (user_id, current_month, current_year)).fetchone()

            else:
                existing = db.execute("""
                    SELECT id
                    FROM budgets
                    WHERE user_id = ?
                    ORDER BY id DESC
                    LIMIT 1
                """, (user_id,)).fetchone()

            if existing:
                db.execute(
                    "UPDATE budgets SET amount = ? WHERE id = ?",
                    (budget_amount_input, existing["id"])
                )

                if has_month and not has_month_year:
                    db.execute(
                        "UPDATE budgets SET month = ? WHERE id = ?",
                        (current_month, existing["id"])
                    )

                if has_year and not has_month_year:
                    db.execute(
                        "UPDATE budgets SET year = ? WHERE id = ?",
                        (current_year, existing["id"])
                    )

            else:
                insert_columns = ["user_id", "amount"]
                insert_values = [user_id, budget_amount_input]

                if has_month:
                    insert_columns.append("month")
                    insert_values.append(current_month)

                if has_year:
                    insert_columns.append("year")
                    insert_values.append(current_year)

                placeholders = ", ".join(["?"] * len(insert_columns))
                column_sql = ", ".join(insert_columns)

                db.execute(
                    f"""
                    INSERT INTO budgets ({column_sql})
                    VALUES ({placeholders})
                    """,
                    insert_values
                )

            db.commit()

            check_budget_notification(user_id)

            flash("Monthly budget saved successfully!", "success")
            return redirect(url_for("budget"))

        if has_month_year:
            budget_row = db.execute("""
                SELECT amount
                FROM budgets
                WHERE user_id = ?
                  AND month = ?
                  AND year = ?
                ORDER BY id DESC
                LIMIT 1
            """, (user_id, current_month, current_year)).fetchone()

        else:
            budget_row = db.execute("""
                SELECT amount
                FROM budgets
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT 1
            """, (user_id,)).fetchone()

        budget_amount = (
            float(budget_row["amount"] or 0)
            if budget_row else 0.0
        )

        month_start = today.replace(day=1).isoformat()

        if current_month == 12:
            next_month_start = date(current_year + 1, 1, 1).isoformat()
        else:
            next_month_start = date(
                current_year, current_month + 1, 1
            ).isoformat()

        spent_row = db.execute("""
            SELECT COALESCE(SUM(CAST(amount AS REAL)), 0) AS total
            FROM expenses
            WHERE user_id = ?
              AND date >= ?
              AND date < ?
        """, (user_id, month_start, next_month_start)).fetchone()

        monthly_spent = float(spent_row["total"] or 0)
        remaining_budget = budget_amount - monthly_spent

        budget_percent = (
            monthly_spent / budget_amount * 100
            if budget_amount > 0 else 0.0
        )

        progress_percent = max(0.0, min(budget_percent, 100.0))

        return render_template(
            "budget.html",
            budget_amount=budget_amount,
            monthly_spent=monthly_spent,
            monthly_expenses=monthly_spent,
            remaining_budget=remaining_budget,
            budget_percent=progress_percent,
            current_month_name=current_month_name,
            current_month=current_month,
            current_year=current_year
        )

    except Exception:
        db.rollback()
        app.logger.exception("BUDGET PAGE FAILED")
        raise


# =========================================================
# REPORTS
# =========================================================

@app.route("/reports")
@login_required
def reports():
    db = get_db()
    user_id = session["user_id"]
    today = date.today()

    total_income = db.execute("""
        SELECT COALESCE(SUM(amount), 0)
        FROM income
        WHERE user_id = ?
    """, (user_id,)).fetchone()[0]

    total_expenses = db.execute("""
        SELECT COALESCE(SUM(amount), 0)
        FROM expenses
        WHERE user_id = ?
    """, (user_id,)).fetchone()[0]

    category_results = db.execute("""
        SELECT
            COALESCE(NULLIF(category, ''), 'Other Expenses') AS category,
            COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE user_id = ?
        GROUP BY COALESCE(NULLIF(category, ''), 'Other Expenses')
        ORDER BY total DESC
    """, (user_id,)).fetchall()

    category_rows = [
        {
            "category": row["category"],
            "total": float(row["total"] or 0)
        }
        for row in category_results
    ]

    monthly_results = db.execute("""
        SELECT
            substr(date, 1, 7) AS month,
            COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE user_id = ?
        GROUP BY substr(date, 1, 7)
        ORDER BY month
    """, (user_id,)).fetchall()

    monthly_rows = [
        {
            "month": row["month"],
            "total": float(row["total"] or 0)
        }
        for row in monthly_results
    ]

    balance = float(total_income or 0) - float(total_expenses or 0)

    return render_template(
        "reports.html",
        total_income=float(total_income or 0),
        total_expenses=float(total_expenses or 0),
        balance=balance,
        category_rows=category_rows,
        monthly_rows=monthly_rows,
        today_label=today.strftime("%d %b %Y"),
        sidebar_balance=get_balance(user_id)
    )


# =========================================================
# TO-DO LIST
# =========================================================

@app.route("/todos", methods=["GET", "POST"])
@login_required
def todos():
    db = get_db()
    user_id = session["user_id"]

    columns = {
        row["name"]
        for row in db.execute("PRAGMA table_info(todos)").fetchall()
    }

    if request.method == "POST":
        title = (
            request.form.get("title")
            or request.form.get("task")
            or ""
        ).strip()

        due_date = request.form.get("due_date", "").strip() or None

        if not title:
            flash("Please enter a task title.", "error")

        elif due_date and not valid_iso_date(due_date):
            flash("Please enter a valid due date.", "error")

        else:
            try:
                if "task" in columns and "title" in columns:
                    db.execute("""
                        INSERT INTO todos
                            (user_id, task, title, due_date, completed)
                        VALUES (?, ?, ?, ?, 0)
                    """, (user_id, title, title, due_date))

                elif "task" in columns:
                    db.execute("""
                        INSERT INTO todos
                            (user_id, task, due_date, completed)
                        VALUES (?, ?, ?, 0)
                    """, (user_id, title, due_date))

                else:
                    db.execute("""
                        INSERT INTO todos
                            (user_id, title, due_date, completed)
                        VALUES (?, ?, ?, 0)
                    """, (user_id, title, due_date))

                db.commit()

                create_notification(
                    user_id,
                    "task_added",
                    "New task added",
                    f'"{title}" was added to your to-do list.',
                    "/todos"
                )

                sync_task_notifications(user_id)

                flash("Task added successfully!", "success")

            except sqlite3.Error:
                db.rollback()
                app.logger.exception("Could not save to-do task")
                flash("Unable to save the task. Please try again.", "error")

        return redirect(url_for("todos"))

    sync_task_notifications(user_id)

    task_column = "task" if "task" in columns else "title"

    tasks = db.execute(f"""
        SELECT *,
               COALESCE(title, {task_column}) AS display_title
        FROM todos
        WHERE user_id = ?
        ORDER BY
            completed ASC,
            CASE WHEN due_date IS NULL THEN 1 ELSE 0 END,
            due_date ASC,
            id DESC
    """, (user_id,)).fetchall()

    return render_template(
        "todos.html",
        todos=tasks,
        tasks=tasks,
        sidebar_balance=get_balance(user_id)
    )


# =========================================================
# TO-DO TOGGLE
# =========================================================

@app.route("/todos/toggle/<int:todo_id>", methods=["POST", "GET"])
@login_required
def toggle_todo(todo_id):
    db = get_db()
    user_id = session["user_id"]

    task = db.execute("""
        SELECT completed
        FROM todos
        WHERE id = ? AND user_id = ?
    """, (todo_id, user_id)).fetchone()

    if task:
        new_status = 0 if task["completed"] else 1

        db.execute("""
            UPDATE todos
            SET completed = ?
            WHERE id = ? AND user_id = ?
        """, (new_status, todo_id, user_id))

        db.commit()
        flash("Task status updated.", "success")

    else:
        flash("Task not found.", "error")

    return redirect(url_for("todos"))


# =========================================================
# DELETE TO-DO
# =========================================================

@app.route("/todos/delete/<int:todo_id>", methods=["POST", "GET"])
@login_required
def delete_todo(todo_id):
    db = get_db()
    user_id = session["user_id"]

    cursor = db.execute("""
        DELETE FROM todos
        WHERE id = ? AND user_id = ?
    """, (todo_id, user_id))

    db.commit()

    if cursor.rowcount:
        flash("Task deleted.", "success")
    else:
        flash("Task not found.", "error")

    return redirect(url_for("todos"))


# =========================================================
# REMINDERS API
# =========================================================

@app.route("/api/reminders")
@login_required
def reminders_api():
    db = get_db()
    user_id = session["user_id"]
    today = date.today().isoformat()

    rows = db.execute("""
        SELECT id, title, due_date, completed
        FROM todos
        WHERE user_id = ?
          AND completed = 0
          AND due_date IS NOT NULL
        ORDER BY due_date ASC
        LIMIT 20
    """, (user_id,)).fetchall()

    reminder_list = []

    for row in rows:
        task = dict(row)
        due_date = task["due_date"]

        if due_date < today:
            status = "Overdue"
        elif due_date == today:
            status = "Due today"
        else:
            status = "Upcoming"

        reminder_list.append({
            "id": task["id"],
            "title": task["title"],
            "due_date": due_date,
            "status": status
        })

    return jsonify({
        "count": len(reminder_list),
        "reminders": reminder_list
    })


# =========================================================
# NOTIFICATIONS API
# =========================================================

@app.route("/api/notifications")
@login_required
def notifications_api():
    db = get_db()
    user_id = session["user_id"]

    sync_task_notifications(user_id)
    check_budget_notification(user_id)

    rows = db.execute("""
        SELECT
            id,
            notification_type,
            title,
            message,
            link,
            is_read,
            created_at
        FROM notifications
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 50
    """, (user_id,)).fetchall()

    unread_count = db.execute("""
        SELECT COUNT(*)
        FROM notifications
        WHERE user_id = ?
          AND is_read = 0
    """, (user_id,)).fetchone()[0]

    return jsonify({
        "unread_count": unread_count,
        "notifications": [dict(row) for row in rows]
    })


@app.route(
    "/api/notifications/mark-read/<int:notification_id>",
    methods=["POST"]
)
@login_required
def mark_notification_read(notification_id):
    db = get_db()

    db.execute("""
        UPDATE notifications
        SET is_read = 1
        WHERE id = ? AND user_id = ?
    """, (notification_id, session["user_id"]))

    db.commit()

    unread_count = db.execute("""
        SELECT COUNT(*)
        FROM notifications
        WHERE user_id = ?
          AND is_read = 0
    """, (session["user_id"],)).fetchone()[0]

    return jsonify({
        "success": True,
        "unread_count": unread_count
    })


@app.route(
    "/api/notifications/mark-all-read",
    methods=["POST"]
)
@login_required
def mark_all_notifications_read():
    db = get_db()

    db.execute("""
        UPDATE notifications
        SET is_read = 1
        WHERE user_id = ?
          AND is_read = 0
    """, (session["user_id"],))

    db.commit()

    return jsonify({
        "success": True,
        "unread_count": 0
    })


# =========================================================
# APPLICATION INITIALIZATION
# =========================================================

with app.app_context():
    create_tables()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))

    debug_mode = (
        os.environ.get("FLASK_DEBUG", "false").lower()
        in ("true", "1", "t")
    )

    app.run(
        host="0.0.0.0",
        port=port,
        debug=debug_mode
    )