
from flask import Flask, render_template, request, redirect, Response, flash
import sqlite3
import csv
import io
from datetime import datetime

app = Flask(__name__)
app.secret_key = "expense_tracker_secret"


def get_db_connection():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn


def create_table():
    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            date TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


create_table()


def validate_transaction(transaction_type, amount, category, date):

    if transaction_type not in ["Income", "Expense"]:
        return "Please select a valid transaction type."

    try:
        amount = float(amount)
    except (ValueError, TypeError):
        return "Please enter a valid amount."

    if amount <= 0:
        return "Amount must be greater than zero."

    if not category or not category.strip():
        return "Please select a category."

    if category not in [
        "Food", "Travel", "Shopping",
        "Education", "Salary", "Other"
    ]:
        return "Please select a valid category."

    try:
        datetime.strptime(date, "%Y-%m-%d")
    except (ValueError, TypeError):
        return "Please select a valid date."

    return None


@app.route("/", methods=["GET", "POST"])
def home():

    conn = get_db_connection()

    if request.method == "POST":

        transaction_type = request.form.get("type", "")
        amount = request.form.get("amount", "")
        category = request.form.get("category", "")
        date = request.form.get("date", "")

        error = validate_transaction(
            transaction_type, amount, category, date
        )

        if error:
            conn.close()
            flash(error, "error")
            return redirect("/")

        conn.execute(
            """INSERT INTO transactions
            (type, amount, category, date)
            VALUES (?, ?, ?, ?)""",
            (transaction_type, float(amount), category, date)
        )

        conn.commit()
        conn.close()

        flash("Transaction added successfully!", "success")
        return redirect("/")

    search = request.args.get("search", "").strip()
    filter_type = request.args.get("filter_type", "")

    query = "SELECT * FROM transactions WHERE 1=1"
    params = []

    if search:
        query += " AND category LIKE ?"
        params.append("%" + search + "%")

    if filter_type in ["Income", "Expense"]:
        query += " AND type = ?"
        params.append(filter_type)

    query += " ORDER BY id DESC"

    transactions = conn.execute(query, params).fetchall()

    total_income = conn.execute(
        "SELECT SUM(amount) FROM transactions WHERE type = 'Income'"
    ).fetchone()[0] or 0

    total_expenses = conn.execute(
        "SELECT SUM(amount) FROM transactions WHERE type = 'Expense'"
    ).fetchone()[0] or 0

    balance = total_income - total_expenses

    category_summary = conn.execute("""
        SELECT category, SUM(amount) AS total
        FROM transactions
        WHERE type = 'Expense'
        GROUP BY category
    """).fetchall()

    monthly_data = conn.execute("""
        SELECT strftime('%Y-%m', date) AS month,
        SUM(amount) AS total
        FROM transactions
        WHERE type = 'Expense'
        GROUP BY strftime('%Y-%m', date)
        ORDER BY month DESC
    """).fetchall()

    monthly_summary = []

    for item in monthly_data:
        month_name = datetime.strptime(
            item["month"], "%Y-%m"
        ).strftime("%B %Y")

        monthly_summary.append({
            "month": month_name,
            "total": item["total"]
        })

    conn.close()

    return render_template(
        "index.html",
        income=total_income,
        expenses=total_expenses,
        balance=balance,
        transactions=transactions,
        category_summary=category_summary,
        monthly_summary=monthly_summary,
        search=search,
        filter_type=filter_type
    )


@app.route("/delete/<int:id>")
def delete_transaction(id):

    conn = get_db_connection()
    conn.execute("DELETE FROM transactions WHERE id = ?", (id,))
    conn.commit()
    conn.close()

    flash("Transaction deleted successfully!", "success")
    return redirect("/")


@app.route("/edit/<int:id>", methods=["GET", "POST"])
def edit_transaction(id):

    conn = get_db_connection()

    transaction = conn.execute(
        "SELECT * FROM transactions WHERE id = ?", (id,)
    ).fetchone()

    if transaction is None:
        conn.close()
        return "Transaction not found", 404

    categories = [
        "Food", "Travel", "Shopping",
        "Education", "Salary", "Other"
    ]

    if request.method == "POST":

        transaction_type = request.form.get("type", "")
        amount = request.form.get("amount", "")
        category = request.form.get("category", "")
        date = request.form.get("date", "")

        error = validate_transaction(
            transaction_type, amount, category, date
        )

        if error:
            conn.close()
            flash(error, "error")
            return redirect("/edit/" + str(id))

        conn.execute("""
            UPDATE transactions
            SET type = ?, amount = ?, category = ?, date = ?
            WHERE id = ?
        """, (transaction_type, float(amount), category, date, id))

        conn.commit()
        conn.close()

        flash("Transaction updated successfully!", "success")
        return redirect("/")

    conn.close()

    return render_template(
        "edit.html",
        transaction=transaction,
        categories=categories
    )


@app.route("/download")
def download_report():

    conn = get_db_connection()

    transactions = conn.execute(
        """SELECT type, category, amount, date
        FROM transactions ORDER BY date DESC"""
    ).fetchall()

    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Transaction Type",
        "Category",
        "Amount (INR)",
        "Date"
    ])

    for transaction in transactions:
        writer.writerow([
            transaction["type"],
            transaction["category"],
            transaction["amount"],
            transaction["date"]
        ])

    csv_data = "\ufeff" + output.getvalue()

    return Response(
        csv_data,
        mimetype="text/csv",
        headers={
            "Content-Disposition":
            "attachment; filename=expense_report.csv"
        }
    )


if __name__ == "__main__":
    app.run(debug=True)
