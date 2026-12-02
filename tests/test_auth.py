def test_register_creates_session_and_hashes_password(client, db):
    from app.models import User
    r = client.post("/api/auth/register", json={"full_name": "Asha", "email": "Asha.Test@Example.com", "password": "Secret123"})
    assert r.status_code == 201
    me = client.get("/api/auth/me").json()
    assert me["email"] == "asha.test@example.com" and me["role"] == "customer"
    stored = db.query(User).filter_by(email="asha.test@example.com").one().password_hash
    assert stored.startswith("scrypt$") and "Secret123" not in stored


def test_duplicate_email_is_rejected(client):
    body = {"full_name": "Dup", "email": "dup@example.com", "password": "Secret123"}
    assert client.post("/api/auth/register", json=body).status_code == 201
    client.post("/api/auth/logout")
    r = client.post("/api/auth/register", json=body)
    assert r.status_code == 409


def test_weak_passwords_and_bad_emails_are_rejected(client):
    for body in ({"full_name": "X Y", "email": "a@b.co", "password": "short1"},
                 {"full_name": "X Y", "email": "a@b.co", "password": "lettersonly"},
                 {"full_name": "X Y", "email": "not-an-email", "password": "Secret123"}):
        r = client.post("/api/auth/register", json=body)
        assert r.status_code == 422, body


def test_login_errors_do_not_reveal_which_emails_exist(client):
    wrong = client.post("/api/auth/login", json={"email": "demo@stylesense.dev", "password": "nope"})
    unknown = client.post("/api/auth/login", json={"email": "ghost@nowhere.dev", "password": "nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_logout_ends_session(customer):
    assert customer.get("/api/auth/me").status_code == 200
    customer.post("/api/auth/logout")
    assert customer.get("/api/auth/me").status_code == 401


def test_admin_routes_require_admin_role(client, customer):
    assert customer.get("/api/admin/analytics").status_code == 403
    customer.post("/api/auth/logout")
    assert client.get("/api/admin/analytics").status_code == 401
    assert client.get("/api/me/wishlist").status_code == 401
