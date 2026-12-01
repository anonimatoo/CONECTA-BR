import hashlib
import hmac
import json

import pyotp
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import app as backend


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(backend, "engine", engine)
    monkeypatch.setenv("APP_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setattr(backend, "STRIPE_KEY", "")
    monkeypatch.setattr(backend, "WEBHOOK_KEY", "")
    with TestClient(backend.app, base_url=backend.ORIGIN, headers={"origin": backend.ORIGIN}) as client:
        yield client
    engine.dispose()


def enroll(client, username="teste"):
    assert client.post("/api/register", json={
        "username": username, "name": "Usuário Teste", "email": f"{username}@example.org",
        "password": "ferradura-pedra-livro", "accepted": True,
    }).status_code == 201
    assert client.get("/api/me").status_code == 403
    result = client.get("/api/otp/enroll").json()
    assert result["qr"].startswith("data:image/png;base64,")
    otp = pyotp.TOTP(result["secret"]).at(backend.now())
    assert client.post("/api/otp", json={"code": otp}).status_code == 200
    return otp


def test_signup_totp_replay_logout(client):
    code = enroll(client)
    assert client.get("/api/me").json()["active"] is False
    assert client.get("/api/otp/enroll").status_code == 409
    assert client.post("/api/otp", json={"code": code}).status_code == 409
    assert client.post("/api/matrix/session").status_code == 402
    assert client.post("/api/logout").status_code == 200
    assert client.get("/api/me").status_code == 401
    assert client.post("/api/login", json={"username":"teste", "password":"ferradura-pedra-livro"}).json() == {"enroll":False}
    assert client.get("/api/me").status_code == 403


def test_cross_origin_and_billing_availability(client):
    assert client.post("/api/login", headers={"origin":"https://example.org"}).status_code == 403
    enroll(client)
    assert client.get("/api/plans").json() == {"BASIC":2990,"PREMIUM":5990,"ELITE":7999}
    assert client.post("/api/checkout", json={"plan":"INVALIDO","request_id":"01010101-0101-4101-8101-010101010101"}).status_code == 422
    assert client.post("/api/checkout", json={"plan":"BASIC","request_id":"01010101-0101-4101-8101-010101010101"}).status_code == 503
    assert client.get("/api/billing").json() == []


def test_profile_persists(client):
    enroll(client)
    data = {"name":"Novo nome","theme":"ciano"}
    assert client.put("/api/profile", json=data).status_code == 200
    for key, value in data.items():
        assert client.get("/api/me").json()[key] == value


@pytest.mark.parametrize("instance_mode", ["test", "live"])
def test_stripe_webhook_signature_pending_and_replay(client, monkeypatch, instance_mode):
    monkeypatch.setenv("STRIPE_BILLING_MODE", instance_mode)
    monkeypatch.setattr(backend, "STRIPE_KEY", "sk_test_unit")
    monkeypatch.setattr(backend, "WEBHOOK_KEY", "whsec_unit")
    enroll(client)
    with Session(backend.engine) as db:
        db.add(backend.Charge(id="abc", username="teste", plan="BASIC", amount=2990,
                              created=backend.now(), session_id="cs_test_unit"))
        db.commit()
    payload = {"id":"evt_unit","object":"event","livemode":False, "type":"checkout.session.completed",
        "data":{"object":{"id":"cs_test_unit","object":"checkout.session","currency":"brl",
                "amount_total":2990, "payment_method_types":["pix"],"payment_status":"unpaid",
                "metadata":{"charge_id":"abc"}}}}
    def send():
        body = json.dumps(payload).encode()
        timestamp = str(backend.now())
        signature = hmac.new(b"whsec_unit", timestamp.encode()+b"."+body, hashlib.sha256).hexdigest()
        return client.post("/api/stripe/webhook", content=body,
                           headers={"stripe-signature":f"t={timestamp},v1={signature}"})
    assert client.post("/api/stripe/webhook", content=b"{}").status_code == 400
    assert send().status_code == 200
    assert client.get("/api/me").json()["paid_until"] == 0
    payload["type"] = "checkout.session.async_payment_succeeded"
    payload["data"]["object"].update(payment_status="paid", payment_intent="pi_test_unit")
    assert send().status_code == 200
    paid = client.get("/api/me").json()["paid_until"]
    assert paid > backend.now() if instance_mode == "test" else paid == 0
    assert send().status_code == 200
    assert client.get("/api/me").json()["paid_until"] == paid


def test_owner_boundaries_and_gateway_secrecy(client, monkeypatch):
    from stripe_admin import Gateway, Owner
    enroll(client)
    assert client.get("/api/owner").status_code == 403
    assert client.get("/api/owner/stripe").status_code == 403
    with Session(backend.engine) as db:
        account = db.get(backend.Account, "teste")
        secret = backend.unseal(account.otp)
        db.add(Owner(id=1, username=account.username))
        db.commit()
    timestamp = (backend.now() // 30 + 1) * 30
    monkeypatch.setattr(backend, "now", lambda: timestamp)
    code = pyotp.TOTP(secret).at(timestamp)
    key = "sk_test_" + "a" * 30
    webhook = "whsec_" + "b" * 30
    response = client.put("/api/owner/stripe/test", json={"secret_key": key, "webhook_secret": webhook, "code": code})
    assert response.status_code == 200
    result = client.get("/api/owner/stripe")
    assert key not in result.text and webhook not in result.text
    assert result.json()["modes"][0]["configured"] is True
    with Session(backend.engine) as db:
        stored = db.get(Gateway, "test")
        assert stored.key != key and backend.unseal(stored.key) == key
        assert stored.webhook != webhook and backend.unseal(stored.webhook) == webhook
    assert client.put("/api/owner/stripe/test", json={"secret_key": key, "webhook_secret": webhook, "code": code}).status_code == 409


def test_basic_cannot_create_group_through_api(client):
    enroll(client)
    with Session(backend.engine) as db:
        account = db.get(backend.Account, "teste")
        account.plan = "BASIC"
        account.paid_until = backend.now() + 3600
        db.commit()
    test = client.post("/api/groups", json={"name":"Não permitido"})
    assert test.status_code == 403
    assert client.get("/api/groups").json() == {"owned": [], "invitations": []}
