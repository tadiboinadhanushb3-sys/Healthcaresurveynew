import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import app as app_module


@pytest.fixture
def client(tmp_path, monkeypatch):
    database = str(tmp_path / "healthcare-test.db")
    monkeypatch.setattr(app_module, "DATABASE", database)
    monkeypatch.setitem(app_module.app.config, "TESTING", True)
    app_module.init_db()
    return app_module.app.test_client()


def csrf_token(client):
    client.get("/login")
    with client.session_transaction() as session:
        return session["csrf_token"]


def login_admin(client):
    token = csrf_token(client)
    return client.post("/login", data={
        "email": "admin@healthcare360.local",
        "password": "Admin@360",
        "csrf_token": token,
    })


def test_demo_responses_seed_once_and_are_flagged(client):
    with sqlite3.connect(app_module.DATABASE) as db:
        assert db.execute("SELECT COUNT(*) FROM survey_responses").fetchone()[0] == 36
        assert db.execute("SELECT COUNT(*) FROM survey_responses WHERE is_demo = 1").fetchone()[0] == 36

    app_module.init_db()
    with sqlite3.connect(app_module.DATABASE) as db:
        assert db.execute("SELECT COUNT(*) FROM survey_responses").fetchone()[0] == 36


def test_dashboard_and_analytics_explain_demo_values(client):
    assert login_admin(client).status_code == 302
    dashboard = client.get("/dashboard")
    analytics = client.get("/analytics")

    assert dashboard.status_code == 200
    assert b"synthetic responses" in dashboard.data
    assert b"data-values=" in dashboard.data
    assert analytics.status_code == 200
    assert b"synthetic examples" in analytics.data
    assert analytics.data.count(b"class=\"analytics-chart\"") == 6


def test_analytics_empty_state_when_filters_exclude_records(client):
    assert login_admin(client).status_code == 302
    response = client.get("/analytics?date_from=1900-01-01&date_to=1900-01-02")
    assert response.status_code == 200
    assert b"No responses match these filters." in response.data
    assert b"class=\"analytics-chart\"" not in response.data


def test_real_survey_is_separated_from_demo_responses(client):
    assert login_admin(client).status_code == 302
    token = csrf_token(client)
    response = client.post("/survey", data={
        "age_group": "31-45",
        "gender": "",
        "locality": "Powerpet",
        "chronic_awareness": "Yes",
        "exercise_frequency": "Sometimes (2-4 days/week)",
        "dietary_habits": "Mixed diet",
        "stress_management": "I use healthy coping practices",
        "sleep_habits": "7-8 hours consistently",
        "regular_checkups": "Yes, every year",
        "bp_awareness": "Yes",
        "sugar_awareness": "Yes",
        "risk_factor_knowledge": "Basic knowledge",
        "observations": "",
        "participation_confirmed": "on",
        "csrf_token": token,
    })
    assert response.status_code == 302
    with sqlite3.connect(app_module.DATABASE) as db:
        assert db.execute("SELECT COUNT(*) FROM survey_responses WHERE is_demo = 0").fetchone()[0] == 1
