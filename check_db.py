import os
import sqlite3

path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "database.db")
print("Database path:", path)
print("Database exists:", os.path.exists(path))

conn = sqlite3.connect(path)
tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
print("Tables:", tables)

for table in ["income", "expenses"]:
    if table in [row[0] for row in tables]:
        result = conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(amount), 0) FROM " + table
        ).fetchone()
        print(table.upper(), "count:", result[0], "total:", result[1])
    else:
        print(table.upper(), "table not found")

conn.close()
