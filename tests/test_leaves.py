import pytest
from fastapi.testclient import TestClient

H = {"X-API-Key": "test-key"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))  # fresh DB per test
    monkeypatch.setenv("API_KEY", "test-key")
    from app.main import app
    return TestClient(app)


def make(client, emp, start, end):
    return client.post("/leaves", json={"employee_id": emp, "start_date": start, "end_date": end}, headers=H)


def approve(client, leave_id):
    return client.post(f"/leaves/{leave_id}/approve", headers=H)


def approved(client, emp, start, end):
    lid = make(client, emp, start, end).json()["id"]
    assert approve(client, lid).status_code == 200
    return lid


# ---- success cases ----
def test_create_leave_is_pending(client):
    r = make(client, "ravi", "2026-12-10", "2026-12-15")
    assert r.status_code == 201
    assert r.json()["status"] == "pending"


def test_approve_leave(client):
    lid = make(client, "ravi", "2026-12-10", "2026-12-15").json()["id"]
    r = approve(client, lid)
    assert r.status_code == 200 and r.json()["status"] == "approved"


# ---- the main rule: overlaps ----
def test_overlap_inside_is_rejected(client):
    approved(client, "ravi", "2026-12-10", "2026-12-15")
    lid = make(client, "ravi", "2026-12-12", "2026-12-14").json()["id"]
    r = approve(client, lid)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "OVERLAP"


def test_overlap_partial_is_rejected(client):
    approved(client, "ravi", "2026-12-10", "2026-12-15")
    lid = make(client, "ravi", "2026-12-14", "2026-12-18").json()["id"]
    assert approve(client, lid).status_code == 409


# ---- boundary cases ----
def test_touching_on_same_day_is_overlap(client):
    approved(client, "ravi", "2026-12-10", "2026-12-15")
    lid = make(client, "ravi", "2026-12-15", "2026-12-20").json()["id"]  # shares 15 Dec
    assert approve(client, lid).status_code == 409


def test_next_day_is_allowed(client):
    approved(client, "ravi", "2026-12-10", "2026-12-15")
    lid = make(client, "ravi", "2026-12-16", "2026-12-20").json()["id"]
    assert approve(client, lid).status_code == 200


def test_single_day_leave_works(client):
    lid = make(client, "ravi", "2026-12-10", "2026-12-10").json()["id"]
    assert approve(client, lid).status_code == 200


def test_other_employee_same_dates_is_allowed(client):
    approved(client, "ravi", "2026-12-10", "2026-12-15")
    lid = make(client, "meena", "2026-12-10", "2026-12-15").json()["id"]
    assert approve(client, lid).status_code == 200


def test_pending_requests_may_overlap_until_approved(client):
    a = make(client, "ravi", "2026-12-10", "2026-12-15").json()["id"]
    b = make(client, "ravi", "2026-12-12", "2026-12-16").json()["id"]
    assert approve(client, a).status_code == 200
    assert approve(client, b).status_code == 409


# ---- repeated requests ----
def test_approving_twice_is_safe(client):
    lid = make(client, "ravi", "2026-12-10", "2026-12-15").json()["id"]
    assert approve(client, lid).status_code == 200
    r = approve(client, lid)
    assert r.status_code == 200 and r.json()["status"] == "approved"


# ---- invalid input -> controlled errors ----
def test_end_before_start_rejected(client):
    r = make(client, "ravi", "2026-12-15", "2026-12-10")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_bad_date_format_rejected(client):
    r = make(client, "ravi", "not-a-date", "2026-12-10")
    assert r.status_code == 422


def test_empty_employee_rejected(client):
    assert make(client, "", "2026-12-10", "2026-12-12").status_code == 422

def test_whitespace_employee_rejected(client):
    r = make(client, "   ", "2026-12-10", "2026-12-12")
    assert r.status_code == 422


def test_missing_field_rejected(client):
    r = client.post("/leaves", json={"employee_id": "ravi"}, headers=H)
    assert r.status_code == 422


def test_unknown_leave_is_404(client):
    r = approve(client, 999)
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


def test_missing_api_key_is_401(client):
    r = client.get("/leaves")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "UNAUTHORIZED"



# ---- additional API tests ----

def test_list_all_leaves(client):
    make(client, "ravi", "2026-12-10", "2026-12-12")
    make(client, "meena", "2026-12-15", "2026-12-18")

    r = client.get("/leaves", headers=H)

    assert r.status_code == 200
    assert len(r.json()) == 2


def test_filter_leaves_by_employee(client):
    make(client, "ravi", "2026-12-10", "2026-12-12")
    make(client, "meena", "2026-12-15", "2026-12-18")

    r = client.get("/leaves?employee_id=ravi", headers=H)

    assert r.status_code == 200
    assert len(r.json()) == 1
    assert r.json()[0]["employee_id"] == "ravi"


def test_get_existing_leave(client):
    created = make(client, "ravi", "2026-12-10", "2026-12-12")
    leave_id = created.json()["id"]

    r = client.get(f"/leaves/{leave_id}", headers=H)

    assert r.status_code == 200
    assert r.json()["id"] == leave_id
    assert r.json()["employee_id"] == "ravi"
