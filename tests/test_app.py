import pytest

from travel_budget import create_app
from travel_budget.db import get_db, init_db
from travel_budget.validators import validate_required


@pytest.fixture
def app(tmp_path):
    db_path = tmp_path / "test.sqlite"
    app = create_app({"TESTING": True, "DATABASE": str(db_path)})
    with app.app_context():
        init_db()
    return app


@pytest.fixture
def client(app):
    return app.test_client()


def test_index_page_returns_200(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Travel Budget" in response.get_data(as_text=True)


def test_add_trip_saves_object_to_database(client, app):
    response = client.post(
        "/trips/new",
        data={
            "title": "Казань 2026",
            "place": "Казань",
            "budget": "50000",
            "currency": "RUB",
            "start_date": "2026-07-01",
            "end_date": "2026-07-05",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    with app.app_context():
        trip = get_db().execute("SELECT * FROM trips WHERE title = ?", ("Казань 2026",)).fetchone()
        assert trip is not None
        assert trip["place"] == "Казань"


def test_expense_filter_returns_only_selected_category(client, app):
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO trips (title, place, budget, currency) VALUES (?, ?, ?, ?)", ("Питер", "Санкт-Петербург", 40000, "RUB"))
        trip_id = db.execute("SELECT id FROM trips WHERE title = ?", ("Питер",)).fetchone()["id"]
        db.execute("INSERT INTO expenses (trip_id, category, description, amount) VALUES (?, ?, ?, ?)", (trip_id, "Еда", "Кафе", 1200))
        db.execute("INSERT INTO expenses (trip_id, category, description, amount) VALUES (?, ?, ?, ?)", (trip_id, "Транспорт", "Ж/д билет", 3500))
        db.commit()
    response = client.get(f"/trips/{trip_id}?category=Еда")
    html = response.get_data(as_text=True)
    assert "Кафе" in html
    assert "Ж/д билет" not in html


def test_missing_trip_returns_404(client):
    response = client.get("/trips/999")
    assert response.status_code == 404
    assert "404" in response.get_data(as_text=True)


def test_required_validator_rejects_empty_field():
    assert validate_required("", "Название") == "Поле «Название» обязательно для заполнения."
    assert validate_required("  ", "Название") == "Поле «Название» обязательно для заполнения."
    assert validate_required("Поездка", "Название") is None
