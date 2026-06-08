from __future__ import annotations

from flask import Blueprint, abort, redirect, render_template, request, url_for

from .db import get_db
from .validators import collect_expense_errors, collect_trip_errors

bp = Blueprint("budget", __name__)

CATEGORIES = ["Еда", "Жильё", "Транспорт", "Развлечения", "Покупки", "Другое"]


def fetch_trip_or_404(trip_id: int):
    trip = get_db().execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if trip is None:
        abort(404)
    return trip


def calculate_trip_summary(trip_id: int, budget: float) -> dict:
    row = get_db().execute(
        "SELECT COALESCE(SUM(amount), 0) AS total FROM expenses WHERE trip_id = ?",
        (trip_id,),
    ).fetchone()
    spent = float(row["total"])
    remaining = float(budget) - spent
    percent = 0 if budget <= 0 else min(round(spent / float(budget) * 100), 100)
    return {"spent": spent, "remaining": remaining, "percent": percent}


@bp.route("/")
def index():
    query = request.args.get("q", "").strip()
    db = get_db()
    if query:
        trips = db.execute(
            """
            SELECT t.*, COALESCE(SUM(e.amount), 0) AS spent
            FROM trips t
            LEFT JOIN expenses e ON e.trip_id = t.id
            WHERE LOWER(t.title) LIKE LOWER(?) OR LOWER(t.place) LIKE LOWER(?)
            GROUP BY t.id
            ORDER BY t.created_at DESC
            """,
            (f"%{query}%", f"%{query}%"),
        ).fetchall()
    else:
        trips = db.execute(
            """
            SELECT t.*, COALESCE(SUM(e.amount), 0) AS spent
            FROM trips t
            LEFT JOIN expenses e ON e.trip_id = t.id
            GROUP BY t.id
            ORDER BY t.created_at DESC
            """
        ).fetchall()
    return render_template("index.html", trips=trips, query=query)


@bp.route("/trips/new", methods=("GET", "POST"))
def create_trip():
    errors: list[str] = []
    if request.method == "POST":
        errors = collect_trip_errors(request.form)
        if not errors:
            get_db().execute(
                """
                INSERT INTO trips (title, place, budget, currency, start_date, end_date)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    request.form["title"].strip(),
                    request.form["place"].strip(),
                    float(request.form["budget"]),
                    request.form.get("currency", "RUB").strip() or "RUB",
                    request.form.get("start_date", ""),
                    request.form.get("end_date", ""),
                ),
            )
            get_db().commit()
            return redirect(url_for("budget.index"))
    return render_template("trip_form.html", trip=None, errors=errors, title="Новая поездка")


@bp.route("/trips/<int:trip_id>")
def trip_detail(trip_id: int):
    trip = fetch_trip_or_404(trip_id)
    category = request.args.get("category", "").strip()
    db = get_db()
    if category:
        expenses = db.execute(
            "SELECT * FROM expenses WHERE trip_id = ? AND category = ? ORDER BY expense_date DESC, id DESC",
            (trip_id, category),
        ).fetchall()
    else:
        expenses = db.execute(
            "SELECT * FROM expenses WHERE trip_id = ? ORDER BY expense_date DESC, id DESC",
            (trip_id,),
        ).fetchall()
    summary = calculate_trip_summary(trip_id, float(trip["budget"]))
    return render_template(
        "trip_detail.html",
        trip=trip,
        expenses=expenses,
        summary=summary,
        categories=CATEGORIES,
        active_category=category,
    )


@bp.route("/trips/<int:trip_id>/edit", methods=("GET", "POST"))
def edit_trip(trip_id: int):
    trip = fetch_trip_or_404(trip_id)
    errors: list[str] = []
    if request.method == "POST":
        errors = collect_trip_errors(request.form)
        if not errors:
            get_db().execute(
                """
                UPDATE trips
                SET title = ?, place = ?, budget = ?, currency = ?, start_date = ?, end_date = ?
                WHERE id = ?
                """,
                (
                    request.form["title"].strip(),
                    request.form["place"].strip(),
                    float(request.form["budget"]),
                    request.form.get("currency", "RUB").strip() or "RUB",
                    request.form.get("start_date", ""),
                    request.form.get("end_date", ""),
                    trip_id,
                ),
            )
            get_db().commit()
            return redirect(url_for("budget.trip_detail", trip_id=trip_id))
    return render_template("trip_form.html", trip=trip, errors=errors, title="Редактирование поездки")


@bp.route("/trips/<int:trip_id>/delete", methods=("POST",))
def delete_trip(trip_id: int):
    fetch_trip_or_404(trip_id)
    get_db().execute("DELETE FROM trips WHERE id = ?", (trip_id,))
    get_db().commit()
    return redirect(url_for("budget.index"))


@bp.route("/trips/<int:trip_id>/expenses/new", methods=("GET", "POST"))
def create_expense(trip_id: int):
    trip = fetch_trip_or_404(trip_id)
    errors: list[str] = []
    if request.method == "POST":
        errors = collect_expense_errors(request.form)
        if not errors:
            get_db().execute(
                """
                INSERT INTO expenses (trip_id, category, description, amount, expense_date)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    trip_id,
                    request.form["category"].strip(),
                    request.form["description"].strip(),
                    float(request.form["amount"]),
                    request.form.get("expense_date", ""),
                ),
            )
            get_db().commit()
            return redirect(url_for("budget.trip_detail", trip_id=trip_id))
    return render_template(
        "expense_form.html",
        trip=trip,
        expense=None,
        errors=errors,
        categories=CATEGORIES,
        title="Новый расход",
    )


@bp.route("/expenses/<int:expense_id>/edit", methods=("GET", "POST"))
def edit_expense(expense_id: int):
    expense = get_db().execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()
    if expense is None:
        abort(404)
    trip = fetch_trip_or_404(expense["trip_id"])
    errors: list[str] = []
    if request.method == "POST":
        errors = collect_expense_errors(request.form)
        if not errors:
            get_db().execute(
                """
                UPDATE expenses
                SET category = ?, description = ?, amount = ?, expense_date = ?
                WHERE id = ?
                """,
                (
                    request.form["category"].strip(),
                    request.form["description"].strip(),
                    float(request.form["amount"]),
                    request.form.get("expense_date", ""),
                    expense_id,
                ),
            )
            get_db().commit()
            return redirect(url_for("budget.trip_detail", trip_id=expense["trip_id"]))
    return render_template(
        "expense_form.html",
        trip=trip,
        expense=expense,
        errors=errors,
        categories=CATEGORIES,
        title="Редактирование расхода",
    )


@bp.route("/expenses/<int:expense_id>/delete", methods=("POST",))
def delete_expense(expense_id: int):
    expense = get_db().execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()
    if expense is None:
        abort(404)
    trip_id = expense["trip_id"]
    get_db().execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    get_db().commit()
    return redirect(url_for("budget.trip_detail", trip_id=trip_id))


@bp.app_errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404
