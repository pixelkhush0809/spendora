import sqlite3

conn = sqlite3.connect("database.db")

for table in ["income", "expenses"]:
    print("\n---", table.upper(), "---")
    rows = conn.execute(
        "SELECT user_id, substr(date, 1, 7) AS month, "
        "COUNT(*), SUM(amount) "
        "FROM " + table +
        " GROUP BY user_id, substr(date, 1, 7) "
        "ORDER BY user_id, month"
    ).fetchall()

    for row in rows:
        print("user_id:", row[0], "| month:", row[1],
              "| records:", row[2], "| total:", row[3])

conn.close()
