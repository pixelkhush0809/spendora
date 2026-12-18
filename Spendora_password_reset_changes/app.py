from flask import Flask, render_template, request, redirect, session, flash
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

app = Flask(__name__)

app.secret_key = "personal-expense-tracker-secret-key"

DATABASE = "database.db"


# =========================================
# DATABASE CONNECTION
# =========================================

def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


# =========================================
# CREATE DATABASE TABLES
# =========================================

def create_tables():

    connection = get_db()

    # USERS TABLE
    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            profile_icon TEXT DEFAULT '👩🏻‍💻'
        )
    """)

    # INCOME TABLE
    connection.execute("""
        CREATE TABLE IF NOT EXISTS income (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            source TEXT NOT NULL,
            amount REAL NOT NULL,
            date TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # EXPENSE TABLE
    connection.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            date TEXT NOT NULL,
            description TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # TO-DO TABLE
    connection.execute("""
        CREATE TABLE IF NOT EXISTS todos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            task TEXT NOT NULL,
            due_date TEXT,
            completed INTEGER DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # BUDGET TABLE
    connection.execute("""
        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            month TEXT NOT NULL,
            amount REAL NOT NULL,
            UNIQUE(user_id, month),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    connection.commit()
    connection.close()


# =========================================
# LOGIN
# =========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        login_value = request.form.get(
            "email",
            ""
        ).strip()

        password = request.form.get(
            "password",
            ""
        )

        connection = get_db()

        user = connection.execute(
            """
            SELECT *
            FROM users
            WHERE email = ? OR username = ?
            """,
            (
                login_value,
                login_value
            )
        ).fetchone()

        connection.close()

        if user is None:

            flash(
                "Invalid email/username or password."
            )

            return redirect("/login")

        if not check_password_hash(
            user["password"],
            password
        ):

            flash(
                "Invalid email/username or password."
            )

            return redirect("/login")

        session.clear()

        session["user_id"] = user["id"]

        session["username"] = user["username"]

        return redirect("/")

    return render_template("auth.html")


# =========================================
# REGISTER
# =========================================

@app.route("/register", methods=["POST"])
def register():

    username = request.form.get(
        "username",
        ""
    ).strip()

    email = request.form.get(
        "email",
        ""
    ).strip()

    password = request.form.get(
        "password",
        ""
    )

    confirm_password = request.form.get(
        "confirm_password",
        ""
    )

    if not username or not email or not password:

        flash(
            "Please fill in all required fields."
        )

        return redirect("/login")

    if password != confirm_password:

        flash(
            "Passwords do not match."
        )

        return redirect("/login")

    if len(password) < 6:

        flash(
            "Password must be at least 6 characters."
        )

        return redirect("/login")

    connection = get_db()

    existing_email = connection.execute(
        """
        SELECT id
        FROM users
        WHERE email = ?
        """,
        (email,)
    ).fetchone()

    if existing_email:

        connection.close()

        flash(
            "This email is already registered."
        )

        return redirect("/login")

    existing_username = connection.execute(
        """
        SELECT id
        FROM users
        WHERE username = ?
        """,
        (username,)
    ).fetchone()

    if existing_username:

        connection.close()

        flash(
            "This username is already taken."
        )

        return redirect("/login")

    hashed_password = generate_password_hash(
        password
    )

    connection.execute(
        """
        INSERT INTO users
        (
            username,
            email,
            password
        )
        VALUES (?, ?, ?)
        """,
        (
            username,
            email,
            hashed_password
        )
    )

    connection.commit()

    connection.close()

    flash(
        "Account created successfully! Please login. 🎀"
    )

    return redirect("/login")




# =========================================
# FORGOT PASSWORD
# =========================================

@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()

        connection = get_db()
        user = connection.execute(
            "SELECT id FROM users WHERE lower(email) = ?",
            (email,)
        ).fetchone()
        connection.close()

        # Always show a generic message so the page doesn't reveal
        # whether an email address is registered.
        if user:
            serializer = URLSafeTimedSerializer(app.secret_key)
            token = serializer.dumps(user["id"], salt="password-reset")
            reset_link = (
                request.host_url.rstrip("/")
                + "/reset-password/"
                + token
            )

            # Local college-project demo: copy this URL from the terminal.
            # For a deployed app, send it through a configured email service.
            app.logger.info("Password reset link for %s: %s", email, reset_link)

        flash(
            "If that email is registered, a reset link has been generated. "
            "For this local demo, check the Flask terminal."
        )
        return redirect("/forgot-password")

    return render_template("forgot_password.html")


# =========================================
# RESET PASSWORD
# =========================================

@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    serializer = URLSafeTimedSerializer(app.secret_key)

    try:
        user_id = serializer.loads(
            token,
            salt="password-reset",
            max_age=1800  # Token expires after 30 minutes.
        )
    except (BadSignature, SignatureExpired):
        flash("This reset link is invalid or has expired.")
        return redirect("/forgot-password")

    connection = get_db()
    user = connection.execute(
        "SELECT id FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()
    connection.close()

    if user is None:
        flash("This reset link is invalid or has expired.")
        return redirect("/forgot-password")

    if request.method == "POST":
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
        elif password != confirm_password:
            flash("Passwords do not match.")
        else:
            connection = get_db()
            connection.execute(
                "UPDATE users SET password = ? WHERE id = ?",
                (generate_password_hash(password), user_id)
            )
            connection.commit()
            connection.close()

            flash("Password changed successfully. Please log in.")
            return redirect("/login")

    return render_template("reset_password.html")



# =========================================
# DASHBOARD
# =========================================

@app.route("/")
def home():

    if "user_id" not in session:

        return redirect("/login")

    connection = get_db()


    # =====================================
    # USER
    # =====================================

    user = connection.execute(
        """
        SELECT *
        FROM users
        WHERE id = ?
        """,
        (session["user_id"],)
    ).fetchone()


    # =====================================
    # THIS MONTH'S INCOME
    # =====================================

    income_result = connection.execute(
        """
        SELECT
            COALESCE(SUM(amount), 0)
            AS total_income

        FROM income

        WHERE user_id = ?

        AND (
            strftime('%Y-%m', date) = strftime('%Y-%m', 'now')
            OR substr(date, 4, 7) = strftime('%m-%Y', 'now')
        )
        """,
        (session["user_id"],)
    ).fetchone()

    total_income = income_result[
        "total_income"
    ]


    # =====================================
    # THIS MONTH'S EXPENSE
    # =====================================

    expense_result = connection.execute(
        """
        SELECT
            COALESCE(SUM(amount), 0)
            AS total_expense

        FROM expenses

        WHERE user_id = ?

        AND (
            strftime('%Y-%m', date) = strftime('%Y-%m', 'now')
            OR substr(date, 4, 7) = strftime('%m-%Y', 'now')
        )
        """,
        (session["user_id"],)
    ).fetchone()

    total_expense = expense_result[
        "total_expense"
    ]


    # =====================================
    # THIS MONTH'S NET SAVINGS
    # =====================================

    net_savings = (
        total_income
        -
        total_expense
    )


    # =====================================
    # OVERALL INCOME
    # =====================================

    overall_income_result = connection.execute(
        """
        SELECT
            COALESCE(SUM(amount), 0)
            AS overall_income

        FROM income

        WHERE user_id = ?
        """,
        (session["user_id"],)
    ).fetchone()

    overall_income = overall_income_result[
        "overall_income"
    ]


    # =====================================
    # OVERALL EXPENSE
    # =====================================

    overall_expense_result = connection.execute(
        """
        SELECT
            COALESCE(SUM(amount), 0)
            AS overall_expense

        FROM expenses

        WHERE user_id = ?
        """,
        (session["user_id"],)
    ).fetchone()

    overall_expense = overall_expense_result[
        "overall_expense"
    ]


    # =====================================
    # OVERALL BALANCE
    # =====================================

    overall_balance = (
        overall_income
        -
        overall_expense
    )


    # =====================================
    # INCOME TRANSACTIONS
    # =====================================

    income_transactions = connection.execute(
        """
        SELECT
            id,
            date,
            source AS description,
            'Income' AS category,
            amount,
            'income' AS transaction_type
        FROM income
        WHERE user_id = ?
        """,
        (session["user_id"],)
    ).fetchall()


    # =====================================
    # EXPENSE TRANSACTIONS
    # =====================================

    expense_transactions = connection.execute(
        """
        SELECT
            id,
            date,
            description,
            category,
            amount,
            'expense' AS transaction_type
        FROM expenses
        WHERE user_id = ?
        """,
        (session["user_id"],)
    ).fetchall()


    # =====================================
    # COMBINE TRANSACTIONS
    # =====================================

    transactions = (
        list(income_transactions)
        +
        list(expense_transactions)
    )


    # =====================================
    # SORT TRANSACTIONS
    # =====================================

    transactions.sort(
        key=lambda transaction:
            transaction["date"],
        reverse=True
    )


    # =====================================
    # GET TO-DO TASKS
    # =====================================

    todos = connection.execute(
        """
        SELECT
            id,
            task,
            due_date,
            completed
        FROM todos
        WHERE user_id = ?
        ORDER BY
            completed ASC,
            due_date ASC,
            id DESC
        """,
        (session["user_id"],)
    ).fetchall()


    # =====================================
    # MONTHLY BUDGET
    # =====================================

    budget_result = connection.execute(
        """
        SELECT amount
        FROM budgets
        WHERE user_id = ?
        AND month = strftime('%Y-%m', 'now')
        """,
        (session["user_id"],)
    ).fetchone()

    budget_amount = (
        budget_result["amount"]
        if budget_result
        else 0
    )

    budget_spent = total_expense

    budget_remaining = (
        budget_amount - budget_spent
    )


    # =====================================
    # MONTHLY EXPENSE REPORT BY CATEGORY
    # =====================================

    report_rows = connection.execute(
        """
        SELECT
            category,
            COALESCE(SUM(amount), 0) AS total

        FROM expenses

        WHERE user_id = ?

        AND (
            strftime('%Y-%m', date) = strftime('%Y-%m', 'now')
            OR substr(date, 4, 7) = strftime('%m-%Y', 'now')
        )

        GROUP BY category
        ORDER BY total DESC
        """,
        (session["user_id"],)
    ).fetchall()


    connection.close()


    # =====================================
    # SEND DATA TO HTML
    # =====================================

    return render_template(
        "index.html",

        user=user,

        total_income=total_income,

        total_expense=total_expense,

        net_savings=net_savings,

        overall_balance=overall_balance,

        transactions=transactions,

        todos=todos,

        budget_amount=budget_amount,

        budget_spent=budget_spent,

        budget_remaining=budget_remaining,

        report_rows=report_rows
    )


# =========================================
# ADD INCOME
# =========================================

@app.route(
    "/add_income",
    methods=["POST"]
)
def add_income():

    if "user_id" not in session:

        return redirect("/login")

    source = request.form.get(
        "source",
        ""
    ).strip()

    amount = request.form.get(
        "amount",
        ""
    )

    date = request.form.get(
        "date",
        ""
    )

    if not source or not amount or not date:

        flash(
            "Please fill in all income details."
        )

        return redirect("/")

    connection = get_db()

    connection.execute(
        """
        INSERT INTO income
        (
            user_id,
            source,
            amount,
            date
        )
        VALUES (?, ?, ?, ?)
        """,
        (
            session["user_id"],
            source,
            amount,
            date
        )
    )

    connection.commit()

    connection.close()

    flash(
        "Income added successfully! 💰"
    )

    return redirect("/")


# =========================================
# ADD EXPENSE
# =========================================

@app.route(
    "/add_expense",
    methods=["POST"]
)
def add_expense():

    if "user_id" not in session:

        return redirect("/login")

    description = request.form.get(
        "description",
        ""
    ).strip()

    amount = request.form.get(
        "amount",
        ""
    )

    category = request.form.get(
        "category",
        ""
    )

    date = request.form.get(
        "date",
        ""
    )

    if (
        not description
        or not amount
        or not category
        or not date
    ):

        flash(
            "Please fill in all expense details."
        )

        return redirect("/")

    connection = get_db()

    connection.execute(
        """
        INSERT INTO expenses
        (
            user_id,
            amount,
            category,
            date,
            description
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            session["user_id"],
            amount,
            category,
            date,
            description
        )
    )

    connection.commit()

    connection.close()

    flash(
        "Expense added successfully! 💸"
    )

    return redirect("/")


# =========================================
# EDIT INCOME
# =========================================

@app.route(
    "/edit_income/<int:transaction_id>",
    methods=["POST"]
)
def edit_income(transaction_id):

    if "user_id" not in session:

        return redirect("/login")

    source = request.form.get(
        "source",
        ""
    ).strip()

    amount = request.form.get(
        "amount",
        ""
    )

    date = request.form.get(
        "date",
        ""
    )

    if not source or not amount or not date:

        flash(
            "Please fill in all income details."
        )

        return redirect("/")

    connection = get_db()

    connection.execute(
        """
        UPDATE income

        SET
            source = ?,
            amount = ?,
            date = ?

        WHERE
            id = ?

            AND user_id = ?
        """,
        (
            source,
            amount,
            date,
            transaction_id,
            session["user_id"]
        )
    )

    connection.commit()

    connection.close()

    flash(
        "Income updated successfully! ✏️"
    )

    return redirect("/")


# =========================================
# EDIT EXPENSE
# =========================================

@app.route(
    "/edit_expense/<int:transaction_id>",
    methods=["POST"]
)
def edit_expense(transaction_id):

    if "user_id" not in session:

        return redirect("/login")

    description = request.form.get(
        "description",
        ""
    ).strip()

    amount = request.form.get(
        "amount",
        ""
    )

    category = request.form.get(
        "category",
        ""
    )

    date = request.form.get(
        "date",
        ""
    )

    if (
        not description
        or not amount
        or not category
        or not date
    ):

        flash(
            "Please fill in all expense details."
        )

        return redirect("/")

    connection = get_db()

    connection.execute(
        """
        UPDATE expenses

        SET
            description = ?,
            amount = ?,
            category = ?,
            date = ?

        WHERE
            id = ?

            AND user_id = ?
        """,
        (
            description,
            amount,
            category,
            date,
            transaction_id,
            session["user_id"]
        )
    )

    connection.commit()

    connection.close()

    flash(
        "Expense updated successfully! ✏️"
    )

    return redirect("/")


# =========================================
# DELETE INCOME
# =========================================

@app.route(
    "/delete_income/<int:transaction_id>",
    methods=["POST"]
)
def delete_income(transaction_id):

    if "user_id" not in session:

        return redirect("/login")

    connection = get_db()

    connection.execute(
        """
        DELETE FROM income

        WHERE
            id = ?

            AND user_id = ?
        """,
        (
            transaction_id,
            session["user_id"]
        )
    )

    connection.commit()

    connection.close()

    flash(
        "Income deleted successfully. 🗑️"
    )

    return redirect("/")


# =========================================
# DELETE EXPENSE
# =========================================

@app.route(
    "/delete_expense/<int:transaction_id>",
    methods=["POST"]
)
def delete_expense(transaction_id):

    if "user_id" not in session:

        return redirect("/login")

    connection = get_db()

    connection.execute(
        """
        DELETE FROM expenses

        WHERE
            id = ?

            AND user_id = ?
        """,
        (
            transaction_id,
            session["user_id"]
        )
    )

    connection.commit()

    connection.close()

    flash(
        "Expense deleted successfully. 🗑️"
    )

    return redirect("/")


# =========================================
# SET MONTHLY BUDGET
# =========================================

@app.route("/set_budget", methods=["POST"])
def set_budget():

    if "user_id" not in session:

        return redirect("/login")

    amount = request.form.get(
        "budget_amount",
        ""
    ).strip()

    if not amount:

        flash(
            "Please enter a monthly budget amount."
        )

        return redirect("/")

    try:
        amount = float(amount)

        if amount <= 0:
            raise ValueError

    except ValueError:

        flash(
            "Budget must be a number greater than 0."
        )

        return redirect("/")

    connection = get_db()

    connection.execute(
        """
        INSERT INTO budgets
        (user_id, month, amount)
        VALUES (?, strftime('%Y-%m', 'now'), ?)
        ON CONFLICT(user_id, month)
        DO UPDATE SET amount = excluded.amount
        """,
        (
            session["user_id"],
            amount
        )
    )

    connection.commit()
    connection.close()

    flash(
        "Monthly budget saved successfully! 💰"
    )

    return redirect("/")


# =========================================
# ADD TO-DO TASK
# =========================================

@app.route(
    "/add_todo",
    methods=["POST"]
)
def add_todo():

    if "user_id" not in session:

        return redirect("/login")

    task = request.form.get(
        "task",
        ""
    ).strip()

    due_date = request.form.get(
        "due_date",
        ""
    )

    if not task:

        flash(
            "Please enter a task."
        )

        return redirect("/")

    connection = get_db()

    connection.execute(
        """
        INSERT INTO todos
        (
            user_id,
            task,
            due_date
        )
        VALUES (?, ?, ?)
        """,
        (
            session["user_id"],
            task,
            due_date
        )
    )

    connection.commit()

    connection.close()

    flash(
        "Task added successfully! 📋"
    )

    return redirect("/")


# =========================================
# COMPLETE / UNCOMPLETE TO-DO
# =========================================

@app.route(
    "/toggle_todo/<int:todo_id>",
    methods=["POST"]
)
def toggle_todo(todo_id):

    if "user_id" not in session:

        return redirect("/login")

    connection = get_db()

    todo = connection.execute(
        """
        SELECT completed
        FROM todos

        WHERE
            id = ?

            AND user_id = ?
        """,
        (
            todo_id,
            session["user_id"]
        )
    ).fetchone()

    if todo:

        new_status = (
            0
            if todo["completed"] == 1
            else 1
        )

        connection.execute(
            """
            UPDATE todos

            SET completed = ?

            WHERE
                id = ?

                AND user_id = ?
            """,
            (
                new_status,
                todo_id,
                session["user_id"]
            )
        )

        connection.commit()

    connection.close()

    return redirect("/")


# =========================================
# EDIT TO-DO TASK
# =========================================

@app.route(
    "/edit_todo/<int:todo_id>",
    methods=["POST"]
)
def edit_todo(todo_id):

    if "user_id" not in session:

        return redirect("/login")

    task = request.form.get(
        "task",
        ""
    ).strip()

    due_date = request.form.get(
        "due_date",
        ""
    )

    if not task:

        flash(
            "Please enter a task."
        )

        return redirect("/")

    connection = get_db()

    connection.execute(
        """
        UPDATE todos

        SET
            task = ?,
            due_date = ?

        WHERE
            id = ?

            AND user_id = ?
        """,
        (
            task,
            due_date,
            todo_id,
            session["user_id"]
        )
    )

    connection.commit()
    connection.close()

    flash(
        "Task updated successfully! ✏️"
    )

    return redirect("/")


# =========================================
# DELETE TO-DO
# =========================================

@app.route(
    "/delete_todo/<int:todo_id>",
    methods=["POST"]
)
def delete_todo(todo_id):

    if "user_id" not in session:

        return redirect("/login")

    connection = get_db()

    connection.execute(
        """
        DELETE FROM todos

        WHERE
            id = ?

            AND user_id = ?
        """,
        (
            todo_id,
            session["user_id"]
        )
    )

    connection.commit()

    connection.close()

    flash(
        "Task deleted successfully. 🗑️"
    )

    return redirect("/")


# =========================================
# UPDATE PROFILE ICON
# =========================================

@app.route(
    "/update_profile_icon",
    methods=["POST"]
)
def update_profile_icon():

    if "user_id" not in session:

        return redirect("/login")

    profile_icon = request.form.get(
        "profile_icon",
        "👩🏻‍💻"
    )

    connection = get_db()

    connection.execute(
        """
        UPDATE users

        SET profile_icon = ?

        WHERE id = ?
        """,
        (
            profile_icon,
            session["user_id"]
        )
    )

    connection.commit()

    connection.close()

    return redirect("/")


# =========================================
# LOGOUT
# =========================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect("/login")


# =========================================
# RUN APPLICATION
# =========================================

if __name__ == "__main__":

    create_tables()

    app.run(
        debug=True,
        host="127.0.0.1",
        port=5000
    )